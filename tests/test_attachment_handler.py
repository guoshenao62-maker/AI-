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

    def test_handle_skips_email_without_raw_bytes(self):
        email_dict = {"subject": "No Content", "raw_bytes": None}
        self.handler.handle(email_dict)

    @patch("os.makedirs")
    @patch("builtins.open", new_callable=mock_open)
    def test_handle_saves_eml_file(self, mock_f, mock_makedirs):
        email_dict = {
            "subject": "Test Report",
            "from_addr": "sender@test.com",
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "raw_bytes": b"raw email content",
            "attachments": [],
        }
        self.handler.handle(email_dict)
        mock_makedirs.assert_called_once()
        # open called once for eml
        mock_f.assert_called_once()
        mock_f.return_value.write.assert_called_once_with(b"raw email content")

    @patch("os.makedirs")
    @patch("builtins.open", new_callable=mock_open)
    def test_handle_saves_attachment_alongside_eml(self, mock_f, mock_makedirs):
        email_dict = {
            "subject": "With Attach",
            "from_addr": "sender@test.com",
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "raw_bytes": b"raw email",
            "attachments": [
                {"filename": "data.xlsx", "data": b"excel content"}
            ],
        }
        self.handler.handle(email_dict)
        # open called twice: eml + attachment
        self.assertEqual(mock_f.call_count, 2)
        # first call is eml, second is attachment
        eml_path = mock_f.call_args_list[0][0][0]
        att_path = mock_f.call_args_list[1][0][0]
        self.assertTrue(eml_path.endswith(".eml"))
        self.assertTrue(att_path.endswith("data.xlsx"))

    @patch("os.makedirs")
    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open)
    def test_handle_deduplicates_eml(self, mock_f, mock_exists, mock_makedirs):
        call_count = [0]

        def only_first_eml_exists(path):
            call_count[0] += 1
            return call_count[0] == 1 and path.endswith(".eml")

        mock_exists.side_effect = only_first_eml_exists
        email_dict = {
            "subject": "Report",
            "from_addr": "sender@test.com",
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "raw_bytes": b"raw email",
            "attachments": [],
        }
        self.handler.handle(email_dict)
        eml_path = mock_f.call_args[0][0]
        self.assertIn("Report_sender@test.com_1.eml", eml_path)


if __name__ == "__main__":
    unittest.main()
