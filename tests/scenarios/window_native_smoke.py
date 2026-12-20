"""window/webview: a real visible native window hosts a loaded WebView.

``window_html_eval_js`` proves the page side; this scenario additionally asks
the OS window system whether the window exists, is visible and has the right
title (where the platform API exposes one).
"""

from __future__ import annotations

import sys

from lumiview import App, Window, WindowHandleKind, WindowOptions

TITLE = "LumiView Native Window Smoke"


async def _entry() -> None:
    from _os_probe import (
        linux_x11_window_state,
        macos_view_window_state,
        windows_window_state,
    )

    app = App.get()
    win = await Window.create(
        WindowOptions(
            title=TITLE,
            width=360,
            height=240,
            html="<html><body><h1 id='x'>native</h1></body></html>",
        )
    )
    await win.wait_loaded(timeout=20)
    assert "native" in str(await win.eval_js("document.getElementById('x').textContent"))
    assert await win.is_visible()

    handle = await win.native_handle()
    kind = await win.native_handle_kind()
    if kind == WindowHandleKind.Win32:
        exists, visible, title = await app.call_on_main(
            lambda: windows_window_state(handle)
        )
        assert exists and visible, (exists, visible)
        assert title == TITLE, title
    elif kind == WindowHandleKind.AppKit:
        visible, title = await app.call_on_main(
            lambda: macos_view_window_state(handle)
        )
        assert visible, "NSView's window is not visible"
        assert title == TITLE, title
    elif kind == WindowHandleKind.X11:
        exists, width, height, _title = await app.call_on_main(
            lambda: linux_x11_window_state(handle)
        )
        assert exists and width > 0 and height > 0, (exists, width, height)
    elif kind == WindowHandleKind.Wayland:
        # The handle is a wl_surface, not a toplevel id we can query without
        # speaking the Wayland protocol; visibility was checked above.
        pass
    else:
        raise AssertionError(f"unexpected native handle kind: {kind!r}")

    await win.close()
    assert win.is_closed
    app.exit(0)


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)
    code = app.run(_entry)
    sys.exit(code if code is not None else 0)


if __name__ == "__main__":
    sys.exit(main())
