# Step-by-Step Configuration (Medplum → LibreHealth Order-Create)

Follow these steps in order. Each step assumes the previous ones are done.

---

## Value Medtech Dev Environment (reference)

When using the **value-medtech-dev-environment** stack, Docker files live under `dev-ready/compose/`:

| Compose file | Services | Network |
|---------------|----------|---------|
| **openhim.yml** | `openhim-core` (API on 8080, host port 5100), `openhim-console` (host port 5105), `openhim-mongo` | medtech-net |
| **medplum.yml** | `medplum-server` (port 8103), `medplum-app` | medtech-net |
| **ris.yml** | `librehealth-ris` (Tomcat 8080), `ris-mysql` | medtech-net |
| **openhim-mediator.yml** | Node.js mediator (`openhim-medplum-lab-mediator`) — **not** the Python HL7/FHIR mediator | medtech-net |

- **OpenHIM Core** (API): internal `https://openhim-core:8080`; host direct `http://localhost:5100`; via nginx `http://openhim-core.value.localhost` (port 80).
- **OpenHIM Console**: host `http://localhost:5105` or via nginx `http://openhim.value.localhost`.
- **Medplum API**: internal `http://medplum-server:8103`; via nginx `http://medplum.value.localhost`.
- **LibreHealth RIS**: internal only `http://librehealth-ris:8080/ws/rest/v1` (no host port in ris.yml).

The **Python** HL7/FHIR mediator (this project) is not in that compose yet; add it to the same stack so it joins **medtech-net** and use the hostnames above in `.env`.

**If you see "Failed to resolve 'openhim-core'"** when running the mediator in its own project: the mediator container is not on the same Docker network as OpenHIM. Add **MEDTECH_NET_NAME** to your `.env` and set it to the **exact** network name that OpenHIM uses:

1. Run: `docker network ls`
2. Find which network has `openhim-core`: run `docker inspect openhim-core` and look at the `"Networks"` block, or run `docker network inspect <network_id>` for each candidate.
3. In `.env` set: `MEDTECH_NET_NAME=<that_network_name>` (e.g. `dev-ready_medtech-net` or `compose_medtech-net` — the name is usually `<project_folder>_medtech-net`).
4. Restart the mediator: `docker-compose down && docker-compose up -d`.

---

## Step 1: LibreHealth RIS URL and credentials (done)

You already set:

- **LIBREHEALTH_RIS_URL** = `http://librehealth-ris:8080/lh-toolkit/ws/rest/v1`
- **LIBREHEALTH_RIS_USERNAME** = `Admin`
- **LIBREHEALTH_RIS_PASSWORD** = `Admin123`

No action needed unless your RIS runs elsewhere or uses different credentials.

**Single source of truth:** For order-create, the mediator uses **Medplum** as the single source of truth for patient and practitioner. The subject (patient) and requester (practitioner) sent to the RIS are always the **Medplum Patient and Practitioner resource identifiers** resolved from the ServiceRequest references; no identifiers are taken from the RIS.

---

## Step 2: OpenHIM connection (.env)

The mediator must talk to OpenHIM to register and send responses.

1. Open your mediator project’s **`.env`** file.
2. Set:

   | Variable | What to set | Example |
   |----------|-------------|--------|
   | **OPENHIM_URL** | OpenHIM Core API URL. Use the **internal** URL if the mediator runs in Docker on the same network. | `https://openhim-core:8080` (same network) or `http://localhost:5100` (mediator on host) |
   | **OPENHIM_USERNAME** | OpenHIM API user (admin). | `root@openhim.org` |
   | **OPENHIM_PASSWORD** | That user’s password. | Your OpenHIM password |

3. Save `.env`.

**Value-medtech-dev-environment:** OpenHIM is in `openhim.yml` as service **openhim-core**, internal port **8080** (HTTPS). Host port **5100** maps to 8080. So:
- **Mediator in Docker on medtech-net:** `OPENHIM_URL=https://openhim-core:8080`
- **Mediator on host:** `OPENHIM_URL=http://localhost:5100`

---

## Step 3: Medplum connection (.env)

The mediator fetches Patient/Practitioner from Medplum and can optionally update the ServiceRequest.

1. In the same **`.env`** file, set:

   | Variable | What to set | Example |
   |----------|-------------|--------|
   | **FHIR_SERVER_URL** | Medplum FHIR R4 base URL. Use the **internal** hostname if the mediator runs in Docker. | `http://medplum-server:8103/fhir/R4` (same network) or `http://medplum.value.localhost/fhir/R4` (from host, via nginx) |
   | **MEDPLUM_CLIENT_ID** | OAuth2 client ID from Medplum (Project → Client Applications). | Your client ID |
   | **MEDPLUM_CLIENT_SECRET** | That client’s secret. | Your client secret |
   | **MEDPLUM_API_KEY** | (Optional) If you use API key auth instead of OAuth2. | Leave empty if using client ID/secret |

2. Save `.env`.

**Value-medtech-dev-environment:** Medplum is in `medplum.yml` as service **medplum-server**, port **8103**. No host port in that file; nginx proxies **medplum.value.localhost** to `medplum-server:8103`. So:
- **Mediator in Docker on medtech-net:** `FHIR_SERVER_URL=http://medplum-server:8103/fhir/R4`
- **Mediator on host:** `FHIR_SERVER_URL=http://medplum.value.localhost/fhir/R4` (no port; nginx uses 80)

**Getting Medplum credentials:** In Medplum, go to **Project** → **Client Applications**, create or choose a client with the right scopes (e.g. `system/*.read`, `system/*.write` for resolving refs and optional update).

---

## Step 4: Optional .env settings

Still in **`.env`**:

| Variable | When to set | Example |
|---------|-------------|--------|
| **ORDER_ID_MAPPING_FILE** | To persist ServiceRequest ID ↔ LibreHealth order ID on disk. | `/app/data/order-mapping.json` (in container) or `./data/order-mapping.json` (if you mount a volume) |
| **MEDPLUM_UPDATE_SERVICEREQUEST** | Set to `true` to PATCH the ServiceRequest in Medplum with the LibreHealth order ID extension after creating the order. | `false` or `true` |

Save `.env` when done.

---

## Step 5: Docker network and mediator service

The mediator must be on the **same Docker network** as OpenHIM, Medplum, and LibreHealth RIS so it can reach them by service name.

1. Open your **mediator** `docker-compose.yml` (in `openhim-mediator-hl7-to-fhir-converter`).
2. Ensure the mediator service has:
   - **networks:** `medtech-net` (or the same network as OpenHIM/Medplum/RIS).
   - **environment:** All variables from `.env` that the mediator needs (or use `env_file: - .env`).
3. **Value-medtech-dev-environment:** The file `dev-ready/compose/openhim-mediator.yml` runs the **Node.js** mediator (from `services/openhim-mediator`), not this Python HL7/FHIR mediator. To run the **Python** mediator in the same stack you can:
   - **Option A:** Add a new compose file under `dev-ready/compose/` (e.g. `openhim-mediator-hl7-fhir.yml`) that builds this project and uses **medtech-net** (external), or
   - **Option B:** Run the Python mediator from its own project with `docker-compose up` and use **medtech-net** as external network (ensure the dev stack has created it).

   Example service for the Python mediator (use **container_name** = `medplum-ris-mediator` so it matches `config/mediator.json` routes, or change that config to your container name):

   ```yaml
   version: "3.9"
   networks:
     medtech-net:
       external: true
   services:
     medplum-ris-mediator:
       build: <path-to-openhim-mediator-hl7-to-fhir-converter>
       container_name: medplum-ris-mediator
       depends_on:
         - openhim-core
       env_file:
         - <path-to-openhim-mediator-hl7-to-fhir-converter>/.env
       environment:
         OPENHIM_URL: https://openhim-core:8080
         FHIR_SERVER_URL: http://medplum-server:8103/fhir/R4
         LIBREHEALTH_RIS_URL: http://librehealth-ris:8080/ws/rest/v1
         LIBREHEALTH_RIS_USERNAME: ${LIBREHEALTH_RIS_USERNAME:-Admin}
         LIBREHEALTH_RIS_PASSWORD: ${LIBREHEALTH_RIS_PASSWORD:-Admin123}
       networks:
         - medtech-net
       ports:
         - "3000:3000"
       restart: unless-stopped
   ```

   Run from the dev environment root with something like:  
   `docker-compose -f dev-ready/compose/openhim.yml -f dev-ready/compose/openhim-mediator-hl7-fhir.yml up -d`  
   (adjust filenames if you added the new compose elsewhere.)

4. The app listens on **port 3000** inside the container; map it as you need (e.g. `3000:3000`).
5. Start (or restart) the mediator (from the mediator project or the dev stack, depending on how you added it).

---

## Step 6: Verify mediator registration with OpenHIM

1. Check mediator logs (use your container name, e.g. `medplum-ris-mediator`):
   ```bash
   docker logs medplum-ris-mediator
   ```
   Look for something like “Successfully registered mediator” (or that the heartbeat is running).

2. Open **OpenHIM Console**. **Value-medtech-dev-environment:** `http://localhost:5105` or `http://openhim.value.localhost` (if nginx and hosts are set).
3. Log in with your OpenHIM admin user.
4. Go to **Mediators**.
5. Confirm the **“LibreHealth to FHIR Converter Mediator”** (or the name in your `config/mediator.json`) is listed and **Active**.

If it’s not registered, the mediator will create the default channels when it registers. Ensure **OPENHIM_URL** points to the OpenHIM Core that the mediator container can reach (e.g. `https://openhim-core:8080` when on medtech-net).

---

## Step 7: Verify OpenHIM channel for Medplum order-create

1. In OpenHIM Console, go to **Channels**.
2. Find a channel whose **URL Pattern** is `^/medplum/order-create$` (or similar).
3. Open it and check:
   - **Route host** = mediator container hostname. **Value-medtech:** Default `config/mediator.json` uses host **`medplum-ris-mediator`**; ensure your mediator container name matches (or update the config to your container name).
   - **Route port** = `3000`.
   - **Route path** = `/medplum/order-create`.
   - **Methods** = POST.

If the mediator registered with the default config from `config/mediator.json`, this channel should already exist. If not, create it manually with the values above.

---

## Step 8: Medplum Subscription (trigger order-create)

This makes Medplum call OpenHIM (and thus the mediator) when a new imaging order is created.

1. Log in to **Medplum**. **Value-medtech-dev-environment:** `http://medplum-app.value.localhost` (or the URL nginx uses for the app).
2. Go to **Project** → **Subscriptions** (or create the resource via the API).
3. Create a new **Subscription** with:

   | Field | Value |
   |-------|--------|
   | **status** | `active` |
   | **criteria** | `ServiceRequest?status=active&intent=order&category=imaging` |
   | **channel.type** | `rest-hook` |
   | **channel.endpoint** | OpenHIM URL reachable **from the Medplum server container** + `/medplum/order-create`. See below. |
   | **channel.payload** | `application/fhir+json` |

4. Save the Subscription.

**Value-medtech-dev-environment:** Medplum runs as **medplum-server** on **medtech-net**. Channel traffic must use the **router port 5000** (not the API port 8080), or you will get 401. Use:
- **Same Docker network (recommended):** `https://openhim-core:5000/medplum/order-create` (port **5000** = router; do not use 8080).
- **Via nginx (if Medplum is configured to use it):** Ensure the proxy forwards to OpenHIM router (port 5000), not the API (8080). See [MEDPLUM_SUBSCRIPTION.md](MEDPLUM_SUBSCRIPTION.md).

---

## Step 9: Quick test

1. In Medplum, create a **ServiceRequest** that matches the subscription:
   - **resourceType** = ServiceRequest  
   - **status** = active  
   - **intent** = order  
   - **category** = include imaging (e.g. `http://terminology.hl7.org/CodeSystem/service-category` with code `imaging`)  
   - **code** = a procedure (e.g. SNOMED)  
   - **subject** = reference to an existing Patient (e.g. `Patient/<id>`)  
   - **requester** = reference to an existing Practitioner (e.g. `Practitioner/<id>`)

2. Save the ServiceRequest.
3. In **OpenHIM Console** → **Transactions**, check for a POST to `/medplum/order-create` and a successful response.
4. In **LibreHealth RIS**, confirm the radiology order was created (if the RIS API is working and the mediator could reach it). **Value-medtech:** RIS has no host port in `ris.yml`; use the RIS UI if you expose it (e.g. via nginx) or check mediator/OpenHIM logs for a successful create.

---

## Debugging: orders not reaching LibreHealth

If OpenHIM shows a **Successful** POST to `/medplum/order-create` but no order appears in LibreHealth, the mediator is receiving the request and returning a response; the failure is inside the mediator (validation, Patient resolution, or LibreHealth RIS call).

1. **Watch the mediator logs** (not OpenHIM server logs):
   ```bash
   docker logs -f medplum-ris-mediator
   ```
   Trigger a new imaging order in Medplum, then look for lines like:
   - `medplum/order-create: request received`
   - `medplum/order-create: body resourceType=ServiceRequest id=...`
   - `medplum/order-create: ServiceRequest validated`
   - `medplum/order-create: resolving subject Patient/... from FHIR server`
   - `medplum/order-create: Patient resolved` or an exception (e.g. Patient not found, 404)
   - `medplum/order-create: mapped to LibreHealth order patient=... concept=...`
   - `LibreHealth RIS create_order: POST ...` then `response status=...` or an exception

2. **Common causes:**
   - **Patient not found (404):** Mediator resolves `subject` from the FHIR server (`FHIR_SERVER_URL`). Ensure `FHIR_SERVER_URL` points to your Medplum FHIR API (e.g. `http://medplum-server:8103/fhir/R4`) and that Medplum credentials (`MEDPLUM_CLIENT_ID` / `MEDPLUM_CLIENT_SECRET` or `MEDPLUM_API_KEY`) are set so the mediator can read the Patient.
   - **LibreHealth RIS create order failed:** Check `LIBREHEALTH_RIS_URL` (must be reachable from the mediator container, e.g. `http://librehealth-ris:8080/lh-toolkit/ws/rest/v1`). If the RIS returns 404, include the context path `/lh-toolkit`. If the RIS returns 400 "Resource Does not Support the Requested Operation", the mediator uses the ProcedureRequest API (POST /procedurerequest); ensure the patient and provider exist in the RIS. If the RIS requires login, set `LIBREHEALTH_RIS_USERNAME` and `LIBREHEALTH_RIS_PASSWORD` in `.env` and in the mediator’s environment.

3. **OpenHIM transaction detail:** In OpenHIM Console → Transactions, open the successful POST to `/medplum/order-create` and check the **response body**. If the mediator returned an error, the body may be a FHIR `OperationOutcome` with the failure reason.

4. **Network:** The mediator container must be on the same Docker network as `medplum-server` (for Patient resolution) and `librehealth-ris` (for creating orders). Confirm with `docker network inspect <your-medtech-net>` that both are attached.

---

## Summary checklist

- [ ] Step 1: LibreHealth RIS URL and credentials in `.env` (done)
- [ ] Step 2: OPENHIM_URL, OPENHIM_USERNAME, OPENHIM_PASSWORD in `.env`
- [ ] Step 3: FHIR_SERVER_URL, MEDPLUM_CLIENT_ID, MEDPLUM_CLIENT_SECRET (or MEDPLUM_API_KEY) in `.env`
- [ ] Step 4: Optional ORDER_ID_MAPPING_FILE, MEDPLUM_UPDATE_SERVICEREQUEST in `.env`
- [ ] Step 5: Mediator on same Docker network, env passed, port 3000 mapped
- [ ] Step 6: Mediator registered and active in OpenHIM Console
- [ ] Step 7: OpenHIM channel for `POST /medplum/order-create` points to mediator:3000
- [ ] Step 8: Medplum Subscription with criteria and endpoint set
- [ ] Step 9: Test by creating a ServiceRequest in Medplum and checking OpenHIM + RIS

For more detail on the Subscription, see [MEDPLUM_SUBSCRIPTION.md](MEDPLUM_SUBSCRIPTION.md). For OpenHIM and mediator setup, see [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md).

**This guide is aligned with the value-medtech-dev-environment compose files under `dev-ready/compose/` (openhim.yml, medplum.yml, ris.yml).** The existing `openhim-mediator.yml` there runs the Node.js mediator; the Python HL7/FHIR mediator (this project) must be added to the stack as in Step 5.
