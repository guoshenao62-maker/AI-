import imaplib
import logging

logger = logging.getLogger(__name__)


class ImapClient:
    def __init__(self, config):
        self._config = config
        self._conn = None

    def connect(self):
        self._conn = imaplib.IMAP4_SSL(self._config.IMAP_SERVER, self._config.IMAP_PORT)
        self._conn.login(self._config.EMAIL, self._config.PASSWORD)
        self._conn.select("INBOX")
        logger.info("IMAP 连接成功: %s", self._config.IMAP_SERVER)

    def disconnect(self):
        if self._conn is not None:
            try:
                self._conn.logout()
            except Exception:
                pass
            self._conn = None

    def is_connected(self):
        return self._conn is not None

    def search_unseen(self):
        status, data = self._conn.search(None, "UNSEEN")
        if status != "OK":
            return []
        raw_ids = data[0].decode().strip()
        if not raw_ids:
            return []
        return raw_ids.split()

    def mark_seen(self, email_id):
        self._conn.store(email_id, "+FLAGS", "\\Seen")
