"""下载 Rider-Waite-Smith 塔罗牌图片。"""

from __future__ import annotations

import argparse
import json
import random
import time
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "tarot_cards.json"
CARDS_DIR = PROJECT_ROOT / "assets" / "cards"
TIMEOUT_SECONDS = 30
DEFAULT_DELAY_SECONDS = 3.0
DEFAULT_RETRIES = 5


def load_cards() -> list[dict]:
    with DATA_PATH.open("r", encoding="utf-8") as file:
        cards = json.load(file)
    if not isinstance(cards, list):
        raise ValueError("tarot_cards.json 顶层结构必须是列表。")
    return cards


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="下载 Rider-Waite-Smith 塔罗牌图片。")
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help=f"每次下载之间的等待秒数，降低被限流概率。默认：{DEFAULT_DELAY_SECONDS}",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
        help=f"单张图片失败后的最大重试次数。默认：{DEFAULT_RETRIES}",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=TIMEOUT_SECONDS,
        help=f"单次请求超时时间。默认：{TIMEOUT_SECONDS}",
    )
    return parser.parse_args()


def build_headers() -> dict[str, str]:
    # Wikimedia 对频繁请求比较敏感，明确 User-Agent 有助于降低误判概率。
    return {
        "User-Agent": (
            "tarot-ai-app/1.0 "
            "(educational local downloader; contact: local-user)"
        )
    }


def get_retry_after_seconds(response: requests.Response) -> float | None:
    """读取 Retry-After；可能是秒数，也可能是 HTTP 日期。"""
    retry_after = response.headers.get("Retry-After")
    if not retry_after:
        return None

    if retry_after.isdigit():
        return float(retry_after)

    try:
        retry_time = parsedate_to_datetime(retry_after)
        return max(0.0, retry_time.timestamp() - time.time())
    except (TypeError, ValueError):
        return None


def get_backoff_seconds(attempt: int, base_delay: float) -> float:
    """指数退避，加入少量随机抖动，避免重复撞限流。"""
    exponential_delay = min(90.0, base_delay * (2 ** max(0, attempt - 1)))
    return exponential_delay + random.uniform(0.5, 2.0)


def download_file(
    session: requests.Session,
    url: str,
    target_path: Path,
    *,
    retries: int,
    timeout: float,
    base_delay: float,
) -> bool:
    """下载单个图片文件，失败时返回 False。"""
    try:
        for attempt in range(1, retries + 1):
            try:
                response = session.get(url, timeout=timeout)

                if response.status_code == 429:
                    if attempt >= retries:
                        print(f"[失败] 持续触发 429 限流：{url}")
                        return False
                    wait_seconds = get_retry_after_seconds(response)
                    if wait_seconds is None:
                        wait_seconds = get_backoff_seconds(attempt, base_delay)
                    print(
                        f"[限流] 429 Too Many Requests，等待 {wait_seconds:.1f} 秒后重试 "
                        f"({attempt}/{retries})"
                    )
                    time.sleep(wait_seconds)
                    continue

                if 500 <= response.status_code < 600 and attempt < retries:
                    wait_seconds = get_backoff_seconds(attempt, base_delay)
                    print(
                        f"[重试] 服务端错误 {response.status_code}，等待 {wait_seconds:.1f} 秒 "
                        f"({attempt}/{retries})"
                    )
                    time.sleep(wait_seconds)
                    continue

                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if "image" not in content_type.lower():
                    print(f"[失败] 响应不是图片：{url} ({content_type})")
                    return False

                target_path.parent.mkdir(parents=True, exist_ok=True)
                temp_path = target_path.with_suffix(target_path.suffix + ".tmp")
                temp_path.write_bytes(response.content)
                temp_path.replace(target_path)
                return True
            except requests.RequestException as exc:
                if attempt >= retries:
                    print(f"[失败] 下载异常：{url} -> {exc}")
                    return False

                wait_seconds = get_backoff_seconds(attempt, base_delay)
                print(
                    f"[重试] 下载异常：{exc}，等待 {wait_seconds:.1f} 秒 "
                    f"({attempt}/{retries})"
                )
                time.sleep(wait_seconds)

        print(f"[失败] 达到最大重试次数：{url}")
        return False
    except OSError as exc:
        print(f"[失败] 写入异常：{target_path} -> {exc}")
        return False


def main() -> None:
    args = parse_args()
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    cards = load_cards()
    session = requests.Session()
    session.headers.update(build_headers())

    downloaded_count = 0
    skipped_count = 0
    failed_count = 0

    for card in cards:
        image_path = PROJECT_ROOT / card["image"]
        source_url = card.get("source_url")

        if image_path.exists():
            skipped_count += 1
            print(f"[跳过] 已存在：{image_path.relative_to(PROJECT_ROOT)}")
            continue

        if not source_url:
            failed_count += 1
            print(f"[失败] 缺少 source_url：{card.get('id', 'unknown')}")
            continue

        print(f"[下载] {card['name_en']} -> {image_path.relative_to(PROJECT_ROOT)}")
        if download_file(
            session,
            source_url,
            image_path,
            retries=args.retries,
            timeout=args.timeout,
            base_delay=args.delay,
        ):
            downloaded_count += 1
        else:
            failed_count += 1

        # 对公共资源保持礼貌限速，避免再次触发 429。
        time.sleep(max(0.0, args.delay))

    print("\n下载完成")
    print(f"下载成功：{downloaded_count}")
    print(f"已存在跳过：{skipped_count}")
    print(f"下载失败：{failed_count}")


if __name__ == "__main__":
    main()
