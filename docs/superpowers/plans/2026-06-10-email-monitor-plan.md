# Email Monitor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python IMAP email monitor that polls QQ mailbox every 60s and downloads attachments for new emails.

**Architecture:** Modular package with ImapClient wrapping stdlib imaplib, a polling Monitor, and a pluggable Handler chain. Currently only AttachmentHandler is implemented; future handlers (classifier, webhook) drop in without touching core code.

**Tech Stack:** Python 3.14, stdlib only (imaplib, email, ssl, unittest.mock)

---

### Task 1: Project Scaffolding

**Files:**
- Create: `E:\工作\AI报关系统\email_monitor\__init__.py`
- Create: `E:\工作\AI报关系统\email_monitor\handlers\__init__.py`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p "E:\工作\AI报关系统\email_monitor\handlers"
```

- [ ] **Step 2: Create email_monitor/__init__.py**

```python
# email_monitor - IMAP email monitoring tool
```

- [ ] **Step 3: Create handlers/__init__.py**

```python
# handlers - pluggable email handlers
```

- [ ] **Step 4: Init git repo**

```bash
cd "E:\工作\AI报关系统" && git init
```

- [ ] **Step 5: Create .gitignore**

```
__pycache__/
*.pyc
attachments/
```

- [ ] **Step 6: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/ .gitignore && git commit -m "feat: project scaffolding for email monitor"
```

---

### Task 2: Config Module

**Files:**
- Create: `E:\工作\AI报关系统\email_monitor\config.py`

- [ ] **Step 1: Write test_config.py**

```python
# tests/test_config.py
import unittest
import sys
sys.path.insert(0, "E:\\工作\\AI报关系统")

class TestConfig(unittest.TestCase):
    def test_config_has_required_fields(self):
        from email_monitor import config
        self.assertTrue(hasattr(config, 'IMAP_SERVER'))
        self.assertTrue(hasattr(config, 'IMAP_PORT'))
        self.assertTrue(hasattr(config, 'EMAIL'))
        self.assertTrue(hasattr(config, 'PASSWORD'))
        self.assertTrue(hasattr(config, 'DOWNLOAD_DIR'))
        self.assertTrue(hasattr(config, 'POLL_INTERVAL'))

    def test_imap_port_is_integer(self):
        from email_monitor import config
        self.assertIsInstance(config.IMAP_PORT, int)
        self.assertEqual(config.IMAP_PORT, 993)

    def test_poll_interval_is_60(self):
        from email_monitor import config
        self.assertEqual(config.POLL_INTERVAL, 60)

if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd "E:\工作\AI报关系统" && python tests/test_config.py
```
Expected: ImportError (no config module yet)

- [ ] **Step 3: Implement config.py**

```python
IMAP_SERVER = "imap.qq.com"
IMAP_PORT = 993
EMAIL = "your_email@qq.com"
PASSWORD = "your_auth_code"
DOWNLOAD_DIR = "./attachments"
POLL_INTERVAL = 60
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd "E:\工作\AI报关系统" && python tests/test_config.py
```
Expected: 3 tests pass

- [ ] **Step 5: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/config.py tests/test_config.py && git commit -m "feat: add config module"
```

---

### Task 3: ImapClient — Connection & Search

**Files:**
- Create: `E:\工作\AI报关系统\email_monitor\imap_client.py`
- Create: `E:\工作\AI报关系统\tests\test_imap_client.py`

- [ ] **Step 1: Write failing test for ImapClient.connect**

```python
# tests/test_imap_client.py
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd "E:\工作\AI报关系统" && python tests/test_imap_client.py
```
Expected: ImportError (no imap_client module yet)

- [ ] **Step 3: Implement ImapClient connect, disconnect, search_unseen, mark_seen**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd "E:\工作\AI报关系统" && python tests/test_imap_client.py -v
```
Expected: all tests pass

- [ ] **Step 5: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/imap_client.py tests/test_imap_client.py && git commit -m "feat: add ImapClient with connect/search_unseen/mark_seen"
```

---

### Task 4: ImapClient — fetch_email with attachment parsing

**Files:**
- Modify: `E:\工作\AI报关系统\email_monitor\imap_client.py`
- Modify: `E:\工作\AI报关系统\tests\test_imap_client.py`

- [ ] **Step 1: Add failing test for fetch_email to test_imap_client.py**

```python
import email
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase


class TestImapClientFetchEmail(unittest.TestCase):
    def setUp(self):
        self.config = MagicMock()
        self.client = ImapClient(self.config)
        self.mock_conn = MagicMock()
        self.client._conn = self.mock_conn

    def _build_raw_email(self, msg):
        return [(b"1", msg.as_bytes())]

    def test_fetch_email_parses_subject_and_from(self):
        msg = MIMEText("body text")
        msg["Subject"] = "Test Subject"
        msg["From"] = "sender@example.com"
        msg["Date"] = "Tue, 10 Jun 2026 14:00:00 +0800"
        self.mock_conn.fetch.return_value = ("OK", self._build_raw_email(msg))

        result = self.client.fetch_email("1")
        self.assertEqual(result["subject"], "Test Subject")
        self.assertEqual(result["from_addr"], "sender@example.com")
        self.assertEqual(result["body"].strip(), "body text")

    def test_fetch_email_extracts_attachments(self):
        msg = MIMEMultipart()
        msg["Subject"] = "With Attachment"
        msg["From"] = "sender@example.com"
        msg["Date"] = "Tue, 10 Jun 2026 14:00:00 +0800"
        msg.attach(MIMEText("email body"))

        attach = MIMEBase("application", "octet-stream")
        attach.set_payload(b"file content here")
        attach.add_header("Content-Disposition", "attachment", filename="report.pdf")
        msg.attach(attach)

        self.mock_conn.fetch.return_value = ("OK", self._build_raw_email(msg))

        result = self.client.fetch_email("1")
        self.assertEqual(len(result["attachments"]), 1)
        self.assertEqual(result["attachments"][0]["filename"], "report.pdf")
        self.assertEqual(result["attachments"][0]["data"], b"file content here")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd "E:\工作\AI报关系统" && python tests/test_imap_client.py
```
Expected: AttributeError (fetch_email not defined)

- [ ] **Step 3: Add fetch_email to ImapClient**

```python
    def fetch_email(self, email_id):
        status, data = self._conn.fetch(email_id, "(RFC822)")
        if status != "OK":
            raise RuntimeError(f"获取邮件失败: {email_id}")

        raw_email = data[0][1]
        msg = email.message_from_bytes(raw_email)

        subject = email.header.decode_header(msg["Subject"] or "")
        subject = self._decode_header(subject)

        from_addr = email.header.decode_header(msg["From"] or "")
        from_addr = self._decode_header(from_addr)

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
```

- [ ] **Step 4: Add the import at top of imap_client.py**

```python
import email.header
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd "E:\工作\AI报关系统" && python tests/test_imap_client.py -v
```
Expected: all tests pass (including previous ones)

- [ ] **Step 6: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/imap_client.py tests/test_imap_client.py && git commit -m "feat: add fetch_email with attachment parsing"
```

---

### Task 5: AttachmentHandler

**Files:**
- Create: `E:\工作\AI报关系统\email_monitor\handlers\attachment.py`
- Create: `E:\工作\AI报关系统\tests\test_attachment_handler.py`

- [ ] **Step 1: Write failing test for AttachmentHandler**

```python
# tests/test_attachment_handler.py
import unittest
from unittest.mock import MagicMock, patch, mock_open
import sys
import os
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
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "attachments": [
                {"filename": "report.pdf", "data": b"pdf content"}
            ],
        }
        self.handler.handle(email_dict)
        mock_makedirs.assert_called_once()
        mock_f.assert_called_once()
        # Verify file was written with correct content
        mock_f.return_value.write.assert_called_once_with(b"pdf content")

    @patch("os.makedirs")
    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open)
    def test_handle_deduplicates_filenames(self, mock_f, mock_exists, mock_makedirs):
        mock_exists.side_effect = lambda p: p.endswith("report.pdf")
        email_dict = {
            "subject": "Report",
            "date": "Tue, 10 Jun 2026 14:00:00 +0800",
            "attachments": [
                {"filename": "report.pdf", "data": b"pdf content"}
            ],
        }
        self.handler.handle(email_dict)
        saved_path = mock_f.call_args[0][0]
        self.assertIn("report_1.pdf", saved_path)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd "E:\工作\AI报关系统" && python tests/test_attachment_handler.py
```
Expected: ImportError (no attachment module yet)

- [ ] **Step 3: Implement AttachmentHandler**

```python
import os
import logging
from email.utils import parsedate_to_datetime

logger = logging.getLogger(__name__)


class AttachmentHandler:
    def __init__(self, config):
        self._config = config

    def handle(self, email_dict):
        attachments = email_dict.get("attachments", [])
        if not attachments:
            return

        date_str = self._extract_date(email_dict)
        save_dir = os.path.join(self._config.DOWNLOAD_DIR, date_str)
        os.makedirs(save_dir, exist_ok=True)

        for att in attachments:
            filename = att["filename"] or "unnamed"
            filepath = os.path.join(save_dir, filename)
            filepath = self._deduplicate(filepath)
            with open(filepath, "wb") as f:
                f.write(att["data"])
            logger.info("已下载: %s", filepath)

    @staticmethod
    def _extract_date(email_dict):
        date_str = email_dict.get("date", "")
        try:
            dt = parsedate_to_datetime(date_str)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return "unknown_date"

    @staticmethod
    def _deduplicate(filepath):
        if not os.path.exists(filepath):
            return filepath
        base, ext = os.path.splitext(filepath)
        counter = 1
        while True:
            new_path = f"{base}_{counter}{ext}"
            if not os.path.exists(new_path):
                return new_path
            counter += 1
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd "E:\工作\AI报关系统" && python tests/test_attachment_handler.py -v
```
Expected: all tests pass

- [ ] **Step 5: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/handlers/attachment.py tests/test_attachment_handler.py && git commit -m "feat: add AttachmentHandler"
```

---

### Task 6: Monitor — Polling Loop

**Files:**
- Create: `E:\工作\AI报关系统\email_monitor\monitor.py`
- Create: `E:\工作\AI报关系统\tests\test_monitor.py`

- [ ] **Step 1: Write failing test for Monitor**

```python
# tests/test_monitor.py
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd "E:\工作\AI报关系统" && python tests/test_monitor.py
```
Expected: ImportError (no monitor module yet)

- [ ] **Step 3: Implement Monitor**

```python
import time
import logging

logger = logging.getLogger(__name__)


class Monitor:
    def __init__(self, config, imap_client, handlers):
        self._config = config
        self._client = imap_client
        self._handlers = handlers
        self._running = False

    def start(self):
        self._running = True
        logger.info("邮件监控已启动，轮询间隔 %ds", self._config.POLL_INTERVAL)
        try:
            while self._running:
                try:
                    self._ensure_connected()
                    self._process_cycle()
                except Exception as e:
                    logger.error("轮询异常: %s", e)
                time.sleep(self._config.POLL_INTERVAL)
        except KeyboardInterrupt:
            logger.info("收到中断信号，正在退出...")
            self._client.disconnect()

    def _ensure_connected(self):
        if not self._client.is_connected():
            self._client.connect()

    def _process_cycle(self):
        email_ids = self._client.search_unseen()
        if not email_ids:
            return

        logger.info("发现 %d 封新邮件", len(email_ids))
        for eid in email_ids:
            try:
                email = self._client.fetch_email(eid)
                for handler in self._handlers:
                    handler.handle(email)
                self._client.mark_seen(eid)
            except Exception as e:
                logger.error("处理邮件 %s 失败: %s", eid, e)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd "E:\工作\AI报关系统" && python tests/test_monitor.py -v
```
Expected: all tests pass

- [ ] **Step 5: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/monitor.py tests/test_monitor.py && git commit -m "feat: add Monitor polling loop"
```

---

### Task 7: main.py Entry Point & Logging

**Files:**
- Create: `E:\工作\AI报关系统\email_monitor\main.py`

- [ ] **Step 1: Create main.py**

```python
import logging
from email_monitor.config import IMAP_SERVER, IMAP_PORT, EMAIL, PASSWORD, DOWNLOAD_DIR, POLL_INTERVAL
from email_monitor.imap_client import ImapClient
from email_monitor.monitor import Monitor
from email_monitor.handlers.attachment import AttachmentHandler


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    client = ImapClient()
    handler = AttachmentHandler()
    monitor = Monitor(client, [handler])

    try:
        monitor.start()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
```

Wait — ImapClient and Monitor currently take a config object. For the hardcoded-config testing phase, let me have them import config directly so main.py is simpler. Let me adjust.

Actually, let me reconsider: the design spec says ImapClient(config), Monitor(config, client, handlers), AttachmentHandler(config). The tests already use MagicMock configs. For main.py, the simplest approach is to have main.py import config and pass it. But a cleaner approach for the testing phase is to have the classes accept config as an optional parameter and default to the hardcoded config module.

Let me go with the simplest: main.py passes the config module as a module object.

- [ ] **Step 1: Create main.py**

```python
import logging
import email_monitor.config as config
from email_monitor.imap_client import ImapClient
from email_monitor.monitor import Monitor
from email_monitor.handlers.attachment import AttachmentHandler


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    client = ImapClient(config)
    handler = AttachmentHandler(config)
    monitor = Monitor(config, client, [handler])

    monitor.start()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Commit**

```bash
cd "E:\工作\AI报关系统" && git add email_monitor/main.py && git commit -m "feat: add main.py entry point"
```

---

### Task 8: Full Integration Smoke Test

**Files:**
- Create: `E:\工作\AI报关系统\tests\test_integration.py`

- [ ] **Step 1: Create integration test**

```python
# tests/test_integration.py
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
```

- [ ] **Step 2: Run integration test**

```bash
cd "E:\工作\AI报关系统" && python tests/test_integration.py -v
```
Expected: test passes, all components work together

- [ ] **Step 3: Run all tests**

```bash
cd "E:\工作\AI报关系统" && python -m unittest discover tests -v
```
Expected: all tests pass

- [ ] **Step 4: Commit**

```bash
cd "E:\工作\AI报关系统" && git add tests/test_integration.py && git commit -m "test: add integration test"
```

---

### Task 9: Verify with Actual QQ Mailbox (Manual)

- [ ] **Step 1: Edit config.py with real credentials**
  - Replace `your_email@qq.com` with actual QQ email
  - Replace `your_auth_code` with QQ mailbox auth code (obtained from QQ Mail Settings → Account → POP3/IMAP/SMTP)

- [ ] **Step 2: Run the monitor**

```bash
cd "E:\工作\AI报关系统" && python -m email_monitor.main
```

Expected: logs show connection success, waiting for new emails.

- [ ] **Step 3: Send a test email with attachment to the monitored account**
  - Verify the attachment is downloaded to `attachments/YYYY-MM-DD/`

- [ ] **Step 4: Stop with Ctrl+C**
  - Verify graceful shutdown message
