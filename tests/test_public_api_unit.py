"""Public surface: Subscription registration, window identity, JS evaluation, menu views."""

from __future__ import annotations

import asyncio
import gc
import logging
import threading
from types import SimpleNamespace

import pytest

from lumiview import (
    App,
    AppState,
    CloseBehavior,
    Subscription,
    Task,
    Window,
    WindowClosedError,
)
from lumiview.events import WindowEvent
from lumiview.menu import Menu, MenuItem, Submenu


def test_app_state_has_no_exit_phase():
    """A pending exit is a flag, not a phase: the app keeps running."""
    assert [state.name for state in AppState] == ["CREATED", "RUNNING", "STOPPED"]


def test_is_running_and_is_stopped_follow_the_state():
    """The two booleans are pure sugar over the monotonic phase."""
    app = object.__new__(App)
    for state, running, exited in (
        (AppState.CREATED, False, False),
        (AppState.RUNNING, True, False),
        (AppState.STOPPED, False, True),
    ):
        app._state = state
        assert app.is_running is running, state
        assert app.is_stopped is exited, state


def test_a_committed_exit_keeps_the_request_latched():
    """Only ``prevent()`` releases the latch — a commit must leave it set."""
    app = object.__new__(App)
    app._name = "test"
    app._state = AppState.RUNNING
    app._exit_code = 0
    app._exit_requested = threading.Event()
    app._forced_exit = False
    app._handlers = {}
    app._handlers_lock = threading.Lock()
    app._async_loop = None
    app._proxy = None

    asyncio.run(app._negotiate_exit(3))

    assert app._exit_requested.is_set()
    assert app._exit_code == 3

    # First request wins: a later one is ignored without touching the code.
    app.exit(9)
    assert app._exit_code == 3


def test_exit_without_a_loop_still_records_the_code():
    """The no-asyncio fallback must latch the request and keep the exit code."""
    app = object.__new__(App)
    app._name = "test"
    app._state = AppState.RUNNING
    app._exit_code = 0
    app._exit_requested = threading.Event()
    app._async_loop = None
    app._proxy = None

    app.exit(3)

    assert app._exit_requested.is_set()
    assert app._exit_code == 3

    # A later request is ignored; a stopped app ignores it entirely.
    app._state = AppState.STOPPED
    app.exit(9)
    assert app._exit_code == 3


def test_subscription_cancel_unregisters():
    handlers: dict = {}
    sub = Subscription(handlers, WindowEvent.TitleChangedEvent, None, threading.Lock())

    @sub
    def handler(event):
        return None

    assert len(handlers[WindowEvent.TitleChangedEvent]) == 1

    sub.cancel()
    assert handlers[WindowEvent.TitleChangedEvent] == []

    sub.cancel()  # idempotent


def test_window_identity_is_read_only():
    window = object.__new__(Window)
    window._win_id = 7
    window._closed = False
    window._bridge = None

    assert window.id == 7
    assert window.is_closed is False
    assert window.bridge is None

    try:
        window.bridge = object()  # type: ignore[misc]
    except AttributeError:
        pass
    else:
        raise AssertionError("Window.bridge must be read-only")


def test_scope_emit_observes_a_failed_emit_task(caplog):
    from lumiview.scope import Scope

    class FakeWindow:
        def emit(self, event, payload):
            return Task._failed(ValueError("window closed"))

    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        Scope("ns").emit("changed", window=FakeWindow())
        gc.collect()

    assert not [
        record for record in caplog.records if "never retrieved" in record.getMessage()
    ]


def test_window_controls_observes_a_failed_emit_task(caplog):
    from lumiview.plugins.window_controls import WindowControls

    class FakeWindow:
        def emit(self, event, payload):
            return Task._failed(ValueError("window closed"))

    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        WindowControls()._emit_maximized(FakeWindow())
        gc.collect()

    assert not [
        record for record in caplog.records if "never retrieved" in record.getMessage()
    ]


def test_window_close_handlers_done_returns_after_teardown(monkeypatch):
    window = object.__new__(Window)
    window._close_lock = threading.Lock()
    window._close_pending = True
    window._closed = True
    window._window = None
    window._win_id = 1
    window._close_behavior = CloseBehavior.Close

    def fail(*args, **kwargs):
        raise AssertionError("a closed window must not be closed again")

    monkeypatch.setattr(Window, "close", fail)
    monkeypatch.setattr(Window, "hide", fail)

    window._on_close_handlers_done(SimpleNamespace(prevented=False))

    assert window._close_pending is False


def test_menu_items_view_and_item_copy():
    menu = Menu.default_app_menu()
    assert isinstance(menu.items, tuple)
    assert len(menu.items) == 3

    item = MenuItem(text="a", on_activate=lambda event: None)
    clone = item.copy(text="b", enabled=False)
    assert clone.text == "b"
    assert clone.enabled is False
    # copy() keeps id and handlers; dataclasses.replace() does not.
    assert clone.id == item.id
    assert clone._activate_callbacks == item._activate_callbacks


def _running_app(monkeypatch) -> App:
    app = object.__new__(App)
    app._state = AppState.RUNNING
    app._main_tid = threading.get_ident()
    monkeypatch.setattr(App, "_instance", app)
    return app


def test_call_on_main_runs_inline_before_run_on_main_thread(monkeypatch):
    app = object.__new__(App)
    app._state = AppState.CREATED
    app._main_tid = threading.get_ident()
    monkeypatch.setattr(App, "_instance", app)

    handle = app.call_on_main(lambda: 42)

    assert handle.done()
    assert handle.result() == 42


def test_call_on_main_from_another_thread_before_run_fails(monkeypatch):
    app = object.__new__(App)
    app._state = AppState.CREATED
    app._main_tid = threading.get_ident()
    monkeypatch.setattr(App, "_instance", app)
    seen: list[Task[int]] = []

    def worker():
        seen.append(app.call_on_main(lambda: 42))

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()

    assert len(seen) == 1
    assert isinstance(seen[0].exception(), RuntimeError)


def test_call_on_main_before_run_fails_even_on_main_thread(monkeypatch):
    app = object.__new__(App)
    app._state = AppState.CREATED
    app._main_tid = None
    monkeypatch.setattr(App, "_instance", app)

    handle = app.call_on_main(lambda: 42)

    assert isinstance(handle.exception(), RuntimeError)


def test_submenu_materialize_does_not_duplicate_children(monkeypatch):
    app = _running_app(monkeypatch)
    app._menu_items = {}

    class FakeSubmenu:
        def __init__(self, **kwargs):
            self.items = []

        def append(self, item):
            self.items.append(item)

    class FakeItem:
        def __init__(self, **kwargs):
            pass

    import lumiview.menu as menu_module

    monkeypatch.setattr(menu_module, "TaoSubmenu", FakeSubmenu)
    monkeypatch.setattr(menu_module, "TaoMenuItem", FakeItem)

    menu = Submenu(
        text="File",
        items=[MenuItem(text="Open", id="open-materialize-once")],
    )

    first = Menu._materialize_item(menu)
    second = Menu._materialize_item(menu)

    assert first is second
    assert len(first.items) == 1


class _FailingMenu:
    def append(self, item: object) -> None:
        raise RuntimeError("native append failed")

    def insert(self, item: object, position: int) -> None:
        raise RuntimeError("native insert failed")

    def remove(self, item: object) -> None:
        raise RuntimeError("native remove failed")


@pytest.mark.parametrize("method", ["append", "insert"])
def test_submenu_keeps_python_items_when_native_edit_fails(monkeypatch, method):
    _running_app(monkeypatch)
    monkeypatch.setattr(Menu, "_materialize_item", staticmethod(lambda item: object()))
    submenu = Submenu(text="File")
    submenu._inner = _FailingMenu()  # type: ignore[assignment]
    item = MenuItem(text="Open", id=f"open-{method}")

    with pytest.raises(RuntimeError, match="native"):
        if method == "append":
            submenu.append(item).result()
        else:
            submenu.insert(item, 0).result()

    assert submenu.items == []


def test_submenu_keeps_python_items_when_native_remove_fails(monkeypatch):
    _running_app(monkeypatch)
    submenu = Submenu(text="File")
    submenu._inner = _FailingMenu()  # type: ignore[assignment]
    item = MenuItem(text="Open", id="open-remove")
    item._inner = object()  # type: ignore[assignment]
    submenu.items.append(item)

    with pytest.raises(RuntimeError, match="native"):
        submenu.remove(item).result()

    assert submenu.items == [item]


@pytest.mark.parametrize("method", ["append", "insert"])
def test_menu_keeps_python_items_when_native_edit_fails(monkeypatch, method):
    _running_app(monkeypatch)
    monkeypatch.setattr(Menu, "_materialize_item", staticmethod(lambda item: object()))
    monkeypatch.setattr(Menu, "_materialize", lambda self: _FailingMenu())
    menu = Menu.__new__(Menu)
    menu._items = []
    menu._inner = None
    item = MenuItem(text="Open", id=f"root-open-{method}")

    with pytest.raises(RuntimeError, match="native"):
        if method == "append":
            menu.append(item).result()
        else:
            menu.insert(item, 0).result()

    assert menu._items == []


def test_menu_keeps_python_items_when_native_remove_fails(monkeypatch):
    _running_app(monkeypatch)
    monkeypatch.setattr(Menu, "_materialize", lambda self: _FailingMenu())
    menu = Menu.__new__(Menu)
    menu._inner = None
    item = MenuItem(text="Open", id="root-open-remove")
    item._inner = object()  # type: ignore[assignment]
    menu._items = [item]

    with pytest.raises(RuntimeError, match="native"):
        menu.remove(item).result()

    assert menu._items == [item]


def test_app_window_snapshot_and_lookup():
    app = object.__new__(App)
    app._windows = {7: "window"}
    app._windows_lock = threading.Lock()

    assert app.windows == ("window",)
    assert app.get_window(7) == "window"
    assert app.get_window(8) is None


def test_on_registers_a_handler_without_calling_the_subscription():
    """``on(event, handler)`` is the imperative form; the decorator form stays."""
    window = object.__new__(Window)
    window._handlers = {}
    window._handlers_lock = threading.Lock()
    window._drag_enabled = False

    def handler(event):
        return None

    def where(event):
        return True

    sub = window.on(WindowEvent.TitleChangedEvent, handler, where=where)

    assert window._handlers[WindowEvent.TitleChangedEvent] == [(handler, where)]

    sub.cancel()
    assert window._handlers[WindowEvent.TitleChangedEvent] == []


def test_eval_js_fails_without_subscribing_when_the_window_is_closed():
    window = object.__new__(Window)
    window._win_id = 7
    window._closed = True
    window._handlers = {}
    window._handlers_lock = threading.Lock()
    window._drag_enabled = False

    handle = window.eval_js("1 + 1")

    assert handle.done()
    assert isinstance(handle.exception(), WindowClosedError)
    # A closed window cannot emit ClosedEvent again: no handler is left behind.
    assert window._handlers == {}


def test_eval_js_drops_the_close_watcher_once_the_task_settles(monkeypatch):
    """The WebView may vanish before the page answers — the watcher is the fallback."""
    from lumiview.app import App as AppClass

    app = object.__new__(AppClass)
    app._state = AppState.RUNNING
    app._main_tid = threading.get_ident()
    monkeypatch.setattr(AppClass, "_instance", app)

    window = object.__new__(Window)
    window._win_id = 7
    window._closed = False
    window._webview = None
    window._handlers = {}
    window._handlers_lock = threading.Lock()
    window._drag_enabled = False

    handle = window.eval_js("1 + 1")

    assert isinstance(handle.exception(), WindowClosedError)
    assert window._handlers[WindowEvent.ClosedEvent] == []
