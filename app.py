from __future__ import annotations

from pathlib import Path

import streamlit as st
from PIL import Image, UnidentifiedImageError

from tarot.deck import TarotDeck, get_keywords, get_meaning
from tarot.llm_client import LLMClient
from tarot.spread import get_spread, list_spreads


APP_DIR = Path(__file__).resolve().parent
DATA_PATH = APP_DIR / "data" / "tarot_cards.json"


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                linear-gradient(135deg, #120d1f 0%, #1f1730 45%, #0d1b1f 100%);
            color: #f7eed7;
        }
        header[data-testid="stHeader"] {
            background: #120d1f;
            border-bottom: 1px solid rgba(220, 188, 116, 0.14);
        }
        [data-testid="stToolbar"] {
            color: #f9e9b7;
        }
        [data-testid="stSidebar"] {
            background: #0f0b19;
            border-right: 1px solid rgba(220, 188, 116, 0.22);
        }
        h1, h2, h3 {
            color: #f9e9b7;
            letter-spacing: 0;
        }
        .stButton > button,
        .stButton > button[kind="primary"] {
            width: 100%;
            border: 1px solid rgba(230, 194, 110, 0.7);
            background: rgba(15, 11, 25, 0.72) !important;
            color: #f9e9b7 !important;
            font-weight: 700;
            border-radius: 8px;
        }
        .stButton > button[kind="primary"] {
            background: #d6a544 !important;
            color: #120d1f !important;
        }
        .stButton > button:hover {
            border-color: #f2d58b;
            background: rgba(30, 22, 45, 0.92) !important;
            color: #f9e9b7 !important;
        }
        .stButton > button[kind="primary"]:hover {
            border-color: #f2d58b;
            background: #f0c76a !important;
            color: #120d1f !important;
        }
        .stButton > button:disabled {
            background: rgba(18, 14, 29, 0.35) !important;
            color: rgba(249, 233, 183, 0.36) !important;
            border-color: rgba(230, 194, 110, 0.14);
        }
        [data-testid="stTextArea"] textarea {
            background: rgba(12, 10, 20, 0.78);
            color: #f7eed7;
            border-color: rgba(230, 194, 110, 0.35);
        }
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li {
            color: #f1e6ce;
        }
        .tarot-meta {
            color: #d9c492;
            font-size: 0.92rem;
        }
        .missing-card {
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 320px;
            border: 1px dashed rgba(230, 194, 110, 0.45);
            border-radius: 8px;
            color: #d9c492;
            text-align: center;
            padding: 1rem;
            background: rgba(10, 8, 16, 0.45);
        }
        .number-grid {
            margin: 0.8rem 0 1rem;
        }
        .stButton > button[key^="card_number_"] {
            min-height: 42px;
            padding: 0.35rem 0.2rem;
            border-color: rgba(230, 194, 110, 0.36);
            box-shadow: none;
        }
        .hint-text {
            color: #d9c492;
            font-size: 0.95rem;
        }
        .selected-number-text {
            color: #f9e9b7;
            font-weight: 700;
        }
        .config-ok {
            color: #9ee6b5;
        }
        .config-warn {
            color: #f2c36b;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    defaults = {
        "drawn_cards": None,
        "reading": "",
        "last_question": "",
        "last_spread_name": "",
        "shuffled_deck": None,
        "prepared_question": "",
        "prepared_spread": None,
        "prepared_allow_reversed": True,
        "selected_numbers": [],
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def display_card_image(image_path: Path, is_reversed: bool) -> None:
    """显示牌面图片；图片缺失时展示占位提示。"""
    if not image_path.exists():
        st.markdown(
            f"""
            <div class="missing-card">
                图片未下载<br>
                {image_path.relative_to(APP_DIR)}
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    try:
        image = Image.open(image_path)
        if is_reversed:
            image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        try:
            st.image(image, width="stretch")
        except TypeError:
            st.image(image, use_container_width=True)
    except (OSError, UnidentifiedImageError) as exc:
        st.warning(f"图片无法读取：{image_path.name}（{exc}）")


def display_drawn_cards(drawn_cards: list[dict]) -> None:
    st.subheader("抽牌结果")
    columns = st.columns(len(drawn_cards))

    for column, item in zip(columns, drawn_cards):
        card = item["card"]
        orientation = item["orientation"]
        image_path = APP_DIR / card["image"]
        keywords = "、".join(get_keywords(card, orientation))
        meaning = get_meaning(card, orientation)

        with column:
            with st.container(border=True):
                display_card_image(image_path, orientation == "reversed")
                st.markdown(f"### {card['name_cn']}")
                st.markdown(f"<div class='tarot-meta'>{card['name_en']}</div>", unsafe_allow_html=True)
                st.markdown(f"**牌位：** {item['position']}")
                st.markdown(f"**方向：** {item['orientation_cn']}")
                st.markdown(f"**关键词：** {keywords}")
                st.markdown(f"**简短含义：** {meaning}")


def toggle_selected_number(number: int, required_count: int) -> None:
    """点击牌背编号时选中或取消选中。"""
    selected_numbers = list(st.session_state.selected_numbers)
    if number in selected_numbers:
        selected_numbers.remove(number)
    elif len(selected_numbers) < required_count:
        selected_numbers.append(number)
    st.session_state.selected_numbers = selected_numbers


def display_number_selector(
    required_count: int,
    max_number: int = 78,
    numbers_per_row: int = 13,
) -> None:
    """显示可点击的牌背编号，不暴露真实牌面。"""
    selected_numbers = list(st.session_state.selected_numbers)
    selected_text = "、".join(str(number) for number in selected_numbers) or "暂未选择"
    st.markdown(
        f"已选择：<span class='selected-number-text'>{selected_text}</span> "
        f"（{len(selected_numbers)} / {required_count}）",
        unsafe_allow_html=True,
    )

    for start in range(1, max_number + 1, numbers_per_row):
        row_numbers = list(range(start, min(start + numbers_per_row, max_number + 1)))
        columns = st.columns(len(row_numbers))
        for column, number in zip(columns, row_numbers):
            is_selected = number in selected_numbers
            is_disabled = len(selected_numbers) >= required_count and not is_selected
            label = f"✓ {number}" if is_selected else str(number)
            button_type = "primary" if is_selected else "secondary"

            with column:
                if st.button(
                    label,
                    key=f"card_number_{number}",
                    type=button_type,
                    disabled=is_disabled,
                    help="点击选择；再次点击可取消",
                ):
                    toggle_selected_number(number, required_count)
                    st.rerun()


def display_llm_status(client: LLMClient) -> None:
    """在侧边栏展示当前大模型配置，不暴露 API Key。"""
    summary = client.get_config_summary()
    status_class = "config-ok" if summary["api_key_detected"] else "config-warn"
    status_text = "已检测到 Key" if summary["api_key_detected"] else "未检测到 Key"

    with st.expander("AI 配置状态", expanded=False):
        st.markdown(f"Provider：`{summary['provider']}`")
        st.markdown(f"Model：`{summary['model']}`")
        st.markdown(f"Base URL：`{summary['base_url']}`")
        st.markdown(f"Key 变量：`{summary['api_key_env_name']}`")
        st.markdown(
            f"<span class='{status_class}'>{status_text}</span>",
            unsafe_allow_html=True,
        )
        st.markdown(f".env 存在：`{summary['env_file_exists']}`")
        st.markdown(f"Streamlit Secrets：`{summary['streamlit_secrets_loaded']}`")
        st.caption(str(summary["env_file"]))


def clear_result() -> None:
    st.session_state.drawn_cards = None
    st.session_state.reading = ""
    st.session_state.last_question = ""
    st.session_state.last_spread_name = ""
    st.session_state.shuffled_deck = None
    st.session_state.prepared_question = ""
    st.session_state.prepared_spread = None
    st.session_state.prepared_allow_reversed = True
    st.session_state.selected_numbers = []


def main() -> None:
    st.set_page_config(page_title="AI 塔罗牌占卜", page_icon="🔮", layout="wide")
    inject_styles()
    init_session_state()

    st.title("AI 塔罗牌占卜")

    question = st.text_area(
        "请输入你想询问的问题",
        placeholder="例如：我接下来三个月的事业发展如何？",
        height=120,
    )

    primary_columns = st.columns([1.4, 1])
    with primary_columns[0]:
        main_submit_clicked = st.button("开始占卜", type="primary")
    with primary_columns[1]:
        st.markdown(
            "<div class='hint-text'>输入问题后点击开始，系统会先洗牌，再由你亲自选牌。</div>",
            unsafe_allow_html=True,
        )

    spreads = list_spreads()
    spread_options = {spread["name"]: spread["key"] for spread in spreads}
    client = LLMClient()

    with st.sidebar:
        st.header("占卜设置")
        selected_spread_name = st.selectbox("牌阵选择", list(spread_options.keys()))
        allow_reversed = st.checkbox("允许逆位", value=True)

        shuffle_clicked = st.button("洗牌 / 开始选牌", type="primary")
        clear_clicked = st.button("清空结果")
        display_llm_status(client)

    if clear_clicked:
        clear_result()
        st.rerun()

    if shuffle_clicked or main_submit_clicked:
        if not question.strip():
            st.warning("请先输入你想询问的问题。")
        else:
            spread = get_spread(spread_options[selected_spread_name])
            try:
                deck = TarotDeck(DATA_PATH, allow_reversed=allow_reversed)
                st.session_state.shuffled_deck = deck.shuffle()
                st.session_state.prepared_question = question.strip()
                st.session_state.prepared_spread = spread
                st.session_state.prepared_allow_reversed = allow_reversed
                st.session_state.drawn_cards = None
                st.session_state.reading = ""
                st.session_state.selected_numbers = []
                st.success("已经完成洗牌，请在下方点击想选择的牌号。")
            except Exception as exc:
                st.error(f"洗牌失败：{exc}")

    if st.session_state.shuffled_deck and not st.session_state.drawn_cards:
        prepared_spread = st.session_state.prepared_spread
        required_count = prepared_spread["card_count"]
        positions = " / ".join(prepared_spread["positions"])

        st.subheader("选择牌号")
        st.markdown(
            f"本次问题：**{st.session_state.prepared_question}**  \n"
            f"牌阵：**{prepared_spread['name']}**  \n"
            f"需要选择：**{required_count}** 张牌（{positions}）"
        )
        display_number_selector(required_count)
        selected_numbers = list(st.session_state.selected_numbers)
        confirm_clicked = st.button(
            "确认抽牌并生成解读",
            type="primary",
            disabled=len(selected_numbers) != required_count,
        )

        if confirm_clicked:
            try:
                deck = TarotDeck(
                    DATA_PATH,
                    allow_reversed=st.session_state.prepared_allow_reversed,
                )
                drawn_cards = deck.draw_by_numbers(
                    st.session_state.shuffled_deck,
                    selected_numbers,
                    prepared_spread["positions"],
                )
                st.session_state.drawn_cards = drawn_cards
                st.session_state.last_question = st.session_state.prepared_question
                st.session_state.last_spread_name = prepared_spread["name"]

                with st.spinner("正在生成 AI 解读..."):
                    st.session_state.reading = client.generate_reading(
                        question=st.session_state.prepared_question,
                        spread_name=prepared_spread["name"],
                        drawn_cards=drawn_cards,
                    )
                st.rerun()
            except Exception as exc:
                st.error(f"抽牌失败：{exc}")

    if st.session_state.drawn_cards:
        display_drawn_cards(st.session_state.drawn_cards)

    if st.session_state.reading:
        st.subheader("AI 解读")
        st.markdown(st.session_state.reading)


if __name__ == "__main__":
    main()
