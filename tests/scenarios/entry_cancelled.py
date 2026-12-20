"""app: cancelling the entry task is not a failure and must not force an exit."""

from __future__ import annotations

import asyncio
import sys

from lumiview import App, AppEvent


async def _entry() -> None:
    # Schedule a normal, negotiated exit before cancelling the entry task.
    asyncio.get_running_loop().call_later(0.1, App.get().exit, 0)
    current = asyncio.current_task()
    assert current is not None
    current.cancel()
    await asyncio.sleep(0)


def main() -> int:
    from _harness import init_logging

    init_logging()
    app = App(exit_on_last_window=False)
    close_requested: list[bool] = []

    @app.on(AppEvent.CloseRequestedEvent)
    async def on_close_requested(_event) -> None:
        close_requested.append(True)

    code = app.run(_entry)
    assert code == 0, f"expected exit 0, got {code}"
    assert close_requested, "the later app.exit() should still negotiate"
    return 0


if __name__ == "__main__":
    sys.exit(main())
