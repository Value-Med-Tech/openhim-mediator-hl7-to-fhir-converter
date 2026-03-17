# FHIR ServiceRequest Schema (Radiology Order)

This document defines the expected shape of FHIR R4 ServiceRequest resources accepted by the Medplum → LibreHealth order-create flow.

## Required Fields

| Field | Type | Requirement |
|-------|------|-------------|
| `resourceType` | string | MUST be `"ServiceRequest"` |
| `status` | string | MUST be `"active"` |
| `intent` | string | MUST be `"order"` |
| `category` | array | MUST contain imaging (see below) |
| `code` | CodeableConcept | Required (procedure) |
| `subject` | Reference | Required; reference to Patient |
| `requester` | Reference | Required for ordering provider (Practitioner or Organization) |

## Category (Imaging)

The mediator accepts ServiceRequests whose category indicates imaging. Valid patterns:

- **HL7 service-category**: `http://terminology.hl7.org/CodeSystem/service-category` with code `imaging`
- **SNOMED**: e.g. `http://snomed.info/sct` with imaging-related codes (e.g. `363679005` Imaging, `363680008` X-ray of chest)

At least one category coding must match an imaging system/code.

## Optional Fields

| Field | Type | Notes |
|-------|------|-------|
| `id` | string | Used as externalOrderId for ID mapping |
| `encounter` | Reference | Encounter reference; resolved if present |
| `occurrenceDateTime` | dateTime | Scheduled date/time |
| `priority` | code | routine, urgent, etc. (mapped to LibreHealth urgency) |
| `authoredOn` | dateTime | When the order was authored |

## Example ServiceRequest (minimal valid)

```json
{
  "resourceType": "ServiceRequest",
  "id": "sr-001",
  "status": "active",
  "intent": "order",
  "category": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/service-category",
          "code": "imaging"
        }
      ]
    }
  ],
  "code": {
    "coding": [
      {
        "system": "http://snomed.info/sct",
        "code": "363680008",
        "display": "X-ray of chest"
      }
    ]
  },
  "subject": {
    "reference": "Patient/patient-123"
  },
  "requester": {
    "reference": "Practitioner/practitioner-456"
  },
  "encounter": {
    "reference": "Encounter/encounter-789"
  }
}
```

## Validation Rules (mediator)

- **Reject (HTTP 400)** if:
  - `resourceType` is not `"ServiceRequest"`
  - `status` is not `"active"`
  - `intent` is not `"order"`
  - `category` is missing or does not contain an imaging coding
  - `subject` or `requester` is missing (subject required; requester used for ordering provider)
  - `code` is missing

References (`subject`, `requester`, `encounter`) are resolved from the FHIR server (Medplum). If Patient cannot be resolved or required identifiers are missing, the request fails with 400/404.
