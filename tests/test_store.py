"""菜单存储：增删、落盘、最近三次避重。"""

from __future__ import annotations

import json
import random

import pytest

from store import MenuStore, RECENT_AVOID


def _store(tmp_path, rng=None) -> MenuStore:
    return MenuStore(tmp_path / "menu.json", rng=rng)


def test_add_remove_and_persist_across_reload(tmp_path) -> None:
    store = _store(tmp_path)
    assert store.dishes == ()
    assert store.add("番茄炒蛋") == ("番茄炒蛋", True)
    assert store.add("红烧肉") == ("红烧肉", True)
    assert store.add("番茄炒蛋") == ("番茄炒蛋", False)

    # 重新读盘 = 重启之后
    reloaded = _store(tmp_path)
    assert reloaded.dishes == ("番茄炒蛋", "红烧肉")

    assert reloaded.remove("番茄炒蛋") == ("番茄炒蛋", True)
    assert reloaded.remove("番茄炒蛋") == ("番茄炒蛋", False)
    assert _store(tmp_path).dishes == ("红烧肉",)


def test_empty_name_is_rejected(tmp_path) -> None:
    store = _store(tmp_path)
    with pytest.raises(ValueError):
        store.add("   ")
    with pytest.raises(ValueError):
        store.remove("")


def test_pick_avoids_the_last_three(tmp_path) -> None:
    store = _store(tmp_path, rng=random.Random(7))
    for dish in ["番茄炒蛋", "红烧肉", "饺子", "火锅", "拉面", "沙拉"]:
        store.add(dish)
    picked = [store.pick() for _ in range(len(store.dishes))]
    assert all(picked)
    # 前四轮：每次挑出来的都不能在之前 3 次里
    for i, dish in enumerate(picked[:4]):
        assert dish not in picked[max(0, i - 3):i]
    # 最近记录最新在前，且重启后还在
    assert store.recent[0] == picked[-1]
    reloaded = _store(tmp_path)
    assert reloaded.recent[0] == picked[-1]
    assert len(reloaded.recent) == len(picked)


def test_small_menu_still_says_something_other_than_the_last_one(tmp_path) -> None:
    store = _store(tmp_path, rng=random.Random(3))
    store.add("A")
    store.add("B")
    picks = [store.pick() for _ in range(20)]
    assert all(p in {"A", "B"} for p in picks)
    # 两道菜时不该连着两次推荐同一道
    assert all(a != b for a, b in zip(picks, picks[1:]))


def test_single_dish_can_repeat(tmp_path) -> None:
    store = _store(tmp_path)
    store.add("唯一一道")
    assert [store.pick() for _ in range(3)] == ["唯一一道", "唯一一道", "唯一一道"]


def test_empty_menu_pick_is_none(tmp_path) -> None:
    assert _store(tmp_path).pick() is None


def test_broken_file_is_treated_as_empty_not_fatal(tmp_path) -> None:
    path = tmp_path / "menu.json"
    path.write_text("{not json", encoding="utf-8")
    store = MenuStore(path)
    assert store.dishes == ()
    store.add("拉面")
    assert json.loads(path.read_text(encoding="utf-8"))["dishes"] == ["拉面"]


def test_recent_is_capped(tmp_path) -> None:
    store = _store(tmp_path)
    for i in range(30):
        store.add(f"菜{i}")
    for _ in range(30):
        store.pick()
    assert len(store.recent) <= 20
    assert RECENT_AVOID == 3
