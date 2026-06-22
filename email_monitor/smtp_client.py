"""SMTP 客户端 — 通过 QQ 邮箱 SMTP 发送回复邮件。"""

import re
import logging
import smtplib
import email.utils
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


class SmtpClient:
    """QQ 邮箱 SMTP 发信客户端。

    使用 SMTP_SSL 连接 smtp.qq.com:465，发送格式化的回复邮件。
    """

    def __init__(self, config):
        self._config = config
        self._conn = None

    def connect(self):
        """建立 SMTP SSL 连接并登录。"""
        self._conn = smtplib.SMTP_SSL(
            self._config.SMTP_SERVER, self._config.SMTP_PORT
        )
        self._conn.login(self._config.EMAIL, self._config.SMTP_PASSWORD)
        logger.info("SMTP 连接成功: %s", self._config.SMTP_SERVER)

    def disconnect(self):
        if self._conn is not None:
            try:
                self._conn.quit()
            except Exception:
                pass
            self._conn = None

    def is_connected(self):
        return self._conn is not None

    def send_reply(self, original_email: dict, reply_body: str) -> bool:
        """对一封邮件发送回复。

        Args:
            original_email: ImapClient.fetch_email 返回的邮件字典
            reply_body: 回复正文（纯文本）

        Returns:
            bool: 发送成功返回 True
        """
        if not self.is_connected():
            logger.warning("SMTP 未连接，无法发送")
            return False

        original_subject = original_email.get("subject", "")
        original_from = original_email.get("from_addr", "")
        original_message_id = self._extract_message_id(original_email)
        original_date = original_email.get("date", "")

        # 提取发件人纯邮箱地址
        to_addr = self._extract_email_addr(original_from)
        if not to_addr:
            logger.warning("无法提取发件人邮箱: %s", original_from)
            return False

        # 构造回复主题：Re: 原标题
        reply_subject = original_subject
        if not reply_subject.lower().startswith("re:"):
            reply_subject = f"Re: {original_subject}"

        # 回复署名
        full_body = f"{reply_body}\n\n--\n{self._config.AUTO_REPLY_SIGNATURE}"

        msg = MIMEText(full_body, "plain", "utf-8")
        msg["From"] = self._config.EMAIL
        msg["To"] = to_addr
        msg["Subject"] = reply_subject

        # 邮件线程头（让回复关联到原始邮件）
        if original_message_id:
            msg["In-Reply-To"] = original_message_id
            msg["References"] = original_message_id

        try:
            self._conn.sendmail(
                self._config.EMAIL,
                [to_addr],
                msg.as_string(),
            )
            logger.info("自动回复已发送 → %s", to_addr)
            return True
        except smtplib.SMTPException as e:
            logger.error("SMTP 发送失败 → %s: %s", to_addr, e)
            return False

    @staticmethod
    def _extract_email_addr(from_addr: str) -> str:
        """从 From 字段提取纯邮箱地址。"""
        match = re.search(r"<([^>]+@[^>]+)>", from_addr)
        if match:
            return match.group(1).strip()
        # 如果没有尖括号，直接返回（可能本身就是纯邮箱）
        if "@" in from_addr:
            return from_addr.strip()
        return ""

    @staticmethod
    def _extract_message_id(email_dict: dict) -> str | None:
        """从原始邮件的 raw_bytes 中提取 Message-ID 头。"""
        raw = email_dict.get("raw_bytes")
        if not raw:
            return None
        # 从原始字节中搜索 Message-ID
        text = raw.decode("utf-8", errors="replace")
        for line in text.split("\n"):
            if line.lower().startswith("message-id:"):
                mid = line.split(":", 1)[1].strip()
                return mid if mid else None
        return None
