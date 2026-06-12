import os
import shutil
import logging

logger = logging.getLogger(__name__)


class ClassifyHandler:
    def __init__(self, config, classifier):
        self._config = config
        self._classifier = classifier

    def handle(self, email_dict):
        saved_path = email_dict.get("_saved_path")
        if not saved_path:
            logger.warning("邮件缺少 _saved_path，跳过分类")
            return

        if not os.path.exists(saved_path):
            logger.warning("文件不存在，跳过分类: %s", saved_path)
            return

        category = self._classifier.classify(email_dict)
        if category is None:
            logger.warning("分类失败，文件保留在原处: %s", saved_path)
            return

        # 存储分类结果，供下游 handler（如 DeclarationHandler）使用
        email_dict["_category"] = category

        dir_name = self._config.CATEGORY_DIR_MAP.get(category, "OTHER（其他）")
        target_dir = os.path.join(self._config.CLASSIFY_TARGET_DIR, dir_name)
        os.makedirs(target_dir, exist_ok=True)

        filename = os.path.basename(saved_path)
        target_path = os.path.join(target_dir, filename)
        target_path = self._deduplicate(target_path)

        shutil.move(saved_path, target_path)
        logger.info("已移动到: %s", target_path)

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
