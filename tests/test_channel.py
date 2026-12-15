"""channel 的形状与四条命令的往返。

用 asyncio.run 跑协程，不依赖 pytest-asyncio（宿主 .venv 里没有那个插件）。
"""

from __future__ import annotations

import asyncio
import random

from channel import CHANNEL_NAME, new_what_to_eat_channel
from store import MenuStore


def _chan(tmp_path):
    store = MenuStore(tmp_path / "menu.json", rng=random.Random(11))
    return store, new_what_to_eat_channel(store)


def _run(coro):
    return asyncio.run(coro)


def test_channel_exposes_four_commands_and_instructions(tmp_path) -> None:
    _store, chan = _chan(tmp_path)

    async def go():
        async with chan.bootstrap() as runtime:
            await runtime.refresh_metas()
            assert set(runtime.own_commands()) == {"add", "remove", "menu", "recommend"}
            meta = runtime.self_meta()
            assert meta.name == CHANNEL_NAME
            assert "随机推荐" in meta.description
            assert "recommend" in meta.instruction
            assert "add" in meta.notice  # 空菜单的提示
            for name in ("add", "remove", "menu", "recommend"):
                command = runtime.get_command(name)
                assert command is not None
                assert command.meta().blocking is False
                assert command.meta().always_observe is True

    _run(go())


def test_add_menu_recommend_remove_roundtrip(tmp_path) -> None:
    store, chan = _chan(tmp_path)

    async def go():
        async with chan.bootstrap() as runtime:
            await runtime.refresh_metas()
            add = runtime.get_command("add")
            menu = runtime.get_command("menu")
            recommend = runtime.get_command("recommend")
            remove = runtime.get_command("remove")

            # 空菜单
            assert "空的" in await recommend()
            assert "空的" in await menu()

            assert "已把「番茄炒蛋」记进菜单" in await add(name="番茄炒蛋")
            assert "已经在菜单里" in await add(name="番茄炒蛋")
            assert "红烧肉" in await add(name="红烧肉")
            assert "饺子" in await add(name="饺子")
            assert "火锅" in await add(name="火锅")

            listed = await menu()
            assert "1. 番茄炒蛋" in listed
            assert "4. 火锅" in listed

            # 连续推荐四次：每次都在菜单里，且不撞前三次
            picks = []
            for _ in range(4):
                out = await recommend()
                assert out.startswith("今天就吃「")
                dish = out.split("「", 1)[1].split("」", 1)[0]
                assert dish in store.dishes
                picks.append(dish)
            for i, dish in enumerate(picks):
                assert dish not in picks[max(0, i - 3):i]

            assert "已把「红烧肉」从菜单里删掉" in await remove(name="红烧肉")
            assert "没有「红烧肉」" in await remove(name="红烧肉")

            # notice 跟着菜单走
            await runtime.refresh_metas()
            assert "番茄炒蛋" in runtime.self_meta().notice

    _run(go())


def test_menu_survives_restart(tmp_path) -> None:
    _store, chan = _chan(tmp_path)

    async def go():
        async with chan.bootstrap() as runtime:
            await runtime.refresh_metas()
            await runtime.get_command("add")(name="拉面")

    _run(go())
    reloaded = MenuStore(tmp_path / "menu.json")
    assert reloaded.dishes == ("拉面",)


def test_ctml_invocation_works(tmp_path) -> None:
    from ghoshell_moss.core.blueprint.channel_builder import test_channel

    _store, chan = _chan(tmp_path)

    async def go():
        tasks = await test_channel(
            chan,
            ctml='<what_to_eat:add name="小笼包" />',
            timeout=10,
        )
        assert len(tasks) == 1
        out = await tasks[0]
        assert "已把「小笼包」记进菜单" in out

    _run(go())
