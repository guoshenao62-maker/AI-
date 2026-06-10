import unittest
from unittest.mock import MagicMock, patch, mock_open
import sys
sys.path.insert(0, "E:\\工作\\AI报关系统")
from email_monitor.handlers.attachment import AttachmentHandler


class TestAttachmentHandler(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.config.DOWNLOAD_DIR = "/tmp/test_attachments"
        self.handler = AttachmentHandler(self.config)

    def test_handle_skips_email_without_attachments(self):
        email_dict = {"subject": "No Attach", "attachments": []}
        self.handler.handle(email_dict)

    @patch("os.makedirs")
    @patch("builtins.open", new_callable=mock_open)
    def test_handle_saves_attachment_to_date_dir(self, mock_f, mock_makedirs):
        email_dict = {
            "subject": "Report",
            "from_addr": "sender@test.com",
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "body": "",
            "attachments": [
                {"filename": "report.pdf", "data": b"pdf content"}
            ],
        }
        self.handler.handle(email_dict)
        mock_makedirs.assert_called_once()
        # open is called twice: first for info.txt, then for attachment
        self.assertEqual(mock_f.call_count, 2)
        # verify attachment content written
        mock_f.return_value.write.assert_called_with(b"pdf content")

    @patch("os.makedirs")
    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open)
    def test_handle_deduplicates_filenames(self, mock_f, mock_exists, mock_makedirs):
        mock_exists.side_effect = lambda p: p.endswith("report.pdf")
        email_dict = {
            "subject": "Report",
            "from_addr": "sender@test.com",
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "body": "",
            "attachments": [
                {"filename": "report.pdf", "data": b"pdf content"}
            ],
        }
        self.handler.handle(email_dict)
        # last open call is for the attachment
        saved_path = mock_f.call_args[0][0]
        self.assertIn("report_1.pdf", saved_path)


if __name__ == "__main__":
    unittest.main()
