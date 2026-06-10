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
        try:
            email_ids = self._client.search_unseen()
        except Exception:
            self._ensure_connected()
            return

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
