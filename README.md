# LibreHealth to FHIR Conversion Mediator

An OpenHIM mediator that converts LibreHealth Radiology JSON to FHIR R4 resources, designed for integration between LibreHealth RIS and Medplum EHR.

## Overview

This mediator provides:
- HL7 v2 message parsing (ADT, ORU, ORM, SIU)
- FHIR R4 resource conversion
- Radiology-specific conversions (ServiceRequest, DiagnosticReport, ImagingStudy)
- Medplum OAuth2 authentication
- OpenHIM integration with heartbeat and orchestration

## Architecture

```
LibreHealth RIS (JSON) → OpenHIM Core → LibreHealth-FHIR Mediator → Medplum (FHIR)
```

## Features

### Supported LibreHealth Resources
- **Orders**: Radiology orders → FHIR ServiceRequest
- **Reports**: Radiology reports → FHIR DiagnosticReport
- **Patients**: Patient data → FHIR Patient

### Radiology Support
- LibreHealth orders converted to ServiceRequest with imaging category
- LibreHealth reports converted to DiagnosticReport
- Automatic resource type detection
- Support for all LibreHealth REST API JSON formats

## Quick Start

### Prerequisites
- Docker and Docker Compose
- OpenHIM Core running
- Medplum account with API credentials

### Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd openhim-mediator-hl7-to-fhir-converter
   ```

2. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

3. Add mediator service to your OpenHIM docker-compose.yml (see `docker-compose.mediator.yml`)

4. Build and start:
   ```bash
   docker-compose build hl7-fhir-mediator
   docker-compose up -d hl7-fhir-mediator
   ```

5. Configure OpenHIM channel (see `docs/INTEGRATION_GUIDE.md`)

## Configuration

### Environment Variables

- `OPENHIM_URL`: OpenHIM Core API endpoint
- `OPENHIM_USERNAME`: OpenHIM authentication username
- `OPENHIM_PASSWORD`: OpenHIM authentication password
- `FHIR_SERVER_URL`: Medplum FHIR endpoint (default: https://api.medplum.com/fhir/R4)
- `MEDPLUM_CLIENT_ID`: Medplum OAuth2 client ID
- `MEDPLUM_CLIENT_SECRET`: Medplum OAuth2 client secret
- `MEDPLUM_API_KEY`: Alternative API key authentication

### Mediator Configuration

Edit `config/mediator.json` to customize:
- Mediator URN and name
- URL patterns
- Route configuration

## Testing

### Run Unit Tests
```bash
python -m unittest discover tests/
```

### Run Specific Tests
```bash
# Test radiology messages
python tests/test_radiology_messages.py

# Test FHIR conversion
python tests/test_fhir_medplum_compatibility.py

# Test integration
python tests/test_integration.py
```

### End-to-End Testing
```bash
# Linux/Mac
bash scripts/test_end_to_end.sh

# Windows
powershell scripts/test_end_to_end.ps1
```

## Documentation

- [Integration Guide](docs/INTEGRATION_GUIDE.md) - Step-by-step integration instructions
- [Testing Guide](docs/TESTING_GUIDE.md) - Comprehensive testing procedures

## Project Structure

```
.
├── config/
│   └── mediator.json          # OpenHIM mediator configuration
├── src/
│   ├── main.py                # Flask application entry point
│   ├── mediator.py           # OpenHIM mediator registration
│   ├── hl7_parser.py          # HL7 message parser
│   ├── fhir_converter.py      # HL7 to FHIR converter
│   └── fhir_client.py         # FHIR API client with Medplum auth
├── tests/
│   ├── test_radiology_messages.py
│   ├── test_fhir_medplum_compatibility.py
│   ├── test_integration.py
│   └── sample_*.hl7           # Sample HL7 messages
├── docs/
│   ├── INTEGRATION_GUIDE.md
│   └── TESTING_GUIDE.md
├── scripts/
│   ├── test_end_to_end.sh
│   └── test_end_to_end.ps1
├── docker-compose.mediator.yml # Mediator service configuration
├── Dockerfile
└── requirements.txt
```

## Usage

### Send LibreHealth Order via OpenHIM

```bash
curl -X POST http://localhost:5100/librehealth/order \
  -H "Content-Type: application/json" \
  -d @tests/sample_librehealth_order.json
```

### Send LibreHealth Report via OpenHIM

```bash
curl -X POST http://localhost:5100/librehealth/report \
  -H "Content-Type: application/json" \
  -d @tests/sample_librehealth_report.json
```

### Send Directly to Mediator

```bash
curl -X POST http://localhost:3000/librehealth/order \
  -H "Content-Type: application/json" \
  -d @tests/sample_librehealth_order.json
```

## Development

### Adding New LibreHealth Resource Types

1. Add converter method in `src/librehealth_converter.py`
2. Map LibreHealth JSON fields to FHIR fields
3. Add validation and error handling
4. Add endpoint in `src/main.py` if needed
5. Update tests in `tests/`

## Troubleshooting

### Mediator Not Registering
- Check OpenHIM URL and credentials
- Verify network connectivity
- Review mediator logs: `docker logs hl7-fhir-mediator`

### Authentication Errors
- Verify Medplum credentials
- Check OAuth2 token endpoint accessibility
- Review authentication logs

### FHIR Resource Creation Fails
- Validate FHIR resource structure
- Check Medplum API requirements
- Review error messages in logs

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]
 
