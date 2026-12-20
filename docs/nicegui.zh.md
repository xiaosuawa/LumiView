# 在 LumiView 中使用 NiceGUI

[NiceGUI](https://nicegui.io/) 是一个自带本地 HTTP 与 WebSocket 服务器的 Python
Web UI 框架。LumiView 提供原生窗口、菜单、托盘与系统 WebView。由于 LumiView 的
自定义协议适配器不代理 WebSocket，NiceGUI 服务器保留在本地端口，而不是通过
`lumiview://` 提供。

示例让 uvicorn 服务器运行在 LumiView 的 asyncio 事件循环上，而不是额外开线程。
这样只有一个事件循环，可以直接读取 uvicorn 的启动状态，并在最后一个 LumiView
窗口关闭时干净地停止服务器。

## 可运行示例

参见 [`examples/nicegui_app.py`](../examples/nicegui_app.py)：

```bash
pip install "lumiview>=0.2.0" "nicegui>=2.0"
python examples/nicegui_app.py
```

## 集成方式

示例通过 `ui.run_with()` 把 NiceGUI 挂到一个小型 FastAPI 应用上：

```python
def create_fastapi_app() -> FastAPI:
    fastapi_app = FastAPI()
    ui.run_with(fastapi_app, title="NiceGUI + LumiView")

    @ui.page("/")
    def index() -> None:
        ui.label("Hello from NiceGUI")

    return fastapi_app
```

示例继承 `uvicorn.Server`，在启动完成后发出信号：

```python
class _Server(uvicorn.Server):
    def __init__(self, config: uvicorn.Config) -> None:
        super().__init__(config)
        self.ready = asyncio.Event()

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        try:
            await super().startup(sockets=sockets)
        finally:
            self.ready.set()
```

在 LumiView 入口中：

```python
app = App(name="NiceGUI+LumiView")


async def main() -> None:
    config = uvicorn.Config(
        create_fastapi_app(),
        host="127.0.0.1",
        port=0,
        log_level="warning",
        access_log=False,
    )
    sock = config.bind_socket()
    server = _Server(config)
    server_task = asyncio.create_task(server.serve(sockets=[sock]))

    await server.ready.wait()
    if not server.started:
        if server_task.done():
            server_task.result()
        raise RuntimeError("NiceGUI server failed to start")

    async def shutdown_server(_) -> None:
        server.should_exit = True
        await server_task

    app.on(AppEvent.ClosedEvent, shutdown_server)

    win = await Window.create(
        WindowOptions(
            title="NiceGUI + LumiView",
            url=f"http://127.0.0.1:{sock.getsockname()[1]}",
        )
    )
    await win.wait_loaded()
```

## 关键细节

- **运行在 LumiView 的事件循环上** — `server.serve()` 作为 asyncio task 与
  `App.run()` 共用同一个循环，不需要额外线程。uvicorn 在非主线程时会跳过自己的
  信号处理器，进程信号仍由 LumiView 管理。
- **预先绑定 socket** — `uvicorn.Config(..., port=0)` 配合
  `config.bind_socket()` 在启动前选好端口，避免“先绑定再关闭”的竞态。
- **等待 `server.started`** — 自定义 `startup()` 设置 `ready` 事件；随后再检查
  `server.started`，避免启动失败却被当作已经启动。
- **通过 `should_exit` 停止** — 设置 `server.should_exit = True`，让 uvicorn 的
  serve 循环走正常关闭流程；不要在循环仍运行时直接调用 `server.shutdown()`。
- **在 `AppEvent.ClosedEvent` 中停止** — 此时原生窗口已关闭，而 LumiView 尚未取消
  剩余 asyncio 任务，是停止服务器的合适时机。
- **只监听 localhost** — 除非明确需要其他机器访问，否则使用
  `host="127.0.0.1"`。

## 可选启动加载页

如果希望 NiceGUI 启动期间原生窗口立即出现，可以先通过 LumiView 的 `Static`
适配器打开本地加载页，等服务器就绪后再导航到 NiceGUI：

```python
from lumiview.serve.static import Static

win = await Window.create(
    WindowOptions(
        title="My app",
        source=Static("assets"),  # 包含 loadingPage.html
        url="lumiview://app/loadingPage.html",
    )
)
# 启动 NiceGUI，等待 server.ready 后：
win.load_url(f"http://127.0.0.1:{sock.getsockname()[1]}")
```

## 生命周期

一个 NiceGUI 服务器可以服务一个或多个 LumiView 窗口；每个窗口会获得独立的
页面会话。关闭最后一个 LumiView 窗口会派发 `AppEvent.ClosedEvent`，处理器设置
`should_exit` 并等待服务器任务结束。
