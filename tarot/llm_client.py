"""OpenAI 兼容格式的大模型客户端。"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from .deck import get_keywords, get_meaning
from .prompts import SYSTEM_PROMPT, build_reading_prompt


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class LLMClient:
    """可替换的大模型客户端，默认使用 DeepSeek，保留 OpenAI 兼容。"""

    def __init__(self) -> None:
        self.env_path = PROJECT_ROOT / ".env"
        self.env_loaded = load_dotenv(self.env_path, override=False)
        self.streamlit_secrets_loaded = False
        self.provider = self._get_provider()
        self.api_key = self._get_api_key()
        self.base_url = self._get_base_url()
        self.model = self._get_model()
        self.deepseek_thinking_enabled = self._config_bool(
            "DEEPSEEK_THINKING_ENABLED", False
        )
        self.deepseek_reasoning_effort = self._get_config(
            "DEEPSEEK_REASONING_EFFORT", "medium"
        )

    def _get_streamlit_secret(self, name: str) -> str:
        """读取 Streamlit Secrets，便于部署到 Community Cloud。"""
        try:
            import streamlit as st

            value = st.secrets.get(name)
            if value is None:
                return ""
            self.streamlit_secrets_loaded = True
            return str(value).strip()
        except Exception:
            return ""

    def _get_config(self, name: str, default: str = "") -> str:
        """按优先级读取配置：环境变量 / .env -> Streamlit Secrets -> 默认值。"""
        value = os.getenv(name)
        if value is not None:
            return value.strip()

        secret_value = self._get_streamlit_secret(name)
        if secret_value:
            return secret_value

        return default

    def _config_bool(self, name: str, default: bool = False) -> bool:
        value = self._get_config(name)
        if not value:
            return default
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}

    def _get_provider(self) -> str:
        configured_provider = self._get_config("LLM_PROVIDER")
        if not configured_provider:
            deepseek_key = self._get_config("DEEPSEEK_API_KEY")
            openai_key = self._get_config("OPENAI_API_KEY")
            if openai_key and not deepseek_key:
                return "openai"
            return "deepseek"

        provider = configured_provider.lower()
        if provider not in {"deepseek", "openai"}:
            return "deepseek"
        return provider

    def _get_api_key(self) -> str:
        if self.provider == "openai":
            return self._get_config("OPENAI_API_KEY")

        return self._get_config("DEEPSEEK_API_KEY")

    def _get_base_url(self) -> str:
        if self.provider == "openai":
            return self._get_config("OPENAI_BASE_URL", "https://api.openai.com/v1")

        return self._get_config("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    def _get_model(self) -> str:
        if self.provider == "openai":
            return self._get_config("OPENAI_MODEL", "gpt-4o-mini")

        return self._get_config("DEEPSEEK_MODEL", "deepseek-v4-flash")

    @property
    def is_configured(self) -> bool:
        """判断是否配置了可用 API Key。"""
        placeholder_values = {
            "your_api_key_here",
            "your_deepseek_api_key_here",
            "your_openai_api_key_here",
        }
        return bool(self.api_key and self.api_key not in placeholder_values)

    @property
    def api_key_env_name(self) -> str:
        """当前 provider 对应的 API Key 环境变量名。"""
        if self.provider == "openai":
            return "OPENAI_API_KEY"
        return "DEEPSEEK_API_KEY"

    def get_config_summary(self) -> dict[str, str | bool]:
        """返回可展示在页面上的配置摘要，不暴露完整 API Key。"""
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "api_key_env_name": self.api_key_env_name,
            "api_key_detected": self.is_configured,
            "env_file": str(self.env_path),
            "env_file_exists": self.env_path.exists(),
            "env_loaded": self.env_loaded,
            "streamlit_secrets_loaded": self.streamlit_secrets_loaded,
        }

    def _build_completion_kwargs(
        self,
        question: str,
        spread_name: str,
        drawn_cards: list[dict],
    ) -> dict:
        """构造 Chat Completions 参数。"""
        kwargs = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": build_reading_prompt(question, spread_name, drawn_cards),
                },
            ],
            "temperature": 0.8,
        }

        # DeepSeek v4-pro 可按官方 OpenAI 兼容示例启用思考模式。
        if self.provider == "deepseek" and self.deepseek_thinking_enabled:
            kwargs["reasoning_effort"] = self.deepseek_reasoning_effort
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}

        return kwargs

    def generate_reading(
        self,
        question: str,
        spread_name: str,
        drawn_cards: list[dict],
    ) -> str:
        """生成塔罗解读。API 不可用时返回本地 fallback 解读。"""
        if not self.is_configured:
            return self._fallback_reading(question, spread_name, drawn_cards)

        try:
            from openai import OpenAI

            client_kwargs = {"api_key": self.api_key}
            if self.base_url:
                client_kwargs["base_url"] = self.base_url

            client = OpenAI(**client_kwargs)
            response = client.chat.completions.create(
                **self._build_completion_kwargs(question, spread_name, drawn_cards)
            )
            content = response.choices[0].message.content
            if not content:
                raise RuntimeError("模型返回了空内容。")
            return content.strip()
        except Exception as exc:
            return self._fallback_reading(
                question,
                spread_name,
                drawn_cards,
                error=f"{type(exc).__name__}: {exc}",
            )

    def _fallback_reading(
        self,
        question: str,
        spread_name: str,
        drawn_cards: list[dict],
        error: str | None = None,
    ) -> str:
        """没有 API Key 或 API 调用失败时的本地解读。"""
        lines = []
        if error:
            lines.append(f"> AI 接口暂时不可用，已切换为本地解读。错误信息：`{error}`\n")
        else:
            lines.append(
                f"> 尚未检测到 `{self.api_key_env_name}`，当前展示本地模拟解读。\n"
            )

        lines.extend(
            [
                "### 问题复述",
                f"你询问的是：**{question.strip() or '当前关心的问题'}**。",
                "",
                "### 整体牌面能量",
                f"本次使用的是 **{spread_name}**。这些牌更适合被看作一面镜子：它们提示你观察当下的状态、资源与可调整的方向，而不是给出不可改变的结论。",
                "",
                "### 每张牌的具体解释",
            ]
        )

        for item in drawn_cards:
            card = item["card"]
            orientation = item["orientation"]
            keywords = "、".join(get_keywords(card, orientation))
            meaning = get_meaning(card, orientation)
            lines.extend(
                [
                    f"**{item['position']}：{card['name_cn']}（{card['name_en']}，{item['orientation_cn']}）**",
                    f"- 关键词：{keywords}",
                    f"- 解读：{meaning}",
                ]
            )

        lines.extend(
            [
                "",
                "### 牌与牌之间的关系",
                "这些牌共同提示你：先辨认真正的问题，再看见自己已经拥有的资源，最后把注意力落到一个可以执行的小行动上。若牌面中出现逆位，它更像是在提醒某种能量暂时受阻，需要放慢、校准或换个角度处理。",
                "",
                "### 行动建议",
                "- 把问题写成一个更具体、可行动的目标。",
                "- 观察最近一周中反复出现的情绪、机会或阻力。",
                "- 选择一件你今天就能推进的小事，让局面开始流动。",
                "",
                "### 温和提醒",
                "塔罗解读只适合作为自我反思和娱乐参考，不应替代现实决策，也不应替代医疗、法律、投资等专业建议。",
            ]
        )
        return "\n".join(lines)
