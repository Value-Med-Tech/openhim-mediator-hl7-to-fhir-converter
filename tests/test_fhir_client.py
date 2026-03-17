import unittest
from unittest.mock import patch

from mediators.fhir_client import FHIRClient


class TestFHIRClient(unittest.TestCase):
    @patch("mediators.fhir_client.requests.post")
    def test_send_success(self, mock_post):
        client = FHIRClient("https://example.com/fhir/R4", "client", "secret")
        resource = {"resourceType": "Patient"}
        # First call: token, second call: resource POST
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.side_effect = [
            {"access_token": "abc", "expires_in": 3600},
            {"id": "1"},
        ]

        response = client.send(resource)
        self.assertEqual(response["id"], "1")
        # We expect two POST calls: token endpoint + resource create
        self.assertEqual(mock_post.call_count, 2)

    @patch("mediators.fhir_client.requests.post")
    def test_send_failure_raises(self, mock_post):
        client = FHIRClient("https://example.com/fhir/R4", "client", "secret")
        resource = {"resourceType": "Patient"}
        mock_post.return_value.status_code = 500
        mock_post.return_value.text = "Internal Server Error"
        # Simulate raise_for_status raising an HTTPError
        mock_post.return_value.raise_for_status.side_effect = Exception("500 error")

        with self.assertRaises(Exception):
            client.send(resource)


if __name__ == "__main__":
    unittest.main()
