import unittest
from unittest.mock import MagicMock, patch
import sys
sys.path.insert(0, "E:\\工作\\AI报关系统")
from email_monitor.imap_client import ImapClient


class TestImapClientConnect(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.config.IMAP_SERVER = "imap.qq.com"
        self.config.IMAP_PORT = 993
        self.config.EMAIL = "test@qq.com"
        self.config.PASSWORD = "secret"

    @patch("imaplib.IMAP4_SSL")
    def test_connect_creates_ssl_connection_and_logs_in(self, mock_imap):
        client = ImapClient(self.config)
        client.connect()
        mock_imap.assert_called_once_with("imap.qq.com", 993)
        mock_imap.return_value.login.assert_called_once_with("test@qq.com", "secret")

    @patch("imaplib.IMAP4_SSL")
    def test_connect_sets_connected_flag(self, mock_imap):
        client = ImapClient(self.config)
        client.connect()
        self.assertTrue(client.is_connected())

    @patch("imaplib.IMAP4_SSL")
    def test_connect_raises_on_failure(self, mock_imap):
        mock_imap.side_effect = OSError("connection refused")
        client = ImapClient(self.config)
        with self.assertRaises(OSError):
            client.connect()
        self.assertFalse(client.is_connected())


class TestImapClientSearchUnseen(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.client = ImapClient(self.config)
        self.mock_conn = MagicMock()
        self.client._conn = self.mock_conn

    def test_search_unseen_returns_list_of_ids(self):
        self.mock_conn.search.return_value = ("OK", [b"1 2 3"])
        ids = self.client.search_unseen()
        self.assertEqual(ids, ["1", "2", "3"])

    def test_search_unseen_returns_empty_list_when_no_unseen(self):
        self.mock_conn.search.return_value = ("OK", [b""])
        ids = self.client.search_unseen()
        self.assertEqual(ids, [])


class TestImapClientMarkSeen(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.client = ImapClient(self.config)
        self.mock_conn = MagicMock()
        self.client._conn = self.mock_conn

    def test_mark_seen_stores_seen_flag(self):
        self.mock_conn.store.return_value = ("OK", [b""])
        self.client.mark_seen("123")
        self.mock_conn.store.assert_called_once_with("123", "+FLAGS", "\\Seen")


class TestImapClientDisconnect(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.client = ImapClient(self.config)
        self.mock_conn = MagicMock()
        self.client._conn = self.mock_conn

    def test_disconnect_logs_out_and_closes(self):
        self.client.disconnect()
        self.mock_conn.logout.assert_called_once()

    def test_disconnect_handles_no_connection(self):
        client = ImapClient(self.config)
        client.disconnect()


if __name__ == "__main__":
    unittest.main()
