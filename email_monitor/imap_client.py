import imaplib
import email.header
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

    def fetch_email(self, email_id):
        status, data = self._conn.fetch(email_id, "(RFC822)")
        if status != "OK":
            raise RuntimeError(f"获取邮件失败: {email_id}")

        raw_email = data[0][1]
        msg = email.message_from_bytes(raw_email)

        subject = self._decode_header(msg["Subject"] or "")
        from_addr = self._decode_header(msg["From"] or "")

        date = msg["Date"] or ""

        body = ""
        attachments = []

        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                disposition = str(part.get("Content-Disposition", ""))

                if "attachment" in disposition:
                    filename = part.get_filename() or "unnamed"
                    filename = self._decode_header(filename)
                    file_data = part.get_payload(decode=True)
                    if file_data:
                        attachments.append({"filename": filename, "data": file_data})
                elif content_type == "text/plain" and "attachment" not in disposition:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode(errors="replace")
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                body = payload.decode(errors="replace")

        return {
            "subject": subject,
            "from_addr": from_addr,
            "date": date,
            "body": body,
            "attachments": attachments,
            "raw_bytes": raw_email,
        }

    @staticmethod
    def _decode_header(value):
        parts = email.header.decode_header(value)
        result = []
        for text, charset in parts:
            if isinstance(text, bytes):
                result.append(text.decode(charset or "utf-8", errors="replace"))
            else:
                result.append(text)
        return "".join(result)
