import unittest
from unittest.mock import patch

from flask import Flask

from mediators.hl7v2_medplum import create_hl7v2_medplum_blueprint


class DummyMediator:
    def response(self, request, response, status_code, orchestrations=None):
        # When orchestrations is provided, return envelope (so view can return (envelope, 404))
        if orchestrations is not None:
            return {
                "status": "Successful" if status_code == 200 else "Failed",
                "response": {"body": response, "status": status_code},
                "orchestrations": orchestrations,
            }
        return response, status_code


class DummyFHIRClient:
    def __init__(self):
        self._resources = {}
        self._search_by_identifier = {}  # resource_type -> { identifier_value: resource }

    def set_resource(self, ref, resource):
        self._resources[ref] = resource

    def set_search_result(self, resource_type, identifier_value, resource):
        """Set the resource to return for search(resource_type, {"identifier": identifier_value})."""
        key = resource_type
        if key not in self._search_by_identifier:
            self._search_by_identifier[key] = {}
        self._search_by_identifier[key][identifier_value] = resource

    def get(self, reference):
        if reference in self._resources:
            return self._resources[reference]
        raise Exception(f"Resource not found: {reference}")

    def search(self, resource_type, params):
        identifier = params.get("identifier") if isinstance(params, dict) else None
        if not identifier:
            return None
        by_type = self._search_by_identifier.get(resource_type, {})
        return by_type.get(identifier)

    def update_resource(self, resource_type, resource_id, body):
        key = f"{resource_type}/{resource_id}"
        self._resources[key] = body
        return body

    def send(self, resource):
        """POST a resource; store by resourceType/id once assigned."""
        rt = resource.get("resourceType")
        rid = resource.get("id") or f"generated-{len(self._resources)}"
        created = {**resource, "id": rid}
        self._resources[f"{rt}/{rid}"] = created
        return created


class TestHL7v2Routes(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.dummy_mediator = DummyMediator()
        self.dummy_fhir_client = DummyFHIRClient()

        # Preload some FHIR resources used by the routes
        self.dummy_fhir_client.set_resource(
            "Patient/pat-1",
            {
                "resourceType": "Patient",
                "id": "pat-1",
                "name": [{"family": "Doe", "given": ["John"]}],
            },
        )
        self.dummy_fhir_client.set_resource(
            "Practitioner/prac-1",
            {
                "resourceType": "Practitioner",
                "id": "prac-1",
            },
        )
        sr1 = {
            "resourceType": "ServiceRequest",
            "id": "sr-1",
            "status": "active",
            "subject": {"reference": "Patient/pat-1"},
        }
        self.dummy_fhir_client.set_resource("ServiceRequest/sr-1", sr1)
        self.dummy_fhir_client.set_search_result("ServiceRequest", "sr-1", sr1)

        # Patch the internal FHIR client factory to use our dummy
        patcher = patch(
            "mediators.hl7v2_medplum._get_fhir_client",
            return_value=self.dummy_fhir_client,
        )
        self.addCleanup(patcher.stop)
        patcher.start()

        bp = create_hl7v2_medplum_blueprint(self.dummy_mediator)
        self.app.register_blueprint(bp)
        self.client = self.app.test_client()

    def test_hl7v2_order_create_returns_message(self):
        body = {
            "resourceType": "ServiceRequest",
            "id": "sr-1",
            "status": "active",
            "intent": "order",
            "code": {
                "coding": [
                    {
                        "code": "12345-6",
                        "display": "CT Scan Head",
                    }
                ]
            },
            "subject": {"reference": "Patient/pat-1"},
            "requester": {"reference": "Practitioner/prac-1"},
        }

        resp = self.client.post(
            "/hl7v2/order-create",
            json=body,
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "Success")
        self.assertIn("hl7v2Message", data)
        self.assertIn("OMI^O23", data["hl7v2Message"])

    def test_hl7v2_order_status_updates_servicerequest(self):
        body = {
            "serviceRequestId": "sr-1",
            "status": "completed",
        }
        resp = self.client.post("/hl7v2/order-status", json=body)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["newStatus"], "completed")
        # Ensure the dummy FHIR client now has the updated resource
        updated = self.dummy_fhir_client.get("ServiceRequest/sr-1")
        self.assertEqual(updated["status"], "completed")

    def test_hl7v2_order_status_hl7_updates_servicerequest(self):
        # ORC|CM|sr-1|... -> CM maps to completed
        hl7 = "MSH|^~\\&|RIS|HOSP|MEDPLUM|MEDPLUM|20260101120000||ORM^O01|MSG1|P|2.5\rORC|CM|sr-1|ACC1\r"
        resp = self.client.post("/hl7v2/order-status", json={"hl7Message": hl7})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "Success")
        self.assertEqual(data["newStatus"], "completed")
        self.assertEqual(data["serviceRequestId"], "sr-1")
        self.assertTrue(data.get("fromHL7"))
        updated = self.dummy_fhir_client.get("ServiceRequest/sr-1")
        self.assertEqual(updated["status"], "completed")

    def test_hl7v2_order_status_hl7_missing_placer_returns_400(self):
        hl7 = "MSH|^~\\&|RIS|HOSP|MEDPLUM|MEDPLUM|20260101120000||ORM^O01|MSG1|P|2.5\rORC|CM||\r"
        resp = self.client.post("/hl7v2/order-status", json={"hl7Message": hl7})
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertIn("Error", data.get("status", ""))
        self.assertIn("Placer order number", data.get("message", ""))

    def _sample_oru_message(self, placer_id="sr-1"):
        return (
            "MSH|^~\\&|RIS|HOSPITAL|MEDPLUM|MEDPLUM|20250615120000||ORU^R01|MSG001|P|2.5\r"
            f"PID|1||PAT123||DOE^JOHN\r"
            f"ORC|RE|{placer_id}|ACC456\r"
            f"OBR|1|{placer_id}|ACC456|71020^Chest X-Ray\r"
            "OBX|1|TX|FINDINGS||No acute cardiopulmonary abnormality.\r"
            "ZDS|1.2.840.113619.2.55.3.2831164114.12345"
        )

    def test_radiology_report_creates_resources(self):
        body = {"hl7Message": self._sample_oru_message("sr-1")}
        resp = self.client.post("/hl7v2/radiology-report", json=body)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("response", data)
        body_data = data["response"]["body"]
        self.assertEqual(body_data["status"], "Success")
        self.assertEqual(body_data["serviceRequestId"], "sr-1")
        self.assertEqual(body_data["serviceRequestStatus"], "completed")
        self.assertIn("imagingStudyId", body_data)
        self.assertIn("diagnosticReportId", body_data)
        updated_sr = self.dummy_fhir_client.get("ServiceRequest/sr-1")
        self.assertEqual(updated_sr["status"], "completed")

    def test_radiology_report_service_request_not_found(self):
        body = {"hl7Message": self._sample_oru_message("NONEXISTENT-123")}
        resp = self.client.post("/hl7v2/radiology-report", json=body)
        self.assertEqual(resp.status_code, 404)
        data = resp.get_json()
        self.assertIn("response", data)
        self.assertIn("ServiceRequest not found", data["response"]["body"]["message"])
        self.assertIn("orchestrations", data)

    def test_radiology_report_patient_not_found(self):
        # ServiceRequest that points to a patient that doesn't exist in our dummy client
        sr_orphan = {
            "resourceType": "ServiceRequest",
            "id": "sr-orphan",
            "status": "active",
            "subject": {"reference": "Patient/nonexistent"},
        }
        self.dummy_fhir_client.set_resource("ServiceRequest/sr-orphan", sr_orphan)
        self.dummy_fhir_client.set_search_result("ServiceRequest", "sr-orphan", sr_orphan)
        body = {"hl7Message": self._sample_oru_message("sr-orphan")}
        resp = self.client.post("/hl7v2/radiology-report", json=body)
        self.assertEqual(resp.status_code, 404)
        data = resp.get_json()
        self.assertIn("Patient not found", data["response"]["body"]["message"])

    def test_radiology_report_invalid_hl7(self):
        body = {"hl7Message": "this is not HL7"}
        resp = self.client.post("/hl7v2/radiology-report", json=body)
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertIn("response", data)
        self.assertEqual(data["response"]["status"], 400)


if __name__ == "__main__":
    unittest.main()

