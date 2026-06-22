"""DeclarationHandler — 对 DECLARE（报关委托）类邮件，调用 AI 生成标准报关单。"""

import os
import re
import logging
from datetime import datetime
from email.utils import parsedate_to_datetime

from email_monitor.attachment_reader import extract_text_from_attachments

logger = logging.getLogger(__name__)

# 标准单格式模板（对齐参考文件格式）
TEMPLATE = """========================
标准报关单
========================

【基础信息】

报关单号：{报关单号}
申报日期：{申报日期}
贸易方式：{贸易方式}
运输方式：{运输方式}

【收发货人】

发货人：{发货人}
收货人：{收货人}

【单证信息】

发票号：{发票号}
箱单号：{箱单号}
提单号：{提单号}

【国家信息】

原产国：{原产国}
目的国：{目的国}

【商品信息】
{商品信息}

【重量信息】

毛重：{毛重}
净重：{净重}

【港口信息】

起运港：{起运港}
目的港：{目的港}

【金额信息】

币种：{币种}
总金额：{总金额}"""

GOODS_TEMPLATE = """序号：{序号}
商品名称：{商品名称}
HS编码：{HS编码}
品牌：{品牌}
型号：{型号}
数量：{数量}
单位：{单位}
单价：{单价}
总价：{总价}
---"""


class DeclarationHandler:
    """处理 DECLARE 类邮件，提取报关信息并生成标准单。"""

    def __init__(self, config, extractor):
        self._config = config
        self._extractor = extractor

    def handle(self, email_dict):
        # 只处理 DECLARE 类邮件
        category = email_dict.get("_category", "")
        if category != "DECLARE":
            return

        logger.info("检测到 DECLARE 邮件，开始提取报关单信息: %s",
                    email_dict.get("subject", ""))

        # 提取附件文本（PDF/OFD/图片 OCR）
        attachment_text = ""
        try:
            attachment_text = extract_text_from_attachments(email_dict)
        except Exception as e:
            logger.warning("附件文本提取异常: %s", e)

        if attachment_text:
            logger.info("附件文本长度: %d 字符", len(attachment_text))

        # 调用 AI 提取
        result = self._extractor.extract(email_dict, attachment_text)
        if result is None:
            logger.warning("报关单信息提取失败，AI 未返回有效结果")
            return

        # 存储提取结果，供下游 handler（如 AutoReplyHandler）使用
        email_dict["_declaration_result"] = result

        # 生成标准单文本
        declaration_text = self._format_declaration(result)

        # 保存到标准单区
        self._save_declaration(email_dict, declaration_text)

    def _format_declaration(self, data: dict) -> str:
        """将 AI 返回的 JSON 格式化为标准单文本。"""
        goods_list = data.get("goods", [])
        if not isinstance(goods_list, list):
            goods_list = []

        goods_texts = []
        for g in goods_list:
            if not isinstance(g, dict):
                continue
            goods_texts.append(GOODS_TEMPLATE.format(
                序号=self._fmt(g.get("序号")),
                商品名称=self._fmt(g.get("商品名称")),
                HS编码=self._fmt(g.get("HS编码")),
                品牌=self._fmt(g.get("品牌")),
                型号=self._fmt(g.get("型号")),
                数量=self._fmt(g.get("数量")),
                单位=self._fmt(g.get("单位")),
                单价=self._fmt(g.get("单价")),
                总价=self._fmt(g.get("总价")),
            ))

        if not goods_texts:
            goods_texts = ["（无商品信息）"]

        goods_block = "\n\n".join(goods_texts)

        return TEMPLATE.format(
            报关单号=self._fmt(data.get("报关单号")),
            申报日期=self._fmt(data.get("申报日期")),
            贸易方式=self._fmt(data.get("贸易方式")),
            运输方式=self._fmt(data.get("运输方式")),
            发货人=self._fmt(data.get("发货人")),
            收货人=self._fmt(data.get("收货人")),
            发票号=self._fmt(data.get("发票号")),
            箱单号=self._fmt(data.get("箱单号")),
            提单号=self._fmt(data.get("提单号")),
            原产国=self._fmt(data.get("原产国")),
            目的国=self._fmt(data.get("目的国")),
            商品信息=goods_block,
            毛重=self._fmt(data.get("毛重")),
            净重=self._fmt(data.get("净重")),
            起运港=self._fmt(data.get("起运港")),
            目的港=self._fmt(data.get("目的港")),
            币种=self._fmt(data.get("币种")),
            总金额=self._fmt(data.get("总金额")),
        )

    def _save_declaration(self, email_dict, text):
        """保存标准单到 标准单区。"""
        output_dir = self._config.DECLARATION_OUTPUT_DIR
        os.makedirs(output_dir, exist_ok=True)

        filename = self._make_filename(email_dict)
        filepath = os.path.join(output_dir, filename)
        filepath = self._deduplicate(filepath)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(text)

        logger.info("标准报关单已保存: %s", filepath)

    def _make_filename(self, email_dict):
        """生成文件名：收件时间 + 发件人.txt"""
        date_str = self._extract_date(email_dict)
        from_addr = email_dict.get("from_addr", "unknown")
        from_addr = re.sub(r'[\\/:*?"<>|]', '_', from_addr)
        return f"{date_str}_{from_addr}.txt"

    @staticmethod
    def _extract_date(email_dict):
        date_str = email_dict.get("date", "")
        try:
            dt = parsedate_to_datetime(date_str)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return "unknown_date"

    @staticmethod
    def _deduplicate(filepath):
        if not os.path.exists(filepath):
            return filepath
        base, ext = os.path.splitext(filepath)
        counter = 1
        while True:
            new_path = f"{base}_{counter}{ext}"
            if not os.path.exists(new_path):
                return new_path
            counter += 1

    @staticmethod
    def _fmt(value):
        """格式化字段值：None → 留空。"""
        if value is None:
            return ""
        return str(value).strip()
