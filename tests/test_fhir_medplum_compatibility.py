"""
Test FHIR resource compatibility with Medplum requirements
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.mediators.librehealth_medplum import LibreHealthToFHIRConverter

class TestFHIRMedplumCompatibility(unittest.TestCase):
    def setUp(self):
        self.converter = LibreHealthToFHIRConverter()

    def test_patient_resource_structure(self):
        """Test Patient resource has required fields for Medplum"""
        patient_json = {
            "uuid": "patient-456",
            "person": {
                "display": "John Doe",
                "gender": "M",
                "birthdate": "1980-01-15"
            }
        }
        
        patient = self.converter.convert_patient(patient_json)
        
        # Required fields for FHIR Patient
        self.assertEqual(patient['resourceType'], 'Patient')
        self.assertIn('identifier', patient)
        self.assertTrue(len(patient['identifier']) > 0)
        self.assertIn('active', patient)

    def test_servicerequest_resource_structure(self):
        """Test ServiceRequest resource has required fields for Medplum"""
        order_json = {
            "uuid": "order-123",
            "orderNumber": "ORD-001",
            "patient": {
                "uuid": "patient-456"
            },
            "concept": {
                "display": "CT CHEST"
            },
            "scheduledDate": "2024-01-15T12:00:00"
        }
        
        service_request = self.converter.convert_order(order_json)
        
        # Required fields for FHIR ServiceRequest
        self.assertEqual(service_request['resourceType'], 'ServiceRequest')
        self.assertIn('status', service_request)
        self.assertIn('intent', service_request)
        self.assertIn('code', service_request)
        self.assertIn('subject', service_request)

    def test_diagnosticreport_resource_structure(self):
        """Test DiagnosticReport resource has required fields for Medplum"""
        report_json = {
            "uuid": "report-123",
            "order": {
                "orderNumber": "ORD-001",
                "patient": {
                    "uuid": "patient-456"
                }
            },
            "reportBody": "Test",
            "impression": "Test",
            "reportType": "FINAL",
            "reportDate": "2024-01-15T13:00:00"
        }
        
        diagnostic_report = self.converter.convert_report(report_json)
        
        # Required fields for FHIR DiagnosticReport
        self.assertEqual(diagnostic_report['resourceType'], 'DiagnosticReport')
        self.assertIn('status', diagnostic_report)
        self.assertIn('code', diagnostic_report)
        # Subject may not be present if patient info is missing
        # But if present, it should be properly formatted
        if 'subject' in diagnostic_report:
            self.assertIn('reference', diagnostic_report['subject'])

    def test_resource_has_valid_references(self):
        """Test that resource references are properly formatted"""
        order_json = {
            "uuid": "order-123",
            "orderNumber": "ORD-001",
            "patient": {
                "uuid": "patient-456"
            },
            "concept": {
                "display": "CT CHEST"
            }
        }
        
        service_request = self.converter.convert_order(order_json)
        
        # Check subject reference format
        if 'subject' in service_request and 'reference' in service_request['subject']:
            ref = service_request['subject']['reference']
            # Should be in format "ResourceType/id" or "ResourceType/identifier"
            self.assertTrue(ref.startswith('Patient/'))

    def test_date_time_formats(self):
        """Test that date/time fields are in valid format"""
        report_json = {
            "uuid": "report-123",
            "reportType": "FINAL",
            "reportDate": "2024-01-15T13:00:00"
        }
        
        diagnostic_report = self.converter.convert_report(report_json)
        
        # Check effectiveDateTime if present
        if 'effectiveDateTime' in diagnostic_report:
            date_str = diagnostic_report['effectiveDateTime']
            # Should be ISO 8601 format (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)
            self.assertTrue(len(date_str) >= 10)  # At least YYYY-MM-DD

if __name__ == '__main__':
    unittest.main()
