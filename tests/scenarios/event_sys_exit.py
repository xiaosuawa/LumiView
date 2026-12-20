from __future__ import annotations

import sys

from lumiview import App, AppEvent

close_requested: list[bool] = []
closed_codes: list[int] = []
entry_ran: list[bool] = []


async def _entry() -> None:
    entry_ran.append(True)


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)

    @app.on(AppEvent.ReadyEvent)
    async def on_ready(_event) -> None:
        sys.exit(9)

    @app.on(AppEvent.CloseRequestedEvent)
    async def on_close_requested(_event) -> None:
        close_requested.append(True)

    @app.on(AppEvent.ClosedEvent)
    def on_closed(event) -> None:
        closed_codes.append(event.exit_code)

    code = app.run(_entry)
    assert code == 9, f"expected exit 9, got {code}"
    assert close_requested == [], "sys.exit() must not run close negotiation"
    assert entry_ran == [], "entry must not run after a forced exit"
    assert closed_codes == [9], f"unexpected ClosedEvent codes: {closed_codes!r}"
    return 0


if __name__ == "__main__":
    sys.exit(main())
