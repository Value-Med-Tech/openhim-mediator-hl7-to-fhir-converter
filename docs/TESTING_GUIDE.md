# Testing Guide for HL7 to FHIR Mediator

This guide provides comprehensive testing procedures for the HL7 to FHIR mediator.

## Test Structure

The test suite is organized into several categories:

1. **Unit Tests**: Test individual components (parser, converter, client)
2. **Integration Tests**: Test component interactions
3. **End-to-End Tests**: Test complete flow through OpenHIM

## Running Tests

### Run All Tests

```bash
python -m pytest tests/
```

Or using unittest:

```bash
python -m unittest discover tests/
```

### Run Specific Test Suites

```bash
# Test HL7 parsing
python tests/test_hl7_parser.py

# Test FHIR conversion
python tests/test_fhir_converter.py

# Test radiology messages
python tests/test_radiology_messages.py

# Test Medplum compatibility
python tests/test_fhir_medplum_compatibility.py

# Test integration
python tests/test_integration.py
```

## Test Cases

### 1. HL7 Parser Tests

**File**: `tests/test_hl7_parser.py`

Tests:
- MSH segment parsing
- PID segment parsing
- OBR segment parsing
- OBX segment parsing
- ORC segment parsing
- Error handling for invalid messages

### 2. FHIR Converter Tests

**File**: `tests/test_fhir_converter.py`

Tests:
- ADT to Patient conversion
- ORU to Observation conversion
- SIU to Appointment conversion
- Generic message conversion
- Gender mapping

### 3. Radiology Message Tests

**File**: `tests/test_radiology_messages.py`

Tests:
- ORM message parsing
- ORU radiology message parsing
- ORM to ServiceRequest conversion
- ORU to DiagnosticReport conversion
- Modality inference

### 4. Medplum Compatibility Tests

**File**: `tests/test_fhir_medplum_compatibility.py`

Tests:
- Patient resource structure
- ServiceRequest resource structure
- DiagnosticReport resource structure
- Resource reference formats
- Date/time format validation

### 5. Integration Tests

**File**: `tests/test_integration.py`

Tests:
- End-to-end ORM flow
- End-to-end ORU radiology flow
- Error handling
- JSON serialization

## Sample HL7 Messages

### ORM (Order) Message

Located in: `tests/sample_radiology_orm.hl7`

```hl7
MSH|^~\&|LibreHealthRIS|HospitalA|OpenHIM|OpenHIM|20240115120000||ORM^O01|MSG001|P|2.5
PID|1||123456^^^MR||Doe^John^Middle||19800115|M|||123 Main St^^City^ST^12345||555-1234||||||
ORC|NW|ORD001|||NW||||20240115120000|||Physician^Dr.^Smith^MD
OBR|1|ORD001|ORD001|CT^CT CHEST W/O CONTRAST^L|||20240115120000|||||||||Physician^Dr.^Smith^MD|||||||F
```

### ORU (Result) Message

Located in: `tests/sample_radiology_oru.hl7`

```hl7
MSH|^~\&|LibreHealthRIS|HospitalA|OpenHIM|OpenHIM|20240115130000||ORU^R01|MSG002|P|2.5
PID|1||123456^^^MR||Doe^John^Middle||19800115|M|||123 Main St^^City^ST^12345||555-1234||||||
OBR|1|ORD001|ORD001|CT^CT CHEST W/O CONTRAST^L|||20240115120000|20240115130000|||||||||Physician^Dr.^Smith^MD|||||||F
OBX|1|TX|FINDINGS^FINDINGS^L||No acute cardiopulmonary process. No pleural effusion.|||F|||20240115130000|Physician^Dr.^Smith^MD
OBX|2|TX|IMPRESSION^IMPRESSION^L||Normal chest CT.|||F|||20240115130000|Physician^Dr.^Smith^MD
```

## Manual Testing

### Test Mediator Endpoint Directly

```bash
# Start mediator (if not in Docker)
python src/main.py

# Send test message
curl -X POST http://localhost:3000/hl7 \
  -H "Content-Type: text/plain" \
  --data-binary @tests/sample_radiology_orm.hl7
```

### Test Through OpenHIM

```bash
# Send message through OpenHIM channel
curl -X POST http://localhost:5100/hl7 \
  -H "Content-Type: text/plain" \
  --data-binary @tests/sample_radiology_orm.hl7
```

### Verify in Medplum

1. Log into Medplum
2. Navigate to Resources
3. Search for created resources
4. Verify data matches HL7 source

## Test Coverage Goals

- **Parser**: 90%+ coverage of HL7 segments
- **Converter**: 90%+ coverage of message types
- **Client**: Authentication and error handling
- **Integration**: All message type flows

## Continuous Integration

Add to CI/CD pipeline:

```yaml
# Example GitHub Actions
- name: Run tests
  run: |
    python -m pytest tests/ --cov=src --cov-report=xml
```

## Performance Testing

### Load Testing

```bash
# Send multiple messages
for i in {1..100}; do
  curl -X POST http://localhost:3000/hl7 \
    -H "Content-Type: text/plain" \
    --data-binary @tests/sample_radiology_orm.hl7
done
```

### Latency Testing

Measure time from HL7 message receipt to FHIR resource creation in Medplum.

## Debugging Failed Tests

1. **Check logs**: Review mediator logs for errors
2. **Validate HL7**: Ensure test messages are valid HL7
3. **Check FHIR**: Validate generated FHIR resources
4. **Network**: Verify connectivity to OpenHIM and Medplum
5. **Credentials**: Verify authentication credentials

## Adding New Tests

1. Create test file in `tests/` directory
2. Follow naming convention: `test_*.py`
3. Use unittest or pytest framework
4. Include docstrings explaining test purpose
5. Add sample data files if needed

Example:

```python
def test_new_message_type(self):
    """Test conversion of new HL7 message type"""
    message = "MSH|..."
    parsed = self.parser.parse(message)
    fhir = self.converter.convert(parsed)
    self.assertEqual(fhir['resourceType'], 'ExpectedResource')
```

