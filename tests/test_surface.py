"""页面服务：/ /state /action 三个入口。"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from store import MenuStore
from surface import PageServer

INDEX = '<!doctype html><title>今天吃什么</title>'


def _get(url: str) -> tuple[int, bytes, str]:
    with urllib.request.urlopen(url, timeout=5) as res:
        return res.status, res.read(), res.headers.get("Content-Type", "")


def _post(url: str, body: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return json.loads(exc.read().decode("utf-8"))


def test_page_and_state_and_actions(tmp_path) -> None:
    html = tmp_path / "index.html"
    html.write_text(INDEX, encoding="utf-8")
    store = MenuStore(tmp_path / "menu.json")
    page = PageServer(store, html, port=0)
    url = page.start()
    try:
        status, body, ctype = _get(url)
        assert status == 200
        assert "text/html" in ctype
        assert "今天吃什么" in body.decode("utf-8")

        status, body, _ = _get(url + "state")
        assert status == 200
        assert json.loads(body) == {"dishes": [], "recent": []}

        out = _post(url + "action", {"action": "add", "name": "肘子"})
        assert out["ok"] is True
        assert "肘子" in out["message"]
        assert out["state"]["dishes"] == ["肘子"]

        _post(url + "action", {"action": "add", "name": "大青菜"})
        out = _post(url + "action", {"action": "recommend"})
        assert out["ok"] is True
        assert out["pick"] in {"肘子", "大青菜"}
        assert out["state"]["recent"][0] == out["pick"]

        out = _post(url + "action", {"action": "remove", "name": "肘子"})
        assert out["ok"] is True
        assert out["state"]["dishes"] == ["大青菜"]

        # 页面与服务读写的是同一份落盘数据
        assert MenuStore(tmp_path / "menu.json").dishes == ("大青菜",)

        out = _post(url + "action", {"action": "unknown"})
        assert out["ok"] is False
    finally:
        page.stop()


def test_recommend_on_empty_menu_is_a_sentence_not_a_crash(tmp_path) -> None:
    html = tmp_path / "index.html"
    html.write_text(INDEX, encoding="utf-8")
    page = PageServer(MenuStore(tmp_path / "menu.json"), html, port=0)
    url = page.start()
    try:
        out = _post(url + "action", {"action": "recommend"})
        assert out["ok"] is False
        assert "空" in out["message"]
    finally:
        page.stop()
