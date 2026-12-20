# Migrating to LumiView 0.2.0

LumiView 0.2.0 brings the refreshed native window/WebView stack, the TypeScript
JS client, two-phase graceful shutdown, event and `Window` API changes, and
explicit `serve`/plugin imports, together with a compatibility layer for 0.1.x
code. This guide covers the full upgrade from 0.1.x to 0.2.0, including all
breaking API and behavioral changes in the 0.2.0 line.

There are two kinds of changes:

- **Deprecated compatibility paths** — the old name still works in 0.2.0 and emits a
  warning. These are planned for removal in 0.3.0 or later; update new code now.
- **Structural changes** — the semantics or lifecycle changed, so the code must be
  updated. No alias can preserve the old behavior.

You can surface Python warnings with:

```bash
python -W always::DeprecationWarning app.py
```

The legacy JavaScript global logs a one-time `console.warn` when first accessed.

---

## 1. Deprecated aliases (old code keeps working for now)

### Window methods

| 0.1.x API | 0.2.0 API | Notes |
|---|---|---|
| `win.set_size(w, h)` | `win.set_inner_size(w, h)` | The old name emits `DeprecationWarning`. |
| `win.minimize(flag=True)` | `win.set_minimized(flag)` | |
| `win.set_maximize(flag=True)` | `win.set_maximized(flag=True)` | |
| `win.set_enable(enabled)` | `win.set_enabled(enabled)` | Windows only. |
| `win.focus(flag=True)` / `win.set_focused(flag)` | `win.focus()` | Passing `flag` is deprecated. `flag=False` always was a no-op (tao has no unfocus operation) and remains a no-op with a warning. |
| `win.set_background_color(r, g, b[, a])` | `win.set_background_color((r, g, b, a))` | Legacy positional and `r=`/`g=`/`b=`/`a=` keyword forms still work with a warning. |

### Import paths

The adapters and plugins now live in dedicated submodules:

```python
# 0.1.x (still works in 0.2.0, with DeprecationWarning)
from lumiview.serve import Static, WSGI, ASGI
from lumiview.plugins import WindowControls

# 0.2.0 (preferred)
from lumiview.serve.static import Static
from lumiview.serve.wsgi import WSGI
from lumiview.serve.asgi import ASGI
from lumiview.plugins.window_controls import WindowControls
```

`lumiview.serve` still exports the core protocol types (`Request`, `Response`,
`Serve`, `RespondFn`, `Handler`) without warning.

A bare `import lumiview` no longer loads `plugins` or `utils` and no longer exposes
them as module attributes; `__all__` also no longer lists `serve`, `plugins` or
`utils`. Import the submodule explicitly (`import lumiview.utils`, or
`from lumiview import plugins`) instead of relying on `lumiview.utils` /
`lumiview.plugins` after a bare import.

### JavaScript global

The old `window.lumiview` global is still installed by the injected client. It is
read-only, warns once, and forwards to `window.__LUMIVIEW__`, which is planned for removal in 0.3.0:

```js
// 0.1.x (deprecated, still works in 0.2.0)
window.lumiview.invoke("greet", { name: "LumiView" });
window.lumiview.window.minimize();

// 0.2.0
window.__LUMIVIEW__.invoke("greet", { name: "LumiView" });
window.__LUMIVIEW__.plugins.window.minimize();
```

The legacy `.window` namespace maps to `window.__LUMIVIEW__.plugins.window`.

---

## 2. Structural changes (code must be updated)

### App lifecycle and shutdown

- `AppState.STARTING` and `AppState.STOPPING` were removed. The state machine is now
  only `CREATED -> RUNNING -> STOPPED`; use `app.state`, `app.is_running` and
  `app.is_stopped`.
- `AppEvent.AppCloseEvent` was removed. Use the two-phase events instead:
  - `AppEvent.CloseRequestedEvent` — dispatched while windows, WebViews, menus and
    trays are still alive; call `event.prevent()` to cancel the exit.
  - `AppEvent.ClosedEvent(exit_code=...)` — dispatched after native resources have
    been released; it cannot be prevented.
- `AppClosedError()` no longer accepts an `app_name` argument.
- An unhandled exception in the `app.run(entry)` entry point now forces an exit with
  code `1` (close negotiation is skipped).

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

Only events derived from `WindowPreventableEvent` / `AppPreventableEvent` expose
`prevent()` and `prevented`; non-preventable events no longer have those attributes.

### `Task` is no longer a Future subclass

`Task` now composes an internal `concurrent.futures.Future` instead of inheriting
from it. `isinstance(task, concurrent.futures.Future)` is no longer true, and a
`Task` can no longer be passed directly to `asyncio.wrap_future()`,
`concurrent.futures.wait()`, or `concurrent.futures.as_completed()`.
Completion is internal, so `Task.set_result()` and `Task.set_exception()` are no
longer exposed.

Continue using `await task`, `task.result()`, `task.exception()`, `task.on_done()`,
`task.on_exception()`, `task.with_timeout()`, `task.done()`, `task.cancel()`,
`task.cancelled()`, and `task.add_done_callback()`; callbacks still receive the
`Task` itself.

Cancelling an `await` or `with_timeout()` waiter no longer cancels the source
`Task`. For thread-pool tasks, `Task.cancel()` forwards to the underlying
`Future` when it has not started yet; already-running work may continue while
the handle is marked cancelled.

### Removed raw input and loop-phase events

To avoid high-frequency GIL acquisitions, these events were removed:

- `MouseInputEvent`, `CursorMovedEvent`, `MouseWheelEvent`, `KeyboardInputEvent`,
  `ModifiersChangedEvent`, `CursorEnteredEvent`, `CursorLeftEvent`
- `AppEvent.NewEventsEvent`, `AppEvent.MainEventsClearedEvent`,
  `AppEvent.RedrawEventsClearedEvent`
- `_core` types `ModifiersState`, `KeyLocation`, `StartCause`

Handle keyboard, mouse and pointer input in the page with DOM events. The remaining
high-level events (`DragEvent`, `FocusedEvent`, `TouchEvent`, the `AppEvent.Device*`
family, etc.) are still available. If you relied on the loop-phase events, replace
them with async tasks, timers, or page-side `requestAnimationFrame`.

### Window API and behavior

- `win._id` is now `win.id`. There is no deprecated alias for the old private name.
- Platform-specific methods are now present on every platform; on an unsupported
  platform they return a failed `Task` (`NotImplementedError`) instead of raising
  `AttributeError` on attribute access. Check the `Task` result or `sys.platform`.
- In `WindowOptions(untrusted=True)` mode, `win.emit()` now returns a failed `Task`
  (`RuntimeError`) instead of a successful `Task` resolving to `None`.
- When `WindowOptions(bridge=None)` is used in trusted mode, a default `Bridge` is
  attached, the client is injected, and plugin lifecycle hooks run. Unknown commands
  are still rejected. If you need no client or IPC parsing, use `untrusted=True`.
- `WSGI(..., max_workers=...)` is deprecated and ignored. Configure the shared
  thread pool with `App(max_workers=...)` instead.

### JavaScript client and plugins

- `window.__LUMIVIEW__` is the client object. Its core methods are read-only, and the
  object is installed non-enumerable and non-writable.
- The old internal `_dispatchResponse` / `_dispatchEvent` hooks were unified into
  `window.__LUMIVIEW__.dispatch(message)`. This matters only if custom injected
  scripts called those internal methods.
- `WindowControls` now creates its JavaScript API under
  `window.__LUMIVIEW__.plugins.<mount-name>` (default `window`). The old
  `window.lumiview.window.*` path works through the 0.2.0 alias, but update it.
- The `lumiview` npm package is a typed facade over the already-injected client, not
  a second client instance.

### Native dependencies and platform support

- The native stack is now `wryview ~= 0.6.1` (wry 0.58.2), `tao 0.38`, `gtk 0.19`,
  `muda 0.22`, and `tray-icon 0.28`. The wryview build enables `linux-body` and
  `mac-proxy`; prebuilt wheels include these versions and `pip` resolves `wryview`
  automatically.
- **Windows 7 is no longer supported** (the native stack uses `windows-rs` 0.62 /
  `webview2-com` 0.39). Windows 10/11 with WebView2 is the supported configuration.
- Building from source, including building from the sdist, requires **Rust 1.92+**.
  Wheel users do not need a Rust toolchain.
- Prebuilt wheels cover Linux x86_64 / aarch64, Windows x64 / x86, and macOS
  arm64 / x86_64.
- Linux wheels require **WebKitGTK 4.1 (2.40+)**. This also provides custom-protocol
  request bodies.
- On macOS, `WindowOptions(proxy=...)` requires **macOS 14+**.
- **Known issue:** on Windows shutdown, logoff, or restart, `tao` handles
  `WM_ENDSESSION` by calling `process::exit(0)`. Graceful close handlers
  (`CloseRequestedEvent` / `ClosedEvent`) and Python cleanup may not run in that
  case. Save work continuously rather than relying solely on shutdown handlers.

---

## 3. Upgrade checklist

1. Install the new version and run the app with warnings visible:

   ```bash
   pip install -U "lumiview==0.2.0"
   python -W always::DeprecationWarning app.py
   ```

2. Search the codebase for removed or deprecated API names:

   ```text
   AppCloseEvent
   AppState.STARTING / AppState.STOPPING
   MouseInputEvent / KeyboardInputEvent / MouseWheelEvent
   ModifiersChangedEvent / CursorMovedEvent / CursorEnteredEvent / CursorLeftEvent
   NewEventsEvent / MainEventsClearedEvent / RedrawEventsClearedEvent
   Window._id
   set_size / minimize / set_maximize / set_enable / set_focused
   focus(False) / focus(flag=...)
   set_background_color(  # positional or r=/g=/b=/a= form
   window.lumiview
   from lumiview.serve import Static / WSGI / ASGI
   from lumiview.plugins import WindowControls
   ```

3. Replace structural uses (`AppCloseEvent`, removed events, `_id`, platform error
   handling, `bridge=None` assumptions, `Task` Future interop) using the examples above.
4. Update page JavaScript from `window.lumiview` to `window.__LUMIVIEW__` and from
   `window.lumiview.window.*` to `window.__LUMIVIEW__.plugins.window.*`.
5. Run the test suite; warnings that remain point to deprecated paths that can be
   migrated before 0.3.0.

For the current API, see the [lifecycle and events](lifecycle-and-events.md),
[window and appearance](window-and-appearance.md),
[Bridge and JS client](bridge-and-js-client.md), and
[serve protocols](serve-protocols.md) guides.
