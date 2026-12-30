"""主入口：每天生成一篇个人认知盲区策展文章。"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# 兼容 python src/main.py 直接运行
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.publisher import (
    cleanup_old_files,
    save_article,
    save_daily_bundle,
    save_publish_log,
)
from src.utils import today_cn
from src.writer import write_curator_article

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> int:
    logger.info(f"开始生成 {today_cn()} 的策展文章...")

    # 清理 7 天前旧文章，避免仓库膨胀
    cleanup_old_files()

    article = write_curator_article()
    if not article:
        logger.error("生成失败：DeepSeek 未返回有效内容")
        return 1

    title = article.get("title", "未命名")
    content = article.get("content", "")
    logger.info(f"生成成功：{title}")

    md_path = save_article(title, content, category="curator")
    bundle_path = save_daily_bundle([article])
    save_publish_log([
        {
            "date": today_cn(),
            "title": title,
            "md_path": md_path,
            "bundle_path": bundle_path,
            "status": "ok",
        }
    ])

    logger.info("全部完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())