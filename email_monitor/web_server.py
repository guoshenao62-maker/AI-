"""AI 报关系统 Web 管理面板 — Flask 服务器 + 后台邮件监控。

启动: python run_web.py
访问: http://localhost:5000
"""

import os
import sys
import json
import time
import queue
import logging
import threading
from pathlib import Path
from datetime import datetime

# 确保项目根目录在 sys.path 中
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from flask import Flask, jsonify, request, send_from_directory

import email_monitor.config as config
from email_monitor.imap_client import ImapClient
from email_monitor.smtp_client import SmtpClient
from email_monitor.monitor import Monitor
from email_monitor.handlers.attachment import AttachmentHandler
from email_monitor.handlers.classify import ClassifyHandler
from email_monitor.handlers.declaration import DeclarationHandler
from email_monitor.handlers.auto_reply import AutoReplyHandler
from email_monitor.classifier import EmailClassifier
from email_monitor.declaration_extractor import DeclarationExtractor
from email_monitor.attachment_reader import extract_text_from_attachments

logger = logging.getLogger(__name__)

app = Flask(__name__)

# ==================== 共享状态 ====================

class EventLog:
    """线程安全的邮件事件日志，用于前端实时展示。"""

    def __init__(self, max_events=500):
        self._lock = threading.Lock()
        self._events = []          # [{type, time, data}, ...]
        self._emails = {}          # {email_id: email_info}
        self._declarations = []    # [{time, filepath, filename, preview}, ...]
        self._auto_replies = []    # [{time, to_addr, subject}, ...]
        self._max_events = max_events
        self._last_event_id = 0  # 用于 SSE / 通知查询

    def add_email(self, email_id, email_info):
        with self._lock:
            self._emails[email_id] = email_info
            event = {
                "id": self._last_event_id + 1,
                "type": "email",
                "time": datetime.now().strftime("%H:%M:%S"),
                "data": {
                    "subject": email_info.get("subject", ""),
                    "from_addr": email_info.get("from_addr", ""),
                    "category": email_info.get("_category", ""),
                    "has_attachments": len(email_info.get("attachments", [])) > 0,
                },
            }
            self._events.append(event)
            self._last_event_id = event["id"]
            if len(self._events) > self._max_events:
                self._events = self._events[-self._max_events:]

    def add_declaration(self, filepath, preview=""):
        with self._lock:
            filename = os.path.basename(filepath)
            event = {
                "id": self._last_event_id + 1,
                "type": "declaration",
                "time": datetime.now().strftime("%H:%M:%S"),
                "data": {
                    "filepath": filepath,
                    "filename": filename,
                    "preview": preview[:200],
                },
            }
            self._events.append(event)
            self._declarations.append(event)
            self._last_event_id = event["id"]
            if len(self._declarations) > 100:
                self._declarations = self._declarations[-100:]
            if len(self._events) > self._max_events:
                self._events = self._events[-self._max_events:]

    def add_status(self, status):
        with self._lock:
            event = {
                "id": self._last_event_id + 1,
                "type": "status",
                "time": datetime.now().strftime("%H:%M:%S"),
                "data": status,
            }
            self._events.append(event)
            self._last_event_id = event["id"]
            if len(self._events) > self._max_events:
                self._events = self._events[-self._max_events:]

    def get_events_since(self, since_id=0):
        with self._lock:
            return [e for e in self._events if e["id"] > since_id]

    def get_recent_emails(self, limit=50):
        with self._lock:
            items = list(self._emails.values())
            items.reverse()
            return items[:limit]

    def get_declarations(self, limit=50):
        with self._lock:
            items = list(self._declarations)
            items.reverse()
            return items[:limit]

    def add_auto_reply(self, to_addr, subject):
        with self._lock:
            event = {
                "id": self._last_event_id + 1,
                "type": "auto_reply",
                "time": datetime.now().strftime("%H:%M:%S"),
                "data": {"to_addr": to_addr, "subject": subject},
            }
            self._events.append(event)
            self._auto_replies.append(event)
            self._last_event_id = event["id"]
            if len(self._auto_replies) > 100:
                self._auto_replies = self._auto_replies[-100:]
            if len(self._events) > self._max_events:
                self._events = self._events[-self._max_events:]

    def get_stats(self):
        with self._lock:
            categories = {}
            for email in self._emails.values():
                cat = email.get("_category", "UNKNOWN")
                categories[cat] = categories.get(cat, 0) + 1
            return {
                "total_emails": len(self._emails),
                "total_declarations": len(self._declarations),
                "categories": categories,
            }


# 全局事件日志
event_log = EventLog()

# 监控状态
monitor_state = {
    "running": False,
    "monitor_thread": None,
    "monitor_instance": None,
    "imap_client": None,
    "status": "已停止",
}


# ==================== 监控包装器 ====================

class NotifyingHandler:
    """包装 handler，在 handle 后通知 event_log。"""

    def __init__(self, handler, handler_name=""):
        self._handler = handler
        self._name = handler_name

    def handle(self, email_dict):
        self._handler.handle(email_dict)
        category = email_dict.get("_category", "")
        logger.info("📧 邮件已处理: %s [%s]", email_dict.get("subject", ""), category)
        event_log.add_email(email_dict.get("subject", ""), email_dict)


class NotifyingDeclarationHandler:
    """包装 DeclarationHandler，在生成标准单后通知 event_log。"""
    # 注意：DeclarationHandler 直接将文件保存。我们拦截 save 动作。

    def __init__(self, handler):
        self._handler = handler
        self._original_save = handler._save_declaration

        def notifying_save(email_dict, text):
            self._original_save(email_dict, text)
            filename = self._handler._make_filename(email_dict)
            filepath = os.path.join(
                self._handler._config.DECLARATION_OUTPUT_DIR, filename
            )
            # 找实际保存的文件路径
            preview = text[:300]
            event_log.add_declaration(filepath, preview)
            logger.info("📝 标准报关单已生成: %s", filename)

        handler._save_declaration = notifying_save

    def handle(self, email_dict):
        return self._handler.handle(email_dict)


class NotifyingAutoReplyHandler:
    """包装 AutoReplyHandler，在发送回复后通知 event_log。"""

    def __init__(self, handler):
        self._handler = handler

    def handle(self, email_dict):
        original_send_reply = self._handler._smtp.send_reply

        def notifying_send_reply(original_email, reply_body):
            result = original_send_reply(original_email, reply_body)
            if result:
                to_addr = self._handler._smtp._extract_email_addr(
                    original_email.get("from_addr", "")
                )
                event_log.add_auto_reply(
                    to_addr, original_email.get("subject", "")
                )
            return result

        self._handler._smtp.send_reply = notifying_send_reply
        return self._handler.handle(email_dict)


def _run_monitor():
    """在后台线程中运行邮件监控。"""
    global monitor_state

    try:
        event_log.add_status({"status": "connecting", "message": "正在连接邮箱..."})
        monitor_state["status"] = "正在连接..."

        client = ImapClient(config)
        monitor_state["imap_client"] = client

        classifier = EmailClassifier(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL,
            model=config.DEEPSEEK_MODEL,
        )

        declaration_extractor = DeclarationExtractor(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL,
            model=config.DEEPSEEK_MODEL,
        )

        attachment_handler = NotifyingHandler(AttachmentHandler(config), "attachment")
        classify_handler = NotifyingHandler(ClassifyHandler(config, classifier), "classify")
        declaration_handler = DeclarationHandler(config, declaration_extractor)
        notifying_dec_handler = NotifyingDeclarationHandler(declaration_handler)

        smtp_client = SmtpClient(config)
        auto_reply_handler = AutoReplyHandler(config, smtp_client, declaration_extractor)
        notifying_reply_handler = NotifyingAutoReplyHandler(auto_reply_handler)

        handlers = [
            attachment_handler,
            classify_handler,
            notifying_dec_handler,
            notifying_reply_handler,
        ]

        monitor = Monitor(config, client, handlers)
        monitor_state["monitor_instance"] = monitor

        event_log.add_status({"status": "running", "message": "监控已启动"})
        monitor_state["status"] = "运行中"
        monitor_state["running"] = True

        monitor.start()

    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error("监控异常: %s", e)
        event_log.add_status({"status": "error", "message": str(e)})
        monitor_state["status"] = f"错误: {str(e)}"
    finally:
        monitor_state["running"] = False
        monitor_state["status"] = "已停止"
        event_log.add_status({"status": "stopped", "message": "监控已停止"})


# ==================== API 路由 ====================

@app.route("/")
def index():
    """返回管理面板首页。"""
    return send_from_directory(
        os.path.dirname(__file__), "templates/index.html"
    )


@app.route("/api/status")
def api_status():
    return jsonify({
        "running": monitor_state["running"],
        "status": monitor_state["status"],
        "email": config.EMAIL,
        "poll_interval": config.POLL_INTERVAL,
        "auto_reply_enabled": config.AUTO_REPLY_ENABLED,
        "auto_reply_categories": list(config.AUTO_REPLY_CATEGORIES),
        "auto_reply_count": len(event_log._auto_replies),
        "stats": event_log.get_stats(),
    })


@app.route("/api/settings", methods=["POST"])
def api_settings():
    data = request.get_json(silent=True) or {}
    new_interval = data.get("poll_interval")
    if new_interval and isinstance(new_interval, int) and new_interval >= 10:
        config.POLL_INTERVAL = new_interval
        # 如果 monitor 实例存在，更新其配置
        if monitor_state.get("monitor_instance"):
            monitor_state["monitor_instance"]._config.POLL_INTERVAL = new_interval
        event_log.add_status({
            "status": "settings_updated",
            "message": f"轮询间隔已更新为 {new_interval} 秒",
        })
        return jsonify({"ok": True, "poll_interval": new_interval})
    return jsonify({"ok": False, "error": "轮询间隔不能小于 10 秒"}), 400


@app.route("/api/emails")
def api_emails():
    limit = request.args.get("limit", 50, type=int)
    return jsonify(event_log.get_recent_emails(limit))


@app.route("/api/declarations")
def api_declarations():
    limit = request.args.get("limit", 50, type=int)
    return jsonify([d["data"] for d in event_log.get_declarations(limit)])


@app.route("/api/replies")
def api_replies():
    limit = request.args.get("limit", 50, type=int)
    replies = event_log._auto_replies[-limit:]
    return jsonify([r["data"] for r in reversed(replies)])


@app.route("/api/events")
def api_events():
    since = request.args.get("since", 0, type=int)
    return jsonify(event_log.get_events_since(since))


@app.route("/api/monitor/start", methods=["POST"])
def api_start_monitor():
    global monitor_state
    if monitor_state["running"]:
        return jsonify({"ok": False, "error": "监控已在运行"})

    monitor_state["running"] = True
    thread = threading.Thread(target=_run_monitor, daemon=True)
    thread.start()
    monitor_state["monitor_thread"] = thread
    return jsonify({"ok": True, "message": "监控已启动"})


@app.route("/api/monitor/stop", methods=["POST"])
def api_stop_monitor():
    global monitor_state
    if not monitor_state["running"]:
        return jsonify({"ok": False, "error": "监控未在运行"})

    monitor_state["running"] = False
    if monitor_state.get("monitor_instance"):
        try:
            monitor_state["monitor_instance"]._running = False
            if monitor_state.get("imap_client"):
                monitor_state["imap_client"].disconnect()
        except Exception:
            pass

    monitor_state["status"] = "已停止"
    event_log.add_status({"status": "stopped", "message": "监控已手动停止"})
    return jsonify({"ok": True, "message": "监控已停止"})


@app.route("/api/config/email", methods=["POST"])
def api_update_email():
    data = request.get_json(silent=True) or {}
    new_email = data.get("email", "").strip()
    new_password = data.get("password", "").strip()
    if new_email:
        config.EMAIL = new_email
    if new_password:
        config.PASSWORD = new_password
    event_log.add_status({
        "status": "config_updated",
        "message": f"邮箱配置已更新: {new_email}",
    })
    return jsonify({"ok": True})


# ==================== 启动 ====================

def create_app():
    """创建 Flask 应用（供 run_web.py 调用）。"""
    # 确保模板目录存在
    template_dir = os.path.join(os.path.dirname(__file__), "templates")
    os.makedirs(template_dir, exist_ok=True)
    return app


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    print()
    print("=" * 50)
    print("  AI 报关系统 Web 管理面板")
    print("  打开浏览器访问: http://localhost:5000")
    print("=" * 50)
    print()

    app.run(host="0.0.0.0", port=5000, debug=False)
