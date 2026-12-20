"""Official prebuilt plugins.

Plugins live in dedicated submodules so importing :mod:`lumiview` does not load
them; for example ``from lumiview.plugins.window_controls import WindowControls``.
"""

import warnings


def __getattr__(name: str):
    if name != "WindowControls":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    warnings.warn(
        "Importing WindowControls from lumiview.plugins is deprecated; "
        "import it from lumiview.plugins.window_controls instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    from lumiview.plugins.window_controls import WindowControls

    globals()[name] = WindowControls
    return WindowControls
