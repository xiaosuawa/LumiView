from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any, get_type_hints

from cattrs import Converter
from cattrs.errors import BaseValidationError, StructureHandlerNotFoundError

from lumiview.bridge import BridgeError
from lumiview.scope import BridgeContext, Command

if TYPE_CHECKING:
    from lumiview.window import Window

INJECTED_TYPES = {BridgeContext}

_converter = Converter(forbid_extra_keys=True)


# cattrs would coerce via constructors; register exact-match hooks.
def _strict_scalar(value, typ):
    if typ is float:
        if type(value) is not bool and isinstance(value, (int, float)):
            return value
        raise StructureHandlerNotFoundError(repr(value), typ)

    if typ is int:
        if type(value) is not bool and isinstance(value, int):
            return value

        if isinstance(value, float) and value.is_integer():
            return int(value)

        raise StructureHandlerNotFoundError(repr(value), typ)

    if type(value) is typ:
        return value
    raise StructureHandlerNotFoundError(repr(value), typ)


for _t in (str, int, float, bool):
    _converter.register_structure_hook(_t, _strict_scalar)


def bind_arguments(
    cmd: Command,
    payload: Any,
    window: "Window | None",
) -> dict[str, Any]:
    """Bind *payload* to *cmd*'s signature; returns kwargs for ``fn(**kw)``.

    Raises :class:`~lumiview.bridge.BridgeError` (``"invalid_argument"``)
    on any binding failure.
    """
    if not isinstance(payload, dict):
        raise BridgeError(
            "invalid_argument",
            f"Payload must be an object, got {type(payload).__name__}",
        )

    # Cached on the Command; fall back for direct/test construction.
    hints = cmd.type_hints
    if hints is None:
        try:
            hints = get_type_hints(cmd.fn)
        except (NameError, TypeError):
            hints = {}
    sig = cmd.signature if cmd.signature is not None else inspect.signature(cmd.fn)
    bound: dict[str, Any] = {}

    for param in sig.parameters.values():
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue  # *args / **kwargs are not supported
        annotation = hints.get(param.name, param.annotation)

        if annotation in INJECTED_TYPES:
            bound[param.name] = BridgeContext(
                window=window,  # type: ignore[arg-type]
                payload=payload,
                command=cmd.full_name,
                scope=cmd.scope,
            )
            continue

        if param.name not in payload:
            if param.default is inspect.Parameter.empty:
                raise BridgeError(
                    "invalid_argument",
                    f"Missing required argument {param.name!r}",
                )
            continue  # use the Python default

        if annotation is inspect.Parameter.empty:
            # An unannotated command parameter accepts any JSON-compatible value.
            bound[param.name] = payload[param.name]
            continue

        try:
            bound[param.name] = _converter.structure(payload[param.name], annotation)
        except (StructureHandlerNotFoundError, BaseValidationError) as exc:
            raise BridgeError(
                "invalid_argument",
                f"Invalid argument {param.name!r}: {exc}",
            ) from exc

    if cmd.strict:
        injected_names = {
            p.name
            for p in sig.parameters.values()
            if hints.get(p.name, p.annotation) in INJECTED_TYPES
        }
        # *args/**kwargs are unsupported: their names must not whitelist keys.
        variadic_names = {
            p.name
            for p in sig.parameters.values()
            if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
        }
        legal = set(sig.parameters) - injected_names - variadic_names
        extra = set(payload) - legal
        if extra:
            raise BridgeError(
                "invalid_argument",
                "Unexpected argument(s): " + ", ".join(sorted(extra)),
            )

    return bound
