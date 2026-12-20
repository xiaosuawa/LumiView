"""lumiview — tao windows + wryview WebView, async-first and thread-safe.

from lumiview import App, Window, WindowOptions

app = App(name="MyApp")
app.run(main)
"""

from lumiview._core import (
    ActivationPolicy,
    AttentionType,
    CursorIcon,
    ElementState,
    Monitor,
    MouseButton,
    ProgressState,
    ResizeDirection,
    ScrollDeltaKind,
    Theme,
    TouchPhase,
    VibrancyMaterial,
    VideoMode,
    WindowEffect,
    WindowHandleKind,
)
from lumiview._utils import Subscription
from lumiview.app import App, AppClosedError, AppState, WindowClosedError
from lumiview.bridge import Bridge, BridgeError
from lumiview.events import (
    AppBaseEvent,
    AppEvent,
    AppPreventableEvent,
    DragDropEvent,
    Event,
    WindowBaseEvent,
    WindowEvent,
    WindowPreventableEvent,
)
from lumiview.menu import (
    CheckMenuItem,
    Menu,
    MenuItem,
    PredefinedMenuItem,
    Submenu,
)
from lumiview.scope import BridgeContext, InitContext, Plugin, Scope, ScopePermission
from lumiview.task import Task, TaskDeadlockError, task
from lumiview.tray import TrayIcon, TrayIconOptions
from lumiview.window import (
    CloseBehavior,
    TitleBarOptions,
    WebContext,
    Window,
    WindowOptions,
)

__version__ = "0.2.0"

__all__ = [
    "App",
    "AppState",
    "AppClosedError",
    "WindowClosedError",
    "WebContext",
    "Window",
    "WindowOptions",
    "TitleBarOptions",
    "CloseBehavior",
    "WindowEffect",
    "ResizeDirection",
    "Theme",
    "CursorIcon",
    "AttentionType",
    "VibrancyMaterial",
    "ProgressState",
    "Monitor",
    "VideoMode",
    "WindowHandleKind",
    "Menu",
    "MenuItem",
    "Submenu",
    "CheckMenuItem",
    "PredefinedMenuItem",
    "TrayIcon",
    "TrayIconOptions",
    "ActivationPolicy",
    "Event",
    "WindowEvent",
    "WindowBaseEvent",
    "WindowPreventableEvent",
    "AppEvent",
    "AppBaseEvent",
    "AppPreventableEvent",
    "DragDropEvent",
    "Subscription",
    "MouseButton",
    "ElementState",
    "ScrollDeltaKind",
    "TouchPhase",
    "Bridge",
    "BridgeError",
    "Scope",
    "Plugin",
    "ScopePermission",
    "BridgeContext",
    "InitContext",
    "task",
    "Task",
    "TaskDeadlockError",
]
