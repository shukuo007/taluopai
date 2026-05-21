"""牌阵定义与查询。"""

from __future__ import annotations

from copy import deepcopy


SPREADS = {
    "single_card": {
        "key": "single_card",
        "name": "单张牌占卜",
        "card_count": 1,
        "positions": ["答案 / 建议"],
        "description": "适合快速获得一个核心提示或行动建议。",
    },
    "three_card_past_present_future": {
        "key": "three_card_past_present_future",
        "name": "三张牌占卜：过去 / 现在 / 未来",
        "card_count": 3,
        "positions": ["过去", "现在", "未来"],
        "description": "适合观察一件事的发展脉络。",
    },
    "three_card_problem_obstacle_advice": {
        "key": "three_card_problem_obstacle_advice",
        "name": "三张牌占卜：问题 / 阻碍 / 建议",
        "card_count": 3,
        "positions": ["问题", "阻碍", "建议"],
        "description": "适合拆解当下处境，并寻找可执行的下一步。",
    },
}


def get_spread(spread_type: str) -> dict:
    """根据牌阵 key 返回牌阵信息。"""
    if spread_type not in SPREADS:
        available = ", ".join(SPREADS)
        raise ValueError(f"未知牌阵：{spread_type}。可用牌阵：{available}")
    return deepcopy(SPREADS[spread_type])


def list_spreads() -> list[dict]:
    """返回所有可用牌阵。"""
    return [deepcopy(spread) for spread in SPREADS.values()]
