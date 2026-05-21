"""塔罗牌组加载、洗牌与抽牌逻辑。"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "tarot_cards.json"


class TarotDeck:
    """Rider-Waite-Smith 塔罗牌组。"""

    def __init__(
        self,
        data_path: str | Path | None = None,
        allow_reversed: bool = True,
        seed: int | None = None,
    ) -> None:
        self.data_path = Path(data_path) if data_path else DEFAULT_DATA_PATH
        self.allow_reversed = allow_reversed
        self._random = random.Random(seed)
        self.cards = self._load_cards()

    def _load_cards(self) -> list[dict]:
        """从 JSON 文件加载牌组数据。"""
        try:
            with self.data_path.open("r", encoding="utf-8") as file:
                cards = json.load(file)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"找不到塔罗牌数据文件：{self.data_path}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"塔罗牌数据不是合法 JSON：{self.data_path}") from exc

        if not isinstance(cards, list):
            raise ValueError("塔罗牌数据格式错误：顶层结构必须是列表。")
        if len(cards) != 78:
            raise ValueError(f"塔罗牌数据应包含 78 张牌，当前为 {len(cards)} 张。")
        return cards

    def shuffle(self) -> list[dict]:
        """返回一副已经随机洗好的新牌组。"""
        deck = [card.copy() for card in self.cards]
        self._random.shuffle(deck)
        return deck

    def draw(self, count: int, positions: Iterable[str] | None = None) -> list[dict]:
        """抽取指定数量的牌，并为每张牌随机分配正位或逆位。"""
        if count <= 0:
            raise ValueError("抽牌数量必须大于 0。")
        if count > len(self.cards):
            raise ValueError("抽牌数量不能超过牌组总数。")

        position_list = list(positions or [str(index + 1) for index in range(count)])
        if len(position_list) != count:
            raise ValueError("牌阵位置数量必须与抽牌数量一致。")

        deck = self.shuffle()
        selected_cards = deck[:count]
        return self.format_drawn_cards(selected_cards, position_list)

    def format_drawn_cards(self, selected_cards: list[dict], positions: Iterable[str]) -> list[dict]:
        """把已选中的牌格式化为界面和大模型需要的抽牌结果。"""
        position_list = list(positions)
        if len(position_list) != len(selected_cards):
            raise ValueError("牌阵位置数量必须与抽牌数量一致。")

        drawn_cards = []
        for position, card in zip(position_list, selected_cards):
            is_reversed = self.allow_reversed and self._random.choice([True, False])
            orientation = "reversed" if is_reversed else "upright"
            drawn_cards.append(
                {
                    "position": position,
                    "card": card,
                    "orientation": orientation,
                    "orientation_cn": "逆位" if is_reversed else "正位",
                }
            )

        return drawn_cards

    def draw_by_numbers(
        self,
        shuffled_deck: list[dict],
        selected_numbers: Iterable[int],
        positions: Iterable[str],
    ) -> list[dict]:
        """根据用户选择的牌背编号，从已洗好的牌组中取牌。编号从 1 开始。"""
        selected_cards = []
        for number in selected_numbers:
            if number < 1 or number > len(shuffled_deck):
                raise ValueError(f"牌号必须在 1 到 {len(shuffled_deck)} 之间。")
            selected_cards.append(shuffled_deck[number - 1])

        return self.format_drawn_cards(selected_cards, positions)


def get_keywords(card: dict, orientation: str) -> list[str]:
    """按正逆位取关键词。"""
    key = "reversed_keywords" if orientation == "reversed" else "upright_keywords"
    return card.get(key, [])


def get_meaning(card: dict, orientation: str) -> str:
    """按正逆位取解释。"""
    key = "reversed_meaning" if orientation == "reversed" else "upright_meaning"
    return card.get(key, "")
