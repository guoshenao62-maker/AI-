import unittest
from unittest.mock import MagicMock, patch
import sys
sys.path.insert(0, "E:\\工作\\AI报关系统")


class TestIntegration(unittest.TestCase):
    @patch("imaplib.IMAP4_SSL")
    @patch("time.sleep")
    def test_full_cycle_connect_search_download(self, mock_sleep, mock_imap):
        """Simulate one full poll cycle with all components wired together."""
        import email_monitor.config as config
        from email_monitor.imap_client import ImapClient
        from email_monitor.monitor import Monitor
        from email_monitor.handlers.attachment import AttachmentHandler

        # Setup mock IMAP
        mock_conn = mock_imap.return_value
        mock_conn.search.return_value = ("OK", [b"1"])
        mock_conn.fetch.return_value = (
            "OK",
            [(b"1", self._make_simple_email())],
        )
        mock_conn.store.return_value = ("OK", [b""])

        # Create real components
        client = ImapClient(config)
        handler = AttachmentHandler(config)
        monitor = Monitor(config, client, [handler])

        # Run one cycle then stop
        monitor._ensure_connected()
        monitor._process_cycle()

        # Verify the chain
        mock_conn.search.assert_called()
        mock_conn.fetch.assert_called()
        mock_conn.store.assert_called()

        monitor._client.disconnect()

    @staticmethod
    def _make_simple_email():
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        from email.mime.base import MIMEBase

        msg = MIMEMultipart()
        msg["Subject"] = "Integration Test"
        msg["From"] = "test@test.com"
        msg["Date"] = "Tue, 10 Jun 2026 14:00:00 +0800"
        msg.attach(MIMEText("body"))

        attach = MIMEBase("application", "octet-stream")
        attach.set_payload(b"attachment data")
        attach.add_header("Content-Disposition", "attachment", filename="test.txt")
        msg.attach(attach)

        return msg.as_bytes()


if __name__ == "__main__":
    unittest.main()
