<p align="center">
  <h1 align="center">LumiView</h1>
  <p align="center">
    <strong>Pythonic 的 WebView 桌面App开发框架 — 轻量、开箱即用、异步优先。</strong>
  </p>
  <p align="center">
    <a href="https://pypi.org/project/lumiview/"><img src="https://img.shields.io/pypi/v/lumiview?label=pypi" alt="PyPI"></a>
    <a href="https://pypi.org/project/lumiview/"><img src="https://img.shields.io/pypi/pyversions/lumiview" alt="Python versions"></a>
    <a href="https://www.npmjs.com/package/lumiview"><img src="https://img.shields.io/npm/v/lumiview?label=npm" alt="npm"></a>
    <a href="https://github.com/xiaosuawa/LumiView/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/lumiview" alt="License: MPL-2.0"></a>
    <a href="https://github.com/xiaosuawa/LumiView/actions/workflows/test.yml"><img src="https://github.com/xiaosuawa/LumiView/actions/workflows/test.yml/badge.svg" alt="CI"></a>
  </p>
  <p align="center">
    <a href="README.md">English</a>
  </p>
</p>

---

> ⚠️ **早期开发阶段 — API 可能变动**
>
> LumiView 目前处于 **alpha** 阶段。API 已可用但**尚未完全稳定**——仍在持续添加功能，1.0 之前方法名、参数结构和导入路径仍可能调整。1.0 之前我们不承诺稳定的 API 或严格的语义化版本。升级时请关注发行版说明和[迁移指南](docs/migration-0.2.zh.md)。
>
> **欢迎早期体验者！** 尝试用它构建应用，然后告诉我们哪里好用、哪里不好用。你的反馈将直接塑造最终的稳定 API。

---

## LumiView 是什么？

LumiView 是一个专注于系统 WebView 的 App 开发框架。底层封装了 [tao](https://github.com/tauri-apps/tao) 和 wry (基于 [wryview](https://github.com/xiaosuawa/wryview))，上层提供简洁开箱即用的 async-first Python API 。

### 架构

```mermaid
flowchart TB
    subgraph py["Python 层"]
        direction LR
        App ~~~ Window ~~~ Bridge ~~~ Task["Task[T]"] ~~~ Serve
    end

    subgraph rust["Rust 层 (PyO3)"]
        TaoWindow ~~~ EventLoop
    end

    subgraph plat["平台 WebView"]
        direction LR
        Win["Windows: WebView2"] ~~~ Mac["macOS: WKWebView"] ~~~ Linux["Linux: WebKitGTK"]
    end

    py --> rust --> plat
```

**线程模型：** 主线程（事件循环 + 原生操作）→ 异步线程（asyncio + 用户协程）→ 线程池（同步代码）。

## 文档

建议先从[文档导航](docs/README.zh.md)和其中的「3 分钟建立心智模型」开始，再按章节深入：

- [快速入门](docs/getting-started.zh.md) — 安装、异步/同步最小应用、`WindowOptions`、多窗口共享上下文与日志
- [架构与并发模型](docs/architecture-and-concurrency.zh.md) — 分层架构、线程模型、`Task[T]`、死锁防护与第三方 GUI 集成
- [生命周期与事件系统](docs/lifecycle-and-events.zh.md) — `AppState`、两阶段优雅退出、可阻止事件与一次性等待
- [窗口管理与原生外观](docs/window-and-appearance.zh.md) — 窗口几何、无边框标题栏、原生特效与 WebView 能力
- [JS ↔ Python 通信](docs/bridge-and-js-client.zh.md) — Bridge、`window.__LUMIVIEW__`、类型化命令与安全模式
- [插件与权限系统](docs/plugins-and-permissions.zh.md) — `Scope` 命令树、`ScopePermission` 权限链与自定义插件
- [Serve 自定义协议](docs/serve-protocols.zh.md) — 通过 `lumiview://` 运行 `Static`、`Handler`、`WSGI` 与 `ASGI`
- [原生菜单与系统托盘](docs/menus-and-tray.zh.md) — 菜单树、快捷键、托盘图标与 close-to-tray
- [在 LumiView 中使用 NiceGUI](docs/nicegui.zh.md) — 在 LumiView 的事件循环中通过本地 uvicorn 服务 NiceGUI
- [迁移到 0.2.0](docs/migration-0.2.zh.md) — 废弃别名、结构性变更与 0.1.x 升级检查清单

> 英文版见 [README.md](README.md)（文档为 `docs/*.md`）。

## 安装

```bash
pip install lumiview        # Python 运行时
npm install lumiview        # 可选：随前端打包的类型化 JS 客户端
```

提供 Linux（x86_64、aarch64）、Windows（x64、x86）和 macOS（arm64、x86_64）的预编译 wheel。

## 快速开始

```python
from lumiview import App, Window

app = App(name="HelloLumiView")

async def main():
    win = await Window.create(
        title="Hello LumiView!",
        url="https://example.com",
        width=900, height=640,
        devtools=True,
    )
    await win.wait_loaded()
    title = await win.eval_js("document.title")
    print(f"Page title: {title}")

app.run(main)
```

## 核心特性

- **🧵 统一 async/sync** — 所有跨线程/异步操作返回 `Task`。`await`、`.result()` 或 `.on_done()`，同一套 API，自由选择。
- **⏳ 事件过滤与一次性等待** — `where=` 谓词、`wait_for()` / `wait_loaded()`、可取消的 `Subscription`，以及页面 → Python 的 `WindowEvent.JsEvent`。
- **🌉 JS ↔ Python Bridge** — Python 函数通过 `window.__LUMIVIEW__.invoke()` 暴露给 JS。无需 HTTP 服务器，无需手动序列化；给打包前端的类型化客户端已发布到 npm：[`lumiview`](https://www.npmjs.com/package/lumiview)。
- **🪟 原生窗口效果** — Acrylic、Mica、Vibrancy `window-vibrancy`。
- **🎨 自定义标题栏** — 声明式 `data-lumiview-drag-region` 拖动区域 + 内置 `__LUMIVIEW__.plugins.window.*` JS API（最小化/最大化/关闭）。
- **📋 原生菜单** — 条目 `on_activate` 回调 + 全局 `MenuItemActivatedEvent`；macOS 默认应用菜单自动安装，Windows 支持窗口菜单栏。
- **🎛️ 系统托盘** — 跨平台托盘图标，支持右键菜单与点击事件；close-to-tray 模式。
- **📁 静态服务 & WSGI & ASGI** — 可直接加载本地文件、代理到 WSGI 应用（Flask、Django 等），或运行 FastAPI/Starlette 应用，无需外部服务器。

可运行代码见 [`examples/`](examples/) 目录。

## 日志

LumiView 使用标准 `logging` 配置输出到 `lumiview` logger 树。需要查看内部诊断信息时，调高 `lumiview` logger 的级别即可：

```python
import logging

logging.getLogger("lumiview").setLevel(logging.INFO)   # 生命周期事件
logging.getLogger("lumiview").setLevel(logging.DEBUG)  # + 调度 / 事件派发详情
```

**报告 Bug 时请附上 DEBUG 级别的日志输出**，它通常能直接定位问题。参见 [CONTRIBUTING.md](CONTRIBUTING.md#-bug-reports)。

## 示例

| 示例 | 内容 |
|---|---|
| [`hello_world.py`](examples/hello_world.py) | 最简应用 — 创建窗口、`wait_loaded()`、加载 URL（异步） |
| [`hello_world_sync.py`](examples/hello_world_sync.py) | 同上，使用 `.result()` — 纯同步写法 |
| [`bridge_demo.py`](examples/bridge_demo.py) | JS ↔ Python IPC — sync/async 命令、错误处理 |
| [`multi_window.py`](examples/multi_window.py) | 多窗口 + 共享 WebContext + 应用窗口注册表 |
| [`custom_titlebar.py`](examples/custom_titlebar.py) | 无系统标题栏 + 原生效果 + 拖动区域 |
| [`events.py`](examples/events.py) | App/Window 事件、JS→Python `JsEvent`、一次性等待、Python→JS `emit` |
| [`fastapi_demo.py`](examples/fastapi_demo.py) | FastAPI 通过 ``source=ASGI(...)`` 运行 |
| [`django_demo.py`](examples/django_demo.py) | Django 通过 ``source=WSGI(...)`` 运行 — 模板渲染、表单 POST、JSON API |
| [`nicegui_app.py`](examples/nicegui_app.py) | 由 uvicorn 提供 NiceGUI 并加载到 LumiView 窗口 |
| [`menu.py`](examples/menu.py) | 原生菜单 — 加速键、`on_activate` 回调、macOS 应用菜单 / Windows 窗口菜单栏 |
| [`tray.py`](examples/tray.py) | 系统托盘 — close-to-tray 模式、托盘右键菜单 |

## 开发状态

- [x] 窗口管理 (TaoWindow + Window)
- [x] WebView 嵌入 (wryview)
- [x] JS ↔ Python Bridge (invoke/emit/listen IPC)
- [x] TypeScript 页面客户端（`js/`）已发布为 npm 包 [`lumiview`](https://www.npmjs.com/package/lumiview)
- [x] 事件类体系 (WindowEvent / AppEvent)
- [x] 事件过滤、一次性等待与可取消订阅
- [x] 统一 async/sync `Task` 接口
- [x] 静态文件服务 + WSGI 代理
- [x] ASGI 适配 (FastAPI, Starlette 等)
- [x] 原生窗口效果 (Acrylic / Mica / Vibrancy)
- [x] 自定义标题栏
- [x] 原生菜单 (muda)
- [x] 系统托盘 (tray-icon)
- [x] abi3 + cp314t + abi3.abi3t wheel 构建（CPython 3.11+ / free-threaded 3.14+）
- [ ] API 稳定化
- [ ] 完整文档站点

## 参与贡献

这是一个早期项目——**你的反馈至关重要**。

受个人时间所限，部分功能可能无法及时完成，欢迎各位通过 PR 等贡献方式一同实现。

- 🐛 [报告 Bug](https://github.com/xiaosuawa/LumiView/issues)（最好附上 DEBUG 日志，见[日志](#日志)）
- 💡 [分享想法](https://github.com/xiaosuawa/LumiView/discussions)
- 🔧 [贡献指南](CONTRIBUTING.md)

在提交 PR 之前请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)——API 仍处于不稳定阶段，重大变更需要先讨论。

## License

Copyright (c) 2026 Xiaosu.

Distributed under the terms of the [Mozilla Public License Version 2.0](https://github.com/xiaosuawa/LumiView/blob/main/LICENSE).
