# OpenHIM Mediator Integration Guide

This guide provides step-by-step instructions for integrating the HL7 to FHIR mediator with OpenHIM and testing the complete flow.

## Prerequisites

- Docker and Docker Compose installed
- OpenHIM Core and Console running
- Medplum account with API credentials
- Access to LibreHealth RIS (or HL7 message simulator)

## Step 1: Configure Environment Variables

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your actual credentials:
   ```env
   OPENHIM_URL=http://openhim-core:8080
   OPENHIM_USERNAME=root@openhim.org
   OPENHIM_PASSWORD=your_password
   
   FHIR_SERVER_URL=https://api.medplum.com/fhir/R4
   MEDPLUM_CLIENT_ID=your_client_id
   MEDPLUM_CLIENT_SECRET=your_client_secret
   ```

## Step 2: Add Mediator Service to Docker Compose

Add the mediator service to your OpenHIM `docker-compose.yml`:

```yaml
  hl7-fhir-mediator:
    build: .
    container_name: hl7-fhir-mediator
    depends_on:
      - openhim-core
    networks:
      - medtech-net
    environment:
      - OPENHIM_URL=http://openhim-core:8080
      - OPENHIM_USERNAME=${OPENHIM_USERNAME:-root@openhim.org}
      - OPENHIM_PASSWORD=${OPENHIM_PASSWORD:-password}
      - FHIR_SERVER_URL=${FHIR_SERVER_URL:-https://api.medplum.com/fhir/R4}
      - MEDPLUM_CLIENT_ID=${MEDPLUM_CLIENT_ID}
      - MEDPLUM_CLIENT_SECRET=${MEDPLUM_CLIENT_SECRET}
    ports:
      - "3000:3000"
    restart: unless-stopped
```

Or use the provided `docker-compose.mediator.yml` as a reference.

## Step 3: Build and Start the Mediator

```bash
docker-compose build hl7-fhir-mediator
docker-compose up -d hl7-fhir-mediator
```

## Step 4: Verify Mediator Registration

1. Check mediator logs:
   ```bash
   docker logs hl7-fhir-mediator
   ```

2. Look for "Successfully registered mediator" message

3. Verify in OpenHIM Console:
   - Navigate to Mediators section
   - You should see "HL7 to FHIR Converter Mediator" registered
   - Status should show as "Active" with heartbeat

## Step 5: Configure OpenHIM Channel

1. Log into OpenHIM Console (http://localhost:5105)

2. Navigate to Channels section

3. Create a new channel with:
   - **Name**: HL7 to FHIR Converter
   - **URL Pattern**: `^/hl7$`
   - **Route Type**: HTTP
   - **Route Host**: `hl7-fhir-mediator`
   - **Route Port**: `3000`
   - **Route Path**: `/hl7`
   - **Methods**: POST
   - **Allow**: admin (or appropriate roles)

4. Save the channel

## Step 6: Test with Sample HL7 Messages

### Test ORM (Order) Message

Send a POST request to OpenHIM:

```bash
curl -X POST http://localhost:5100/hl7 \
  -H "Content-Type: text/plain" \
  -d @tests/sample_radiology_orm.hl7
```

Or using the sample file:

```bash
curl -X POST http://localhost:5100/hl7 \
  -H "Content-Type: text/plain" \
  --data-binary @tests/sample_radiology_orm.hl7
```

### Test ORU (Result) Message

```bash
curl -X POST http://localhost:5100/hl7 \
  -H "Content-Type: text/plain" \
  --data-binary @tests/sample_radiology_oru.hl7
```

## Step 7: Verify in OpenHIM Console

1. Navigate to Transactions section
2. Find the transaction for your test message
3. Review:
   - Request details (HL7 message)
   - Response details (FHIR resource)
   - Orchestration logs
   - Status (should be "Successful")

## Step 8: Verify in Medplum

1. Log into your Medplum instance
2. Navigate to Resources section
3. Search for the resource type you sent (ServiceRequest, DiagnosticReport, etc.)
4. Verify the resource was created with correct data

## Troubleshooting

### Mediator Not Registering

- Check OpenHIM URL and credentials in `.env`
- Verify OpenHIM Core is accessible from mediator container
- Check network connectivity: `docker network inspect medtech-net`

### Authentication Errors

- Verify Medplum credentials are correct
- Check if OAuth2 token endpoint is accessible
- Review mediator logs for authentication errors

### FHIR Resource Creation Fails

- Verify FHIR server URL is correct
- Check Medplum API logs
- Validate FHIR resource structure matches Medplum requirements
- Review error messages in mediator logs

### Message Parsing Errors

- Verify HL7 message format is correct
- Check for required segments (MSH, PID, etc.)
- Review parser logs for specific field errors

## Testing End-to-End Flow

### Using Python Test Scripts

```bash
# Test HL7 parsing
python tests/test_radiology_messages.py

# Test FHIR conversion
python tests/test_fhir_medplum_compatibility.py

# Test integration
python tests/test_integration.py
```

### Manual Testing

1. **Send HL7 message through OpenHIM:**
   ```bash
   curl -X POST http://localhost:5100/hl7 \
     -H "Content-Type: text/plain" \
     -d "MSH|^~\&|LibreHealthRIS|HospitalA|OpenHIM|OpenHIM|20240115120000||ORM^O01|MSG001|P|2.5
   PID|1||123456^^^MR||Doe^John^Middle||19800115|M"
   ```

2. **Check OpenHIM transaction logs**

3. **Verify FHIR resource in Medplum**

## Next Steps

- Configure LibreHealth RIS to send HL7 messages to OpenHIM
- Set up monitoring and alerting
- Implement error handling and retry logic
- Add support for additional HL7 message types
- Configure audit logging

