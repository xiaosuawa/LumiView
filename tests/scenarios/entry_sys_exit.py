from __future__ import annotations

import sys
import time

from lumiview import App, AppEvent

close_requested: list[bool] = []
closed_codes: list[int] = []


def _entry() -> None:
    # Stay pending long enough for on_exception() to be registered; the
    # failure callback then runs on the thread-pool thread.
    time.sleep(0.05)
    sys.exit(7)


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)

    @app.on(AppEvent.CloseRequestedEvent)
    async def on_close_requested(_event) -> None:
        close_requested.append(True)

    @app.on(AppEvent.ClosedEvent)
    def on_closed(event) -> None:
        closed_codes.append(event.exit_code)

    code = app.run(_entry)
    assert code == 7, f"expected exit 7, got {code}"
    assert close_requested == [], "sys.exit() must not run close negotiation"
    assert closed_codes == [7], f"unexpected ClosedEvent codes: {closed_codes!r}"
    return 0


if __name__ == "__main__":
    sys.exit(main())
