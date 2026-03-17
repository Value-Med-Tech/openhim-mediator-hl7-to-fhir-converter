import unittest

from mediators.hl7v2_medplum.mapper_hl7v2_to_fhir import (
    parse_oru_r01,
    parse_order_status_message,
    hl7_order_status_to_fhir,
    build_imaging_study,
    build_diagnostic_report,
)


SAMPLE_ORU = (
    "MSH|^~\\&|RIS|HOSPITAL|MEDPLUM|MEDPLUM|20250615120000||ORU^R01|MSG001|P|2.5\r"
    "PID|1||PAT123||DOE^JOHN\r"
    "ORC|RE|sr-123|ACC456\r"
    "OBR|1|sr-123|ACC456|71020^Chest X-Ray\r"
    "OBX|1|TX|FINDINGS||No acute cardiopulmonary abnormality.\r"
    "OBX|2|TX|IMPRESSION||Normal chest radiograph.\r"
    "ZDS|1.2.840.113619.2.55.3.2831164114.12345"
)


class TestParseOruR01(unittest.TestCase):
    def test_parse_oru_r01_extracts_fields(self):
        parsed = parse_oru_r01(SAMPLE_ORU)
        self.assertEqual(parsed["placer_order_number"], "sr-123")
        self.assertEqual(parsed["accession_number"], "ACC456")
        self.assertEqual(parsed["study_instance_uid"], "1.2.840.113619.2.55.3.2831164114.12345")
        self.assertIn("No acute cardiopulmonary abnormality", parsed["findings"])
        self.assertIn("Normal chest radiograph", parsed["findings"])

    def test_parse_oru_r01_fallback_obr(self):
        # ORC with empty placer/filler; OBR has them
        msg = (
            "MSH|^~\\&|RIS|HOSP|MEDPLUM|MEDPLUM|20250615120000||ORU^R01|MSG001|P|2.5\r"
            "ORC|RE||\r"
            "OBR|1|placer-from-obr|filler-from-obr|71020^Chest\r"
            "ZDS|1.2.3.4.5"
        )
        parsed = parse_oru_r01(msg)
        self.assertEqual(parsed["placer_order_number"], "placer-from-obr")
        self.assertEqual(parsed["accession_number"], "filler-from-obr")
        self.assertEqual(parsed["study_instance_uid"], "1.2.3.4.5")

    def test_parse_oru_r01_multiple_obx(self):
        parsed = parse_oru_r01(SAMPLE_ORU)
        self.assertIn("No acute cardiopulmonary abnormality", parsed["findings"])
        self.assertIn("Normal chest radiograph", parsed["findings"])

    def test_parse_oru_r01_rejects_non_oru(self):
        msg = (
            "MSH|^~\\&|SEND|FAC|RECV|FAC|20250615120000||OMI^O23|MSG001|P|2.5\r"
            "PID|1||PAT123\r"
            "ORC|NW|sr-123|ACC456\r"
        )
        with self.assertRaises(ValueError) as ctx:
            parse_oru_r01(msg)
        self.assertIn("ORU^R01", str(ctx.exception))

    def test_parse_oru_r01_requires_placer(self):
        msg = (
            "MSH|^~\\&|RIS|HOSP|MEDPLUM|MEDPLUM|20250615120000||ORU^R01|MSG001|P|2.5\r"
            "ORC|RE||\r"
            "OBR|1|||71020^Chest\r"
        )
        with self.assertRaises(ValueError) as ctx:
            parse_oru_r01(msg)
        self.assertIn("Placer order number", str(ctx.exception))

    def test_parse_oru_r01_empty_message_raises(self):
        with self.assertRaises(ValueError):
            parse_oru_r01("")
        with self.assertRaises(ValueError):
            parse_oru_r01("   ")


class TestParseOrderStatusMessage(unittest.TestCase):
    def test_parse_order_status_extracts_placer_and_status(self):
        msg = "MSH|^~\\&|RIS|HOSP|RECV|RECV|20260101120000||ORM^O01|MSG1|P|2.5\rORC|CM|sr-99|ACC1\r"
        parsed = parse_order_status_message(msg)
        self.assertEqual(parsed["placer_order_number"], "sr-99")
        self.assertEqual(parsed["order_status_fhir"], "completed")
        self.assertEqual(parsed["order_status_hl7"], "CM")

    def test_parse_order_status_fallback_obr_placer(self):
        msg = "MSH|^~\\&|S|F|R|R|20260101||ORM^O01|1|P|2.5\rOBR|1|placer-from-obr||\r"
        parsed = parse_order_status_message(msg)
        self.assertEqual(parsed["placer_order_number"], "placer-from-obr")
        self.assertEqual(parsed["order_status_fhir"], "active")

    def test_parse_order_status_missing_placer_raises(self):
        msg = "MSH|^~\\&|S|F|R|R|20260101||ORM^O01|1|P|2.5\rORC|CM||\r"
        with self.assertRaises(ValueError) as ctx:
            parse_order_status_message(msg)
        self.assertIn("Placer order number", str(ctx.exception))


class TestHl7OrderStatusToFhir(unittest.TestCase):
    def test_maps_cm_to_completed(self):
        self.assertEqual(hl7_order_status_to_fhir("CM"), "completed")

    def test_maps_ca_to_cancelled(self):
        self.assertEqual(hl7_order_status_to_fhir("CA"), "cancelled")

    def test_unknown_defaults_to_active(self):
        self.assertEqual(hl7_order_status_to_fhir("XX"), "active")
        self.assertEqual(hl7_order_status_to_fhir(""), "active")


class TestBuildImagingStudy(unittest.TestCase):
    def test_build_imaging_study_structure(self):
        out = build_imaging_study(
            patient_ref="Patient/pat-1",
            service_request_ref="ServiceRequest/sr-1",
            accession_number="ACC456",
            study_uid="1.2.840.113619.2.55.3.2831164114.12345",
            endpoint_id="ohif-dicomweb-server",
        )
        self.assertEqual(out["resourceType"], "ImagingStudy")
        self.assertEqual(out["status"], "available")
        self.assertEqual(out["subject"], {"reference": "Patient/pat-1"})
        self.assertEqual(out["basedOn"], [{"reference": "ServiceRequest/sr-1"}])
        self.assertEqual(out["endpoint"], [{"reference": "Endpoint/ohif-dicomweb-server"}])
        self.assertIsInstance(out["identifier"], list)
        values = [i.get("value") for i in out["identifier"]]
        self.assertIn("ACC456", values)
        self.assertIn("1.2.840.113619.2.55.3.2831164114.12345", values)


class TestBuildDiagnosticReport(unittest.TestCase):
    def test_build_diagnostic_report_structure(self):
        out = build_diagnostic_report(
            patient_ref="Patient/pat-1",
            service_request_ref="ServiceRequest/sr-1",
            imaging_study_ref="ImagingStudy/is-1",
            findings="No acute abnormality.",
            accession_number="ACC456",
            study_uid="1.2.3.4.5",
            ris_base_url="https://ris-portal.com",
            ohif_base_url="https://ohif.example.com",
        )
        self.assertEqual(out["resourceType"], "DiagnosticReport")
        self.assertEqual(out["status"], "final")
        self.assertEqual(out["subject"], {"reference": "Patient/pat-1"})
        self.assertEqual(out["basedOn"], [{"reference": "ServiceRequest/sr-1"}])
        self.assertEqual(out["imagingStudy"], [{"reference": "ImagingStudy/is-1"}])
        self.assertEqual(out["conclusion"], "No acute abnormality.")
        urls = [p["url"] for p in out["presentedForm"]]
        self.assertIn("https://ris-portal.com/ACC456", urls)
        self.assertIn("https://ohif.example.com/1.2.3.4.5", urls)


if __name__ == "__main__":
    unittest.main()
