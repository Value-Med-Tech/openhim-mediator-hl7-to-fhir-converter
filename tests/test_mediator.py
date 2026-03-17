import unittest
from unittest.mock import MagicMock, patch

from mediator import OpenHIMMediator


class TestOpenHIMMediator(unittest.TestCase):
    @patch("mediator.requests.post")
    def test_register_mediator_success_starts_heartbeat(self, mock_post):
        mock_post.return_value.status_code = 201
        mock_post.return_value.raise_for_status.return_value = None

        mediator = OpenHIMMediator()
        mediator._start_heartbeat = MagicMock()

        mediator.register_mediator()

        mock_post.assert_called_once()
        mediator._start_heartbeat.assert_called_once()

    @patch("mediator.requests.post")
    def test_register_mediator_failure_prints_error(self, mock_post):
        # Simulate HTTP error via raise_for_status
        mock_post.return_value.raise_for_status.side_effect = Exception("boom")
        mock_post.return_value.status_code = 500

        mediator = OpenHIMMediator()

        # Should not raise; errors are caught and printed
        mediator.register_mediator()
        mock_post.assert_called_once()

    def test_response_success_and_failed_status(self):
        mediator = OpenHIMMediator()

        # Successful
        dummy_request = type(
            "Req",
            (),
            {
                "method": "POST",
                "headers": {"X-Test": "1"},
                "get_data": lambda self, as_text=False: "body",
            },
        )()
        out = mediator.response(dummy_request, {"ok": True}, 200)
        self.assertEqual(out["status"], "Successful")
        self.assertEqual(out["response"]["status"], 200)

        # Failed
        out_failed = mediator.response(dummy_request, {"error": "x"}, 400)
        self.assertEqual(out_failed["status"], "Failed")
        self.assertEqual(out_failed["response"]["status"], 400)

    @patch("mediator.requests.post")
    def test_send_metrics_swallows_errors(self, mock_post):
        mock_post.side_effect = Exception("network")
        mediator = OpenHIMMediator()
        # Should not raise
        mediator.send_metrics({"metric": "value"})
        mock_post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
