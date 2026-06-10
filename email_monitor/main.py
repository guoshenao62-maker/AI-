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
