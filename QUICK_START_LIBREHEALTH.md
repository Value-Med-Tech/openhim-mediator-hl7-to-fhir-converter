# Quick Start: LibreHealth to Medplum via OpenHIM

## Overview

You can now send data directly from LibreHealth Radiology to Medplum via OpenHIM **without using HL7**. The mediator accepts LibreHealth JSON format and converts it directly to FHIR.

## Flow

```
LibreHealth RIS (JSON) → OpenHIM → Mediator → Medplum (FHIR)
```

## Endpoints

Send LibreHealth JSON to these endpoints:

- **`/librehealth/order`** - For radiology orders → FHIR ServiceRequest
- **`/librehealth/report`** - For radiology reports → FHIR DiagnosticReport  
- **`/librehealth/patient`** - For patient data → FHIR Patient
- **`/librehealth`** - Auto-detects resource type

## Quick Test

### 1. Test Order Endpoint

```bash
curl -X POST http://localhost:5100/librehealth/order \
  -H "Content-Type: application/json" \
  -d @tests/sample_librehealth_order.json
```

### 2. Test Report Endpoint

```bash
curl -X POST http://localhost:5100/librehealth/report \
  -H "Content-Type: application/json" \
  -d @tests/sample_librehealth_report.json
```

## Setup OpenHIM Channel

1. Log into OpenHIM Console (http://localhost:5105)
2. Go to Channels
3. Create new channel:
   - **Name**: LibreHealth to FHIR
   - **URL Pattern**: `^/librehealth`
   - **Route Host**: `hl7-fhir-mediator`
   - **Route Port**: `3000`
   - **Route Path**: `/librehealth/order` (or `/librehealth/report`)
   - **Methods**: POST
   - **Content-Type**: application/json

## Configure LibreHealth

You need to configure LibreHealth to send data to OpenHIM. Options:

### Option 1: Webhook (if supported)
Point LibreHealth webhooks to:
- `http://openhim-core:8080/librehealth/order`
- `http://openhim-core:8080/librehealth/report`

### Option 2: Polling Service
Create a service that polls LibreHealth API and forwards to OpenHIM (see `docs/LIBREHEALTH_DIRECT_INTEGRATION.md`)

### Option 3: Event Listener
Configure LibreHealth event listeners to POST to OpenHIM endpoints

## JSON Format

### Order Example
```json
{
  "uuid": "order-123",
  "orderNumber": "ORD-001",
  "patient": {
    "uuid": "patient-456",
    "person": {
      "display": "John Doe",
      "gender": "M",
      "birthdate": "1980-01-15"
    }
  },
  "concept": {
    "display": "CT CHEST W/O CONTRAST"
  },
  "scheduledDate": "2024-01-15T12:00:00"
}
```

### Report Example
```json
{
  "uuid": "report-123",
  "order": {
    "orderNumber": "ORD-001"
  },
  "reportBody": "Findings...",
  "impression": "Impression...",
  "reportType": "FINAL",
  "reportDate": "2024-01-15T13:00:00"
}
```

## Verify

1. Check OpenHIM Console → Transactions
2. Check Medplum → Resources (ServiceRequest, DiagnosticReport, Patient)

## Documentation

- Full integration guide: `docs/LIBREHEALTH_DIRECT_INTEGRATION.md`
- Testing guide: `docs/TESTING_GUIDE.md`

