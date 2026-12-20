# NiceGUI inside LumiView

[NiceGUI](https://nicegui.io/) is a Python web UI framework with its own local
HTTP and WebSocket server. LumiView provides the native window, menus, tray and
system WebView. Because LumiView's custom-protocol adapters do not proxy
WebSocket traffic, NiceGUI's server runs on a localhost port instead of through
`lumiview://`.

The example runs uvicorn's server on LumiView's asyncio loop rather than in a
separate thread. That keeps a single event loop, exposes uvicorn's startup
state, and lets the server shut down cleanly when the last LumiView window
closes.

## Runnable example

See [`examples/nicegui_app.py`](../examples/nicegui_app.py):

```bash
pip install "lumiview>=0.2.0" "nicegui>=2.0"
python examples/nicegui_app.py
```

## Integration pattern

NiceGUI is mounted on a small FastAPI app with `ui.run_with()`:

```python
def create_fastapi_app() -> FastAPI:
    fastapi_app = FastAPI()
    ui.run_with(fastapi_app, title="NiceGUI + LumiView")

    @ui.page("/")
    def index() -> None:
        ui.label("Hello from NiceGUI")

    return fastapi_app
```

The example subclasses `uvicorn.Server` to signal when startup has completed:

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

From the LumiView entry point:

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

## Important details

- **Run on LumiView's event loop** — `server.serve()` runs as an asyncio task on
  the same loop as `App.run()`. No extra thread is needed. Uvicorn skips its
  signal handlers there, leaving LumiView in control of the process.
- **Pre-bind the socket** — `uvicorn.Config(..., port=0)` plus
  `config.bind_socket()` picks a free port before startup begins and avoids a
  bind-then-close race.
- **Wait for `server.started`** — the custom `startup()` method sets a
  `ready` event. After that, check `server.started` so a failed startup is not
  mistaken for a running server.
- **Keep a reference to `server_task`** — the event loop only keeps weak
  references to asyncio tasks. `server_task` is also what shutdown awaits.
- **Stop through `should_exit`** — setting `server.should_exit = True` lets
  uvicorn's serve loop run its normal shutdown path. Avoid calling
  `server.shutdown()` directly while that loop is still active.
- **Stop on `AppEvent.ClosedEvent`** — this fires after the native windows have
  closed and before LumiView cancels remaining asyncio tasks, which is the right
  point to stop the server.
- **Bind to localhost** — use `host="127.0.0.1"` unless you explicitly want
  other machines to access the UI.

## Optional loading page

If you want the native window to appear immediately while NiceGUI starts, open
a local loading page through LumiView's `Static` adapter, then navigate to the
NiceGUI server once it is ready:

```python
from lumiview.serve.static import Static

win = await Window.create(
    WindowOptions(
        title="My app",
        source=Static("assets"),  # contains loadingPage.html
        url="lumiview://app/loadingPage.html",
    )
)
# Start NiceGUI, wait for server.ready, then:
win.load_url(f"http://127.0.0.1:{sock.getsockname()[1]}")
```

## Lifecycle

A single NiceGUI server can serve one or more LumiView windows; each window
gets its own page session. Closing the last LumiView window dispatches
`AppEvent.ClosedEvent`, where the handler sets `should_exit` and awaits the
server task.
