"""Public synthetic inputs only. One stream loop and a pipe to each independent local reader."""
import asyncio
from contextlib import ExitStack, closing, contextmanager
from importlib.metadata import version
import json
import os
from pathlib import Path
from secrets import token_hex
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from prefix import encoded
from stream_owner import require
from .owner import Native, expected

CATALOG = {"synthetic_cell_fixture": "get_flight_status"}
ALIAS = next(iter(CATALOG))
DENIED = {"denied": True}


@contextmanager
def offline():
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, clear=True, OPENAI_AGENTS_DISABLE_TRACING="1",
                                       OPENBLAS_NUM_THREADS="1"))
        for obj, key in ((socket, "getaddrinfo"), (socket.socket, "connect"),
                         (socket.socket, "connect_ex"), (socket.socket, "sendto")):
            blocker = stack.enter_context(patch.object(obj, key, side_effect=AssertionError("network")))
            stack.callback(blocker.assert_not_called)
        from agents import get_trace_processors, set_trace_processors
        stack.callback(set_trace_processors, list(get_trace_processors()))
        set_trace_processors([])
        yield


@contextmanager
def rejects(*kinds):
    try:
        yield
    except kinds:
        return
    raise AssertionError("unexpected acceptance")


def read(path, worker, grant, pause=None):
    msg = dict(path=str(path), worker=str(worker), catalog=CATALOG, grant=grant, pause=pause is not None)
    with subprocess.Popen([sys.executable, "-B", "-m", "host.native_cell.consumer"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        child.stdin.write(encoded(msg)+b"\n")
        child.stdin.flush()
        if pause is not None:
            require(child.stdout.readline() == b"ready\n", "reader did not pause")
            pause()
            child.stdin.write(b"go\n")
            child.stdin.flush()
        result = child.stdout.read(256)
        require(child.wait(timeout=30) == 0 and len(result) < 256, "reader")
        return json.loads(result)


async def trial(owner, grant, group, *, batches=(2, 1), stop=False, success=True):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    @function_tool(name_override=ALIAS, failure_error_function=None)
    async def inert(slot: int) -> str:
        """Return a fixed local marker."""
        await asyncio.sleep(0)
        return "fixture_response_marker"

    def call(i, j):
        return ResponseFunctionToolCall(type="function_call", status="completed", name=ALIAS,
            call_id=f"fixture_call_{i}_{j}", id=f"fixture_item_{i}_{j}", arguments='{"slot":0}')

    rounds = [[call(i, j) for j in range(n)] for i, n in enumerate(batches)]
    model = ScriptedModel([*rounds, [assistant_message("fixture_answer_marker")]], emit_traces=False)
    agent = Agent(name="synthetic", model=model, tools=[inert])
    source, lease, approval = grant
    observer = owner.start(source, group, 0, agent, learn=lease, approval=approval)
    try:
        observer.begin(accepted=True)
        config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
        run = Runner.run_streamed(agent, "fixture_question_marker", max_turns=len(rounds)+1, run_config=config)
        seen = 0
        async for item in run.stream_events():
            if isinstance(item, RawResponsesStreamEvent):
                continue
            if isinstance(item, AgentUpdatedStreamEvent):
                require(item.new_agent is agent, "handoff")
                continue
            require(isinstance(item, RunItemStreamEvent), "item type")
            seen += 1
            if stop and seen == 2:
                observer.abort()
            if not stop or seen < 2:
                observer.push(lambda: item, accepted=True)
        model.assert_complete()
        require(all(c.streamed and c.tracing is ModelTracing.DISABLED for c in model.calls), "tracing")
        require(seen == 1+2*sum(batches) and run.final_output == "fixture_answer_marker", "fixture")
        return "stopped" if stop else observer.finish(lambda: run, accepted=True, success=success)
    finally:
        observer.abort()


async def exercise(path, worker, host, clock):
    owner = Native(Endpoint(host, CATALOG), worker)
    deadline = int(time.time())+3600

    def enroll(purpose):
        src = token_hex(32)
        lease = owner.endpoint.grant(src, purpose, approved=True, until=deadline)
        with rejects(ValueError):
            owner.approve(src, lease, purpose)
        return src, lease, owner.approve(src, lease, purpose, approved=True)

    def snapshot():
        with host._transaction():
            counts = owner.db.execute("SELECT count(*) FROM cell_counts").fetchone()[0]
            seen = owner.db.execute("SELECT count(*) FROM seen").fetchone()[0]
            return counts, seen, host._store._read()[-1], owner._epoch()

    reads = []
    def inspect(grant, pause=None):
        result = read(path, worker, grant, pause)
        reads.append((pause is not None, result == DENIED))
        return result

    a, b = enroll(LEARN), enroll(LEARN)
    view, aux = enroll(SHADOW), enroll(SHADOW)
    start = snapshot()
    with rejects(PermissionError):
        owner.start(a[0], token_hex(32), 0, object(), learn=a[1], approval=view[2])
    key = token_hex(32)
    require(await trial(owner, a, key, stop=True) == "stopped" and snapshot() == start, "stop")
    # A real child rejects the malformed numerical suffix. No invalid data reach the database.
    native = owner._run
    with patch.object(owner, "_run", lambda op, _: native(op, [1])), rejects(sqlite3.OperationalError):
        await trial(owner, a, key)
    rollbacks = [snapshot() == start]
    require(rollbacks[-1], "process failure rollback")
    # Simulate a later failure after the native insert and before completion of the host update.
    owner.db.execute("CREATE TEMP TRIGGER fail_commit AFTER UPDATE ON main.grants "
                     "WHEN EXISTS(SELECT 1 FROM cell_counts) BEGIN SELECT RAISE(ABORT,'fixture'); END")
    try:
        with rejects(sqlite3.IntegrityError):
            await trial(owner, a, key)
    finally:
        owner.db.execute("DROP TRIGGER temp.fail_commit")
    rollbacks.append(snapshot() == start)
    require(rollbacks[-1], "post-insert rollback")
    require(await trial(owner, a, key) == "learned", "first")
    after_a = snapshot()
    require(after_a[:2] == (1, 1) and after_a[2] != start[2], "joint commit")
    with patch.object(owner, "_run", side_effect=AssertionError("unexpected second update")):
        require(await trial(owner, a, key) == "duplicate" and snapshot() == after_a, "duplicate")
        require(await trial(owner, a, token_hex(32), success=False) == "failed", "negative terminal")
    after_failed = snapshot()
    require(after_failed[:2] == (1, 2) and after_failed[2:] == after_a[2:], "no training on failure")
    one = inspect(view)
    require(one == {"q24": expected([[0,1],[0,0],[0,1],[1,0],[0,0]])}, "first numeric check")
    require(inspect(a) == DENIED, "learn cannot read")
    require(await trial(owner, b, token_hex(32), batches=(1, 2)) == "learned", "second")
    both = inspect(view)
    pair = snapshot()
    primary_rows = sum(sum(sum(x) for x in json.loads(v)) for v, in owner.db.execute("SELECT counts FROM cell_counts"))
    require(primary_rows == 6, "six actual assistant rows")
    require(pair[:2] == (2, 3) and both == {"q24": expected([[0,2],[0,1],[0,1],[1,0],[1,0]])},
            "combined numeric check")
    require(inspect(aux, lambda: owner.revoke(aux[2])) == DENIED, "withdrawn reader")
    require(inspect(view, lambda: owner.revoke(b[2])) == DENIED, "obsolete generation")
    restored = snapshot()[2] == pair[2] and inspect(view) == one
    require(restored, "native-only rollback")
    with closing(Controller(path, "airline")) as other:
        require(other.revoke(a[1]), "other connection")
    remaining = snapshot()[0]
    require(remaining == 0 and inspect(view) == DENIED, "no data")
    require(host.revoke(b[1]) and not host._store._read()[2].any(), "host zero")
    # Independent expiry sweep at the next operation. Clock jumps only inside this synthetic owner.
    c = enroll(LEARN)
    require(await trial(owner, c, token_hex(32)) == "learned", "expiry setup")
    with rejects(PermissionError):
        owner.consume(*view, barrier=lambda: clock.update(offset=7200))
    require(snapshot()[0] == 0 and not host._store._read()[2].any(), "expire")
    dump = "\n".join(owner.db.iterdump())
    require(all(marker not in dump for marker in ("fixture_", ALIAS, '"slot"', *a, *b, *view)), "payload")
    return dict(sdk=version("openai-agents"), primary_assistant_rows=primary_rows, primary_sources=pair[0],
                first_q24=one["q24"], combined_q24=both["q24"], cross_process_reads=len(reads),
                held_before_release_denied=reads.count((True, True)), rollbacks=sum(rollbacks), duplicate_added=0,
                native_only_restore=restored, after_source_removal=remaining, after_expiry=snapshot()[0],
                external_calls=0, raw_fixture_markers_stored=0)


def run(executable):
    with offline(), TemporaryDirectory() as folder:
        path, clock = Path(folder)/"owner.sqlite", {"offset": 0}
        with closing(Controller(path, "airline", create=True,
                                clock=lambda: int(time.time())+clock["offset"])) as host:
            return asyncio.run(exercise(path, Path(executable).resolve(), host, clock))


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=1, sort_keys=True))
