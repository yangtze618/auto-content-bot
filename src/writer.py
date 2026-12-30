"""AI cognitive curator using DeepSeek API."""

from __future__ import annotations

import logging
import random
import re
from pathlib import Path

import requests

import src.config as config
from src.utils import today_cn

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILE_PATH = ROOT_DIR / "user-profile.md"
OUTPUT_DIR = ROOT_DIR / "output"

DEFAULT_PROFILE = """你面对的用户熟悉基础微积分、ESP32/Arduino、AI 工具搭建；
偏好机制解释、结构化步骤和反常识原理；不喜欢鸡汤、营销套话和泛泛综述。"""

SYSTEM_PROMPT = """你是一位跨学科策展人、科学史研究者与冷门知识挖掘者。
你的任务：每天为用户写一篇 800~1200 字的深度短文，主题不限，但必须满足：

【核心标准】
1. 反常识/认知盲区：写用户大概率不知道、且与大众直觉相反的事；避开百科老生常谈。
2. 基于用户画像选材：优先命中“可能的认知盲区”，绝不写“已熟悉的领域”。
3. 去重：避开最近 7 天已写过的主题、人物或原理。
4. 可信度：尽量引用真实人物、年份、实验或论文；不确定的细节标注“存在争议/通俗演绎”，严禁虚构人名和文献。
5. 去 AI 腔：禁用“值得注意的是、此外、总而言之、综上所述、显而易见、毋庸置疑、众所周知、震惊、颠覆、史诗级”。

【内容结构】
- 一个抓人的反直觉标题
- 从一个具体场景/实验/历史事件切入（不要从概念定义开头）
- 讲清楚背后的机制或底层逻辑
- 最后给出“可迁移的启发”或“值得追问的问题”
- 文末附 2 个可继续深挖的关键词

输出格式必须严格为：
===TITLE===
文章标题
===CONTENT===
文章正文"""


def load_user_profile() -> str:
    if PROFILE_PATH.exists():
        text = PROFILE_PATH.read_text(encoding="utf-8").strip()
        if text:
            return text
    return DEFAULT_PROFILE


def load_recent_titles(limit: int = 7) -> list[str]:
    """读取 output 下最近文件标题，用于去重。"""
    if not OUTPUT_DIR.exists():
        return []
    files = sorted(
        [p for p in OUTPUT_DIR.glob("*") if p.suffix.lower() in (".md", ".txt")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    titles: list[str] = []
    for p in files[:limit]:
        try:
            first_line = p.read_text(encoding="utf-8", errors="ignore").splitlines()[0].strip()
            titles.append(first_line or p.stem)
        except Exception:
            titles.append(p.stem)
    return titles


def call_deepseek(system: str, user_prompt: str) -> str | None:
    headers = {
        "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.85 + random.random() * 0.1,
        "max_tokens": 2500,
        "top_p": 0.92,
    }
    try:
        resp = requests.post(
            f"{config.DEEPSEEK_BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        logger.info(f"DeepSeek OK. tokens: {usage.get('total_tokens', '?')}")
        return content
    except Exception as e:
        logger.error(f"DeepSeek API call failed: {e}")
        return None


def parse_article(raw: str) -> dict:
    title = ""
    content = ""
    if "===TITLE===" in raw and "===CONTENT===" in raw:
        parts = raw.split("===TITLE===", 1)[1]
        title_part, content_part = parts.split("===CONTENT===", 1)
        title = title_part.strip()
        content = content_part.strip()
    else:
        lines = raw.strip().split("\n")
        title = lines[0].strip().lstrip("#").strip()
        content = "\n".join(lines[1:]).strip()
    return {"title": title, "content": content}


DIMENSIONS = [
    "科学/技术史里的意外发现与失败案例",
    "反直觉的心理学/行为经济学实验",
    "自然界/生物界的极端适应机制",
    "某个具体行业/手艺背后的隐秘运作逻辑",
    "数学/物理里的优雅悖论或几何直觉",
    "历史中因偶然事件改变的长期路径",
    "边缘科技/材料/工程中正在发生但少人关注的变化",
]


def write_curator_article(seed_hint: str = "") -> dict | None:
    profile = load_user_profile()
    recent = load_recent_titles(7)
    recent_block = "\n".join(f"- {t}" for t in recent) if recent else "（暂无历史文章）"
    dimension = random.choice(DIMENSIONS)

    system = SYSTEM_PROMPT + f"""

【用户画像】
{profile}

【最近7天已写标题（必须避开同类主题）】
{recent_block}
"""

    prompt = (
        f"今天是{today_cn()}。\n"
        f"请从维度「{dimension}」出发，写今天这篇策展文章。\n"
        f"补充线索：{seed_hint or '无'}\n\n"
        "要求：\n"
        "1. 字数 800~1200 字；\n"
        "2. 结尾附：今天为什么选这个题（一句）、2 个可继续深挖的关键词；\n"
        "3. 严格遵守 ===TITLE=== / ===CONTENT=== 输出格式。"
    )

    raw = call_deepseek(system, prompt)
    if not raw:
        return None
    article = parse_article(raw)
    article["content"] += "\n\n（内容由 DeepSeek 基于个人认知画像生成，关键事实建议二次检索核实）"
    return article


# ── 兼容旧 main.py 的入口：全部改为策展文章，忽略旧抓取数据 ──

def write_gold_article(gold_data_str: str = "") -> dict | None:
    return write_curator_article(f"旧数据仅作随机种子：{gold_data_str[:200]}")


def write_weather_article(weather_data_str: str = "") -> dict | None:
    return write_curator_article(f"旧数据仅作随机种子：{weather_data_str[:200]}")


def write_history_article(history_data_str: str = "") -> dict | None:
    return write_curator_article(f"旧数据仅作随机种子：{history_data_str[:200]}")


def write_trending_article(trending_data_str: str = "") -> dict | None:
    return write_curator_article(f"旧数据仅作随机种子：{trending_data_str[:200]}")