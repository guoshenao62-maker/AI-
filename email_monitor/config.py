import os

IMAP_SERVER = "imap.qq.com"
IMAP_PORT = 993
EMAIL = "2821494378@qq.com"
PASSWORD = "dinccrqonydddccg"
DOWNLOAD_DIR = "./attachments"
POLL_INTERVAL = 60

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

# 分类目录名映射
CATEGORY_DIR_MAP = {
    "DECLARE": "DECLARE（报关委托）",
    "SUPPLEMENT": "SUPPLEMENT（资料补充）",
    "QUERY_STATUS": "QUERY_STATUS（状态查询）",
    "BOOKING_INFO": "BOOKING_INFO（订舱信息）",
    "CUSTOMER_REPLY": "CUSTOMER_REPLY（客户回复）",
    "OTHER": "OTHER（其他）",
}
