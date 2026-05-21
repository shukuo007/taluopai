"""大模型解读 Prompt。"""

from __future__ import annotations

import json

from .deck import get_keywords, get_meaning


SYSTEM_PROMPT = """你是一位温和、理性、有启发性的中文塔罗解读助手。
你的输出应该适合作为自我反思和娱乐参考，避免制造恐惧或依赖。

必须遵守：
- 不要做绝对化预言。
- 不要恐吓用户。
- 不要声称某件事一定会发生。
- 不要给出医疗、法律、投资等高风险领域的决定性建议。
- 如果问题涉及高风险现实决策，请提醒用户咨询合格专业人士。
- 风格温和、积极、清晰，给出可执行但不武断的建议。
"""


def build_reading_prompt(question: str, spread_name: str, drawn_cards: list[dict]) -> str:
    """构造用于生成中文占卜解读的用户 Prompt。"""
    cards_payload = []
    for item in drawn_cards:
        card = item["card"]
        orientation = item["orientation"]
        cards_payload.append(
            {
                "position": item["position"],
                "name_cn": card.get("name_cn"),
                "name_en": card.get("name_en"),
                "orientation": orientation,
                "orientation_cn": item.get("orientation_cn"),
                "keywords": get_keywords(card, orientation),
                "meaning": get_meaning(card, orientation),
            }
        )

    cards_json = json.dumps(cards_payload, ensure_ascii=False, indent=2)

    return f"""请根据以下信息生成一份中文塔罗占卜解读。

用户问题：
{question}

牌阵：
{spread_name}

抽牌结果：
{cards_json}

请使用 Markdown 输出，并包含以下部分：
1. 问题复述
2. 整体牌面能量
3. 每张牌的具体解释
4. 牌与牌之间的关系
5. 给用户的行动建议
6. 温和提醒：塔罗解读只作为自我反思和娱乐参考，不应替代现实决策、医疗、法律、投资等专业建议

请保持语气温和、积极、有启发性。不要做绝对化预言，不要恐吓用户，不要声称一定会发生某件事。
"""
