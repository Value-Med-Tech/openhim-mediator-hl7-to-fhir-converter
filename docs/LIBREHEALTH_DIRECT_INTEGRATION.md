# LibreHealth to Medplum Direct Integration Guide

This guide shows how to send data directly from LibreHealth Radiology to Medplum via OpenHIM, **without using HL7**.

## Architecture

```
LibreHealth RIS (REST/JSON)
    ↓
OpenHIM Core
    ↓
HL7-FHIR Mediator (/librehealth endpoints)
    ↓
Medplum (FHIR)
```

## Endpoints Available

The mediator now supports direct LibreHealth JSON input through these endpoints:

1. **`/librehealth`** - Auto-detects resource type (order, report, or patient)
2. **`/librehealth/order`** - Specifically for radiology orders
3. **`/librehealth/report`** - Specifically for radiology reports
4. **`/librehealth/patient`** - Specifically for patient data

## Setup

### 1. Configure OpenHIM Channel

In OpenHIM Console, create a channel for LibreHealth:

- **Name**: LibreHealth to FHIR Converter
- **URL Pattern**: `^/librehealth`
- **Route Type**: HTTP
- **Route Host**: `hl7-fhir-mediator`
- **Route Port**: `3000`
- **Route Path**: `/librehealth` (or specific path like `/librehealth/order`)
- **Methods**: POST
- **Content-Type**: application/json

### 2. Configure LibreHealth to Send to OpenHIM

You have several options:

#### Option A: Webhook (if supported)
Configure LibreHealth to send webhooks to:
```
http://openhim-core:8080/librehealth/order
http://openhim-core:8080/librehealth/report
```

#### Option B: Polling Service
Create a service that polls LibreHealth REST API and forwards to OpenHIM:

```python
import requests
import time

LIBREHEALTH_URL = "http://librehealth:8080/ws/rest/v1"
OPENHIM_URL = "http://openhim-core:8080"

def poll_and_forward_orders():
    """Poll for new orders and forward to OpenHIM"""
    # Get new orders
    response = requests.get(f"{LIBREHEALTH_URL}/radiologyorder?status=ACTIVE")
    orders = response.json().get('results', [])
    
    for order in orders:
        # Forward to OpenHIM
        requests.post(
            f"{OPENHIM_URL}/librehealth/order",
            json=order,
            headers={'Content-Type': 'application/json'}
        )

while True:
    poll_and_forward_orders()
    time.sleep(60)  # Poll every minute
```

#### Option C: Event Listener
If LibreHealth supports event listeners, configure them to POST to OpenHIM endpoints.

## JSON Format Examples

### Radiology Order

```json
{
  "uuid": "order-uuid-123",
  "orderNumber": "ORD-12345",
  "patient": {
    "uuid": "patient-uuid-456",
    "person": {
      "display": "John Doe",
      "gender": "M",
      "birthdate": "1980-01-15"
    }
  },
  "concept": {
    "display": "CT CHEST W/O CONTRAST",
    "uuid": "concept-uuid-789"
  },
  "orderer": {
    "display": "Dr. Smith"
  },
  "scheduledDate": "2024-01-15T12:00:00",
  "urgency": "ROUTINE",
  "orderStatus": "ACTIVE"
}
```

**Sends to**: `POST /librehealth/order`

**Converts to**: FHIR ServiceRequest

### Radiology Report

```json
{
  "uuid": "report-uuid-123",
  "order": {
    "uuid": "order-uuid-123",
    "orderNumber": "ORD-12345",
    "patient": {
      "uuid": "patient-uuid-456"
    }
  },
  "reportBody": "No acute cardiopulmonary process. No pleural effusion.",
  "impression": "Normal chest CT.",
  "reportType": "FINAL",
  "reportDate": "2024-01-15T13:00:00",
  "principalResultsInterpreter": {
    "display": "Dr. Radiologist"
  }
}
```

**Sends to**: `POST /librehealth/report`

**Converts to**: FHIR DiagnosticReport

### Patient

```json
{
  "uuid": "patient-uuid-456",
  "person": {
    "display": "John Doe",
    "gender": "M",
    "birthdate": "1980-01-15",
    "addresses": [{
      "address1": "123 Main St",
      "cityVillage": "City",
      "stateProvince": "ST",
      "postalCode": "12345",
      "country": "USA"
    }],
    "phoneNumber": "555-1234"
  }
}
```

**Sends to**: `POST /librehealth/patient`

**Converts to**: FHIR Patient

## Testing

### Test Order Endpoint

```bash
curl -X POST http://localhost:5100/librehealth/order \
  -H "Content-Type: application/json" \
  -d '{
    "uuid": "test-order-123",
    "orderNumber": "ORD-TEST-001",
    "patient": {
      "uuid": "test-patient-456",
      "person": {
        "display": "Test Patient",
        "gender": "M",
        "birthdate": "1980-01-15"
      }
    },
    "concept": {
      "display": "CT CHEST W/O CONTRAST"
    },
    "orderer": {
      "display": "Dr. Test"
    },
    "scheduledDate": "2024-01-15T12:00:00",
    "urgency": "ROUTINE"
  }'
```

### Test Report Endpoint

```bash
curl -X POST http://localhost:5100/librehealth/report \
  -H "Content-Type: application/json" \
  -d '{
    "uuid": "test-report-123",
    "order": {
      "uuid": "test-order-123",
      "orderNumber": "ORD-TEST-001"
    },
    "reportBody": "Test findings",
    "impression": "Test impression",
    "reportType": "FINAL",
    "reportDate": "2024-01-15T13:00:00"
  }'
```

### Test Auto-Detect Endpoint

```bash
# The /librehealth endpoint will auto-detect the resource type
curl -X POST http://localhost:5100/librehealth \
  -H "Content-Type: application/json" \
  -H "X-Resource-Type: order" \
  -d '{...order JSON...}'
```

## Field Mapping

### Order → ServiceRequest

| LibreHealth Field | FHIR Field |
|-------------------|------------|
| orderNumber | identifier.value |
| concept.display | code.coding.display |
| patient.uuid | subject.reference |
| scheduledDate | occurrenceDateTime |
| urgency | priority |
| orderStatus | status |

### Report → DiagnosticReport

| LibreHealth Field | FHIR Field |
|-------------------|------------|
| uuid | identifier.value |
| reportBody | presentedForm |
| impression | conclusion |
| reportType | status |
| reportDate | effectiveDateTime |
| order.orderNumber | basedOn.reference |

### Patient → Patient

| LibreHealth Field | FHIR Field |
|-------------------|------------|
| uuid | identifier.value |
| person.display | name |
| person.gender | gender |
| person.birthdate | birthDate |
| person.addresses | address |
| person.phoneNumber | telecom |

## Verification

1. **Check OpenHIM Transactions**
   - Log into OpenHIM Console
   - Navigate to Transactions
   - Find your transaction
   - Verify request (LibreHealth JSON) and response (FHIR resource)

2. **Check Medplum**
   - Log into Medplum
   - Navigate to Resources
   - Search for ServiceRequest, DiagnosticReport, or Patient
   - Verify resources were created correctly

## Error Handling

The mediator will return appropriate error codes:

- **400**: Invalid JSON or missing required fields
- **500**: Conversion or FHIR server error

Error response format:
```json
{
  "status": "Error",
  "message": "Error description"
}
```

## Next Steps

1. Configure LibreHealth to send data to OpenHIM
2. Test with sample orders and reports
3. Monitor transactions in OpenHIM
4. Verify resources in Medplum
5. Set up error alerting and monitoring

## Notes

- The converter auto-detects resource type if not specified
- Patient references are created using LibreHealth UUIDs
- All dates should be in ISO 8601 format
- The converter handles missing optional fields gracefully

