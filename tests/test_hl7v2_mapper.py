import unittest

from mediators.hl7v2_medplum.mapper_fhir_to_hl7v2 import build_omi_o23_message


class TestHL7v2Mapper(unittest.TestCase):
    def test_build_omi_o23_minimal(self):
        service_request = {
            "resourceType": "ServiceRequest",
            "id": "sr-123",
            "status": "active",
            "intent": "order",
            "code": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": "12345-6",
                        "display": "CT Scan Head",
                    }
                ]
            },
            "subject": {"reference": "Patient/pat-1"},
            "requester": {"reference": "Practitioner/prac-1"},
            "occurrenceDateTime": "2025-01-02T03:04:05Z",
        }

        patient = {
            "resourceType": "Patient",
            "id": "pat-1",
            "identifier": [{"system": "http://hospital.example/patients", "value": "P123"}],
            "name": [{"family": "Doe", "given": ["Jane"]}],
        }

        practitioner = {
            "resourceType": "Practitioner",
            "id": "prac-1",
            "identifier": [{"system": "http://hospital.example/providers", "value": "DR123"}],
        }

        msg = build_omi_o23_message(
            service_request=service_request,
            patient=patient,
            practitioner=practitioner,
        )

        # Basic structural checks
        self.assertIn("MSH|^~\\&|", msg)
        self.assertIn("OMI^O23", msg)
        self.assertIn("PID|1||P123||Doe^Jane", msg)
        self.assertIn("ORC|NW|sr-123", msg)
        self.assertIn("OBR|1|sr-123", msg)
        self.assertIn("^CT Scan Head", msg)


if __name__ == "__main__":
    unittest.main()

