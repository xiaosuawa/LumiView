"""menu: native menu attachment is observable through the OS.

Windows exposes the window's HMENU via ``GetMenu``; macOS exposes
``NSApp.mainMenu``; Linux has no window menu bar, so the scenario only checks
that the native menu tree was materialized (it is used by tray menus).
"""

from __future__ import annotations

import sys

from lumiview import App, Menu, MenuItem, Submenu, Window, WindowOptions


async def _entry() -> None:
    from _os_probe import (
        macos_main_menu_titles,
        windows_menu_titles,
    )

    app = App.get()
    menu = await Menu.create(
        items=[
            Submenu(
                text="CustomMenu",
                items=[MenuItem(text="Open", id="menu-smoke-open")],
            )
        ]
    )

    if sys.platform == "win32":
        win = await Window.create(
            WindowOptions(html="<html></html>", visible=False)
        )
        await win.wait_loaded(timeout=20)
        await menu.attach_to_window(win)
        hwnd = await win.native_handle()
        titles = await app.call_on_main(lambda: windows_menu_titles(hwnd))
        assert "CustomMenu" in titles, titles
        await menu.remove_from_window(win)
        assert await app.call_on_main(lambda: windows_menu_titles(hwnd)) == []
        await win.close()
    elif sys.platform == "darwin":
        await menu.install_nsapp()
        titles = await app.call_on_main(macos_main_menu_titles)
        assert "CustomMenu" in titles, titles
    else:
        # No window menu bar on Linux; the native tree is still materialized
        # for tray menus (exercised by tray_smoke).
        assert menu._inner is not None

    app.exit(0)


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)
    code = app.run(_entry)
    sys.exit(code if code is not None else 0)


if __name__ == "__main__":
    sys.exit(main())
