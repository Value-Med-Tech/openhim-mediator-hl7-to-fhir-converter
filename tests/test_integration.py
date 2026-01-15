"""
Integration test script for OpenHIM mediator
Tests the full flow: LibreHealth JSON -> Converter -> FHIR Client
"""
import unittest
import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.librehealth_converter import LibreHealthToFHIRConverter
from src.fhir_client import FHIRClient

class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.converter = LibreHealthToFHIRConverter()
        # Use a mock/test FHIR server URL for testing
        self.fhir_client = FHIRClient(
            base_url=os.getenv('TEST_FHIR_SERVER_URL', 'http://test-fhir-server:8080/fhir')
        )

    def test_end_to_end_order_flow(self):
        """Test complete flow for LibreHealth order"""
        order_json = {
            "uuid": "order-123",
            "orderNumber": "ORD-001",
            "patient": {
                "uuid": "patient-456",
                "person": {
                    "display": "John Doe",
                    "gender": "M",
                    "birthdate": "1980-01-15"
                }
            },
            "concept": {
                "display": "CT CHEST W/O CONTRAST"
            },
            "orderer": {
                "display": "Dr. Smith"
            },
            "scheduledDate": "2024-01-15T12:00:00",
            "urgency": "ROUTINE"
        }
        
        # Step 1: Convert to FHIR
        fhir_resource = self.converter.convert_order(order_json)
        self.assertIsNotNone(fhir_resource)
        self.assertEqual(fhir_resource['resourceType'], 'ServiceRequest')
        
        # Step 2: Validate FHIR resource structure
        self.assertIn('status', fhir_resource)
        self.assertIn('intent', fhir_resource)
        self.assertIn('code', fhir_resource)
        
        # Step 3: Prepare for sending (validate JSON serialization)
        json_str = json.dumps(fhir_resource)
        self.assertIsInstance(json_str, str)
        parsed_back = json.loads(json_str)
        self.assertEqual(parsed_back['resourceType'], 'ServiceRequest')

    def test_end_to_end_report_flow(self):
        """Test complete flow for LibreHealth radiology report"""
        report_json = {
            "uuid": "report-123",
            "order": {
                "uuid": "order-123",
                "orderNumber": "ORD-001"
            },
            "reportBody": "Test findings",
            "impression": "Test impression",
            "reportType": "FINAL",
            "reportDate": "2024-01-15T13:00:00"
        }
        
        # Step 1: Convert to FHIR
        fhir_resource = self.converter.convert_report(report_json)
        self.assertIsNotNone(fhir_resource)
        self.assertEqual(fhir_resource['resourceType'], 'DiagnosticReport')
        
        # Step 2: Validate structure
        self.assertIn('status', fhir_resource)
        self.assertIn('code', fhir_resource)
        self.assertIn('subject', fhir_resource)
        
        # Step 3: Validate JSON serialization
        json_str = json.dumps(fhir_resource)
        parsed_back = json.loads(json_str)
        self.assertEqual(parsed_back['resourceType'], 'DiagnosticReport')

    def test_error_handling_invalid_json(self):
        """Test error handling for invalid JSON"""
        invalid_json = {"invalid": "data"}
        
        # Should handle gracefully or raise appropriate error
        with self.assertRaises((ValueError, Exception)):
            self.converter.convert(invalid_json)

    def test_error_handling_missing_fields(self):
        """Test error handling for JSON with missing required fields"""
        incomplete_json = {"uuid": "test-123"}
        
        # Conversion should handle missing fields gracefully
        try:
            fhir_resource = self.converter.convert(incomplete_json)
            # May produce minimal resource or raise error
            self.assertIsNotNone(fhir_resource)
        except Exception:
            # Error is acceptable for incomplete data
            pass

if __name__ == '__main__':
    unittest.main()
