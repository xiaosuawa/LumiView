"""System tray icons (tray-icon).

Options are pure data; the native icon is created on the main thread with
``await TrayIcon.create(options)`` and removed by dropping it or
:meth:`TrayIcon.close`.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from lumiview._core import TaoTrayIcon
from lumiview._utils import main_thread
from lumiview.app import App

_log = logging.getLogger("lumiview.tray")

if TYPE_CHECKING:
    from lumiview.menu import Menu
    from lumiview.window import _IconSource


def _auto_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


@dataclass(kw_only=True)
class TrayIconOptions:
    """Options for creating a :class:`TrayIcon`.

    On Linux the tooltip is unsupported and the menu cannot be replaced after
    creation.
    """

    icon: "_IconSource"
    """Raw RGBA bytes ``(rgba_bytes, width, height)``, a file path, or a
    PIL image (same accepted forms as :class:`~lumiview.window.WindowOptions`
    icon inputs)."""
    id: str | None = None
    tooltip: str | None = None
    menu: "Menu | None" = None
    menu_on_left_click: bool = True
    menu_on_right_click: bool = True
    icon_as_template: bool = False
    """macOS: draw the icon as a template image (auto light/dark)."""


class TrayIcon:
    """A system tray icon (create with ``await TrayIcon.create``)."""

    def __init__(self) -> None:
        raise RuntimeError("Use 'await TrayIcon.create(TrayIconOptions(...))' instead")

    _tray: TaoTrayIcon | None = None
    _id: str = ""

    @property
    def id(self) -> str:
        """The tray icon id (as passed at construction)."""
        return self._id

    @classmethod
    @main_thread
    def create(cls, options: TrayIconOptions) -> "TrayIcon":
        """Create the tray icon on the main thread."""
        app = App.get()
        if options.menu is not None:
            options.menu._materialize()
        rgba, width, height = _load_icon(options.icon)
        tray = cls.__new__(cls)
        tray._id = options.id or _auto_id("tray")
        tray._tray = TaoTrayIcon(
            id=tray._id,
            icon=rgba,
            icon_width=width,
            icon_height=height,
            tooltip=options.tooltip,
            menu=options.menu._inner if options.menu is not None else None,
            menu_on_left_click=options.menu_on_left_click,
            menu_on_right_click=options.menu_on_right_click,
            icon_as_template=options.icon_as_template,
        )
        app._register_tray(tray)
        _log.info("Tray icon created (id=%s)", tray._id)
        return tray

    def _release_native(self) -> None:
        """Drop the native tray handle (main thread only)."""
        self._tray = None

    @main_thread
    def close(self) -> None:
        """Remove the icon from the system tray (native handle is
        dropped on the main thread)."""
        app = App.get()
        app._unregister_tray(self)
        self._tray = None
        _log.debug("Tray icon removed (id=%s)", self._id)

    @main_thread
    def set_tooltip(self, tooltip: str | None) -> None:
        """Replace the tooltip (``None`` removes it)."""
        if self._tray is not None:
            self._tray.set_tooltip(tooltip)

    @main_thread
    def set_visible(self, visible: bool) -> None:
        """Show or hide the icon."""
        if self._tray is not None:
            self._tray.set_visible(visible)

    @main_thread
    def rect(self) -> tuple[float, float, float, float] | None:
        """Return the OS-reported icon bounds ``(x, y, width, height)`` in
        physical pixels, or ``None`` when the platform cannot report it
        (Linux) or the icon is closed."""
        if self._tray is None:
            return None
        return self._tray.rect()

    def __repr__(self) -> str:
        return f"TrayIcon(id={self._id!r})"


def _load_icon(icon: "_IconSource") -> tuple[bytes, int, int]:
    """Resolve icon input to ``(rgba_bytes, width, height)`` (Pillow for paths/images)."""
    from lumiview.window import _load_icon as _window_load_icon

    return _window_load_icon(icon)
