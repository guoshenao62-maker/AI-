import logging
import sys
from pathlib import Path

import email_monitor.config as config
from email_monitor.imap_client import ImapClient
from email_monitor.monitor import Monitor
from email_monitor.handlers.attachment import AttachmentHandler
from email_monitor.handlers.classify import ClassifyHandler
from email_monitor.classifier import EmailClassifier

current_dir = Path(__file__).parent
sys.path.append(str(current_dir.parent))


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if not config.DEEPSEEK_API_KEY:
        logging.error("未设置 DEEPSEEK_API_KEY，请在 config.py 中填写")
        sys.exit(1)

    client = ImapClient(config)
    classifier = EmailClassifier(
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        model=config.DEEPSEEK_MODEL,
    )

    handlers = [
        AttachmentHandler(config),
        ClassifyHandler(config, classifier),
    ]

    monitor = Monitor(config, client, handlers)
    monitor.start()


if __name__ == "__main__":
    main()
