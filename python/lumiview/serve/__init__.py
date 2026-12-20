"""Core types for ``lumiview://`` custom protocol handlers.

``Window.create(source=...)`` accepts one handler or a list (multiple schemes).

The built-in adapters live in dedicated submodules so importing this package stays
lightweight: :class:`lumiview.serve.static.Static`,
:class:`lumiview.serve.wsgi.WSGI` and :class:`lumiview.serve.asgi.ASGI`.
"""

import warnings
from importlib import import_module

from lumiview.serve.base import Request, Response, Serve, RespondFn, Handler


__all__ = [
    "Request",
    "Response",
    "RespondFn",
    "Serve",
    "Handler",
]

_DEPRECATED_ADAPTERS = {
    "Static": "static",
    "WSGI": "wsgi",
    "ASGI": "asgi",
}


def __getattr__(name: str):
    submodule = _DEPRECATED_ADAPTERS.get(name)
    if submodule is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    warnings.warn(
        f"Importing {name} from lumiview.serve is deprecated; "
        f"import it from lumiview.serve.{submodule} instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    module = import_module(f"{__name__}.{submodule}")
    value = getattr(module, name)
    globals()[name] = value
    return value
