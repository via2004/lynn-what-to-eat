# 今天吃什么 · what_to_eat

一个很小的小灵 Node：记下你喜欢吃的菜，不知道吃什么的时候让它随机挑一个，
最近三次推荐过的尽量不重复；重启之后菜单还在。

## 命令

| 命令 | 作用 |
| --- | --- |
| `add(name)` | 往菜单里加一道菜 |
| `remove(name)` | 删掉一道菜 |
| `menu()` | 看菜单和最近三次推荐 |
| `recommend()` | 随机推荐一个（尽量避开最近三次） |

## 页面

节点会起一个本地页面并作为 `webview` 服务宣告出去，小灵的屏上会出现
「今天吃什么」窗口：能看菜单、加菜、点 × 删菜，点中间按钮就随机挑一个。

## 数据与配置

- 菜单和最近推荐存在 `runtime/menu.json`（不进版本），重启不丢。
- `WHAT_TO_EAT_DATA` 可以改数据文件路径；`WHAT_TO_EAT_PORT` 可以指定页面端口
  （默认 0 = 临时端口，不抢固定端口）。
- 依赖只有 Python 标准库与 `ghoshell_moss`，不需要额外安装。

## 测试

```bash
.venv/bin/python -m pytest nodes/what_to_eat/tests -q
```
