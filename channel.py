"""channel 装配 + 模型面。

四条命令：add / remove / menu / recommend。菜单状态通过 notice 常驻可见，
模型不用每次都先 menu() 才知道有什么。
"""

from __future__ import annotations

from ghoshell_moss.core.blueprint.channel_builder import MutableChannel, new_channel

from store import MenuStore, RECENT_AVOID

__all__ = ["CHANNEL_NAME", "new_what_to_eat_channel"]

CHANNEL_NAME = "what_to_eat"

_INSTRUCTION = (
    "「今天吃什么」—— 从主人记下的菜单里随机推荐一道菜。\n\n"
    "什么时候用它：\n"
    "- 他问「今天吃什么」「吃啥好」→ 调 `recommend`，把他推荐的那道菜说出来；不要自己编菜名。\n"
    "- 他说「我喜欢吃 X」「把 X 加进去」→ 调 `add`。\n"
    "- 他说「把 X 删掉」「不吃 X 了」→ 调 `remove`。\n"
    "- 他说「看看菜单」→ 调 `menu`。\n\n"
    "规则：\n"
    "- 菜单存在本机，重启不丢；只有这一份。\n"
    "- 每次 `recommend` 都记进「最近推荐」；最近三次推荐过的菜会被尽量避开。\n"
    "- 他说要吃别的、菜单里没有的，先用 `add` 记下来再说。"
)


def new_what_to_eat_channel(store: MenuStore, *, url: str = "") -> MutableChannel:
    """按 store 建 channel；``store`` 由调用方注入（测试塞临时目录）。"""
    chan = new_channel(
        name=CHANNEL_NAME,
        description="今天吃什么 —— 记下你喜欢吃的菜，随机推荐一个，最近三次吃过的尽量不重复",
    )

    @chan.build.instruction
    def instruction() -> str:
        return _INSTRUCTION

    @chan.build.notice
    def notice() -> str:
        dishes = store.dishes
        page = f"\n页面：{url}" if url else ""
        if not dishes:
            return f"菜单还是空的 —— 他说喜欢吃什么就 add 进去。{page}"
        recent = "、".join(store.recent[:RECENT_AVOID]) or "还没有"
        return f"菜单（{len(dishes)} 道）：{'、'.join(dishes)}\n最近三次推荐：{recent}{page}"

    @chan.build.command(name="add", blocking=False, always_observe=True)
    async def add(name: str) -> str:
        """往菜单里加一道菜，记在本机，重启不丢。

        :param name: 菜名，例如「番茄炒蛋」
        """
        try:
            dish, added = store.add(name)
        except ValueError:
            return "菜名是空的，告诉我一道具体的菜。"
        if added:
            return f"已把「{dish}」记进菜单（现在共 {len(store.dishes)} 道菜）。"
        return f"「{dish}」已经在菜单里了（共 {len(store.dishes)} 道菜）。"

    @chan.build.command(name="remove", blocking=False, always_observe=True)
    async def remove(name: str) -> str:
        """从菜单里删掉一道菜。

        :param name: 菜名
        """
        try:
            dish, removed = store.remove(name)
        except ValueError:
            return "菜名是空的，告诉我删哪一道菜。"
        if removed:
            return f"已把「{dish}」从菜单里删掉（还剩 {len(store.dishes)} 道菜）。"
        if not store.dishes:
            return f"菜单里没有「{dish}」，现在菜单是空的。"
        return f"菜单里没有「{dish}」。现在的菜单：{'、'.join(store.dishes)}"

    @chan.build.command(name="menu", blocking=False, always_observe=True)
    async def menu() -> str:
        """查看现在的菜单和最近三次推荐过的菜。"""
        if not store.dishes:
            return "菜单还是空的 —— 先告诉我几样你喜欢吃的。"
        lines = [f"菜单（{len(store.dishes)} 道）："]
        lines.extend(f"{i}. {dish}" for i, dish in enumerate(store.dishes, 1))
        recent = "、".join(store.recent[:RECENT_AVOID]) or "还没有"
        lines.append(f"最近三次推荐：{recent}")
        return "\n".join(lines)

    @chan.build.command(name="recommend", blocking=False, always_observe=True)
    async def recommend() -> str:
        """从菜单里随机推荐一道菜；最近三次推荐过的尽量避开。"""
        dish = store.pick()
        if dish is None:
            return "菜单还是空的 —— 先告诉我几样你喜欢吃的，我再帮你挑。"
        return f"今天就吃「{dish}」吧！（菜单共 {len(store.dishes)} 道）"

    return chan
