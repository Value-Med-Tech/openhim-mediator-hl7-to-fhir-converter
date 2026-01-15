from flask import Flask, request, jsonify
from mediator import OpenHIMMediator
from librehealth_converter import LibreHealthToFHIRConverter
from fhir_client import FHIRClient
import os
import signal
import sys
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
mediator = OpenHIMMediator()
librehealth_converter = LibreHealthToFHIRConverter()
fhir_client = FHIRClient(
    base_url=os.getenv('FHIR_SERVER_URL', 'https://api.medplum.com/fhir/R4'),
    client_id=os.getenv('MEDPLUM_CLIENT_ID'),
    client_secret=os.getenv('MEDPLUM_CLIENT_SECRET')
)

def signal_handler(sig, frame):
    """Handle shutdown gracefully"""
    print('Shutting down...')
    mediator.stop_heartbeat()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

@app.route('/librehealth', methods=['POST'])
def receive_librehealth():
    """
    Receive LibreHealth Radiology JSON and convert directly to FHIR
    Accepts: order, report, or patient JSON from LibreHealth REST API
    """
    try:
        # Get JSON data from request
        if not request.is_json:
            return jsonify({
                'status': 'Error',
                'message': 'Request must be JSON'
            }), 400
        
        json_data = request.get_json()
        
        # Optional resource type hint from query parameter or header
        resource_type = request.args.get('type') or request.headers.get('X-Resource-Type')
        
        # Convert LibreHealth JSON to FHIR
        fhir_resource = librehealth_converter.convert(json_data, resource_type)
        
        # Send to FHIR server (Medplum)
        response = fhir_client.send(fhir_resource)
        
        # Create response for OpenHIM
        result = {
            'status': 'Success',
            'resourceType': fhir_resource.get('resourceType'),
            'response': response
        }
        
        return mediator.response(
            request=request,
            response=result,
            status_code=200
        )
        
    except ValueError as e:
        error_result = {
            'status': 'Error',
            'message': f'Invalid data format: {str(e)}'
        }
        return mediator.response(
            request=request,
            response=error_result,
            status_code=400
        )
    except Exception as e:
        error_result = {
            'status': 'Error',
            'message': str(e)
        }
        return mediator.response(
            request=request,
            response=error_result,
            status_code=500
        )

@app.route('/librehealth/order', methods=['POST'])
def receive_librehealth_order():
    """Specific endpoint for LibreHealth radiology orders"""
    try:
        if not request.is_json:
            return jsonify({'status': 'Error', 'message': 'Request must be JSON'}), 400
        
        json_data = request.get_json()
        fhir_resource = librehealth_converter.convert_order(json_data)
        response = fhir_client.send(fhir_resource)
        
        result = {
            'status': 'Success',
            'resourceType': 'ServiceRequest',
            'response': response
        }
        
        return mediator.response(
            request=request,
            response=result,
            status_code=200
        )
    except Exception as e:
        error_result = {
            'status': 'Error',
            'message': str(e)
        }
        return mediator.response(
            request=request,
            response=error_result,
            status_code=500
        )

@app.route('/librehealth/report', methods=['POST'])
def receive_librehealth_report():
    """Specific endpoint for LibreHealth radiology reports"""
    try:
        if not request.is_json:
            return jsonify({'status': 'Error', 'message': 'Request must be JSON'}), 400
        
        json_data = request.get_json()
        fhir_resource = librehealth_converter.convert_report(json_data)
        response = fhir_client.send(fhir_resource)
        
        result = {
            'status': 'Success',
            'resourceType': 'DiagnosticReport',
            'response': response
        }
        
        return mediator.response(
            request=request,
            response=result,
            status_code=200
        )
    except Exception as e:
        error_result = {
            'status': 'Error',
            'message': str(e)
        }
        return mediator.response(
            request=request,
            response=error_result,
            status_code=500
        )

@app.route('/librehealth/patient', methods=['POST'])
def receive_librehealth_patient():
    """Specific endpoint for LibreHealth patient data"""
    try:
        if not request.is_json:
            return jsonify({'status': 'Error', 'message': 'Request must be JSON'}), 400
        
        json_data = request.get_json()
        fhir_resource = librehealth_converter.convert_patient(json_data)
        response = fhir_client.send(fhir_resource)
        
        result = {
            'status': 'Success',
            'resourceType': 'Patient',
            'response': response
        }
        
        return mediator.response(
            request=request,
            response=result,
            status_code=200
        )
    except Exception as e:
        error_result = {
            'status': 'Error',
            'message': str(e)
        }
        return mediator.response(
            request=request,
            response=error_result,
            status_code=500
        )

if __name__ == '__main__':
    mediator.register_mediator()
    app.run(host='0.0.0.0', port=3000)
