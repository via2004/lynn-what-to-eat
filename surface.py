"""页面服务：一个极小的 HTTP 服务，把「今天吃什么」的页面和 JSON 接口供出去。

只用标准库（http.server）—— 不需要额外依赖，也不会抢固定端口（默认绑临时端口）。
路由：
    GET  /        页面本身（index.html）
    GET  /state   当前菜单与最近推荐：{"dishes": [...], "recent": [...]}
    POST /action  页面操作：{"action": "add" | "remove" | "recommend", "name": "..."}
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from store import MenuStore

__all__ = ["PageServer"]


class _Handler(BaseHTTPRequestHandler):
    store: MenuStore
    index_html: Path

    # 别把每个请求打进 stderr —— 轮询一次两秒，日志会飞。
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    # ---- 响应工具 ----------------------------------------------------------

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, data: Any, status: int = 200) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send(status, payload, "application/json; charset=utf-8")

    # ---- 路由 --------------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path == "/":
            try:
                body = self.index_html.read_bytes()
            except OSError:
                self._json({"ok": False, "message": "页面文件不见了"}, 500)
                return
            self._send(200, body, "text/html; charset=utf-8")
            return
        if path == "/state":
            self._json(self._state())
            return
        self._json({"ok": False, "message": "没有这个地址"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path != "/action":
            self._json({"ok": False, "message": "没有这个地址"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(length, 64 * 1024)) if length else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, OSError, UnicodeDecodeError):
            self._json({"ok": False, "message": "请求看不懂"}, 400)
            return
        if not isinstance(data, dict):
            self._json({"ok": False, "message": "请求看不懂"}, 400)
            return

        action = str(data.get("action") or "")
        name = str(data.get("name") or "")
        store = self.store
        try:
            if action == "add":
                dish, added = store.add(name)
                message = (
                    f"已把「{dish}」记进菜单"
                    if added
                    else f"「{dish}」已经在菜单里了"
                )
                self._json({"ok": True, "message": message, "state": self._state()})
                return
            if action == "remove":
                dish, removed = store.remove(name)
                message = (
                    f"已把「{dish}」从菜单里删掉" if removed else f"菜单里没有「{dish}」"
                )
                self._json({"ok": True, "message": message, "state": self._state()})
                return
            if action == "recommend":
                dish = store.pick()
                if dish is None:
                    self._json(
                        {"ok": False, "message": "菜单还是空的，先加几道菜", "state": self._state()}
                    )
                    return
                self._json(
                    {"ok": True, "pick": dish, "message": f"今天就吃「{dish}」吧！", "state": self._state()}
                )
                return
        except ValueError as exc:
            self._json({"ok": False, "message": str(exc), "state": self._state()})
            return
        self._json({"ok": False, "message": f"不认识的动作：{action}"}, 400)

    def _state(self) -> dict[str, Any]:
        return {"dishes": list(self.store.dishes), "recent": list(self.store.recent)}


class PageServer:
    """在后台线程里跑一个小 HTTP 服务；默认绑 127.0.0.1 的临时端口。"""

    def __init__(
        self,
        store: MenuStore,
        index_html: str | Path,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> None:
        self._store = store
        self._index_html = Path(index_html)
        self._host = host
        self._port = port
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        """页面真实地址（端口为 0 时 start() 之后才确定）。"""
        if self._httpd is None:
            return ""
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}/"

    def start(self) -> str:
        store, html = self._store, self._index_html

        class _Bound(_Handler):
            pass

        _Bound.store = store
        _Bound.index_html = html
        self._httpd = ThreadingHTTPServer((self._host, self._port), _Bound)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="what_to_eat-page",
            daemon=True,
        )
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None
