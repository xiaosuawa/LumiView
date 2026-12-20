"""tray: creating a tray icon reaches the platform tray implementation.

Windows and macOS report the icon bounds through the OS; the Linux tray backend
does not expose bounds, so there the scenario checks creation, visibility
changes, menu attachment and clean removal.
"""

from __future__ import annotations

import asyncio
import sys

from lumiview import App, Menu, MenuItem, Submenu, TrayIcon, TrayIconOptions


async def _entry() -> None:
    app = App.get()
    menu = await Menu.create(
        items=[
            Submenu(
                text="Tray",
                items=[MenuItem(text="Quit", id="tray-smoke-quit")],
            )
        ]
    )
    icon = (bytes([0x33, 0x99, 0xEE, 0xFF] * (16 * 16)), 16, 16)
    tray = await TrayIcon.create(
        TrayIconOptions(
            id="lumiview-tray-smoke",
            icon=icon,
            tooltip="LumiView tray smoke",
            menu=menu,
        )
    )
    assert tray.id == "lumiview-tray-smoke"
    if sys.platform in ("win32", "darwin"):
        rect = None
        for _ in range(20):
            rect = await tray.rect()
            if rect is not None and rect[2] > 0:
                break
            await asyncio.sleep(0.1)
        assert rect is not None and rect[2] > 0, rect
        # Some macOS runner menu bars report a zero-height status-item window;
        # a non-zero width still proves the OS located the icon.
        assert rect[3] >= 0, rect
    else:
        assert await tray.rect() is None

    await tray.set_visible(False)
    await tray.set_visible(True)
    await tray.close()
    assert tray._tray is None
    app.exit(0)


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)
    code = app.run(_entry)
    sys.exit(code if code is not None else 0)


if __name__ == "__main__":
    sys.exit(main())
