"""
Pydantic model for FHIR R4 ServiceRequest (radiology order).
Used for validation in Medplum → LibreHealth order-create flow.
"""

from typing import Any, List, Optional

from pydantic import BaseModel, field_validator


# Recognized imaging category systems and codes (SNOMED CT / HL7)
IMAGING_CATEGORY_SYSTEMS = frozenset({
    "http://terminology.hl7.org/CodeSystem/service-category",
    "http://snomed.info/sct",
})
IMAGING_CATEGORY_CODES = frozenset({
    "imaging",
    "363679005",
    "363680008",
})


class CodingSchema(BaseModel):
    """FHIR Coding (system, code, display)."""
    system: Optional[str] = None
    code: Optional[str] = None
    display: Optional[str] = None


class CodeableConceptSchema(BaseModel):
    """FHIR CodeableConcept."""
    coding: Optional[List[CodingSchema]] = None
    text: Optional[str] = None


class ReferenceSchema(BaseModel):
    """FHIR Reference (e.g. Patient/123)."""
    reference: Optional[str] = None
    display: Optional[str] = None


class CategoryEntrySchema(BaseModel):
    """Single category entry with coding."""
    coding: Optional[List[CodingSchema]] = None


class ServiceRequestSchema(BaseModel):
    """
    FHIR R4 ServiceRequest for radiology orders.
    Validates status=active, intent=order, imaging category, code, subject, requester.
    """
    resourceType: str = "ServiceRequest"
    status: str = "active"
    intent: str = "order"
    category: List[CategoryEntrySchema]
    code: CodeableConceptSchema
    subject: ReferenceSchema
    requester: ReferenceSchema

    id: Optional[str] = None
    encounter: Optional[ReferenceSchema] = None
    occurrenceDateTime: Optional[str] = None
    priority: Optional[str] = None
    authoredOn: Optional[str] = None

    @field_validator("resourceType")
    @classmethod
    def resource_type_must_be_service_request(cls, v: str) -> str:
        if v != "ServiceRequest":
            raise ValueError("resourceType must be ServiceRequest")
        return v

    @field_validator("status")
    @classmethod
    def status_must_be_active(cls, v: str) -> str:
        if v != "active":
            raise ValueError("status must be active")
        return v

    @field_validator("intent")
    @classmethod
    def intent_must_be_order(cls, v: str) -> str:
        if v != "order":
            raise ValueError("intent must be order")
        return v

    @field_validator("category")
    @classmethod
    def category_must_contain_imaging(cls, v: List[Any]) -> List[Any]:
        if not v:
            raise ValueError("category must contain imaging (e.g. service-category imaging or SNOMED imaging)")
        for cat in v:
            codings = getattr(cat, "coding", None) or (cat.get("coding") if isinstance(cat, dict) else [])
            if not codings:
                continue
            for c in codings:
                if hasattr(c, "model_dump"):
                    coding = c.model_dump()
                elif isinstance(c, dict):
                    coding = c
                else:
                    coding = {}
                system = (coding.get("system") or "").strip()
                code = (coding.get("code") or "").strip()
                if system in IMAGING_CATEGORY_SYSTEMS and code in IMAGING_CATEGORY_CODES:
                    return v
                if "snomed" in system.lower() and code:
                    return v
                # Accept code "imaging" (or known codes) even when system is missing (e.g. Medplum UI)
                if code in IMAGING_CATEGORY_CODES:
                    return v
        raise ValueError("category must contain imaging (e.g. service-category imaging or SNOMED imaging)")

    @field_validator("subject")
    @classmethod
    def subject_must_be_patient_ref(cls, v: Any) -> Any:
        ref = v.reference if isinstance(v, ReferenceSchema) else (v.get("reference") if isinstance(v, dict) else "")
        if not ref or not isinstance(ref, str) or "Patient/" not in ref:
            raise ValueError("subject must be a reference to a Patient")
        return v

    def to_fhir_dict(self) -> dict:
        """Export to FHIR-style dict (e.g. for response or PATCH)."""
        return self.model_dump(exclude_none=True, by_alias=False)
