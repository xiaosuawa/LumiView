"""System-API probes used by the platform smoke scenarios.

Only test scenarios import this module. Every function loads its platform
library lazily, so importing it on another OS is harmless.
"""

from __future__ import annotations

import ctypes
import ctypes.util


# ── Windows ─────────────────────────────────────────────────────────────────


def windows_window_state(hwnd: int) -> tuple[bool, bool, str]:
    """Return ``(is_window, is_visible, title)`` for a Win32 HWND."""

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.IsWindow.argtypes = [ctypes.c_void_p]
    user32.IsWindow.restype = ctypes.c_int
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    user32.IsWindowVisible.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_int,
    ]
    user32.GetWindowTextW.restype = ctypes.c_int

    handle = ctypes.c_void_p(hwnd)
    buffer = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(handle, buffer, len(buffer))
    return (
        bool(user32.IsWindow(handle)),
        bool(user32.IsWindowVisible(handle)),
        buffer.value,
    )


def windows_menu_titles(hwnd: int) -> list[str]:
    """Return the top-level menu item titles attached to a Win32 HWND."""

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetMenu.argtypes = [ctypes.c_void_p]
    user32.GetMenu.restype = ctypes.c_void_p
    user32.GetMenuItemCount.argtypes = [ctypes.c_void_p]
    user32.GetMenuItemCount.restype = ctypes.c_int
    user32.GetMenuStringW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_wchar_p,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    user32.GetMenuStringW.restype = ctypes.c_int

    menu = user32.GetMenu(ctypes.c_void_p(hwnd))
    if not menu:
        return []
    titles: list[str] = []
    for index in range(user32.GetMenuItemCount(menu)):
        buffer = ctypes.create_unicode_buffer(512)
        user32.GetMenuStringW(menu, index, buffer, len(buffer), 0x400)  # MF_BYPOSITION
        titles.append(buffer.value.replace("&", ""))
    return titles


# ── macOS / AppKit ──────────────────────────────────────────────────────────


_MACOS_LIBS: tuple[ctypes.CDLL, ctypes.CDLL, object, object] | None = None


def _macos_libs():
    """Load AppKit + the Objective-C runtime once and return messaging helpers."""

    global _MACOS_LIBS
    if _MACOS_LIBS is None:
        objc = ctypes.CDLL(
            ctypes.util.find_library("objc") or "/usr/lib/libobjc.A.dylib"
        )
        appkit = ctypes.CDLL(
            ctypes.util.find_library("AppKit")
            or "/System/Library/Frameworks/AppKit.framework/AppKit"
        )
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        send_address = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value

        def selector(name: str):
            return objc.sel_registerName(name.encode())

        def send(restype, *argtypes):
            return ctypes.CFUNCTYPE(
                restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes
            )(send_address)

        _MACOS_LIBS = (objc, appkit, selector, send)
    return _MACOS_LIBS[0], _MACOS_LIBS[1], _MACOS_LIBS[2], _MACOS_LIBS[3]


def _macos_nsstring(send, selector, obj) -> str | None:
    if not obj:
        return None
    raw = send(ctypes.c_char_p)(obj, selector("UTF8String"))
    return raw.decode("utf-8") if raw else ""


def _macos_menu_titles(send, selector, menu) -> list[str]:
    if not menu:
        return []
    count = send(ctypes.c_long)(menu, selector("numberOfItems"))
    titles: list[str] = []
    for index in range(count):
        item = send(ctypes.c_void_p, ctypes.c_long)(
            menu, selector("itemAtIndex:"), index
        )
        title = _macos_nsstring(
            send, selector, send(ctypes.c_void_p)(item, selector("title"))
        )
        titles.append(title or "")
    return titles


def macos_main_menu_titles() -> list[str]:
    """Return the top-level NSApp menu titles (AppKit system API)."""

    objc, _appkit, selector, send = _macos_libs()
    app = send(ctypes.c_void_p)(
        objc.objc_getClass(b"NSApplication"), selector("sharedApplication")
    )
    menu = send(ctypes.c_void_p)(app, selector("mainMenu"))
    return _macos_menu_titles(send, selector, menu)


def macos_submenu_titles(index: int) -> list[str]:
    """Return the item titles of the top-level menu at *index*."""

    objc, _appkit, selector, send = _macos_libs()
    app = send(ctypes.c_void_p)(
        objc.objc_getClass(b"NSApplication"), selector("sharedApplication")
    )
    menu = send(ctypes.c_void_p)(app, selector("mainMenu"))
    item = send(ctypes.c_void_p, ctypes.c_long)(
        menu, selector("itemAtIndex:"), index
    )
    submenu = send(ctypes.c_void_p)(item, selector("submenu"))
    return _macos_menu_titles(send, selector, submenu)


def macos_view_window_state(view_address: int) -> tuple[bool, str]:
    """Return ``(is_visible, title)`` of the NSWindow containing an NSView."""

    _objc, _appkit, selector, send = _macos_libs()
    view = ctypes.c_void_p(view_address)
    window = send(ctypes.c_void_p)(view, selector("window"))
    if not window:
        return False, ""
    visible = bool(send(ctypes.c_byte)(window, selector("isVisible")))
    title = _macos_nsstring(
        send, selector, send(ctypes.c_void_p)(window, selector("title"))
    )
    return visible, title or ""


# ── Linux / X11 ─────────────────────────────────────────────────────────────


def linux_x11_window_state(xid: int) -> tuple[bool, int, int, str | None]:
    """Return ``(exists, width, height, title)`` for an X11 window id."""

    lib = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    lib.XOpenDisplay.restype = ctypes.c_void_p
    lib.XGetGeometry.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint),
    ]
    lib.XGetGeometry.restype = ctypes.c_int
    lib.XFetchName.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_char_p),
    ]
    lib.XFetchName.restype = ctypes.c_int
    lib.XFree.argtypes = [ctypes.c_void_p]
    lib.XFree.restype = ctypes.c_int
    lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
    lib.XCloseDisplay.restype = ctypes.c_int

    display = lib.XOpenDisplay(None)
    if not display:
        return False, 0, 0, None
    try:
        root = ctypes.c_ulong()
        x = ctypes.c_int()
        y = ctypes.c_int()
        width = ctypes.c_uint()
        height = ctypes.c_uint()
        border = ctypes.c_uint()
        depth = ctypes.c_uint()
        exists = bool(
            lib.XGetGeometry(
                display,
                xid,
                ctypes.byref(root),
                ctypes.byref(x),
                ctypes.byref(y),
                ctypes.byref(width),
                ctypes.byref(height),
                ctypes.byref(border),
                ctypes.byref(depth),
            )
        )
        name = ctypes.c_char_p()
        has_name = lib.XFetchName(display, xid, ctypes.byref(name))
        title = (
            name.value.decode("utf-8", "replace")
            if has_name and name.value
            else None
        )
        if name.value:
            lib.XFree(ctypes.cast(name, ctypes.c_void_p))
        return exists, int(width.value), int(height.value), title
    finally:
        lib.XCloseDisplay(display)
