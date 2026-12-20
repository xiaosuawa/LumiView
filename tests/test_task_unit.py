"""Task regressions: settlement, observation and cancellation."""

from __future__ import annotations

import asyncio
import concurrent.futures
import gc
import logging
import weakref

from lumiview.task import Task


async def _consume_failure(task: Task[int]) -> None:
    try:
        await task
    except ValueError:
        pass


def test_settle_resolves_a_pending_task():
    task: Task[int] = Task()
    task._settle(result=42)
    assert task.result() == 42


def test_settle_ignores_an_already_cancelled_task():
    task: Task[int] = Task()
    task.cancel()
    task._settle(result=42)
    assert task.cancelled()


def test_settle_keeps_the_first_settlement():
    """Two racing producers (a callback and a close watcher) are the norm."""
    task: Task[int] = Task()
    task._settle(result=1)
    task._settle(result=2)
    task._settle(exc=ValueError("late"))
    assert task.result() == 1


def test_from_future_cancel_propagates_to_source_future(caplog):
    """Cancelling a thread-pool Task cancels its unstarted source Future."""
    future: concurrent.futures.Future[int] = concurrent.futures.Future()
    task = Task._from_future(future)

    with caplog.at_level(logging.ERROR, logger="concurrent.futures"):
        assert task.cancel() is True

    assert task.cancelled()
    assert future.cancelled()
    assert not [
        record
        for record in caplog.records
        if "exception calling callback" in record.getMessage()
    ]


def test_from_future_cancel_is_false_after_source_started():
    future: concurrent.futures.Future[int] = concurrent.futures.Future()
    assert future.set_running_or_notify_cancel() is True
    task = Task._from_future(future)

    assert task.cancel() is False
    assert not task.cancelled()

    future.set_result(42)
    assert task.result() == 42


def test_unhandled_failure_is_logged_when_collected(caplog):
    """__del__ is the last line of defence for a dropped failed Task.

    The check must inspect the internal Future without marking the Task as
    observed, or the safety net would be disabled entirely.
    """
    task = Task._failed(ValueError("boom"))
    ref = weakref.ref(task)

    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        del task
        gc.collect()

    assert ref() is None
    assert any(
        "never retrieved" in record.getMessage() for record in caplog.records
    ), [record.getMessage() for record in caplog.records]


def test_task_is_not_a_future_subclass():
    task = Task._done(1)
    assert not isinstance(task, concurrent.futures.Future)


def test_add_done_callback_receives_the_task():
    task = Task._done(1)
    seen: list[Task[int]] = []

    task.add_done_callback(seen.append)

    assert seen == [task]


def test_on_done_calls_callback_with_success_value():
    task = Task._done(42)
    seen: list[int] = []

    task.on_done(seen.append)

    assert seen == [42]


def test_await_consumes_a_failure(caplog):
    task = Task._failed(ValueError("handled"))
    asyncio.run(_consume_failure(task))
    ref = weakref.ref(task)

    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        del task
        gc.collect()

    assert ref() is None
    assert not [
        record
        for record in caplog.records
        if "never retrieved" in record.getMessage()
    ]


def test_cancelling_await_waiter_does_not_cancel_source():
    async def run() -> None:
        task: Task[int] = Task()

        async def consume() -> int:
            return await task

        waiter = asyncio.create_task(consume())
        await asyncio.sleep(0)
        waiter.cancel()
        try:
            await waiter
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError("waiter was not cancelled")

        assert not task.done()
        assert not task.cancelled()
        task._settle(result=7)
        assert await task == 7

    asyncio.run(run())


def test_on_exception_consumes_a_failure(caplog):
    task = Task._failed(ValueError("handled"))
    seen: list[BaseException] = []
    task.on_exception(seen.append)

    assert len(seen) == 1
    assert isinstance(seen[0], ValueError)
    ref = weakref.ref(task)
    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        del task
        gc.collect()

    assert ref() is None
    assert not [
        record
        for record in caplog.records
        if "never retrieved" in record.getMessage()
    ]


def test_on_done_does_not_consume_a_failure(caplog):
    """on_done skips failures, but must leave them unhandled until collected."""
    task = Task._failed(ValueError("boom"))
    seen: list[object] = []

    task.on_done(seen.append)

    assert seen == []
    ref = weakref.ref(task)
    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        del task
        gc.collect()

    assert ref() is None
    assert any(
        "never retrieved" in record.getMessage() for record in caplog.records
    ), [record.getMessage() for record in caplog.records]


def test_retrieved_failure_is_not_logged_when_collected(caplog):
    task = Task._failed(ValueError("handled"))
    assert isinstance(task.exception(), ValueError)

    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        del task
        gc.collect()

    assert not [
        record
        for record in caplog.records
        if "never retrieved" in record.getMessage()
    ]


def test_cancelled_awaitable_is_not_logged(caplog):
    """A CancelledError settles the Task as cancelled, not as a failure."""
    task: Task[None] = Task()
    task._settle(exc=asyncio.CancelledError())
    assert task.cancelled()
    ref = weakref.ref(task)

    with caplog.at_level(logging.ERROR, logger="lumiview.task"):
        del task
        gc.collect()

    assert ref() is None
    assert not [
        record
        for record in caplog.records
        if "never retrieved" in record.getMessage()
    ]


def test_cancelled_error_marks_task_cancelled():
    task: Task[int] = Task()
    seen: list[BaseException] = []
    task.on_exception(seen.append)

    task._settle(exc=asyncio.CancelledError())

    assert task.cancelled()
    assert seen == []
