"""附件文本提取器 — 从 PDF / OFD / 图片等附件中提取文本内容。"""

import logging
import os
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

logger = logging.getLogger(__name__)

# 可读取文本的附件后缀
TEXT_EXTENSIONS = {".txt", ".csv", ".json", ".xml", ".html", ".htm", ".eml", ".log"}
# PDF 后缀
PDF_EXTENSIONS = {".pdf"}
# OFD 后缀
OFD_EXTENSIONS = {".ofd"}
# 图片后缀（需要 OCR）
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif"}

# easyocr 模型存储目录（放在项目目录下，避免沙箱限制）
_EASYOCR_MODEL_DIR = None

# easyocr reader 单例（懒加载，避免反复初始化）
_easyocr_reader = None


def _get_easyocr_reader():
    """懒加载 easyocr Reader，使用项目本地模型目录。"""
    global _easyocr_reader, _EASYOCR_MODEL_DIR
    if _easyocr_reader is not None:
        return _easyocr_reader

    # 模型目录放在项目同级目录
    _EASYOCR_MODEL_DIR = r"E:\工作\关务\AI报关系统\.easyocr_models"
    os.makedirs(_EASYOCR_MODEL_DIR, exist_ok=True)

    try:
        import easyocr
        logger.info("正在初始化 easyocr (模型目录: %s)...", _EASYOCR_MODEL_DIR)
        _easyocr_reader = easyocr.Reader(
            ["ch_sim", "en"],
            gpu=False,
            model_storage_directory=_EASYOCR_MODEL_DIR,
            download_enabled=True,
            verbose=False,
        )
        logger.info("easyocr 初始化完成")
        return _easyocr_reader
    except Exception as e:
        logger.error("easyocr 初始化失败: %s", e)
        return None


def extract_text_from_attachments(email_dict: dict) -> str:
    """从邮件的 attachments 列表中提取所有可读文本。

    Args:
        email_dict: ImapClient.fetch_email 返回的邮件字典

    Returns:
        拼接后的附件文本内容，格式为 "=== 附件: xxx.pdf ===\\n文本内容\\n"
    """
    attachments = email_dict.get("attachments", [])
    if not attachments:
        return ""

    parts = []
    for att in attachments:
        filename = att.get("filename", "unnamed")
        data = att.get("data")
        if not data:
            continue

        ext = Path(filename).suffix.lower()
        try:
            content = _extract_one(ext, data, filename)
        except Exception as e:
            logger.warning("提取附件文本失败 %s: %s", filename, e)
            continue

        if content and content.strip():
            parts.append(f"=== 附件: {filename} ===\n{content.strip()}")

    return "\n\n".join(parts)


def _extract_one(ext: str, data: bytes, filename: str) -> str:
    if ext in TEXT_EXTENSIONS:
        return _read_text(data)

    if ext in PDF_EXTENSIONS:
        return _read_pdf(data)

    if ext in OFD_EXTENSIONS:
        return _read_ofd(data)

    if ext in IMAGE_EXTENSIONS:
        return _read_image(data, filename)

    # 其他类型暂不支持文本提取
    logger.debug("附件类型 %s 暂不支持文本提取: %s", ext, filename)
    return f"[{ext.upper()} 附件，无法自动提取文本内容: {filename}]"


def _read_text(data: bytes) -> str:
    for enc in ("utf-8", "gbk", "gb2312", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def _read_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        logger.warning("pypdf 未安装，跳过 PDF 文本提取")
        return "[PDF 附件，pypdf 库未安装，无法提取文本]"

    import io
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n".join(pages)


def _read_ofd(data: bytes) -> str:
    """解析 OFD 电子发票/文档，提取文本内容。

    OFD 是 ZIP 压缩格式，内部为 XML 结构，文本内容在
    Doc_*/Pages/Page_*/Content.xml 中。
    """
    import io
    texts = []

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for name in zf.namelist():
                if "Content.xml" in name and "Res" not in name:
                    try:
                        xml_content = zf.read(name).decode("utf-8")
                        tree = ET.fromstring(xml_content)
                        for text_obj in tree.iter():
                            tag = text_obj.tag.split("}")[-1] if "}" in text_obj.tag else text_obj.tag
                            if tag == "TextObject":
                                value = text_obj.get("Value") or text_obj.get("value") or ""
                                if value.strip():
                                    texts.append(value.strip())
                            elif tag == "TextCode":
                                text = text_obj.text or ""
                                if not text.strip():
                                    text = text_obj.get("Text", "")
                                if text.strip():
                                    texts.append(text.strip())
                    except Exception as e:
                        logger.debug("解析 OFD 文件 %s 失败: %s", name, e)
    except zipfile.BadZipFile:
        logger.warning("OFD 文件损坏，无法解析")
        return "[OFD 文件损坏，无法解析]"

    if not texts:
        return "[OFD 附件，未找到可提取的文本]"

    return "\n".join(texts)


def _read_image(data: bytes, filename: str) -> str:
    """使用 easyocr 对图片附件进行 OCR 识别。"""
    reader = _get_easyocr_reader()
    if reader is None:
        return "[图片附件，easyocr 不可用: {filename}]"

    import io
    from PIL import Image

    try:
        img = Image.open(io.BytesIO(data))
        # 如果图片过大，等比缩放以加速识别
        max_dim = 2000
        if max(img.size) > max_dim:
            ratio = max_dim / max(img.size)
            new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
            img = img.resize(new_size, Image.LANCZOS)
            logger.debug("图片缩放: %s -> %s", img.size, new_size)

        # 保存为临时 PNG（easyocr 对 PNG 处理更好）
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            img.save(tmp, format="PNG")
            tmp_path = tmp.name

        try:
            results = reader.readtext(tmp_path, detail=0)
        finally:
            os.unlink(tmp_path)

        if not results:
            return "[图片附件，未识别到文字: {filename}]"

        logger.info("OCR 识别到 %d 段文字: %s", len(results), filename)
        return "\n".join(results)

    except ImportError:
        logger.warning("Pillow 未安装，无法处理图片: %s", filename)
        return "[图片附件，Pillow 未安装: {filename}]"
    except Exception as e:
        logger.error("OCR 识别失败 %s: %s", filename, e)
        return f"[图片附件 OCR 失败: {filename}]"
