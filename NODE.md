---
name: 'what_to_eat'
title: 今天吃什么
description: '记下你喜欢吃的菜，随时增删查看；问你今天吃什么时随机推荐一个，最近三次吃过的尽量不重复，重启不丢'
category: tools
platforms: [mac, win, linux]
singleton: true
exec:
  command: python
  args: main.py
check:
  command: python
  args: -c "import ghoshell_moss"
---

「今天吃什么」—— 一只菜单本加一个骰子。主人说喜欢吃什么就 `add` 记下，问今天吃什么就 `recommend` 随机推荐一个；最近三次推荐过的尽量避开。

- 四条命令：`add` / `remove` / `menu` / `recommend`；菜单存在本机 `runtime/menu.json`，重启不丢。
- 菜单是主人自己的，每台机器一份；不要替他编菜名，菜单里有什么就从什么里挑。
