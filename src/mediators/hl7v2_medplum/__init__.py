import logging
import os
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify

from mediators.fhir_client import FHIRClient
from .mapper_fhir_to_hl7v2 import build_omi_o23_message
from .mapper_hl7v2_to_fhir import (
    parse_oru_r01,
    parse_order_status_message,
    build_imaging_study,
    build_diagnostic_report,
)


logger = logging.getLogger(__name__)


def _get_fhir_client() -> FHIRClient:
    """
    Construct a FHIRClient for Medplum using existing environment variables.
    """
    return FHIRClient(
        base_url=os.getenv("FHIR_SERVER_URL", "https://api.medplum.com/fhir/R4"),
        client_id=os.getenv("MEDPLUM_CLIENT_ID"),
        client_secret=os.getenv("MEDPLUM_CLIENT_SECRET"),
    )


def create_hl7v2_medplum_blueprint(mediator):
    """
    Create the HL7 v2 – Medplum blueprint.

    Exposes:
    - POST /hl7v2/order-create: given a Medplum ServiceRequest (and optionally related
      Patient/Practitioner), build an HL7 v2 OMI^O23 imaging order message and return
      it in the HTTP response so it is visible in mediator/OpenHIM logs.
    - POST /hl7v2/order-status: accept a simple JSON status update and propagate it
      back to the corresponding ServiceRequest in Medplum.
    """
    bp = Blueprint("hl7v2_medplum", __name__)
    fhir_client = _get_fhir_client()

    @bp.route("/hl7v2/order-create", methods=["POST"])
    def hl7v2_order_create():
        """
        Entry point for creating an HL7 v2 OMI^O23 imaging order message.

        Expected JSON body:
        - Either a full FHIR ServiceRequest resource
        - Or a wrapper object that contains the ServiceRequest under `resource`
          (as some Subscription implementations do).
        """
        if not request.is_json:
            return mediator.response(
                request=request,
                response={"status": "Error", "message": "Request must be JSON"},
                status_code=400,
            )

        body = request.get_json()
        # Allow wrapper { "resource": { ServiceRequest } } or direct ServiceRequest
        service_request = body.get("resource") if isinstance(body, dict) and isinstance(body.get("resource"), dict) else body

        if not isinstance(service_request, dict) or service_request.get("resourceType") != "ServiceRequest":
            return mediator.response(
                request=request,
                response={
                    "status": "Error",
                    "message": "Body must be a FHIR ServiceRequest or { \"resource\": ServiceRequest }",
                },
                status_code=400,
            )

        sr_id = service_request.get("id")
        logger.info("hl7v2/order-create: ServiceRequest id=%s", sr_id)

        # Optionally resolve Patient and Practitioner if only references are present
        patient = None
        practitioner = None

        subject = service_request.get("subject")
        if isinstance(subject, dict) and subject.get("reference"):
            try:
                patient = fhir_client.get(subject["reference"])
                logger.info(
                    "hl7v2/order-create: resolved Patient reference=%s id=%s",
                    subject["reference"],
                    patient.get("id") if isinstance(patient, dict) else None,
                )
            except Exception as e:
                logger.warning("hl7v2/order-create: failed to resolve Patient: %s", e)

        requester = service_request.get("requester")
        if isinstance(requester, dict) and requester.get("reference"):
            try:
                practitioner = fhir_client.get(requester["reference"])
                logger.info(
                    "hl7v2/order-create: resolved Practitioner reference=%s id=%s",
                    requester["reference"],
                    practitioner.get("id") if isinstance(practitioner, dict) else None,
                )
            except Exception as e:
                logger.warning("hl7v2/order-create: failed to resolve Practitioner: %s", e)

        try:
            hl7_message = build_omi_o23_message(
                service_request=service_request,
                patient=patient,
                practitioner=practitioner,
            )
        except Exception as e:
            logger.exception("hl7v2/order-create: failed to build HL7 v2 message: %s", e)
            return mediator.response(
                request=request,
                response={"status": "Error", "message": f"Failed to build HL7 v2 message: {e}"},
                status_code=500,
            )

        logger.info("hl7v2/order-create: generated HL7 v2 OMI^O23 message\n%s", hl7_message)

        result = {
            "status": "Success",
            "serviceRequestId": sr_id,
            "hl7v2Message": hl7_message,
        }
        return mediator.response(request=request, response=result, status_code=200)

    @bp.route("/hl7v2/order-status", methods=["POST"])
    def hl7v2_order_status():
        """
        Accept a status update and push it back into Medplum.

        Input (either):
        - JSON: { "serviceRequestId": "123", "status": "completed" }
        - HL7 v2: raw body starting with MSH| or JSON { "hl7Message": "MSH|..." }.
          Parses ORC-2 (placer order number) and ORC-5/ORC-1 (order status), maps to FHIR status.
        """
        service_request_id = None
        new_status = None
        from_hl7 = False

        # Detect HL7: raw text or JSON wrapper
        raw_hl7 = None
        if request.is_json:
            body = request.get_json() or {}
            raw_hl7 = body.get("hl7Message") if isinstance(body, dict) else None
            if raw_hl7 and isinstance(raw_hl7, str) and raw_hl7.strip().startswith("MSH"):
                pass  # use raw_hl7
            elif body.get("serviceRequestId") is not None or body.get("status") is not None:
                raw_hl7 = None  # treat as JSON
            else:
                raw_hl7 = None
        else:
            raw_body = request.get_data(as_text=True) or ""
            if raw_body.strip().startswith("MSH"):
                raw_hl7 = raw_body

        if raw_hl7 and raw_hl7.strip():
            try:
                parsed = parse_order_status_message(raw_hl7)
                service_request_id = parsed["placer_order_number"]
                new_status = parsed["order_status_fhir"]
                from_hl7 = True
                logger.info(
                    "hl7v2/order-status: parsed HL7 placer=%s hl7_status=%s -> fhir_status=%s",
                    service_request_id,
                    parsed.get("order_status_hl7"),
                    new_status,
                )
            except ValueError as e:
                return mediator.response(
                    request=request,
                    response={"status": "Error", "message": str(e)},
                    status_code=400,
                )
        else:
            if not request.is_json:
                return mediator.response(
                    request=request,
                    response={
                        "status": "Error",
                        "message": "Request must be JSON or HL7 v2 (raw text or {\"hl7Message\": \"MSH|...\"})",
                    },
                    status_code=400,
                )
            body = request.get_json() or {}
            service_request_id = body.get("serviceRequestId")
            new_status = body.get("status")

        if not service_request_id or not new_status:
            return mediator.response(
                request=request,
                response={
                    "status": "Error",
                    "message": "Both serviceRequestId and status are required (JSON) or placer order number in ORC-2 (HL7)",
                },
                status_code=400,
            )

        logger.info(
            "hl7v2/order-status: updating ServiceRequest/%s to status=%s%s",
            service_request_id,
            new_status,
            " (from HL7)" if from_hl7 else "",
        )

        try:
            # Resolve by id if not found by identifier (same fallback as radiology-report)
            current_sr = None
            try:
                current_sr = fhir_client.search("ServiceRequest", {"identifier": service_request_id})
            except Exception:
                pass
            if not current_sr or current_sr.get("resourceType") != "ServiceRequest":
                try:
                    current_sr = fhir_client.get(f"ServiceRequest/{service_request_id}")
                except Exception:
                    current_sr = None
            if not current_sr or current_sr.get("resourceType") != "ServiceRequest":
                return mediator.response(
                    request=request,
                    response={"status": "Error", "message": f"ServiceRequest not found: {service_request_id}"},
                    status_code=404,
                )

            sr_id = current_sr.get("id") or service_request_id
            current_sr["status"] = new_status
            updated = fhir_client.update_resource("ServiceRequest", sr_id, current_sr)
        except Exception as e:
            logger.exception(
                "hl7v2/order-status: failed to update ServiceRequest/%s: %s",
                service_request_id,
                e,
            )
            return mediator.response(
                request=request,
                response={"status": "Error", "message": str(e)},
                status_code=500,
            )

        result = {
            "status": "Success",
            "serviceRequestId": service_request_id,
            "newStatus": new_status,
            "serviceRequest": updated,
        }
        if from_hl7:
            result["fromHL7"] = True
        return mediator.response(request=request, response=result, status_code=200)

    @bp.route("/hl7v2/radiology-report", methods=["POST"])
    def hl7v2_radiology_report():
        """
        Accept an HL7 ORU^R01 message (from RIS/PACS or Postman), look up the ServiceRequest
        in Medplum, create ImagingStudy and DiagnosticReport, and update ServiceRequest status.

        Input: JSON {"hl7Message": "MSH|..."} or raw HL7 text (Content-Type: text/plain).
        """
        def _ts():
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

        orchestrations = []

        # 1. Extract raw HL7 message
        raw_hl7 = None
        if request.is_json:
            body = request.get_json() or {}
            raw_hl7 = body.get("hl7Message") if isinstance(body, dict) else None
        else:
            raw_hl7 = request.get_data(as_text=True) or ""

        if not raw_hl7 or not raw_hl7.strip():
            orchestrations.append({
                "name": "HL7 ORU Parse",
                "request": {"body": "(empty or missing)", "timestamp": _ts()},
                "response": {"status": 400, "body": {"error": "Missing HL7 message. Send JSON {\"hl7Message\": \"MSH|...\"} or raw text."}, "timestamp": _ts()},
            })
            return mediator.response(
                request=request,
                response={"status": "Error", "message": "Missing HL7 message. Send JSON {\"hl7Message\": \"MSH|...\"} or raw text."},
                status_code=400,
                orchestrations=orchestrations,
            ), 400

        # 2. Parse ORU^R01
        try:
            parsed = parse_oru_r01(raw_hl7)
        except ValueError as e:
            orchestrations.append({
                "name": "HL7 ORU Parse",
                "request": {"body": raw_hl7[:500] + ("..." if len(raw_hl7) > 500 else ""), "timestamp": _ts()},
                "response": {"status": 400, "body": {"error": str(e)}, "timestamp": _ts()},
            })
            return mediator.response(
                request=request,
                response={"status": "Error", "message": str(e)},
                status_code=400,
                orchestrations=orchestrations,
            ), 400

        orchestrations.append({
            "name": "HL7 ORU Parse",
            "request": {"body": raw_hl7[:500] + ("..." if len(raw_hl7) > 500 else ""), "timestamp": _ts()},
            "response": {"status": 200, "body": parsed, "timestamp": _ts()},
        })

        placer_id = parsed["placer_order_number"]

        # 3. Find ServiceRequest by placer order number: try identifier search, then get-by-id (Medplum often uses id only)
        service_request = None
        lookup_note = "GET ServiceRequest?identifier=" + placer_id
        try:
            service_request = fhir_client.search("ServiceRequest", {"identifier": placer_id})
        except Exception as e:
            orchestrations.append({
                "name": "Search ServiceRequest",
                "request": {"method": lookup_note, "timestamp": _ts()},
                "response": {"status": 500, "body": {"error": str(e)}, "timestamp": _ts()},
            })
            logger.exception("hl7v2/radiology-report: search failed for placer=%s: %s", placer_id, e)
            return mediator.response(
                request=request,
                response={"status": "Error", "message": str(e)},
                status_code=500,
                orchestrations=orchestrations,
            ), 500

        if not service_request or service_request.get("resourceType") != "ServiceRequest":
            try:
                service_request = fhir_client.get(f"ServiceRequest/{placer_id}")
                lookup_note = "GET ServiceRequest/" + placer_id + " (by id)"
            except Exception:
                service_request = None

        if not service_request or service_request.get("resourceType") != "ServiceRequest":
            orchestrations.append({
                "name": "Search ServiceRequest",
                "request": {"method": lookup_note, "timestamp": _ts()},
                "response": {"status": 404, "body": {"error": f"ServiceRequest not found for placer order number: {placer_id}"}, "timestamp": _ts()},
            })
            return mediator.response(
                request=request,
                response={"status": "Error", "message": f"ServiceRequest not found for placer order number: {placer_id}"},
                status_code=404,
                orchestrations=orchestrations,
            ), 404

        orchestrations.append({
            "name": "Search ServiceRequest",
            "request": {"method": lookup_note, "timestamp": _ts()},
            "response": {"status": 200, "body": {"id": service_request.get("id")}, "timestamp": _ts()},
        })

        # 4. Resolve Patient reference
        subject = service_request.get("subject")
        if not subject or not isinstance(subject, dict) or not subject.get("reference"):
            orchestrations.append({
                "name": "Resolve Patient",
                "request": {"reference": None}, "response": {"status": 404, "body": {"error": "ServiceRequest has no subject reference"}, "timestamp": _ts()},
            })
            return mediator.response(
                request=request,
                response={"status": "Error", "message": "ServiceRequest has no subject reference"},
                status_code=404,
                orchestrations=orchestrations,
            ), 404

        patient_ref = subject["reference"]
        try:
            patient = fhir_client.get(patient_ref)
        except Exception as e:
            err_msg = str(e)
            is_forbidden = "Forbidden" in err_msg or "403" in err_msg
            status = 403 if is_forbidden else 404
            if is_forbidden:
                user_msg = (
                    f"Access denied: the Medplum client used by the mediator does not have permission to read "
                    f"Patient {patient_ref}. Grant the client (MEDPLUM_CLIENT_ID) read access to Patient in "
                    "Medplum (e.g. AccessPolicy or project permissions)."
                )
            else:
                user_msg = f"Patient not found: {patient_ref}"
            orchestrations.append({
                "name": "Resolve Patient",
                "request": {"reference": patient_ref}, "response": {"status": status, "body": {"error": err_msg}, "timestamp": _ts()},
            })
            logger.warning("hl7v2/radiology-report: Patient resolve failed %s: %s", patient_ref, e)
            return mediator.response(
                request=request,
                response={"status": "Error", "message": user_msg},
                status_code=status,
                orchestrations=orchestrations,
            ), status

        orchestrations.append({
            "name": "Resolve Patient",
            "request": {"reference": patient_ref}, "response": {"status": 200, "body": {"id": patient.get("id") if isinstance(patient, dict) else None}, "timestamp": _ts()},
        })

        sr_id = service_request.get("id")
        service_request_ref = f"ServiceRequest/{sr_id}"

        ris_base = os.getenv("RIS_PORTAL_BASE_URL", "https://ris-portal.com")
        ohif_base = os.getenv("OHIF_VIEWER_BASE_URL", "https://ohif.example.com")
        endpoint_id = os.getenv("OHIF_ENDPOINT_ID", "ohif-dicomweb-server")

        # 5. Create ImagingStudy
        imaging_study_body = build_imaging_study(
            patient_ref=patient_ref,
            service_request_ref=service_request_ref,
            accession_number=parsed.get("accession_number", ""),
            study_uid=parsed.get("study_instance_uid", ""),
            endpoint_id=endpoint_id,
        )
        try:
            imaging_study_created = fhir_client.send(imaging_study_body)
        except Exception as e:
            orchestrations.append({
                "name": "Create ImagingStudy",
                "request": {"body": imaging_study_body}, "response": {"status": 500, "body": {"error": str(e)}, "timestamp": _ts()},
            })
            logger.exception("hl7v2/radiology-report: create ImagingStudy failed: %s", e)
            return mediator.response(
                request=request,
                response={"status": "Error", "message": str(e)},
                status_code=500,
                orchestrations=orchestrations,
            ), 500

        is_id = imaging_study_created.get("id")
        imaging_study_ref = f"ImagingStudy/{is_id}"
        orchestrations.append({
            "name": "Create ImagingStudy",
            "request": {"method": "POST", "resourceType": "ImagingStudy", "timestamp": _ts()},
            "response": {"status": 200, "body": {"id": is_id}, "timestamp": _ts()},
        })

        # 6. Create DiagnosticReport
        diagnostic_report_body = build_diagnostic_report(
            patient_ref=patient_ref,
            service_request_ref=service_request_ref,
            imaging_study_ref=imaging_study_ref,
            findings=parsed.get("findings", ""),
            accession_number=parsed.get("accession_number", ""),
            study_uid=parsed.get("study_instance_uid", ""),
            ris_base_url=ris_base,
            ohif_base_url=ohif_base,
        )
        try:
            diagnostic_report_created = fhir_client.send(diagnostic_report_body)
        except Exception as e:
            orchestrations.append({
                "name": "Create DiagnosticReport",
                "request": {"body": diagnostic_report_body}, "response": {"status": 500, "body": {"error": str(e)}, "timestamp": _ts()},
            })
            logger.exception("hl7v2/radiology-report: create DiagnosticReport failed: %s", e)
            return mediator.response(
                request=request,
                response={"status": "Error", "message": str(e)},
                status_code=500,
                orchestrations=orchestrations,
            ), 500

        dr_id = diagnostic_report_created.get("id")
        orchestrations.append({
            "name": "Create DiagnosticReport",
            "request": {"method": "POST", "resourceType": "DiagnosticReport", "timestamp": _ts()},
            "response": {"status": 200, "body": {"id": dr_id}, "timestamp": _ts()},
        })

        # 7. Update ServiceRequest status to completed
        service_request["status"] = "completed"
        try:
            updated_sr = fhir_client.update_resource("ServiceRequest", sr_id, service_request)
        except Exception as e:
            orchestrations.append({
                "name": "Update ServiceRequest Status",
                "request": {"method": "PUT", "resource": f"ServiceRequest/{sr_id}", "timestamp": _ts()},
                "response": {"status": 500, "body": {"error": str(e)}, "timestamp": _ts()},
            })
            logger.exception("hl7v2/radiology-report: update ServiceRequest failed: %s", e)
            return mediator.response(
                request=request,
                response={"status": "Error", "message": str(e)},
                status_code=500,
                orchestrations=orchestrations,
            ), 500

        orchestrations.append({
            "name": "Update ServiceRequest Status",
            "request": {"method": "PUT", "resource": f"ServiceRequest/{sr_id}", "timestamp": _ts()},
            "response": {"status": 200, "body": {"status": "completed"}, "timestamp": _ts()},
        })

        result = {
            "status": "Success",
            "serviceRequestId": sr_id,
            "imagingStudyId": is_id,
            "diagnosticReportId": dr_id,
            "serviceRequestStatus": "completed",
        }
        return mediator.response(
            request=request,
            response=result,
            status_code=200,
            orchestrations=orchestrations,
        )

    return bp

