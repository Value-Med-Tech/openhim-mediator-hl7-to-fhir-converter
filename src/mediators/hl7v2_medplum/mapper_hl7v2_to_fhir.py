"""
Parse HL7 v2 ORU^R01 messages and build FHIR ImagingStudy and DiagnosticReport resources.
"""
from typing import Any, Dict, List, Optional


def _segment_fields(segment: str) -> List[str]:
    """Split an HL7 segment into fields (pipe-delimited)."""
    return segment.split("|")


def _get_segments(raw_message: str) -> List[str]:
    """Split raw HL7 message into segments (\\r or \\n)."""
    if not raw_message or not raw_message.strip():
        raise ValueError("HL7 message is empty")
    normalized = raw_message.replace("\r\n", "\r").replace("\n", "\r")
    segments = [s.strip() for s in normalized.split("\r") if s.strip()]
    if not segments:
        raise ValueError("HL7 message has no segments")
    return segments


def _get_message_type(segments: List[str]) -> str:
    """Extract message type from MSH-9 (e.g. ORU^R01)."""
    for seg in segments:
        if seg.startswith("MSH|"):
            fields = _segment_fields(seg)
            if len(fields) > 8:
                return (fields[8] or "").strip()
            break
    return ""


def parse_oru_r01(raw_message: str) -> Dict[str, Any]:
    """
    Parse an HL7 v2 ORU^R01 message and extract placer order number, accession number,
    study instance UID, and report findings.

    Returns a dict with keys: placer_order_number, accession_number, study_instance_uid, findings.
    Raises ValueError if the message is not ORU^R01 or required segments are missing.
    """
    segments = _get_segments(raw_message)
    msg_type = _get_message_type(segments)
    if msg_type != "ORU^R01":
        raise ValueError(f"Expected message type ORU^R01, got: {msg_type}")

    placer_order_number = ""
    accession_number = ""
    study_instance_uid = ""
    findings_parts: List[str] = []

    for seg in segments:
        if seg.startswith("ORC|"):
            fields = _segment_fields(seg)
            if len(fields) > 2 and not placer_order_number:
                placer_order_number = (fields[2] or "").strip()
            if len(fields) > 3 and not accession_number:
                accession_number = (fields[3] or "").strip()
        elif seg.startswith("OBR|"):
            fields = _segment_fields(seg)
            if len(fields) > 2 and not placer_order_number:
                placer_order_number = (fields[2] or "").strip()
            if len(fields) > 3 and not accession_number:
                accession_number = (fields[3] or "").strip()
        elif seg.startswith("OBX|"):
            fields = _segment_fields(seg)
            if len(fields) > 5:
                findings_parts.append((fields[5] or "").strip())
        elif seg.startswith("ZDS|"):
            fields = _segment_fields(seg)
            if len(fields) > 1:
                study_instance_uid = (fields[1] or "").strip()

    if not placer_order_number:
        raise ValueError("Placer order number not found in ORC-2 or OBR-2")

    return {
        "placer_order_number": placer_order_number,
        "accession_number": accession_number or "",
        "study_instance_uid": study_instance_uid or "",
        "findings": " ".join(p for p in findings_parts if p).strip(),
    }


# HL7 order status (ORC-5) and order control (ORC-1) to FHIR ServiceRequest.status
# FHIR: draft | active | on-hold | revoked | completed | cancelled | entered-in-error
_HL7_TO_FHIR_ORDER_STATUS: Dict[str, str] = {
    "CM": "completed",   # complete
    "CA": "cancelled",   # cancel
    "IP": "active",      # in progress (FHIR has no in-progress; use active)
    "SC": "active",      # scheduled
    "RE": "revoked",     # revised / reject
    "OH": "on-hold",     # on hold
    "HD": "on-hold",     # hold
    "RP": "active",      # replace
    "OK": "active",      # order accepted
    "UA": "active",      # unable to accept
    "NW": "active",      # new
    "UC": "active",      # unchanged
    "DC": "cancelled",   # discontinue
}


def hl7_order_status_to_fhir(hl7_code: str) -> str:
    """
    Map HL7 order status (ORC-5) or order control (ORC-1) to FHIR ServiceRequest.status.
    Returns 'active' for unknown codes.
    """
    if not hl7_code:
        return "active"
    code = (hl7_code or "").strip().upper()
    return _HL7_TO_FHIR_ORDER_STATUS.get(code, "active")


def parse_order_status_message(raw_message: str) -> Dict[str, Any]:
    """
    Parse an HL7 order status message (e.g. ORM^O01 or any message with ORC).
    Extracts placer order number (ORC-2 / OBR-2) and order status from ORC-5 (fallback ORC-1).

    Returns a dict with keys: placer_order_number, order_status_hl7, order_status_fhir.
    Raises ValueError if placer order number is missing.
    """
    segments = _get_segments(raw_message)
    placer_order_number = ""
    order_status_hl7 = ""

    for seg in segments:
        if seg.startswith("ORC|"):
            fields = _segment_fields(seg)
            if len(fields) > 2:
                placer_order_number = (fields[2] or "").strip()
            if len(fields) > 5:
                order_status_hl7 = (fields[5] or "").strip()  # ORC-5 order status
            if not order_status_hl7 and len(fields) > 1:
                order_status_hl7 = (fields[1] or "").strip()  # ORC-1 order control
        elif seg.startswith("OBR|") and not placer_order_number:
            fields = _segment_fields(seg)
            if len(fields) > 2:
                placer_order_number = (fields[2] or "").strip()

    if not placer_order_number:
        raise ValueError("Placer order number not found in ORC-2 or OBR-2")

    order_status_fhir = hl7_order_status_to_fhir(order_status_hl7)
    return {
        "placer_order_number": placer_order_number,
        "order_status_hl7": order_status_hl7 or "(none)",
        "order_status_fhir": order_status_fhir,
    }


def build_imaging_study(
    patient_ref: str,
    service_request_ref: str,
    accession_number: str,
    study_uid: str,
    endpoint_id: str,
) -> Dict[str, Any]:
    """
    Build a FHIR ImagingStudy resource.
    """
    identifiers: List[Dict[str, Any]] = []
    if accession_number:
        identifiers.append({
            "use": "official",
            "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v2-0203", "code": "ACSN"}]},
            "value": accession_number,
        })
    if study_uid:
        identifiers.append({
            "system": "urn:dicom:uid",
            "value": study_uid,
        })

    resource: Dict[str, Any] = {
        "resourceType": "ImagingStudy",
        "status": "available",
        "subject": {"reference": patient_ref},
        "basedOn": [{"reference": service_request_ref}],
        "endpoint": [{"reference": f"Endpoint/{endpoint_id}"}],
    }
    if identifiers:
        resource["identifier"] = identifiers
    return resource


def build_diagnostic_report(
    patient_ref: str,
    service_request_ref: str,
    imaging_study_ref: str,
    findings: str,
    accession_number: str,
    study_uid: str,
    ris_base_url: str,
    ohif_base_url: str,
) -> Dict[str, Any]:
    """
    Build a FHIR DiagnosticReport resource with RIS and OHIF links.
    """
    ris_url = ris_base_url.rstrip("/") + "/" + (accession_number.lstrip("/") if accession_number else "")
    ohif_url = ohif_base_url.rstrip("/") + "/" + (study_uid.lstrip("/") if study_uid else "")

    presented_form: List[Dict[str, Any]] = [
        {"contentType": "text/html", "url": ris_url, "title": "RIS Report"},
    ]
    if ohif_url:
        presented_form.append({"contentType": "text/html", "url": ohif_url, "title": "OHIF Viewer"})

    resource: Dict[str, Any] = {
        "resourceType": "DiagnosticReport",
        "status": "final",
        "code": {
            "coding": [
                {
                    "system": "http://loinc.org",
                    "code": "18748-4",
                    "display": "Diagnostic imaging report",
                }
            ]
        },
        "subject": {"reference": patient_ref},
        "basedOn": [{"reference": service_request_ref}],
        "imagingStudy": [{"reference": imaging_study_ref}],
        "presentedForm": presented_form,
    }
    if findings:
        resource["conclusion"] = findings
    elif ohif_url:
        resource["conclusion"] = ohif_url
    return resource
