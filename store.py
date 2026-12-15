"""菜单存储：一份 JSON，装菜单和最近推荐过的东西。

存哪儿由 main 决定（默认 node 目录下的 ``runtime/menu.json``），这里只管读写和推荐规则。

规则：
- ``dishes``：菜单，按添加顺序；同名只留一条。
- ``recent``：最近推荐过的菜，最新的在最前，最多留 ``RECENT_KEEP`` 条。
- 推荐时尽量避开最近 ``RECENT_AVOID`` 条；菜单太小避不开时，至少避开最近那一条。
"""

from __future__ import annotations

import json
import os
import random
import threading
from pathlib import Path

__all__ = ["MenuStore", "RECENT_AVOID", "RECENT_KEEP"]

#: 推荐时尽量避开的最近条数 —— 主人要的「最近三次吃过的尽量不要重复」。
RECENT_AVOID = 3
#: 历史最多留多少条：够避开就行，不留成账本。
RECENT_KEEP = 20


def _clean(value: str) -> str:
    """菜名：去首尾空白，内部连续空白压成一个空格。"""
    return " ".join(str(value or "").split())


class MenuStore:
    """一份菜单 + 最近推荐记录；每次改动立即落盘。"""

    def __init__(self, path: str | Path, rng: random.Random | None = None) -> None:
        self.path = Path(path)
        self._rng = rng or random.Random()
        self._lock = threading.RLock()  # channel 在事件循环线程，页面在 HTTP 线程
        self._dishes: list[str] = []
        self._recent: list[str] = []
        self._load()

    # ---- 读 ----------------------------------------------------------------

    @property
    def dishes(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._dishes)

    @property
    def recent(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._recent)

    def _load(self) -> None:
        if not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            # 文件坏了当作空菜单，不因为坏文件把 node 打翻。
            return
        if not isinstance(data, dict):
            return
        dishes: list[str] = []
        for item in data.get("dishes") or []:
            name = _clean(item)
            if name and name not in dishes:
                dishes.append(name)
        recent: list[str] = []
        for item in data.get("recent") or []:
            name = _clean(item)
            if name:
                recent.append(name)
        self._dishes = dishes
        self._recent = recent[:RECENT_KEEP]

    # ---- 写 ----------------------------------------------------------------

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"dishes": self._dishes, "recent": self._recent}
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    # ---- 菜单 --------------------------------------------------------------

    def add(self, name: str) -> tuple[str, bool]:
        """加一道菜。返回 (菜名, 是否新加)；已存在时 False。"""
        dish = _clean(name)
        if not dish:
            raise ValueError("菜名是空的")
        with self._lock:
            if dish in self._dishes:
                return dish, False
            self._dishes.append(dish)
            self._save()
            return dish, True

    def remove(self, name: str) -> tuple[str, bool]:
        """删一道菜。返回 (菜名, 是否删掉)；没有时 False。"""
        dish = _clean(name)
        if not dish:
            raise ValueError("菜名是空的")
        with self._lock:
            if dish not in self._dishes:
                return dish, False
            self._dishes = [d for d in self._dishes if d != dish]
            self._save()
            return dish, True

    def pick(self) -> str | None:
        """随机推荐一道菜并记进最近；菜单为空返回 None。"""
        with self._lock:
            if not self._dishes:
                return None
            avoid = set(self._recent[:RECENT_AVOID])
            pool = [d for d in self._dishes if d not in avoid]
            if not pool:
                # 菜单太小（<= 3 道），全被最近三次占了：至少避开刚刚推荐的这一条。
                last = self._recent[0] if self._recent else None
                pool = [d for d in self._dishes if d != last] or list(self._dishes)
            dish = self._rng.choice(pool)
            self._recent.insert(0, dish)
            del self._recent[RECENT_KEEP:]
            self._save()
            return dish
