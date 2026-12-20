from __future__ import annotations

import sys

from lumiview import App, AppEvent

close_requested: list[bool] = []


async def _entry() -> None:
    raise RuntimeError("boom")


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)

    @app.on(AppEvent.CloseRequestedEvent)
    async def on_close_requested(_event) -> None:
        close_requested.append(True)

    code = app.run(_entry)
    assert code == 1, f"expected exit 1, got {code}"
    assert close_requested == [], "entry exceptions must not run close negotiation"
    sys.exit(code)


if __name__ == "__main__":
    sys.exit(main())
