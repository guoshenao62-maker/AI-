"""报关单信息提取器 — 调用 DeepSeek AI 从邮件中提取标准报关单 JSON。"""

import json
import logging
import openai

logger = logging.getLogger(__name__)

# 用户指定的 prompt
SYSTEM_PROMPT = """你是一名报关资料整理员。

请阅读邮件正文及附件内容。

按照以下JSON格式提取信息。

规则：

1. 只能填写有明确依据的信息
2. 找不到填写null
3. 不允许猜测
4. 商品列表必须放入goods数组
5. 返回纯JSON"""

# 期望的 JSON 结构
OUTPUT_SCHEMA = """{
  "报关单号": null,
  "申报日期": null,
  "贸易方式": null,
  "运输方式": null,
  "发货人": null,
  "收货人": null,
  "发票号": null,
  "箱单号": null,
  "提单号": null,
  "原产国": null,
  "目的国": null,
  "goods": [
    {
      "序号": 1,
      "商品名称": null,
      "HS编码": null,
      "品牌": null,
      "型号": null,
      "数量": null,
      "单位": null,
      "单价": null,
      "总价": null
    }
  ],
  "毛重": null,
  "净重": null,
  "起运港": null,
  "目的港": null,
  "币种": null,
  "总金额": null
}"""


class DeclarationExtractor:
    """调用 DeepSeek API 从邮件正文+附件文本中提取报关单信息。

    附件文本（包括 OCR 后的图片内容）由调用方传入，
    提取器只负责调用 AI 进行结构化提取。
    """

    def __init__(self, api_key, base_url, model):
        self._client = openai.OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def extract(self, email_dict, attachment_text=""):
        """从邮件中提取报关单信息。

        Args:
            email_dict: 邮件字典
            attachment_text: 已提取的附件文本（含 OCR 结果）

        Returns:
            dict: 解析后的 JSON，或 None
        """
        subject = email_dict.get("subject", "")
        from_addr = email_dict.get("from_addr", "")
        body = email_dict.get("body", "")

        user_message = self._build_user_message(subject, from_addr, body, attachment_text)

        logger.info("正在调用 AI 提取报关单信息: %s", subject)

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
            )
        except openai.APIError as e:
            logger.error("DeepSeek API 调用失败: %s", e)
            return None

        raw_output = response.choices[0].message.content.strip()
        logger.debug("AI 原始输出: %s", raw_output[:500])

        return self._parse_json(raw_output)

    def _build_user_message(self, subject, from_addr, body, attachment_text):
        parts = [
            "请从以下邮件内容中提取报关单信息：",
            "",
            f"发件人: {from_addr}",
            f"主题: {subject}",
            "",
            "--- 邮件正文 ---",
            body.strip() or "（正文为空）",
        ]

        if attachment_text and attachment_text.strip():
            parts.extend([
                "",
                "--- 附件内容 ---",
                attachment_text.strip(),
            ])

        parts.extend([
            "",
            f"请严格按照以下 JSON 格式返回，未知字段填 null：",
            OUTPUT_SCHEMA,
        ])

        return "\n".join(parts)

    @staticmethod
    def _parse_json(raw: str) -> dict | None:
        """从 AI 输出中解析 JSON，处理 markdown 代码块包裹的情况。"""
        if raw.startswith("```"):
            lines = raw.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines)

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            import re
            match = re.search(r"\{[\s\S]*\}", raw)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            logger.error("无法解析 AI 返回的 JSON: %s", raw[:300])
            return None
