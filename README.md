# HL7v2 ↔ Medplum Radiology Mediator

An OpenHIM mediator that connects Medplum FHIR orders and results with HL7 v2 radiology workflows.  
It exposes `/hl7v2/*` HTTP endpoints that:

- Accept FHIR `ServiceRequest` from Medplum and emit HL7 v2 **OMI^O23** order messages.
- Accept HL7 v2 **ORM** order status updates and update the originating `ServiceRequest`.
- Accept HL7 v2 **ORU^R01** radiology reports and create `ImagingStudy` and `DiagnosticReport` resources in Medplum.

The mediator runs behind OpenHIM and uses the shared `OpenHIMMediator` helper for registration, heartbeat, and response envelopes.

## Overview

This mediator provides:
- HL7 v2 message parsing for radiology (ORM, ORU).
- FHIR R4 resource interactions with Medplum.
- Radiology-specific flows (ServiceRequest, DiagnosticReport, ImagingStudy).
- Medplum OAuth2 / API key authentication.
- OpenHIM integration with heartbeat and orchestrations visible in the Console.

## Quick Start (local Docker + OpenHIM)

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

3. Add mediator service to your OpenHIM `docker-compose.yml` (see `docker-compose.mediator.yml`).

4. Build and start:
   ```bash
   docker-compose build hl7-fhir-mediator
   docker-compose up -d hl7-fhir-mediator
   ```

5. Configure OpenHIM channels for:
   - `POST /hl7v2/order-create`
   - `POST /hl7v2/order-status`
   - `POST /hl7v2/radiology-report`

   See `docs/INTEGRATION_GUIDE.md` for details.

## Configuration

### Environment Variables

Core variables (see `.env.example` for full list and documentation):

- `OPENHIM_URL`: OpenHIM Core API endpoint (e.g. `https://openhim-core:8080` in Docker).
- `OPENHIM_USERNAME`: OpenHIM authentication username.
- `OPENHIM_PASSWORD`: OpenHIM authentication password.
- `FHIR_SERVER_URL`: Medplum FHIR endpoint (e.g. `http://medplum-server:8103/fhir/R4`).
- `MEDPLUM_CLIENT_ID`: Medplum OAuth2 client ID.
- `MEDPLUM_CLIENT_SECRET`: Medplum OAuth2 client secret.
- `MEDPLUM_API_KEY`: Optional Medplum API key.
- `MEDTECH_NET_NAME`: Docker network name shared with OpenHIM/Medplum/RIS.

### Mediator Configuration

Edit `config/mediator.json` to customize:
- Mediator URN and name.
- URL patterns.
- Route configuration pointing to the Python app (`medplum-ris-mediator` service by default).

## Testing

### Run Unit Tests
```bash
python -m unittest discover tests/
```

### Run HL7v2 / Medplum Tests
```bash
python -m unittest \
  tests.test_hl7v2_mapper \
  tests.test_oru_mapper \
  tests.test_hl7v2_routes \
  tests.test_fhir_client \
  tests.test_mediator
```

### End-to-End Testing
```bash
# Linux/Mac
bash scripts/test_end_to_end.sh

# Windows
powershell scripts/test_end_to_end.ps1
```

## Documentation

- `docs/INTEGRATION_GUIDE.md` – OpenHIM + mediator integration (channels, testing flows).
- `docs/CONFIGURATION_STEPS.md` – Environment/dev stack configuration in `value-medtech-dev-environment`.
- `docs/SERVICEREQUEST_SCHEMA.md` – Expected Medplum `ServiceRequest` shape for imaging orders.
- `docs/MEDPLUM_SUBSCRIPTION.md` – Medplum `Subscription` setup for imaging orders.
- `docs/TESTING_GUIDE.md` – Testing procedures and sample HL7 messages.
## Project Structure

```
.
├── config/
│   └── mediator.json              # OpenHIM mediator configuration
├── src/
│   ├── main.py                    # Flask app; registers integration blueprints
│   ├── mediator.py                # Shared OpenHIM mediator (registration, heartbeat, responses)
│   └── mediators/
│       └── hl7v2_medplum/         # HL7v2 ↔ Medplum integration
│           ├── __init__.py        # Flask blueprint + route handlers
│           ├── fhir_client.py     # Medplum FHIR client
│           ├── mapper_fhir_to_hl7v2.py
│           └── mapper_hl7v2_to_fhir.py
├── tests/
│   ├── test_hl7v2_routes.py
│   ├── test_hl7v2_mapper.py
│   ├── test_oru_mapper.py
│   ├── test_fhir_client.py
│   └── test_mediator.py
├── docs/
├── docker-compose.mediator.yml
├── Dockerfile
└── requirements.txt
```

## Usage

### 1. Medplum → HL7v2 Order Create

Once Medplum is configured with a `Subscription` (see `docs/MEDPLUM_SUBSCRIPTION.md`), new imaging `ServiceRequest` resources trigger POSTs to OpenHIM, which routes to:

- `POST /hl7v2/order-create`

You can also call it directly for testing:

```bash
curl -X POST http://localhost:3000/hl7v2/order-create \
  -H "Content-Type: application/json" \
  --data-binary @tests/sample_servicerequest.json
```

The response contains an `hl7v2Message` field with the generated OMI^O23 message.

### 2. Order Status Updates

Use the `hl7v2/order-status` endpoint to update a `ServiceRequest` status from RIS/HL7 systems:

```bash
# JSON payload
curl -X POST http://localhost:3000/hl7v2/order-status \
  -H "Content-Type: application/json" \
  -d '{ "serviceRequestId": "sr-1", "status": "completed" }'

# HL7 payload
curl -X POST http://localhost:3000/hl7v2/order-status \
  -H "Content-Type: application/json" \
  -d '{ "hl7Message": "MSH|^~\\&|...ORM^O01..." }'
```

### 3. Radiology Report (ORU^R01)

Use the `hl7v2/radiology-report` endpoint with an HL7 ORU message:

```bash
curl -X POST http://localhost:3000/hl7v2/radiology-report \
  -H "Content-Type: application/json" \
  -d @tests/sample_oru_message.json
```

The mediator will:
- Parse the ORU message.
- Lookup the `ServiceRequest` in Medplum.
- Create `ImagingStudy` and `DiagnosticReport`.
- Mark the `ServiceRequest` as `completed`.

## Development

### Adding New LibreHealth Resource Types

1. Add converter method in `src/mediators/librehealth_medplum/librehealth_converter.py`
2. Map LibreHealth JSON fields to FHIR fields
3. Add validation and error handling
4. Add route in `src/mediators/librehealth_medplum/routes.py` if needed
5. Update tests in `tests/`

### Adding Another Mediator (e.g. SeNaite to Medplum)

1. Create a new package under `src/mediators/` (e.g. `senait_medplum/`).
2. Implement routes (Flask blueprint), converters, and any API clients.
3. In `src/main.py`, register the new blueprint: `app.register_blueprint(create_xyz_blueprint(mediator))`.
4. Add corresponding channels in `config/mediator.json` for the new paths.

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
 
