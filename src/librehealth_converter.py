"""
LibreHealth Radiology JSON to FHIR Converter
Converts LibreHealth REST API JSON directly to FHIR R4 resources
"""

class LibreHealthToFHIRConverter:
    def __init__(self):
        pass
    
    def convert(self, json_data, resource_type=None):
        """
        Convert LibreHealth JSON to FHIR resource
        Auto-detects resource type if not specified
        """
        if resource_type:
            if resource_type.lower() == 'order':
                return self.convert_order(json_data)
            elif resource_type.lower() == 'report':
                return self.convert_report(json_data)
            elif resource_type.lower() == 'patient':
                return self.convert_patient(json_data)
        
        # Auto-detect resource type
        if 'orderNumber' in json_data or 'concept' in json_data:
            return self.convert_order(json_data)
        elif 'reportBody' in json_data or 'impression' in json_data or 'reportType' in json_data:
            return self.convert_report(json_data)
        elif 'person' in json_data or 'uuid' in json_data and 'patient' not in json_data:
            return self.convert_patient(json_data)
        else:
            raise ValueError("Cannot determine resource type from JSON data")
    
    def convert_order(self, order_json):
        """
        Convert LibreHealth Radiology Order to FHIR ServiceRequest
        """
        # Extract patient information
        patient = order_json.get('patient', {})
        person = patient.get('person', {}) if isinstance(patient, dict) else {}
        
        # Extract order information
        order_number = order_json.get('orderNumber') or order_json.get('uuid', '')
        concept = order_json.get('concept', {})
        procedure_name = concept.get('display', '') if isinstance(concept, dict) else str(concept)
        procedure_code = concept.get('uuid', '') if isinstance(concept, dict) else ''
        
        # Extract dates
        scheduled_date = order_json.get('scheduledDate') or order_json.get('dateActivated')
        urgency = order_json.get('urgency', 'ROUTINE')
        
        # Extract orderer
        orderer = order_json.get('orderer', {})
        orderer_name = orderer.get('display', '') if isinstance(orderer, dict) else str(orderer)
        
        # Build FHIR ServiceRequest
        service_request = {
            "resourceType": "ServiceRequest",
            "status": self._map_order_status(order_json.get('orderStatus', 'ACTIVE')),
            "intent": "order",
            "category": [{
                "coding": [{
                    "system": "http://snomed.info/sct",
                    "code": "363679005",
                    "display": "Imaging"
                }]
            }]
        }
        
        # Add identifier
        if order_number:
            service_request["identifier"] = [{
                "system": "LibreHealth",
                "value": order_number
            }]
        
        # Add code (procedure)
        if procedure_name:
            code_obj = {
                "coding": [{
                    "system": "http://loinc.org",
                    "code": procedure_code if procedure_code else procedure_name,
                    "display": procedure_name
                }]
            }
            if not procedure_code:
                # Try to infer from procedure name
                code_obj["text"] = procedure_name
            service_request["code"] = code_obj
        
        # Add patient reference
        patient_uuid = patient.get('uuid', '') if isinstance(patient, dict) else ''
        if patient_uuid:
            service_request["subject"] = {
                "reference": f"Patient/{patient_uuid}",
                "identifier": {
                    "system": "LibreHealth",
                    "value": patient_uuid
                }
            }
        
        # Add orderer (requester)
        if orderer_name:
            service_request["requester"] = {
                "display": orderer_name
            }
        
        # Add scheduled date/time
        if scheduled_date:
            service_request["occurrenceDateTime"] = scheduled_date
        
        # Add priority
        service_request["priority"] = self._map_urgency(urgency)
        
        # Add authored date
        if order_json.get('dateActivated'):
            service_request["authoredOn"] = order_json.get('dateActivated')
        
        return service_request
    
    def convert_report(self, report_json):
        """
        Convert LibreHealth Radiology Report to FHIR DiagnosticReport
        """
        # Extract order information
        order = report_json.get('order', {})
        order_number = order.get('orderNumber', '') if isinstance(order, dict) else ''
        order_uuid = order.get('uuid', '') if isinstance(order, dict) else ''
        
        # Extract patient
        patient = report_json.get('patient', {}) or order.get('patient', {})
        patient_uuid = patient.get('uuid', '') if isinstance(patient, dict) else ''
        
        # Extract report information
        report_body = report_json.get('reportBody', '') or report_json.get('body', '')
        impression = report_json.get('impression', '')
        report_type = report_json.get('reportType', 'FINAL')
        report_date = report_json.get('reportDate') or report_json.get('date', '')
        
        # Extract interpreter
        interpreter = report_json.get('principalResultsInterpreter', {})
        interpreter_name = interpreter.get('display', '') if isinstance(interpreter, dict) else str(interpreter)
        
        # Build FHIR DiagnosticReport
        diagnostic_report = {
            "resourceType": "DiagnosticReport",
            "status": self._map_report_status(report_type),
            "category": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                    "code": "RAD",
                    "display": "Radiology"
                }]
            }]
        }
        
        # Add identifier
        report_uuid = report_json.get('uuid', '')
        if report_uuid:
            diagnostic_report["identifier"] = [{
                "system": "LibreHealth",
                "value": report_uuid
            }]
        
        # Add code (procedure from order)
        if order_number or order_uuid:
            diagnostic_report["code"] = {
                "coding": [{
                    "system": "LibreHealth",
                    "code": order_number or order_uuid,
                    "display": f"Radiology Report for Order {order_number or order_uuid}"
                }]
            }
        
        # Add patient reference
        if patient_uuid:
            diagnostic_report["subject"] = {
                "reference": f"Patient/{patient_uuid}",
                "identifier": {
                    "system": "LibreHealth",
                    "value": patient_uuid
                }
            }
        
        # Add effective date/time
        if report_date:
            diagnostic_report["effectiveDateTime"] = report_date
        
        # Add issued date
        if report_json.get('dateCreated'):
            diagnostic_report["issued"] = report_json.get('dateCreated')
        
        # Add performer (interpreter)
        if interpreter_name:
            diagnostic_report["performer"] = [{
                "display": interpreter_name
            }]
        
        # Add conclusion (impression)
        if impression:
            diagnostic_report["conclusion"] = impression
        
        # Add conclusionCode (if available)
        if report_json.get('conclusionCode'):
            diagnostic_report["conclusionCode"] = [{
                "coding": [{
                    "system": "LibreHealth",
                    "code": report_json.get('conclusionCode')
                }]
            }]
        
        # Add presentedForm (report body as attachment)
        if report_body:
            diagnostic_report["presentedForm"] = [{
                "contentType": "text/plain",
                "data": report_body.encode('utf-8').hex() if isinstance(report_body, str) else report_body,
                "title": "Radiology Report"
            }]
        
        # Link to ServiceRequest if order info available
        if order_number or order_uuid:
            diagnostic_report["basedOn"] = [{
                "reference": f"ServiceRequest/{order_uuid or order_number}",
                "identifier": {
                    "system": "LibreHealth",
                    "value": order_number or order_uuid
                }
            }]
        
        return diagnostic_report
    
    def convert_patient(self, patient_json):
        """
        Convert LibreHealth Patient to FHIR Patient
        """
        person = patient_json.get('person', {})
        if not person:
            # If person data is at root level
            person = patient_json
        
        # Extract name
        name_parts = person.get('display', '').split() if person.get('display') else []
        given_names = name_parts[1:] if len(name_parts) > 1 else []
        family_name = name_parts[0] if name_parts else ''
        
        # Build FHIR Patient
        patient = {
            "resourceType": "Patient",
            "active": True
        }
        
        # Add identifier
        patient_uuid = patient_json.get('uuid') or person.get('uuid', '')
        if patient_uuid:
            patient["identifier"] = [{
                "system": "LibreHealth",
                "value": patient_uuid
            }]
        
        # Add name
        if family_name or given_names:
            name_obj = {}
            if family_name:
                name_obj["family"] = family_name
            if given_names:
                name_obj["given"] = given_names
            if name_obj:
                patient["name"] = [name_obj]
        
        # Add gender
        gender = person.get('gender', '')
        if gender:
            patient["gender"] = self._map_gender(gender)
        
        # Add birth date
        birthdate = person.get('birthdate') or person.get('birthDate')
        if birthdate:
            patient["birthDate"] = birthdate
        
        # Add address if available
        addresses = person.get('addresses', [])
        if addresses and len(addresses) > 0:
            address = addresses[0] if isinstance(addresses, list) else addresses
            if isinstance(address, dict):
                fhir_address = {}
                if address.get('address1'):
                    fhir_address["line"] = [address.get('address1')]
                if address.get('cityVillage'):
                    fhir_address["city"] = address.get('cityVillage')
                if address.get('stateProvince'):
                    fhir_address["state"] = address.get('stateProvince')
                if address.get('postalCode'):
                    fhir_address["postalCode"] = address.get('postalCode')
                if address.get('country'):
                    fhir_address["country"] = address.get('country')
                if fhir_address:
                    patient["address"] = [fhir_address]
        
        # Add telecom (phone, email)
        telecom = []
        if person.get('phoneNumber'):
            telecom.append({
                "system": "phone",
                "value": person.get('phoneNumber')
            })
        if person.get('email'):
            telecom.append({
                "system": "email",
                "value": person.get('email')
            })
        if telecom:
            patient["telecom"] = telecom
        
        return patient
    
    def _map_order_status(self, status):
        """Map LibreHealth order status to FHIR ServiceRequest status"""
        status_map = {
            'ACTIVE': 'active',
            'COMPLETED': 'completed',
            'CANCELLED': 'revoked',
            'DISCONTINUED': 'revoked',
            'IN_PROGRESS': 'in-progress',
            'ON_HOLD': 'on-hold'
        }
        return status_map.get(status.upper(), 'active')
    
    def _map_report_status(self, report_type):
        """Map LibreHealth report type to FHIR DiagnosticReport status"""
        status_map = {
            'FINAL': 'final',
            'PRELIMINARY': 'preliminary',
            'AMENDED': 'amended',
            'CANCELLED': 'cancelled',
            'ENTERED_IN_ERROR': 'entered-in-error'
        }
        return status_map.get(report_type.upper(), 'final')
    
    def _map_urgency(self, urgency):
        """Map LibreHealth urgency to FHIR priority"""
        urgency_map = {
            'STAT': 'urgent',
            'URGENT': 'urgent',
            'ROUTINE': 'routine',
            'ASAP': 'asap',
            'ON_SCHEDULED_DATE': 'routine'
        }
        return urgency_map.get(urgency.upper(), 'routine')
    
    def _map_gender(self, gender):
        """Map LibreHealth gender to FHIR gender"""
        gender_map = {
            'M': 'male',
            'F': 'female',
            'O': 'other',
            'U': 'unknown'
        }
        return gender_map.get(gender.upper(), 'unknown')
