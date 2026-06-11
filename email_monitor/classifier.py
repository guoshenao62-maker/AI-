import logging
import openai

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一个邮件分类助手。根据以下规则对报关相关邮件进行分类。

## 核心原则
- **以正文内容为唯一判断依据**，主题（Subject）中的关键词仅作辅助参考，不能作为分类依据。
- 如果主题包含报关相关词汇，但正文内容与报关业务无关，则必须归入 OTHER。
- 仔细阅读正文，理解邮件的真实意图，再做出判断。

## 分类规则（按优先级从高到低排列）

### 1. DECLARE（报关委托）— 最高优先级
客户提交报关资料，希望进行出口或进口报关。
判定条件：正文中明确表达了委托报关的意图，例如要求"请帮忙报关"、"安排申报"、"这批货需要出口报关"等。或者附件中包含发票、装箱单、合同、提单等报关单证。

### 2. SUPPLEMENT（资料补充）
针对已有业务单据补充新的资料。
判定条件：正文明确表示要补充、更新、重新发送某些资料或文件。例如"补充一下发票"、"重新发一下装箱单"。

### 3. BOOKING_INFO（订舱信息）
提供或更新订舱信息。
判定条件：正文包含船名、航次、订舱号（SO/Booking No.）等具体订舱信息，或附件为订舱确认书。

### 4. QUERY_STATUS（状态查询）
查询报关进度、放行情况、船期等。
判定条件：正文的主要目的是询问状态、进度。例如"报关好了吗"、"什么时候放行"、"船开了没有"。

### 5. CUSTOMER_REPLY（客户回复）
对历史邮件的简单确认，没有新的业务数据。
判定条件：正文很短，仅为"收到谢谢"、"OK"、"已确认"之类的确认回复，不包含任何新的业务信息或附件。

### 6. OTHER（其他）
无法归入以上任何分类的邮件。如果正文内容与报关业务完全无关（如闲聊、广告、测试邮件等），归入此类。

## 优先级规则
如果一封邮件同时满足多个分类的条件，选择优先级更高的类别。
优先级顺序：DECLARE > SUPPLEMENT > BOOKING_INFO > QUERY_STATUS > CUSTOMER_REPLY > OTHER

## 回复格式
只回复类别名称，不要包含任何其他文字。例如：DECLARE"""

VALID_CATEGORIES = {
    "DECLARE", "SUPPLEMENT", "BOOKING_INFO",
    "QUERY_STATUS", "CUSTOMER_REPLY", "OTHER",
}


class EmailClassifier:
    def __init__(self, api_key, base_url, model):
        self._client = openai.OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def classify(self, email_dict):
        subject = email_dict.get("subject", "")
        from_addr = email_dict.get("from_addr", "")
        body = email_dict.get("body", "")
        attachments = email_dict.get("attachments", [])

        attachment_names = ", ".join(
            a.get("filename", "") for a in attachments
        ) if attachments else "（无附件）"

        user_message = (
            f"--- 正文（主要判断依据）---\n"
            f"{body}\n\n"
            f"--- 邮件元信息（辅助参考）---\n"
            f"发件人: {from_addr}\n"
            f"主题: {subject}\n"
            f"附件: {attachment_names}"
        )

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

        category = response.choices[0].message.content.strip().upper()

        if category not in VALID_CATEGORIES:
            logger.warning("DeepSeek 返回了未知类别: %s，归入 OTHER", category)
            return "OTHER"

        logger.info("邮件 [%s] 分类为 %s", subject, category)
        return category
