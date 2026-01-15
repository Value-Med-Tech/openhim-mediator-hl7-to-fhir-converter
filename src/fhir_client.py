import requests
import os
import time
from requests.auth import HTTPBasicAuth

class FHIRClient:
    def __init__(self, base_url, client_id=None, client_secret=None):
        self.base_url = base_url.rstrip('/')
        self.client_id = client_id or os.getenv('MEDPLUM_CLIENT_ID')
        self.client_secret = client_secret or os.getenv('MEDPLUM_CLIENT_SECRET')
        self._access_token = None
        self._token_expires_at = 0
        
    def _get_access_token(self):
        """
        Get OAuth2 access token from Medplum using client credentials flow
        """
        # If we have a valid token, return it
        if self._access_token and time.time() < self._token_expires_at:
            return self._access_token
        
        # Medplum uses OAuth2 client credentials flow
        # Token endpoint is typically at /oauth2/token
        token_url = f"{self.base_url.replace('/fhir/R4', '').replace('/fhir', '')}/oauth2/token"
        
        # If no client credentials provided, try to use basic auth or API key
        if not self.client_id or not self.client_secret:
            # Fallback: Medplum may accept API key in Authorization header
            # or use basic auth with username/password
            api_key = os.getenv('MEDPLUM_API_KEY')
            if api_key:
                self._access_token = api_key
                self._token_expires_at = time.time() + 3600  # Assume 1 hour validity
                return self._access_token
            # If no auth configured, proceed without token (may work for public endpoints)
            return None
        
        try:
            # Request token using client credentials
            auth = HTTPBasicAuth(self.client_id, self.client_secret)
            data = {
                'grant_type': 'client_credentials',
                'scope': 'system/*.read system/*.write'
            }
            
            response = requests.post(token_url, auth=auth, data=data)
            response.raise_for_status()
            token_data = response.json()
            
            self._access_token = token_data.get('access_token')
            expires_in = token_data.get('expires_in', 3600)
            self._token_expires_at = time.time() + expires_in - 60  # Refresh 1 min early
            
            return self._access_token
            
        except requests.exceptions.RequestException as e:
            # If OAuth fails, try without token (some Medplum instances may allow public access)
            print(f"Warning: Failed to get OAuth token: {str(e)}. Proceeding without authentication.")
            return None
        
    def _get_headers(self):
        """
        Get headers with authentication
        """
        headers = {
            'Content-Type': 'application/fhir+json',
            'Accept': 'application/fhir+json'
        }
        
        token = self._get_access_token()
        if token:
            headers['Authorization'] = f'Bearer {token}'
        
        return headers
        
    def send(self, resource):
        """
        Send FHIR resource to FHIR server
        """
        resource_type = resource['resourceType']
        url = f"{self.base_url}/{resource_type}"
        
        headers = self._get_headers()
        
        try:
            response = requests.post(url, json=resource, headers=headers)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            error_detail = ""
            if hasattr(e.response, 'text'):
                error_detail = f" - {e.response.text}"
            raise Exception(f"Failed to send to FHIR server: {str(e)}{error_detail}") 