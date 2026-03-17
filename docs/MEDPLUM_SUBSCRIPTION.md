# Medplum FHIR Subscription (Order Create)

To trigger the Radiology Order Mediator when new imaging orders are created in Medplum, configure a FHIR R4 Subscription with a rest-hook channel pointing at the OpenHIM channel for order-create.

## Subscription criteria

- **Resource**: `ServiceRequest`
- **Criteria**: `ServiceRequest?status=active&intent=order&category=imaging`

Only ServiceRequests that are **active**, have **intent=order**, and are in the **imaging** category will trigger the subscription. This aligns with the mediator’s validation (see [SERVICEREQUEST_SCHEMA.md](SERVICEREQUEST_SCHEMA.md)). Create the Subscription in the Medplum UI or via the FHIR API.

## Channel configuration

- **Type**: `rest-hook`
- **Endpoint**: OpenHIM **router** URL for order-create (see port note below).
- **Payload**: `application/fhir+json`

**Critical – use the router port, not the API port:** OpenHIM exposes two ports: **8080** is the **API** (Console, clients; requires API auth). **5000** is the **router** (channels). The subscription must call the **router** so the request is matched to the channel. Use `https://<openhim-host>:5000/medplum/order-create` (port **5000**). If you use port 8080, you will get **401 Unauthorized** with logs like "API request could not be authenticated".

Ensure the Medplum Order Create channel is set to **Public** in OpenHIM (or has `authType: "public"`) so unauthenticated webhook POSTs are allowed. Ensure OpenHIM is reachable from Medplum (and for dev, see TLS/self-signed notes below).

## Example Subscription resource

Create this resource in Medplum (Project → Subscriptions or via API `POST /fhir/R4/Subscription`):

```json
{
  "resourceType": "Subscription",
  "status": "active",
  "criteria": "ServiceRequest?status=active&intent=order&category=imaging",
  "channel": {
    "type": "rest-hook",
    "endpoint": "https://openhim-core.example.org:5000/medplum/order-create",
    "payload": "application/fhir+json"
  }
}
```

Replace `openhim-core.example.org` with your actual OpenHIM host (e.g. `openhim-core` when Medplum and OpenHIM are on the same Docker network). **Use port 5000** (router); do not use port 8080 (API). The path `/medplum/order-create` must match the channel configured in OpenHIM (see [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md)).

**Important:** Use **`https://`** (not `http://`) for the router. Use **port 5000** for channel traffic (not 8080). Using port 8080 sends the request to the API, which requires authentication and returns 401. Using `http://` can cause "socket hang up" when the subscription fires.

## Configuration required (your side)

To get the Medplum → LibreHealth order-create flow working end-to-end, configure the following.

| Step | Where | What to do |
|------|--------|------------|
| 1. Environment | Mediator `.env` or Docker env | Set `FHIR_SERVER_URL`, `MEDPLUM_CLIENT_ID`, `MEDPLUM_CLIENT_SECRET` (or `MEDPLUM_API_KEY`). For order-create: set `LIBREHEALTH_RIS_URL` (and `LIBREHEALTH_RIS_USERNAME` / `LIBREHEALTH_RIS_PASSWORD` if the RIS API requires auth). Optionally set `ORDER_ID_MAPPING_FILE` and `MEDPLUM_UPDATE_SERVICEREQUEST=true` to persist mappings and update Medplum. |
| 2. OpenHIM channel | OpenHIM Console | Ensure a channel exists for `POST /medplum/order-create` that routes to the mediator (host/port from your deployment). If you register the mediator with the default config, this channel is created automatically. |
| 3. Medplum Subscription | Medplum UI or API | Create a Subscription with criteria `ServiceRequest?status=active&intent=order&category=imaging`, channel type `rest-hook`, and endpoint = OpenHIM **router** URL with **port 5000** + `/medplum/order-create` (e.g. `https://openhim-core:5000/medplum/order-create`). Do not use port 8080. |
| 4. Network / auth | OpenHIM, Medplum, LibreHealth | Medplum must be able to reach the OpenHIM endpoint. If OpenHIM uses client certs or API keys for the channel, configure them as required. LibreHealth RIS must be reachable from the mediator container. |

See [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) for OpenHIM and mediator setup details.

## Troubleshooting

**401 Unauthorized / "API request could not be authenticated":** The subscription is calling the **API port (8080)** instead of the **router port (5000)**. Edit the Subscription in Medplum and set the channel endpoint to **`https://openhim-core:5000/medplum/order-create`** (port **5000**, not 8080). Ensure the Medplum Order Create channel is **Public** in the OpenHIM Console.

**"Socket hang up" or FetchError when creating an order:** Use **HTTPS** and the **router port 5000**. Set the channel endpoint to **`https://openhim-core:5000/medplum/order-create`**. Save and try creating the ServiceRequest again.

**"Self-signed certificate" (FetchError) when using HTTPS:** Medplum’s subscription client (Node.js) rejects OpenHIM’s HTTPS endpoint when OpenHIM uses a self-signed certificate. For **development only**, you can allow it by making the Medplum server skip TLS verification for outbound requests:

1. In your Medplum stack (e.g. **value-medtech-dev-environment**), edit the **medplum-server** service in `dev-ready/compose/medplum.yml`.
2. Under `environment:` add:
   ```yaml
   NODE_TLS_REJECT_UNAUTHORIZED: "0"
   ```
3. Restart Medplum: `docker-compose up -d medplum-server`.

**Warning:** `NODE_TLS_REJECT_UNAUTHORIZED=0` disables certificate verification for all outbound HTTPS from the Medplum server. Use only in development; in production, use a proper certificate for OpenHIM or add OpenHIM’s CA to Medplum’s trusted store (e.g. `caCertificatesOverride` in Medplum server config if available).

## Manual test

1. Create the Subscription in Medplum.
2. Create a new imaging ServiceRequest in Medplum (status=active, intent=order, category=imaging, subject + requester + code set).
3. Confirm OpenHIM receives the payload: check the OpenHIM console Transactions for a POST to `/medplum/order-create` with the ServiceRequest body.

**Orders not reaching LibreHealth:** OpenHIM may show the transaction as "Successful" even when the mediator returns an error (e.g. Patient not found or RIS failure). Watch the **mediator** logs with `docker logs -f medplum-ris-mediator` and trigger a new order; the logs show each step (validation, Patient resolution, LibreHealth RIS call). See [CONFIGURATION_STEPS.md](CONFIGURATION_STEPS.md#debugging-orders-not-reaching-librehealth) for a full debugging checklist.
