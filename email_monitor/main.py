import logging
import email_monitor.config as config
from email_monitor.imap_client import ImapClient
from email_monitor.monitor import Monitor
from email_monitor.handlers.attachment import AttachmentHandler
import sys
from pathlib import Path

# 获取当前文件的目录
current_dir = Path(__file__).parent
# 将项目根目录加入 Python 路径
sys.path.append(str(current_dir.parent))

# 之后可以统一用包的方式导入
from email_monitor.handlers import attachment
from email_monitor.config import *
from email_monitor.imap_client import *
from email_monitor.monitor import *

if __name__ == "__main__":
    print("程序启动成功！")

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
