"""macOS: ``App.run()`` installs the default application menu.

The regression was invisible to Python-level tests: ``install_nsapp()`` returned
a failed Task during startup, so AppKit never received the menu. This scenario
asks AppKit directly what NSApp's main menu contains.
"""

from __future__ import annotations

import sys

from lumiview import App


async def _entry() -> None:
    from _os_probe import macos_main_menu_titles, macos_submenu_titles

    app = App.get()
    titles = await app.call_on_main(macos_main_menu_titles)
    assert len(titles) >= 3, f"NSApp.mainMenu has no default menu: {titles!r}"
    assert "Edit" in titles and "Window" in titles, titles

    application_items = await app.call_on_main(lambda: macos_submenu_titles(0))
    assert "Quit" in application_items, application_items
    app.exit(0)


def main() -> int:
    if sys.platform != "darwin":
        return 0

    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)
    code = app.run(_entry)
    assert code == 0, f"run() returned {code}"
    return 0


if __name__ == "__main__":
    sys.exit(main())
