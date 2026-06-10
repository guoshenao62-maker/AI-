import unittest
from unittest.mock import MagicMock, patch
import sys
sys.path.insert(0, "E:\\工作\\AI报关系统")
from email_monitor.monitor import Monitor


class TestMonitor(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.config.POLL_INTERVAL = 0.01
        self.client = MagicMock()
        self.handler = MagicMock()

    def test_ensure_connected_connects_when_disconnected(self):
        monitor = Monitor(self.config, self.client, [self.handler])
        self.client.is_connected.return_value = False
        monitor._ensure_connected()
        self.client.connect.assert_called_once()

    def test_ensure_connected_skips_when_connected(self):
        monitor = Monitor(self.config, self.client, [self.handler])
        self.client.is_connected.return_value = True
        monitor._ensure_connected()
        self.client.connect.assert_not_called()

    @patch("time.sleep")
    def test_process_cycle_searches_and_handles_unseen(self, mock_sleep):
        self.client.search_unseen.return_value = ["1", "2"]

        email1 = {"subject": "Email 1", "attachments": []}
        email2 = {"subject": "Email 2", "attachments": [{"filename": "f.pdf", "data": b"x"}]}
        self.client.fetch_email.side_effect = [email1, email2]

        monitor = Monitor(self.config, self.client, [self.handler])
        monitor._process_cycle()

        self.client.search_unseen.assert_called_once()
        self.assertEqual(self.client.fetch_email.call_count, 2)
        self.assertEqual(self.client.mark_seen.call_count, 2)
        self.handler.handle.assert_any_call(email1)
        self.handler.handle.assert_any_call(email2)

    @patch("time.sleep")
    def test_process_cycle_skips_when_no_unseen(self, mock_sleep):
        self.client.search_unseen.return_value = []

        monitor = Monitor(self.config, self.client, [self.handler])
        monitor._process_cycle()

        self.client.fetch_email.assert_not_called()

    @patch("time.sleep")
    def test_process_cycle_reconnects_on_search_error(self, mock_sleep):
        self.client.search_unseen.side_effect = OSError("connection lost")
        self.client.is_connected.return_value = False

        monitor = Monitor(self.config, self.client, [self.handler])
        monitor._process_cycle()

        self.client.connect.assert_called_once()


if __name__ == "__main__":
    unittest.main()
