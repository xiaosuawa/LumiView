# 迁移到 LumiView 0.2.0

LumiView 0.2.0 带来刷新后的原生窗口/WebView 依赖栈、新的 TypeScript JS 客户端、
两阶段优雅退出、事件与 `Window` API 调整，以及显式的 `serve`/插件导入结构，同时
为 0.1.x 代码提供兼容层。本指南覆盖从 0.1.x 到 0.2.0 的完整升级，包括 0.2.0
系列中的全部破坏性 API 与行为变更。

变更分为两类：

- **弃用兼容路径** — 旧名称在 0.2.0 中仍可用，但会发出警告。这些别名计划在 0.3.0
  或后续版本移除，请尽快在新代码中改用新 API。
- **结构性变更** — 语义或生命周期已经改变，必须修改代码；旧别名无法保留原有行为。

可以通过下面的命令显示 Python 警告：

```bash
python -W always::DeprecationWarning app.py
```

旧的 JavaScript 全局对象在首次访问时会输出一次 `console.warn`。

---

## 1. 弃用别名（旧代码暂时仍可运行）

### Window 方法

| 0.1.x API | 0.2.0 API | 说明 |
|---|---|---|
| `win.set_size(w, h)` | `win.set_inner_size(w, h)` | 旧名称会发出 `DeprecationWarning`。 |
| `win.minimize(flag=True)` | `win.set_minimized(flag)` | |
| `win.set_maximize(flag=True)` | `win.set_maximized(flag=True)` | |
| `win.set_enable(enabled)` | `win.set_enabled(enabled)` | 仅 Windows。 |
| `win.focus(flag=True)` / `win.set_focused(flag)` | `win.focus()` | 传入 `flag` 已弃用。`flag=False` 从来都是空操作（tao 没有 unfocus 操作），现在仍为空操作并发出警告。 |
| `win.set_background_color(r, g, b[, a])` | `win.set_background_color((r, g, b, a))` | 旧的位置参数和 `r=`/`g=`/`b=`/`a=` 关键字形式仍可用，但会发出警告。 |

### 导入路径

适配器和插件现在位于各自的子模块：

```python
# 0.1.x（0.2.0 中仍可用，但发出 DeprecationWarning）
from lumiview.serve import Static, WSGI, ASGI
from lumiview.plugins import WindowControls

# 0.2.0（推荐）
from lumiview.serve.static import Static
from lumiview.serve.wsgi import WSGI
from lumiview.serve.asgi import ASGI
from lumiview.plugins.window_controls import WindowControls
```

`lumiview.serve` 仍会无警告地导出核心协议类型（`Request`、`Response`、`Serve`、
`RespondFn`、`Handler`）。

裸 `import lumiview` 不再加载 `plugins` 或 `utils`，也不再将它们暴露为模块属性；
`__all__` 也不再包含 `serve`/`plugins`/`utils`。请显式导入子模块（例如
`import lumiview.utils` 或 `from lumiview import plugins`），不要依赖裸导入后的
`lumiview.utils` / `lumiview.plugins` 属性。

### JavaScript 全局对象

注入客户端仍会安装旧的 `window.lumiview` 全局对象。它是只读的，首次访问时警告一次，
并转发到 `window.__LUMIVIEW__`，该别名计划在0.3.0 移除：

```js
// 0.1.x（已弃用，0.2.0 中仍可用）
window.lumiview.invoke("greet", { name: "LumiView" });
window.lumiview.window.minimize();

// 0.2.0
window.__LUMIVIEW__.invoke("greet", { name: "LumiView" });
window.__LUMIVIEW__.plugins.window.minimize();
```

旧的 `.window` 命名空间映射到 `window.__LUMIVIEW__.plugins.window`。

---

## 2. 结构性变更（必须修改代码）

### App 生命周期与退出

- 移除了 `AppState.STARTING` 和 `AppState.STOPPING`。状态机现在只有
  `CREATED -> RUNNING -> STOPPED`；请使用 `app.state`、`app.is_running` 和
  `app.is_stopped`。
- 移除了 `AppEvent.AppCloseEvent`。请改用两阶段事件：
  - `AppEvent.CloseRequestedEvent` — 窗口、WebView、菜单和托盘仍然存活时派发；
    调用 `event.prevent()` 可以取消退出。
  - `AppEvent.ClosedEvent(exit_code=...)` — 原生资源释放后派发；无法阻止。
- `AppClosedError()` 不再接受 `app_name` 参数。
- `app.run(entry)` 的入口函数抛出未捕获异常时，现在会以退出码 `1` 强制退出（跳过关闭协商）。

```python
# 0.1.x
@app.on(AppEvent.AppCloseEvent)
async def on_close(event):
    await cleanup()

# 0.2.0
@app.on(AppEvent.CloseRequestedEvent)
async def on_close_requested(event):
    if not await can_close():
        event.prevent()

@app.on(AppEvent.ClosedEvent)
async def on_closed(event):
    await cleanup()
    print("exit code:", event.exit_code)
```

只有继承自 `WindowPreventableEvent` / `AppPreventableEvent` 的事件才有
`prevent()` 和 `prevented`；不可阻止的事件不再提供这些属性。

### `Task` 不再是 `Future` 子类

`Task` 现在组合一个内部的 `concurrent.futures.Future`，不再继承它。
`isinstance(task, concurrent.futures.Future)` 不再为真，也不能再把 `Task` 直接传给
`asyncio.wrap_future()`、`concurrent.futures.wait()` 或
`concurrent.futures.as_completed()`。完成操作是内部实现，因此
`Task.set_result()` 与 `Task.set_exception()` 也不再暴露。

继续使用 `await task`、`task.result()`、`task.exception()`、`task.on_done()`、
`task.on_exception()`、`task.with_timeout()`、`task.done()`、`task.cancel()`、
`task.cancelled()` 和 `task.add_done_callback()`；回调函数收到的仍然是 `Task`
本身。

取消一个 `await` 或 `with_timeout()` 等待器不再取消源 `Task`。对于线程池任务，
`Task.cancel()` 会在底层 `Future` 尚未开始时转发取消；已经运行的工作可能继续执行，
但句柄会被标记为已取消。

### 移除的原始输入事件与循环阶段事件

为了减少高频 GIL 获取，以下事件已被移除：

- `MouseInputEvent`、`CursorMovedEvent`、`MouseWheelEvent`、`KeyboardInputEvent`、
  `ModifiersChangedEvent`、`CursorEnteredEvent`、`CursorLeftEvent`
- `AppEvent.NewEventsEvent`、`AppEvent.MainEventsClearedEvent`、
  `AppEvent.RedrawEventsClearedEvent`
- `_core` 类型 `ModifiersState`、`KeyLocation`、`StartCause`

键盘、鼠标和指针输入请在页面中用 DOM 事件处理。其余高层事件（`DragEvent`、
`FocusedEvent`、`TouchEvent`、`AppEvent.Device*` 系列等）仍然可用。如果代码依赖
循环阶段事件，请改用异步任务、定时器或页面侧的 `requestAnimationFrame`。

### Window API 与行为

- `win._id` 已改为 `win.id`。旧的私有名称没有弃用别名。
- 平台专属方法现在在所有平台都存在；在不支持的平台上，它们返回失败的 `Task`
  （`NotImplementedError`），而不是在访问属性时抛出 `AttributeError`。请检查
  `Task` 结果或 `sys.platform`。
- 在 `WindowOptions(untrusted=True)` 模式下，`win.emit()` 现在返回失败的 `Task`
  （`RuntimeError`），而不是成功完成并解析为 `None` 的 `Task`。
- 可信模式下使用 `WindowOptions(bridge=None)` 时，现在会附加默认 `Bridge`、注入
  客户端并执行插件生命周期钩子；未知命令仍会被拒绝。如果不需要客户端或 IPC 解析，
  请使用 `untrusted=True`。
- `WSGI(..., max_workers=...)` 已弃用并被忽略。请用 `App(max_workers=...)` 配置
  共享线程池。

### JavaScript 客户端与插件

- `window.__LUMIVIEW__` 是客户端对象。其核心方法只读，对象以不可枚举、不可覆盖的
  方式安装。
- 旧的内部方法 `_dispatchResponse` / `_dispatchEvent` 统一为
  `window.__LUMIVIEW__.dispatch(message)`。只有调用过这些内部方法的自定义注入脚本
  需要修改。
- `WindowControls` 现在把 JavaScript API 放在
  `window.__LUMIVIEW__.plugins.<挂载名>` 下（默认 `window`）。旧的
  `window.lumiview.window.*` 路径可通过 0.2.0 的别名继续使用，但建议更新。
- `lumiview` npm 包是已注入客户端的类型化门面，不是第二个客户端实例。

### 原生依赖与平台支持

- 原生依赖栈现在为 `wryview ~= 0.6.1`（wry 0.58.2）、`tao 0.38`、`gtk 0.19`、
  `muda 0.22` 与 `tray-icon 0.28`。wryview 构建启用了 `linux-body` 与 `mac-proxy`；
  预编译 wheel 已包含这些版本，`pip` 会自动解析 `wryview`。
- **不再支持 Windows 7**（原生栈使用 `windows-rs` 0.62 / `webview2-com` 0.39）。
  支持的配置为带有 WebView2 的 Windows 10/11。
- 从源码构建（包括从 sdist 构建）需要 **Rust 1.92+**。wheel 用户无需 Rust 工具链。
- 预编译 wheel 覆盖 Linux x86_64 / aarch64、Windows x64 / x86、macOS arm64 / x86_64。
- Linux wheel 需要 **WebKitGTK 4.1（2.40+）**；该版本同时提供自定义协议请求体支持。
- macOS 上 `WindowOptions(proxy=...)` 需要 **macOS 14+**。
- **已知问题：** Windows 关机、注销或重启时，`tao` 会在处理 `WM_ENDSESSION` 时
  调用 `process::exit(0)`。此时优雅关闭处理器（`CloseRequestedEvent` /
  `ClosedEvent`）和 Python 清理可能不会执行。请持续保存工作，不要只依赖关机回调。

---

## 3. 升级检查清单

1. 安装新版本，并带着警告运行应用：

   ```bash
   pip install -U "lumiview==0.2.0"
   python -W always::DeprecationWarning app.py
   ```

2. 在代码库中搜索已移除或已弃用的 API 名称：

   ```text
   AppCloseEvent
   AppState.STARTING / AppState.STOPPING
   MouseInputEvent / KeyboardInputEvent / MouseWheelEvent
   ModifiersChangedEvent / CursorMovedEvent / CursorEnteredEvent / CursorLeftEvent
   NewEventsEvent / MainEventsClearedEvent / RedrawEventsClearedEvent
   Window._id
   set_size / minimize / set_maximize / set_enable / set_focused
   focus(False) / focus(flag=...)
   set_background_color(  # 位置参数或 r=/g=/b=/a= 形式
   window.lumiview
   from lumiview.serve import Static / WSGI / ASGI
   from lumiview.plugins import WindowControls
   ```

3. 按照上面的示例替换结构性用法（`AppCloseEvent`、已移除事件、`_id`、平台错误处理、
   `bridge=None` 相关假设、`Task` 的 Future 互操作）。
4. 将页面 JavaScript 从 `window.lumiview` 更新为 `window.__LUMIVIEW__`，从
   `window.lumiview.window.*` 更新为 `window.__LUMIVIEW__.plugins.window.*`。
5. 运行测试套件；剩余的警告会指出应在 0.3.0 之前迁移的弃用路径。

当前 API 请参阅[生命周期与事件](lifecycle-and-events.zh.md)、
[窗口管理与原生外观](window-and-appearance.zh.md)、
[JS ↔ Python 通信](bridge-and-js-client.zh.md)和
[Serve 自定义协议](serve-protocols.zh.md)。
