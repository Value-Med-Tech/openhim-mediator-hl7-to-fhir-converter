# OpenHIM Mediator Integration Guide

This guide provides step-by-step instructions for integrating the Medplum → HL7 v2 order mediator with OpenHIM and testing the complete flow.

## Prerequisites

- Docker and Docker Compose installed
- OpenHIM Core and Console running
- Medplum account with API credentials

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
   
   FHIR_SERVER_URL=http://medplum.value.localhost/fhir/R4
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

## Step 5: Configure OpenHIM Channels

1. Log into OpenHIM Console (http://localhost:5105)

2. Navigate to Channels section

3. Create a new channel for order creation with:
   - **Name**: Medplum HL7v2 Order Create
   - **URL Pattern**: `^/hl7v2/order-create$`
   - **Route Type**: HTTP
   - **Route Host**: `medplum-ris-mediator`
   - **Route Port**: `3000`
   - **Route Path**: `/hl7v2/order-create`
   - **Methods**: POST
   - **Allow**: [] (public) or configure auth as required

4. Save the channel

**Medplum order-create channel**: To receive FHIR ServiceRequest (radiology orders) from Medplum subscriptions, ensure this `^/hl7v2/order-create` channel is reachable from Medplum (router base URL + `/hl7v2/order-create`). Configure auth (mutual TLS or API key) on the channel as required so Medplum can POST to it. See [MEDPLUM_SUBSCRIPTION.md](MEDPLUM_SUBSCRIPTION.md) for the Subscription setup.

## Step 6: Test Medplum → HL7 v2 order flow

Send a POST request to OpenHIM router with a sample ServiceRequest (as Medplum would):

```bash
curl -X POST http://localhost:5100/hl7v2/order-create \
  -H "Content-Type: application/json" \
  --data-binary @tests/sample_servicerequest.json
```

The mediator will return JSON that includes an `hl7v2Message` field containing the OMI^O23 message; you can inspect this in the OpenHIM transaction view.

### Updating order status (JSON or HL7 v2)

The **order-status** endpoint (`POST /hl7v2/order-status`) accepts either:

- **JSON:** `{"serviceRequestId": "<id>", "status": "completed"}` (or other FHIR status: `active`, `cancelled`, `on-hold`, `revoked`, etc.).
- **HL7 v2:** Raw message starting with `MSH|`, or JSON `{"hl7Message": "MSH|..."}`. The mediator parses **ORC-2** (placer order number = ServiceRequest id) and **ORC-5** or **ORC-1** (order status), maps to FHIR, and updates the ServiceRequest. Example HL7: `MSH|^~\&|RIS|HOSP|MEDPLUM|MEDPLUM|20260101120000||ORM^O01|MSG1|P|2.5\rORC|CM|89bf6bb6-4e4b-4ae5-a462-4972c7192117|ACC1\r` (ORC-1 `CM` = completed).

Common HL7 status codes: `CM` → completed, `CA` → cancelled, `IP` → active, `OH`/`HD` → on-hold, `RE` → revoked.

## Testing the radiology-report flow (ORU^R01)

This flow simulates a RIS/PACS sending a finalized radiology report (HL7 ORU^R01) to the mediator. The mediator looks up the original ServiceRequest in Medplum, creates an ImagingStudy and DiagnosticReport, and updates the ServiceRequest status to completed. You can test it with **Postman** (or any HTTP client) without a real RIS.

### Prerequisites

- Mediator running (local or Docker) and registered with OpenHIM.
- At least one **ServiceRequest** in Medplum that the report will be linked to. The mediator finds it by **identifier**: the value you put in ORC-2/OBR-2 (placer order number) must match either:
  - The ServiceRequest resource **id** (e.g. `sr-123`), or  
  - An **identifier** on the ServiceRequest (e.g. `identifier: [{ "value": "sr-123" }]`).
- That ServiceRequest must have a **subject** reference to a Patient that exists in Medplum.

If you created an order via `/hl7v2/order-create`, use that ServiceRequest’s `id` (or its identifier value) as the placer order number in the ORU message.

### 1. Happy path (Postman)

- **Method:** `POST`
- **URL (via OpenHIM):** `http://localhost:5100/hl7v2/radiology-report`  
  **Or direct to mediator:** `http://localhost:3000/hl7v2/radiology-report`
- **Headers:** `Content-Type: application/json`
- **Body (raw JSON):** Replace `<your-ServiceRequest-id>` with a real ServiceRequest id (or identifier value) from Medplum.

```json
{
  "hl7Message": "MSH|^~\\&|RIS|HOSPITAL|MEDPLUM|MEDPLUM|20250615120000||ORU^R01|MSG001|P|2.5\rPID|1||PAT123||DOE^JOHN\rORC|RE|<your-ServiceRequest-id>|ACC456\rOBR|1|<your-ServiceRequest-id>|ACC456|71020^Chest X-Ray\rOBX|1|TX|FINDINGS||No acute cardiopulmonary abnormality.\rOBX|2|TX|IMPRESSION||Normal chest radiograph.\rZDS|1.2.840.113619.2.55.3.2831164114.12345"
}
```

**Expected:** HTTP **200**, JSON body with `status: "Success"`, `serviceRequestId`, `imagingStudyId`, `diagnosticReportId`, and `orchestrations` listing each step. In Medplum you should see the new ImagingStudy and DiagnosticReport and the ServiceRequest status set to `completed`.

### 2. Error: wrong Order ID (ServiceRequest not found)

Use a placer order number that does not exist in Medplum (e.g. `NONEXISTENT-123`) in both ORC-2 and OBR-2 in the same JSON body.

**Expected:** HTTP **404**, body message like `"ServiceRequest not found for placer order number: NONEXISTENT-123"`. The response still includes `orchestrations` so you can see which step failed in OpenHIM.

### 3. Error: malformed or non-ORU HL7

Send:

```json
{ "hl7Message": "this is not HL7" }
```

**Expected:** HTTP **400**, with an error message about message type or parsing.

### 4. View transactions in OpenHIM

1. Open the OpenHIM Console (e.g. http://localhost:5105).
2. Go to **Transactions**.
3. Find the request to `/hl7v2/radiology-report`.
4. Open it to see the **orchestrations** for: HL7 ORU Parse, Search ServiceRequest, Resolve Patient, Create ImagingStudy, Create DiagnosticReport, Update ServiceRequest Status. Each step shows request/response and timestamp.

### Optional: run unit tests

From the project root with `PYTHONPATH=src`:

```bash
# Windows (PowerShell)
$env:PYTHONPATH="src"; python -m unittest tests.test_oru_mapper tests.test_hl7v2_routes -v

# Linux/macOS
PYTHONPATH=src python -m unittest tests.test_oru_mapper tests.test_hl7v2_routes -v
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

