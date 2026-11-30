import asyncio
import queue
import threading

import pytest

from openai_codex import _message_router
from openai_codex.async_client import AsyncCodexClient
from openai_codex.client import CodexClient
from openai_codex.errors import TransportClosedError
from openai_codex.generated.v2_all import (
    CommandExecutionThreadItem,
    ItemCompletedNotification,
    TurnStartResponse,
)
from openai_codex.models import Notification


def _events(client: CodexClient, thread_id: str, turn_id: str) -> list[Notification]:
    """Use protocol notifications, including a failed tool call, before the RPC reply."""
    return [
        client._coerce_notification(
            "item/agentMessage/delta",
            {
                "threadId": thread_id,
                "turnId": turn_id,
                "itemId": "message-1",
                "delta": "checking",
            },
        ),
        client._coerce_notification(
            "item/completed",
            {
                "threadId": thread_id,
                "turnId": turn_id,
                "completedAtMs": 12,
                "item": {
                    "type": "commandExecution",
                    "id": "command-1",
                    "command": "test-command",
                    "commandActions": [],
                    "cwd": "/test",
                    "status": "failed",
                    "exitCode": 2,
                    "aggregatedOutput": "tool failure",
                },
            },
        ),
        client._coerce_notification(
            "turn/completed",
            {
                "threadId": thread_id,
                "turn": {
                    "id": turn_id,
                    "items": [],
                    "status": "failed",
                    "error": {"message": "turn failure"},
                },
            },
        ),
    ]


def _response(turn_id: str) -> TurnStartResponse:
    return TurnStartResponse.model_validate(
        {"turn": {"id": turn_id, "items": [], "status": "inProgress"}}
    )


@pytest.mark.parametrize("asynchronous", [False, True])
def test_turn_start_retains_early_complete_trace(monkeypatch, asynchronous: bool) -> None:
    client = AsyncCodexClient() if asynchronous else CodexClient()
    sync = client._sync if asynchronous else client
    expected = _events(sync, "thread-1", "turn-1")

    def reply(method, params, *, response_model):
        assert (method, params["threadId"], response_model) == (
            "turn/start",
            "thread-1",
            TurnStartResponse,
        )
        for event in expected:
            sync._router.route_notification(event)
        return _response("turn-1")

    monkeypatch.setattr(sync, "request", reply)
    started = (
        asyncio.run(client.turn_start("thread-1", "input"))
        if asynchronous
        else client.turn_start("thread-1", "input")
    )
    # TurnHandle.stream registers again; it must not duplicate the replay.
    sync.register_turn_notifications(started.turn.id)
    # Nonblocking reads make a dropped completion fail instead of hanging pytest.
    routed = sync._router._turn_notifications[started.turn.id]
    actual = [routed.get_nowait() for _ in expected]
    assert actual == expected
    assert routed.empty()
    payload = actual[1].payload
    assert isinstance(payload, ItemCompletedNotification)
    assert isinstance(payload.item.root, CommandExecutionThreadItem)
    assert (payload.item.root.exit_code, payload.item.root.aggregated_output) == (2, "tool failure")
    sync.unregister_turn_notifications(started.turn.id)
    assert sync._router._pending_turn_notifications == {}


@pytest.mark.parametrize("failure_type", [RuntimeError, asyncio.CancelledError])
def test_turn_start_failure_cleans_only_its_partial_events(monkeypatch, failure_type) -> None:
    client = CodexClient()
    first_reply = threading.Event()
    allow_first_reply = threading.Event()
    errors: list[BaseException] = []

    def reply(method, params, *, response_model):
        thread_id = params["threadId"]
        events = _events(client, thread_id, f"turn-{thread_id}")
        # The rejected start has only a partial trace, with no turn/completed
        # notification available to drive the old unregistered-turn cleanup.
        for event in events if thread_id == "first" else events[:-1]:
            client._router.route_notification(event)
        if thread_id == "first":
            first_reply.set()
            assert allow_first_reply.wait(2)
            return _response("turn-first")
        raise failure_type("rejected second start")

    def start_first() -> None:
        try:
            client.turn_start("first", "input")
        except BaseException as exc:
            errors.append(exc)

    monkeypatch.setattr(client, "request", reply)
    worker = threading.Thread(target=start_first, daemon=True)
    worker.start()
    try:
        assert first_reply.wait(2)
        with pytest.raises(failure_type, match="rejected second start"):
            client.turn_start("second", "input")
        assert "turn-second" not in client._router._pending_turn_notifications
    finally:
        allow_first_reply.set()
        worker.join(2)
    assert not worker.is_alive()
    assert errors == []
    actual = client._router._turn_notifications["turn-first"]
    assert [actual.get_nowait() for _ in range(3)] == _events(client, "first", "turn-first")
    assert actual.empty()
    assert client._router._pending_turn_notifications == {}


@pytest.mark.parametrize("cancel_before_reply", [False, True])
def test_cancelled_async_start_retires_its_event_queue(monkeypatch, cancel_before_reply) -> None:
    async def scenario() -> None:
        client = AsyncCodexClient()
        sync = client._sync
        request_started = threading.Event()
        allow_reply = threading.Event()
        queue_retired = threading.Event()
        reply_ready = asyncio.Event()
        hold_delivery = asyncio.Event()
        calls: list[str] = []
        call_sync = client._call_sync

        class ObservedQueues(dict):
            def pop(self, key, *default):
                result = super().pop(key, *default)
                if key == "turn-1":
                    queue_retired.set()
                return result

        sync._router._turn_notifications = ObservedQueues()

        def reply(method, params, *, response_model):
            calls.append(method)
            for event in _events(sync, "thread-1", "turn-1"):
                sync._router.route_notification(event)
            request_started.set()
            if cancel_before_reply:
                assert allow_reply.wait(2)
            return _response("turn-1")

        async def delay_delivery(fn, *args, **kwargs):
            result = await call_sync(fn, *args, **kwargs)
            reply_ready.set()
            await hold_delivery.wait()
            return result

        monkeypatch.setattr(sync, "request", reply)
        if not cancel_before_reply:
            monkeypatch.setattr(client, "_call_sync", delay_delivery)
        task = asyncio.create_task(client.turn_start("thread-1", "input"))
        try:
            assert await asyncio.to_thread(request_started.wait, 2)
            if not cancel_before_reply:
                await asyncio.wait_for(reply_ready.wait(), 2)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            allow_reply.set()
        assert await asyncio.to_thread(queue_retired.wait, 2)
        assert sync._router._turn_notifications == {}
        assert sync._router._pending_turn_notifications == {}
        assert sync._router._starting_turns == {}
        assert sync._router._pending_start_turns == {}
        assert sync._router._turn_start_registrations == {}
        # Cancelling a local wait is not authority to replay or interrupt a
        # remote turn whose start request was already sent.
        assert calls == ["turn/start"]

    asyncio.run(scenario())


def test_all_cancelled_starts_release_their_shared_unclaimed_queue(monkeypatch) -> None:
    async def scenario() -> None:
        client = AsyncCodexClient()
        sync = client._sync
        replies_ready = asyncio.Event()
        hold_delivery = asyncio.Event()
        call_sync = client._call_sync
        replies = 0

        def reply(method, params, *, response_model):
            return _response("turn-1")

        async def delay_delivery(fn, *args, **kwargs):
            nonlocal replies
            result = await call_sync(fn, *args, **kwargs)
            replies += 1
            if replies == 2:
                replies_ready.set()
            await hold_delivery.wait()
            return result

        monkeypatch.setattr(sync, "request", reply)
        monkeypatch.setattr(client, "_call_sync", delay_delivery)
        first = asyncio.create_task(client.turn_start("thread-1", "input"))
        second = asyncio.create_task(client.turn_start("thread-1", "steer"))
        await asyncio.wait_for(replies_ready.wait(), 2)
        shared_queue = sync._router._turn_notifications["turn-1"]
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert sync._router._turn_notifications.get("turn-1") is shared_queue
        second.cancel()
        with pytest.raises(asyncio.CancelledError):
            await second
        assert sync._router._turn_notifications == {}
        assert sync._router._turn_start_registrations == {}

    asyncio.run(scenario())


@pytest.mark.parametrize("other_owner", ["existing", "replacement", "later_start"])
def test_cancelled_async_start_preserves_other_turn_owner(monkeypatch, other_owner) -> None:
    async def scenario() -> None:
        client = AsyncCodexClient()
        sync = client._sync
        reply_ready = asyncio.Event()
        hold_delivery = asyncio.Event()
        call_sync = client._call_sync

        def reply(method, params, *, response_model):
            # App Server turn/start can steer an existing turn and return its id.
            return _response("turn-1")

        async def delay_delivery(fn, *args, **kwargs):
            result = await call_sync(fn, *args, **kwargs)
            reply_ready.set()
            await hold_delivery.wait()
            return result

        monkeypatch.setattr(sync, "request", reply)
        monkeypatch.setattr(client, "_call_sync", delay_delivery)
        if other_owner == "existing":
            sync.register_turn_notifications("turn-1")
        task = asyncio.create_task(client.turn_start("thread-1", "input"))
        await asyncio.wait_for(reply_ready.wait(), 2)
        if other_owner == "replacement":
            sync.unregister_turn_notifications("turn-1")
            sync.register_turn_notifications("turn-1")
        elif other_owner == "later_start":
            sync.turn_start("thread-1", "steer")
        owned_queue = sync._router._turn_notifications["turn-1"]
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert sync._router._turn_notifications.get("turn-1") is owned_queue
        event = _events(sync, "thread-1", "turn-1")[0]
        sync._router.route_notification(event)
        assert owned_queue.get_nowait() == event
        assert owned_queue.empty()

    asyncio.run(scenario())


def test_reader_failure_during_start_is_not_lost_before_registration(monkeypatch) -> None:
    client = CodexClient()
    failure = TransportClosedError("reader disconnected before turn registration")

    def reply(method, params, *, response_model):
        client._router.fail_all(failure)
        return _response("turn-1")

    monkeypatch.setattr(client, "request", reply)
    with pytest.raises(TransportClosedError) as caught:
        client.turn_start("thread-1", "input")
    assert caught.value is failure
    assert client._router._turn_notifications == {}
    assert client._router._pending_turn_notifications == {}


def test_register_turn_preserves_pending_before_live_completion(monkeypatch) -> None:
    client = CodexClient()
    early, _, completed = _events(client, "thread-1", "turn-1")
    client._router.route_notification(early)
    replay_entered = threading.Event()
    replay_allowed = threading.Event()
    completion_done = threading.Event()
    errors: list[BaseException] = []
    queue_type = queue.Queue

    class GatedQueue(queue_type):
        def put(self, item, block=True, timeout=None):
            if item is early:
                replay_entered.set()
                assert replay_allowed.wait(2)
            super().put(item, block, timeout)

    def register() -> None:
        try:
            client.register_turn_notifications("turn-1")
        except BaseException as exc:
            errors.append(exc)

    def complete() -> None:
        try:
            client._router.route_notification(completed)
        except BaseException as exc:
            errors.append(exc)
        finally:
            completion_done.set()

    monkeypatch.setattr(_message_router.queue, "Queue", GatedQueue)
    registrar = threading.Thread(target=register, daemon=True)
    sender = threading.Thread(target=complete, daemon=True)
    registrar.start()
    try:
        assert replay_entered.wait(2)
        sender.start()
        # If replay released the router lock, force the live notification to
        # win the race. Otherwise the sender must wait for the replay below.
        if not client._router._lock.locked():
            assert completion_done.wait(2)
    finally:
        replay_allowed.set()
        registrar.join(2)
        if sender.ident is not None:
            sender.join(2)
    assert not registrar.is_alive()
    assert not sender.is_alive()
    assert errors == []
    routed = client._router._turn_notifications["turn-1"]
    assert [routed.get_nowait(), routed.get_nowait()] == [early, completed]
    assert routed.empty()
