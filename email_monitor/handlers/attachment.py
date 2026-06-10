import os
import re
import logging
from email.utils import parsedate_to_datetime

logger = logging.getLogger(__name__)


class AttachmentHandler:
    def __init__(self, config):
        self._config = config

    def handle(self, email_dict):
        raw_bytes = email_dict.get("raw_bytes")
        if not raw_bytes:
            return

        date_str = self._extract_date(email_dict)
        save_dir = os.path.join(self._config.DOWNLOAD_DIR, date_str)
        os.makedirs(save_dir, exist_ok=True)

        # 保存完整 eml 文件
        eml_name = self._make_eml_name(email_dict)
        eml_path = os.path.join(save_dir, eml_name)
        eml_path = self._deduplicate(eml_path)
        with open(eml_path, "wb") as f:
            f.write(raw_bytes)
        logger.info("已保存: %s", eml_path)

        # 同时提取附件
        for att in email_dict.get("attachments", []):
            filename = att["filename"] or "unnamed"
            filepath = os.path.join(save_dir, filename)
            filepath = self._deduplicate(filepath)
            with open(filepath, "wb") as f:
                f.write(att["data"])
            logger.info("已下载附件: %s", filepath)

    @staticmethod
    def _make_eml_name(email_dict):
        subject = email_dict.get("subject", "no_subject")
        subject = re.sub(r'[\\/:*?"<>|]', '_', subject)
        from_addr = email_dict.get("from_addr", "unknown")
        from_addr = re.sub(r'[\\/:*?"<>|]', '_', from_addr)
        return f"{subject}_{from_addr}.eml"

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
