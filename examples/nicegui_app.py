"""
nicegui_app.py — Run a NiceGUI page inside a LumiView window.

LumiView owns the native window. NiceGUI's FastAPI app is served by a local
uvicorn server; the window loads that server's URL once it is listening.

Run:
    pip install "lumiview>=0.2.0" "nicegui>=2.0"
    python examples/nicegui_app.py
"""

import asyncio
import socket

import uvicorn
import sys
from fastapi import FastAPI
from nicegui import ui

from lumiview import App, AppEvent, Window, WindowOptions


def create_fastapi_app() -> FastAPI:
    """Build the ASGI application that serves the NiceGUI page."""
    fastapi_app = FastAPI()
    ui.run_with(
        fastapi_app,
        title="NiceGUI + LumiView",
        show_welcome_message=False,
    )

    @ui.page("/")
    def index() -> None:
        with ui.column().classes("absolute-center items-center gap-6 px-6"):
            with ui.row().classes("items-center gap-3"):
                ui.icon("layers", size="44px").classes("text-indigo-400")
                ui.label("LumiView × NiceGUI").classes(
                    "text-4xl font-bold tracking-tight"
                )
            ui.label("A native desktop shell for NiceGUI apps").classes(
                "text-lg text-slate-400"
            )

            with ui.card().classes(
                "w-80 rounded-2xl border border-slate-700 "
                "bg-slate-900/80 p-6 shadow-2xl"
            ):
                ui.label("Interactive demo").classes(
                    "text-xs font-semibold uppercase tracking-[0.2em] text-slate-400"
                )
                counter = {"value": 0}
                display = ui.label("0").classes(
                    "my-2 text-6xl font-black text-indigo-400"
                )

                def increment() -> None:
                    counter["value"] += 1
                    display.set_text(str(counter["value"]))

                ui.button(
                    "Click me",
                    icon="touch_app",
                    on_click=increment,
                ).classes(
                    "w-full"
                ).props("unelevated rounded color=primary")

            ui.label("Native window · System WebView · Pure Python UI").classes(
                "text-xs text-slate-500"
            )

    return fastapi_app


class _Server(uvicorn.Server):
    def __init__(self, config: uvicorn.Config) -> None:
        super().__init__(config)
        self.ready = asyncio.Event()

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        try:
            await super().startup(sockets=sockets)
        finally:
            self.ready.set()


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
        await server_task
        raise RuntimeError("NiceGUI server failed to start")

    async def shutdown_server(_) -> None:
        server.should_exit = True
        await server_task

    app.on(AppEvent.ClosedEvent, shutdown_server)

    win = await Window.create(
        WindowOptions(
            title="NiceGUI + LumiView",
            url=f"http://127.0.0.1:{sock.getsockname()[1]}",
            width=960,
            height=640,
        )
    )
    await win.wait_loaded()
    print("NiceGUI server is ready — close the window to exit.")


app = App(name="NiceGUI+LumiView")


if __name__ == "__main__":
    app.run(main)
