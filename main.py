"""what_to_eat —— 「今天吃什么」 node 入口。

入口做三件事：定数据路径、起页面服务并向 mesh 宣告 webview、把 channel 交给 matrix。
store / channel / 页面服务分别在 ``store.py`` / ``channel.py`` / ``surface.py``。
"""

from __future__ import annotations

import os
from pathlib import Path

from ghoshell_moss.core.blueprint.matrix import Matrix
from ghoshell_moss.services.webview import WebViewDeclaration, WebViewServer

from channel import CHANNEL_NAME, new_what_to_eat_channel
from store import MenuStore
from surface import PageServer

__all__ = ["DEFAULT_DATA", "TITLE", "data_path", "page_port", "main"]

NODE_DIR = Path(__file__).resolve().parent
#: 默认落盘位置：node 目录下 runtime/menu.json（runtime/ 不进版本）。
DEFAULT_DATA = NODE_DIR / "runtime" / "menu.json"
INDEX_HTML = NODE_DIR / "index.html"

TITLE = "今天吃什么"
DESCRIPTION = "我的菜单 · 随机推荐一个 · 最近三次吃过的尽量不重复"


def data_path() -> Path:
    """数据文件位置；``WHAT_TO_EAT_DATA`` 可覆盖（测试 / 调试用）。"""
    override = os.environ.get("WHAT_TO_EAT_DATA", "").strip()
    return Path(override) if override else DEFAULT_DATA


def page_port() -> int:
    """页面端口；默认 0（临时端口，绝不抢别人的）。``WHAT_TO_EAT_PORT`` 可指定。"""
    raw = os.environ.get("WHAT_TO_EAT_PORT", "").strip()
    try:
        return int(raw) if raw else 0
    except ValueError:
        return 0


async def main(matrix: Matrix) -> None:
    store = MenuStore(data_path())
    page = PageServer(store, INDEX_HTML, port=page_port())
    url = page.start()
    print(f"[{CHANNEL_NAME}] 菜单 {len(store.dishes)} 道 · 数据 {store.path} · 页面 {url}", flush=True)

    # 宣告 webview：屏是 webview 的消费者，会自己把这个页面摆上桌。
    # 顺序必须是 起页面 → 宣告 → 装配 channel → provide。
    view = await WebViewServer.serve(
        matrix,
        WebViewDeclaration(url=url, title=TITLE, description=DESCRIPTION),
    )
    view.set_face(line="今天吃什么")

    channel = new_what_to_eat_channel(store, url=url)
    await matrix.provide_channel(channel)


if __name__ == "__main__":
    Matrix.discover().run(main)
