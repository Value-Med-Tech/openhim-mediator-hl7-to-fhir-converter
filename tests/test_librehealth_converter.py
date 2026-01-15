"""
Test LibreHealth JSON to FHIR conversion
"""
import unittest
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.librehealth_converter import LibreHealthToFHIRConverter

class TestLibreHealthConverter(unittest.TestCase):
    def setUp(self):
        self.converter = LibreHealthToFHIRConverter()

    def test_convert_order(self):
        """Test conversion of LibreHealth order to FHIR ServiceRequest"""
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
        
        fhir_resource = self.converter.convert_order(order_json)
        
        self.assertEqual(fhir_resource['resourceType'], 'ServiceRequest')
        self.assertEqual(fhir_resource['status'], 'active')
        self.assertEqual(fhir_resource['intent'], 'order')
        self.assertIn('identifier', fhir_resource)
        self.assertIn('code', fhir_resource)
        self.assertIn('subject', fhir_resource)

    def test_convert_report(self):
        """Test conversion of LibreHealth report to FHIR DiagnosticReport"""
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
        
        fhir_resource = self.converter.convert_report(report_json)
        
        self.assertEqual(fhir_resource['resourceType'], 'DiagnosticReport')
        self.assertEqual(fhir_resource['status'], 'final')
        self.assertIn('category', fhir_resource)
        self.assertIn('code', fhir_resource)
        self.assertIn('conclusion', fhir_resource)

    def test_convert_patient(self):
        """Test conversion of LibreHealth patient to FHIR Patient"""
        patient_json = {
            "uuid": "patient-456",
            "person": {
                "display": "John Doe",
                "gender": "M",
                "birthdate": "1980-01-15"
            }
        }
        
        fhir_resource = self.converter.convert_patient(patient_json)
        
        self.assertEqual(fhir_resource['resourceType'], 'Patient')
        self.assertIn('identifier', fhir_resource)
        self.assertIn('name', fhir_resource)
        self.assertIn('gender', fhir_resource)
        self.assertIn('birthDate', fhir_resource)

    def test_auto_detect_order(self):
        """Test auto-detection of order type"""
        order_json = {
            "orderNumber": "ORD-001",
            "concept": {
                "display": "CT CHEST"
            }
        }
        
        fhir_resource = self.converter.convert(order_json)
        self.assertEqual(fhir_resource['resourceType'], 'ServiceRequest')

    def test_auto_detect_report(self):
        """Test auto-detection of report type"""
        report_json = {
            "reportBody": "Test",
            "impression": "Test"
        }
        
        fhir_resource = self.converter.convert(report_json)
        self.assertEqual(fhir_resource['resourceType'], 'DiagnosticReport')

    def test_status_mapping(self):
        """Test status mapping functions"""
        self.assertEqual(self.converter._map_order_status('ACTIVE'), 'active')
        self.assertEqual(self.converter._map_order_status('COMPLETED'), 'completed')
        self.assertEqual(self.converter._map_report_status('FINAL'), 'final')
        self.assertEqual(self.converter._map_report_status('PRELIMINARY'), 'preliminary')
        self.assertEqual(self.converter._map_urgency('STAT'), 'urgent')
        self.assertEqual(self.converter._map_urgency('ROUTINE'), 'routine')

if __name__ == '__main__':
    unittest.main()
