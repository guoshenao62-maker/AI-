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
