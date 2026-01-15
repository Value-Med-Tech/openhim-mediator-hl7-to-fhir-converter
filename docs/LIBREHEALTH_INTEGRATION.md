# LibreHealth Radiology Integration Guide

## LibreHealth Radiology Data Format

Based on current information about LibreHealth Radiology (LH-Radiology), here's what we know about its data format:

### Current Format Support

1. **REST API with JSON** (Primary Format)
   - LibreHealth Radiology exposes data via REST API endpoints
   - Returns JSON representations of internal data models
   - Resources include:
     - `RadiologyOrderResource` - For imaging orders
     - Patient resources
     - Report resources
   - Endpoints typically follow pattern: `/ws/rest/v1/radiologyorder`

2. **HL7 Support Status**
   - HL7 queue/tables exist in the database
   - Community discussions indicate HL7 export is **not fully implemented**
   - No definitive evidence of production-ready HL7 message sending
   - Forum posts show users trying to implement HL7 export

3. **FHIR Support Status**
   - Discussions about REST JSON to FHIR JSON mapping
   - Not fully implemented in production
   - Some UI components may use FHIR resources internally

## Integration Options

### Option 1: REST API to HL7 Adapter (Recommended)

Since LibreHealth primarily uses REST API, you'll need an adapter layer:

```
LibreHealth RIS (REST/JSON) → Adapter → HL7 Messages → OpenHIM → Mediator → Medplum
```

#### Implementation Steps:

1. **Create REST API Listener/Webhook**
   - Listen for order creation events from LibreHealth
   - Listen for report completion events
   - Can be implemented as:
     - Webhook endpoint in LibreHealth (if supported)
     - Polling service that queries LibreHealth REST API
     - Event listener in LibreHealth (if event system exists)

2. **Convert REST JSON to HL7**
   - Map LibreHealth JSON to HL7 segments:
     - Patient data → PID segment
     - Order data → ORC + OBR segments (ORM^O01)
     - Report data → OBR + OBX segments (ORU^R01)

3. **Send HL7 to OpenHIM**
   - POST HL7 message to OpenHIM channel
   - Existing mediator will handle conversion to FHIR

#### Sample Adapter Code Structure:

```python
# librehealth_adapter.py
import requests
from hl7_parser import HL7Parser
from hl7_builder import HL7Builder

class LibreHealthAdapter:
    def __init__(self, librehealth_api_url, openhim_url):
        self.librehealth_url = librehealth_api_url
        self.openhim_url = openhim_url
        self.hl7_builder = HL7Builder()
    
    def convert_order_to_hl7(self, order_json):
        """Convert LibreHealth order JSON to HL7 ORM message"""
        # Extract patient info
        patient = order_json.get('patient', {})
        # Extract order info
        order = order_json.get('order', {})
        
        # Build HL7 message
        hl7_message = self.hl7_builder.build_orm(
            patient_id=patient.get('uuid'),
            patient_name=patient.get('person', {}).get('display'),
            order_number=order.get('orderNumber'),
            procedure_code=order.get('concept', {}).get('display'),
            # ... other fields
        )
        return hl7_message
    
    def send_to_openhim(self, hl7_message):
        """Send HL7 message to OpenHIM"""
        response = requests.post(
            f"{self.openhim_url}/hl7",
            data=hl7_message,
            headers={'Content-Type': 'text/plain'}
        )
        return response
```

### Option 2: Direct REST to FHIR Conversion

Skip HL7 entirely and convert directly:

```
LibreHealth RIS (REST/JSON) → REST to FHIR Converter → Medplum
```

This would require:
- New converter service (not using this mediator)
- Direct mapping from LibreHealth JSON to FHIR resources
- Bypassing OpenHIM (or using it as pass-through)

### Option 3: Enhance LibreHealth to Export HL7

If you have access to LibreHealth codebase:
- Implement HL7 export functionality
- Add HL7 message generation for orders and reports
- Send directly to OpenHIM

## Recommended Approach

**Use Option 1 (REST to HL7 Adapter)** because:
1. Leverages existing HL7→FHIR mediator
2. Maintains OpenHIM as middleware
3. Standard HL7 format for interoperability
4. Easier to debug and monitor

## LibreHealth REST API Structure

Based on LibreHealth Toolkit patterns, typical endpoints:

### Radiology Orders
```
GET /ws/rest/v1/radiologyorder/{uuid}
GET /ws/rest/v1/radiologyorder?patient={patient_uuid}
POST /ws/rest/v1/radiologyorder (if supported)
```

### Sample Order JSON Structure (Inferred)
```json
{
  "uuid": "order-uuid",
  "orderNumber": "ORD-12345",
  "patient": {
    "uuid": "patient-uuid",
    "person": {
      "display": "John Doe",
      "gender": "M",
      "birthdate": "1980-01-15"
    }
  },
  "concept": {
    "display": "CT CHEST W/O CONTRAST",
    "uuid": "concept-uuid"
  },
  "orderer": {
    "display": "Dr. Smith"
  },
  "scheduledDate": "2024-01-15T12:00:00",
  "urgency": "ROUTINE"
}
```

### Sample Report JSON Structure (Inferred)
```json
{
  "uuid": "report-uuid",
  "order": {
    "uuid": "order-uuid",
    "orderNumber": "ORD-12345"
  },
  "patient": {
    "uuid": "patient-uuid"
  },
  "reportDate": "2024-01-15T13:00:00",
  "reportType": "FINAL",
  "principalResultsInterpreter": {
    "display": "Dr. Radiologist"
  },
  "reportBody": "No acute cardiopulmonary process...",
  "impression": "Normal chest CT"
}
```

## Mapping Guide

### LibreHealth Order → HL7 ORM

| LibreHealth Field | HL7 Segment | HL7 Field |
|-------------------|-------------|-----------|
| order.orderNumber | ORC | ORC.2 (Placer Order Number) |
| order.orderNumber | OBR | OBR.2 (Placer Order Number) |
| order.concept.display | OBR | OBR.4 (Universal Service ID) |
| order.scheduledDate | OBR | OBR.7 (Observation Date/Time) |
| patient.person.display | PID | PID.5 (Patient Name) |
| patient.uuid | PID | PID.3 (Patient ID) |
| patient.person.birthdate | PID | PID.7 (Date of Birth) |
| patient.person.gender | PID | PID.8 (Sex) |

### LibreHealth Report → HL7 ORU

| LibreHealth Field | HL7 Segment | HL7 Field |
|-------------------|-------------|-----------|
| order.orderNumber | OBR | OBR.2 (Placer Order Number) |
| report.reportDate | OBR | OBR.22 (Results Rpt/Status Chng - Date/Time) |
| report.reportBody | OBX | OBX.5 (Observation Value) |
| report.impression | OBX | OBX.5 (Observation Value) |
| report.principalResultsInterpreter | OBR | OBR.32 (Principal Result Interpreter) |

## Implementation Checklist

- [ ] Identify LibreHealth REST API endpoints
- [ ] Determine event triggers (webhook, polling, or events)
- [ ] Create REST to HL7 adapter service
- [ ] Map LibreHealth JSON structure to HL7 segments
- [ ] Test HL7 message generation
- [ ] Configure adapter to send to OpenHIM
- [ ] Test end-to-end flow: LibreHealth → Adapter → OpenHIM → Mediator → Medplum
- [ ] Handle error cases and retries
- [ ] Set up monitoring and logging

## Next Steps

1. **Examine LibreHealth Repository**
   - Review actual REST API structure
   - Check for webhook/event capabilities
   - Identify exact JSON field names

2. **Build Adapter Service**
   - Create new service or extend existing mediator
   - Implement REST API client for LibreHealth
   - Implement HL7 message builder

3. **Test Integration**
   - Create test orders in LibreHealth
   - Verify HL7 message format
   - Test through OpenHIM to Medplum

## Resources

- LibreHealth Radiology: https://librehealth.io/projects/lh-radiology/
- LibreHealth Forums: https://forums.librehealth.io/
- LibreHealth Toolkit REST API Docs: Check repository documentation

## Notes

- LibreHealth Radiology is still under development
- HL7 export functionality may need to be implemented
- REST API structure may vary by version
- Consider contributing HL7 export feature to LibreHealth if implementing adapter

