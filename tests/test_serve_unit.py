"""Serve adapter regressions: shutdown races and thread-pool ownership."""

from __future__ import annotations

import asyncio
import gc
import warnings

import pytest

from lumiview.app import App, AppState
from lumiview.serve import Handler, Request
from lumiview.serve.asgi import ASGI
from lumiview.serve.base import Serve
from lumiview.serve.static import Static
from lumiview.serve import wsgi as wsgi_module
from lumiview.serve.wsgi import WSGI
from lumiview.window import _make_protocol_handler


def _request(path: str = "/") -> Request:
    return Request(
        method="GET",
        url=f"lumiview://app{path}",
        path=path,
        query="",
        headers=[],
        body=b"",
    )


def test_asgi_call_answers_when_the_loop_is_closed(monkeypatch):
    """Scheduling on a closed loop must still answer the request and must
    not leak the coroutine."""
    loop = asyncio.new_event_loop()
    loop.close()

    # Only the attributes ASGI touches: the closed loop and the scheduler
    # helpers from the real App class.
    app = object.__new__(App)
    app._async_loop = loop
    app._state = AppState.RUNNING
    monkeypatch.setattr(App, "get", classmethod(lambda cls: app))

    adapter = ASGI(lambda scope, receive, send: None)
    responses: list[int] = []

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        adapter(_request(), lambda status, headers, body: responses.append(status))
        gc.collect()

    assert responses == [503]
    assert not [w for w in caught if "never awaited" in str(w.message)]


def test_asgi_answers_503_before_the_loop_exists(monkeypatch):
    app = object.__new__(App)
    app._async_loop = None
    app._state = AppState.RUNNING
    monkeypatch.setattr(App, "get", classmethod(lambda cls: app))

    responses: list[int] = []
    ASGI(lambda scope, receive, send: None)(
        _request(), lambda status, headers, body: responses.append(status)
    )

    assert responses == [503]


def test_static_ignores_registry_mime_for_javascript(tmp_path, monkeypatch):
    (tmp_path / "app.js").write_text("export default 1;", encoding="utf-8")
    import lumiview.serve.static as static_module

    monkeypatch.setattr(
        static_module.mimetypes, "guess_type", lambda path: ("text/plain", None)
    )
    responses: list[tuple[int, list[tuple[str, str]], bytes]] = []
    Static(tmp_path)(
        _request("/app.js"),
        lambda status, headers, body: responses.append((status, headers, body)),
    )

    assert responses[0][0] == 200
    assert dict(responses[0][1])["Content-Type"] == "text/javascript"


def test_asgi_rejects_oversized_response_while_sending():
    """The limit is enforced as chunks arrive, not after joining all of them."""

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send(
            {"type": "http.response.body", "body": b"a" * 8, "more_body": True}
        )
        await send(
            {"type": "http.response.body", "body": b"b" * 8, "more_body": False}
        )

    responses: list[tuple[int, bytes]] = []
    adapter = ASGI(app, max_body=8)
    asyncio.run(
        adapter._execute(
            _request(),
            lambda status, headers, body: responses.append((status, body)),
        )
    )

    assert responses == [(500, b"Response too large")]


# ---------------------------------------------------------------------------
# WSGI — the App owns the pool now
# ---------------------------------------------------------------------------


class _RecordingPool:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def submit(self, fn, *args):
        self.calls.append((fn, args))


def _app_with_pool(pool, *, state=AppState.RUNNING) -> App:
    app = object.__new__(App)
    app._threadpool = pool
    app._state = state
    app._async_loop = None
    return app


def test_wsgi_submits_to_the_app_pool(monkeypatch):
    pool = _RecordingPool()
    app = _app_with_pool(pool)
    monkeypatch.setattr(App, "get", classmethod(lambda cls: app))

    WSGI(lambda environ, start_response: [])(
        _request(), lambda status, headers, body: None
    )

    assert len(pool.calls) == 1


def test_wsgi_answers_503_when_the_app_is_gone(monkeypatch):
    app = _app_with_pool(None)
    monkeypatch.setattr(App, "get", classmethod(lambda cls: app))

    responses: list[int] = []
    WSGI(lambda environ, start_response: [])(
        _request(), lambda status, headers, body: responses.append(status)
    )

    assert responses == [503]


def test_wsgi_answers_503_when_the_pool_rejects_the_submit(monkeypatch):
    class _ClosedPool:
        def submit(self, fn, *args):
            raise RuntimeError("cannot schedule new futures after shutdown")

    app = _app_with_pool(_ClosedPool())
    monkeypatch.setattr(App, "get", classmethod(lambda cls: app))

    responses: list[int] = []
    WSGI(lambda environ, start_response: [])(
        _request(), lambda status, headers, body: responses.append(status)
    )

    assert responses == [503]


def test_wsgi_max_workers_is_deprecated():
    with pytest.warns(DeprecationWarning):
        WSGI(lambda environ, start_response: [], max_workers=2)


def test_wsgi_rejects_oversized_response_while_iterating(monkeypatch):
    closed: list[bool] = []

    def body():
        try:
            yield b"a" * 8
            yield b"b"
        finally:
            closed.append(True)

    def app(environ, start_response):
        start_response("200 OK", [("Content-Type", "text/plain")])
        return body()

    responses: list[tuple[int, bytes]] = []
    WSGI(app, max_body=8)._handle(
        _request(),
        lambda status, headers, body: responses.append((status, body)),
    )

    assert responses == [(500, b"Response too large")]
    assert closed == [True]


def test_wsgi_rejects_oversized_write(monkeypatch):
    def app(environ, start_response):
        write = start_response("200 OK", [("Content-Type", "text/plain")])
        write(b"x" * 9)
        return []

    responses: list[tuple[int, bytes]] = []
    WSGI(app, max_body=8)._handle(
        _request(),
        lambda status, headers, body: responses.append((status, body)),
    )

    assert responses == [(500, b"Response too large")]


def test_custom_protocol_handler_responds_once_when_serve_raises():
    class BadServe(Serve):
        def __init__(self) -> None:
            super().__init__(scheme="bad")

        def __call__(self, request, respond):
            respond(200, [("Content-Type", "text/plain")], b"ok")
            raise RuntimeError("boom")

    responses: list[tuple[int, bytes]] = []
    handler = _make_protocol_handler(BadServe())
    handler(
        "GET",
        "bad://app/",
        [],
        b"",
        lambda status, headers, body: responses.append((status, body)),
    )

    assert responses == [(200, b"ok")]


# ---------------------------------------------------------------------------
# Handler — shutdown behaviour
# ---------------------------------------------------------------------------


def test_handler_answers_503_when_the_loop_is_closed(monkeypatch):
    loop = asyncio.new_event_loop()
    loop.close()

    app = object.__new__(App)
    app._async_loop = loop
    app._state = AppState.RUNNING
    monkeypatch.setattr(App, "get", classmethod(lambda cls: app))

    responses: list[int] = []
    Handler(lambda request: None)(
        _request(), lambda status, headers, body: responses.append(status)
    )

    assert responses == [503]
