import os
import time
from typing import Any, Dict, Optional

import requests
from requests.auth import HTTPBasicAuth


class FHIRClient:
    """
    Minimal FHIR client for talking to Medplum.

    Supports:
    - OAuth2 client-credentials flow (preferred)
    - Optional API key fallback (MEDPLUM_API_KEY)
    - Basic GET / PUT / POST operations for resources.
    """

    def __init__(self, base_url: str, client_id: Optional[str] = None, client_secret: Optional[str] = None):
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id or os.getenv("MEDPLUM_CLIENT_ID")
        self.client_secret = client_secret or os.getenv("MEDPLUM_CLIENT_SECRET")
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0

    def _get_access_token(self) -> Optional[str]:
        if self._access_token and time.time() < self._token_expires_at:
            return self._access_token

        # Medplum token endpoint is typically at /oauth2/token next to the FHIR base
        token_url = f"{self.base_url.replace('/fhir/R4', '').replace('/fhir', '')}/oauth2/token"

        # API key fallback
        if not self.client_id or not self.client_secret:
            api_key = os.getenv("MEDPLUM_API_KEY")
            if api_key:
                self._access_token = api_key
                self._token_expires_at = time.time() + 3600
                return self._access_token
            return None

        auth = HTTPBasicAuth(self.client_id, self.client_secret)
        data = {"grant_type": "client_credentials", "scope": "system/*.read system/*.write"}

        try:
            resp = requests.post(token_url, auth=auth, data=data)
            resp.raise_for_status()
            token_data = resp.json()
            self._access_token = token_data.get("access_token")
            expires_in = token_data.get("expires_in", 3600)
            self._token_expires_at = time.time() + expires_in - 60
            return self._access_token
        except requests.exceptions.RequestException as e:
            print(f"Warning: Failed to get OAuth token: {e}. Proceeding without authentication.")
            return None

    def _get_headers(self) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/fhir+json",
            "Accept": "application/fhir+json",
        }
        token = self._get_access_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def send(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        POST a FHIR resource to the server.
        """
        resource_type = resource["resourceType"]
        url = f"{self.base_url}/{resource_type}"
        try:
            resp = requests.post(url, json=resource, headers=self._get_headers())
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            detail = ""
            if getattr(e, "response", None) is not None and getattr(e.response, "text", None):
                detail = f" - {e.response.text}"
            raise Exception(f"Failed to send to FHIR server: {e}{detail}")

    def get(self, reference: str) -> Dict[str, Any]:
        """
        Resolve a FHIR reference (e.g. 'Patient/123').
        """
        if not reference or "/" not in reference:
            raise ValueError("reference must be in form ResourceType/id")
        resource_type, resource_id = reference.split("/", 1)
        url = f"{self.base_url}/{resource_type}/{resource_id}"
        try:
            resp = requests.get(url, headers=self._get_headers())
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            if getattr(e, "response", None) is not None:
                if e.response.status_code == 404:
                    raise Exception(f"Resource not found: {reference}")
                if e.response.status_code == 403:
                    raise Exception(f"Forbidden: {reference} (mediator client lacks read permission)")
                if getattr(e.response, "text", None):
                    raise Exception(f"Failed to get {reference}: {e.response.text}")
            raise Exception(f"Failed to get {reference}: {e}")

    def search(self, resource_type: str, params: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """
        Search for FHIR resources. Returns the first match or None if no results.
        """
        url = f"{self.base_url}/{resource_type}"
        try:
            resp = requests.get(url, params=params, headers=self._get_headers())
            resp.raise_for_status()
            bundle = resp.json()
            entries = bundle.get("entry", [])
            if entries:
                return entries[0].get("resource")
            return None
        except requests.exceptions.RequestException as e:
            detail = ""
            if getattr(e, "response", None) is not None and getattr(e.response, "text", None):
                detail = f" - {e.response.text}"
            raise Exception(f"Failed to search {resource_type}: {e}{detail}")

    def update_resource(self, resource_type: str, resource_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update a FHIR resource via PUT.
        """
        url = f"{self.base_url}/{resource_type}/{resource_id}"
        try:
            resp = requests.put(url, json=body, headers=self._get_headers())
            resp.raise_for_status()
            return resp.json() if resp.content else body
        except requests.exceptions.RequestException as e:
            detail = ""
            if getattr(e, "response", None) is not None and getattr(e.response, "text", None):
                detail = f" - {e.response.text}"
            raise Exception(f"Failed to update {resource_type}/{resource_id}: {e}{detail}")

