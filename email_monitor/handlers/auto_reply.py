"""自动回复处理器 — 对 DECLARE 等分类邮件自动回复（模板 + AI 混合模式）。"""

import os
import json
import time
import logging
import email.utils
import threading

logger = logging.getLogger(__name__)

# ---- 回复模板 ----
# 基础模板（无标准单信息时使用）
DECLARE_TEMPLATE_BASIC = "您好，已收到您的报关委托邮件。我们正在处理中，如有问题会及时与您联系。"

# AI 增强模板（从标准单提取到信息后使用）
DECLARE_TEMPLATE_ENHANCED = "您好，已收到您的报关委托，经初步整理如下："

# AI 生成回复的 System Prompt
REPLY_SYSTEM_PROMPT = """你是一名报关客服人员。

请根据邮件内容和已提取的标准单信息，拟一封简洁专业的回复邮件。

要求：
1. 确认已收到报关委托
2. 如果有标准单关键信息，简要列出让客户确认
3. 语气专业、友好
4. 不超过 200 字
5. 不要包含任何敏感承诺"""


class ReplyTracker:
    """已回复记录追踪器，防重复回复。

    记录格式: { "sender_hash": last_reply_timestamp }
    通过发件人邮箱的 hash 去重，时间戳用于间隔控制。
    """

    def __init__(self, log_file, min_interval=300):
        self._log_file = log_file
        self._min_interval = min_interval
        self._records = {}
        self._lock = threading.Lock()
        self._load()

    def should_reply(self, from_addr: str) -> bool:
        """判断是否应回复该发件人。

        规则：
        1. 该发件人从未回过 → True
        2. 距离上次回复超过 min_interval → True
        3. 距离上次回复不足 min_interval → False
        """
        key = self._hash(from_addr)
        now = time.time()
        with self._lock:
            last = self._records.get(key, 0)
            if now - last >= self._min_interval:
                return True
            return False

    def mark_replied(self, from_addr: str):
        """记录该发件人已被回复。"""
        key = self._hash(from_addr)
        now = time.time()
        with self._lock:
            self._records[key] = now
        self._save()

    @staticmethod
    def _hash(addr: str) -> str:
        import hashlib
        return hashlib.md5(addr.strip().lower().encode()).hexdigest()

    def _load(self):
        if os.path.exists(self._log_file):
            try:
                with open(self._log_file, "r", encoding="utf-8") as f:
                    self._records = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning("回复记录文件损坏，将重新创建: %s", e)
                self._records = {}

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self._log_file), exist_ok=True)
            with open(self._log_file, "w", encoding="utf-8") as f:
                json.dump(self._records, f, ensure_ascii=False)
        except IOError as e:
            logger.warning("保存回复记录失败: %s", e)


class AutoReplyHandler:
    """自动回复处理器。

    对指定分类的邮件：
    1. 检查是否应回复（去重 + 间隔控制）
    2. 用混合模式生成回复内容（模板 + AI 增强）
    3. 通过 SMTP 发送
    """

    def __init__(self, config, smtp_client, declaration_extractor=None):
        self._config = config
        self._smtp = smtp_client
        self._declaration_extractor = declaration_extractor
        self._reply_tracker = ReplyTracker(
            config.AUTO_REPLY_LOG_FILE,
            config.AUTO_REPLY_MIN_INTERVAL,
        )

    def handle(self, email_dict):
        if not self._config.AUTO_REPLY_ENABLED:
            return

        category = email_dict.get("_category", "")
        if category not in self._config.AUTO_REPLY_CATEGORIES:
            return

        from_addr = email_dict.get("from_addr", "")
        if not from_addr:
            return

        # 去重检查
        if not self._reply_tracker.should_reply(from_addr):
            logger.info("跳过自动回复（间隔未到）: %s", from_addr)
            return

        # 生成回复内容（混合模式）
        reply_body = self._build_reply(email_dict)

        # 确保 SMTP 连接
        self._ensure_smtp_connected()

        # 发送回复
        success = self._smtp.send_reply(email_dict, reply_body)
        if success:
            self._reply_tracker.mark_replied(from_addr)
            email_dict["_auto_replied"] = True
        else:
            logger.warning("自动回复发送失败，稍后重试: %s", from_addr)

    def _build_reply(self, email_dict: dict) -> str:
        """混合模式生成回复内容。"""
        category = email_dict.get("_category", "")

        # 检查是否有标准单提取结果（由 DeclarationHandler 写入）
        declaration_result = email_dict.get("_declaration_result")
        if declaration_result and isinstance(declaration_result, dict):
            return self._build_enhanced_reply(email_dict, declaration_result)

        # 否则使用基础模板
        return DECLARE_TEMPLATE_BASIC

    def _build_enhanced_reply(self, email_dict, declaration: dict) -> str:
        """AI 增强模式：已提取到标准单信息，让 AI 整合关键数据做专业化回复。"""
        if self._declaration_extractor is None:
            return self._build_enhanced_template(declaration)

        subject = email_dict.get("subject", "")
        body = email_dict.get("body", "")

        # 提取关键信息摘要
        summary_parts = []
        goods = declaration.get("goods", [])
        if goods:
            for g in goods[:3]:
                name = g.get("商品名称") or "—"
                hs = g.get("HS编码") or "—"
                qty = g.get("数量") or "—"
                unit = g.get("单位") or ""
                summary_parts.append(f"{name} (HS:{hs}) × {qty}{unit}")

        fields = {
            "原产国": declaration.get("原产国"),
            "目的国": declaration.get("目的国"),
            "目的港": declaration.get("目的港"),
            "币种": declaration.get("币种"),
            "总金额": declaration.get("总金额"),
        }
        for k, v in fields.items():
            if v:
                summary_parts.append(f"{k}: {v}")

        summary = ", ".join(summary_parts) if summary_parts else "待确认"

        # 让 AI 生成回复
        try:
            import openai
            client = openai.OpenAI(
                api_key=self._config.DEEPSEEK_API_KEY,
                base_url=self._config.DEEPSEEK_BASE_URL,
            )

            user_prompt = (
                f"客户邮件主题：{subject}\n"
                f"客户邮件正文：{body[:500]}\n\n"
                f"系统提取的标准单关键信息：{summary}\n\n"
                f"请写一封回复邮件。"
            )

            response = client.chat.completions.create(
                model=self._config.DEEPSEEK_MODEL,
                messages=[
                    {"role": "system", "content": REPLY_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
            ai_reply = response.choices[0].message.content.strip()
            if ai_reply:
                logger.info("AI 生成回复: %s...", ai_reply[:50])
                return ai_reply
        except Exception as e:
            logger.warning("AI 生成回复失败，回退到模板: %s", e)

        # 回退到模板增强
        return self._build_enhanced_template(declaration)

    def _build_enhanced_template(self, declaration: dict) -> str:
        """用模板 + 标准单关键信息拼接回复。"""
        lines = [DECLARE_TEMPLATE_ENHANCED, ""]

        goods = declaration.get("goods", [])
        if goods:
            lines.append("【货物信息】")
            for g in goods[:5]:
                name = g.get("商品名称")
                hs = g.get("HS编码")
                qty = g.get("数量")
                unit = g.get("单位", "")
                if name:
                    line = f"  · {name}"
                    if hs:
                        line += f"（HS:{hs}）"
                    if qty is not None:
                        line += f" × {qty}{unit}"
                    lines.append(line)

        # 其他关键字段
        extra_fields = [
            ("原产国", "原产国"),
            ("目的国", "目的国"),
            ("目的港", "目的港"),
            ("币种", "币种"),
            ("总金额", "总金额"),
        ]
        extra = []
        for key, label in extra_fields:
            v = declaration.get(key)
            if v:
                extra.append(f"{label}: {v}")
        if extra:
            lines.append("")
            lines.extend(extra)

        lines.append("")
        lines.append("以上为系统初步整理，如有不符请及时告知。我们将尽快安排申报。")

        return "\n".join(lines)

    def _ensure_smtp_connected(self):
        if not self._smtp.is_connected():
            try:
                self._smtp.connect()
            except Exception as e:
                logger.error("SMTP 连接失败: %s", e)
