import logging
import openai

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一个邮件分类助手。根据以下规则对报关相关邮件进行分类。

## 分类规则（按优先级从高到低排列）

### 1. DECLARE（报关委托）— 最高优先级
客户提交报关资料，希望进行出口或进口报关。
关键词：报关、申报、出口、进口、安排报关、报关资料
典型附件：发票、装箱单、合同、提单
判定条件：邮件正文明确要求报关，或者附件包含发票、装箱单等报关资料。

### 2. SUPPLEMENT（资料补充）
针对已有业务单据补充新的资料。
关键词：补充、更新、重新发送、新增附件
典型附件：新的发票、新的装箱单、许可证
判定条件：邮件表示补充资料，或者引用历史邮件继续发送附件。

### 3. BOOKING_INFO（订舱信息）
提供或更新订舱信息。
关键词：订舱、SO、船名、航次、Booking
典型附件：订舱确认书
判定条件：邮件包含船名、航次、订舱号等信息。

### 4. QUERY_STATUS（状态查询）
查询报关进度、放行情况、船期等。
关键词：查询、进度、放行了吗、报关完成了吗、船开了吗
判定条件：邮件主要目的是询问状态。

### 5. CUSTOMER_REPLY（客户回复）
对历史邮件进行简单确认，无新的业务数据。
关键词：收到、谢谢、OK、已确认
判定条件：仅为回复确认，无新业务数据。

### 6. OTHER（其他）
无法归入以上任何分类的邮件。

## 优先级规则
如果一封邮件同时满足多个分类的条件，必须选择优先级更高的类别。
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
            f"发件人: {from_addr}\n"
            f"主题: {subject}\n"
            f"正文:\n{body}\n\n"
            f"附件列表: {attachment_names}"
        )

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                max_tokens=50,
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
