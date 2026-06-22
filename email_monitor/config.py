import os
import json

IMAP_SERVER = "imap.qq.com"
IMAP_PORT = 993
EMAIL = "2821494378@qq.com"
PASSWORD = "dinccrqonydddccg"
DOWNLOAD_DIR = "./attachments"
POLL_INTERVAL = 60

# ---- SMTP 发信配置 ----
SMTP_SERVER = "smtp.qq.com"
SMTP_PORT = 465
SMTP_PASSWORD = "ogkfhybvjrusdebb"  # SMTP 授权码

# ---- 邮件分类配置 ----
CLASSIFY_TARGET_DIR = os.environ.get(
    "CLASSIFY_TARGET_DIR",
    r"E:\工作\关务\分类区",
)
DEEPSEEK_API_KEY = os.environ.get(
    "DEEPSEEK_API_KEY",
    "sk-284320c25398495f97dd923989208ed2",
)
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-reasoner"

# ---- 报关单生成配置 ----
DECLARATION_OUTPUT_DIR = os.environ.get(
    "DECLARATION_OUTPUT_DIR",
    r"E:\工作\关务\标准单区",
)

# ---- 自动回复配置 ----
AUTO_REPLY_ENABLED = True
# 哪些分类触发自动回复
AUTO_REPLY_CATEGORIES = {"DECLARE"}
# 同一发件人最小回复间隔（秒），防止频繁回复
AUTO_REPLY_MIN_INTERVAL = 300
# 已回复记录存储文件
AUTO_REPLY_LOG_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "auto_reply_log.json",
)
# 回复署名
AUTO_REPLY_SIGNATURE = "AI报关系统 · 自动回复"

# 分类目录名映射
CATEGORY_DIR_MAP = {
    "DECLARE": "DECLARE（报关委托）",
    "SUPPLEMENT": "SUPPLEMENT（资料补充）",
    "QUERY_STATUS": "QUERY_STATUS（状态查询）",
    "BOOKING_INFO": "BOOKING_INFO（订舱信息）",
    "CUSTOMER_REPLY": "CUSTOMER_REPLY（客户回复）",
    "OTHER": "OTHER（其他）",
}
