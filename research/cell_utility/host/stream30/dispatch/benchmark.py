"""Only synthetic SDK services and host-owned shadow callbacks in this interpreter."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from threading import get_ident
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller
from host.adapter.receiver import Endpoint
from stream_owner import require
from ..trial import (END, NAMES, OUTPUT, QUESTION, Study, close, entries, offline, state)
from ..timing.measure import Watch, delta, fixture
from ..observer import attach
from .compact import Book, begin, packet
from .compare import METHODS, order, summarize


class Site:
    """A single trusted local consumer. Its SQLite connection is confined to its own thread."""
    def __init__(self, host, source, view):
        self.endpoint = Endpoint(host, NAMES)
        self.source, self.view = source, view
        self.book = Book()
        self.ident = get_ident()
        self.client = None

    def prepare(self):
        require(self.ident == get_ident(), "owner thread")
        return self.book.build(self.endpoint, self.source, self.view)

    def withdraw(self):
        require(self.ident == get_ident() and self.client is None, "owner thread")
        try:
            self.endpoint._validate(self.source_id(), self.grants())
        except PermissionError:
            self.book.clear()
            return
        raise AssertionError("authorization still active")

    def source_id(self):
        from stream_owner import opaque
        return opaque(self.source)

    def grants(self):
        from stream_owner import opaque
        from host import SHADOW
        return [(opaque(self.view), SHADOW)]

    def stop(self):
        if self.client is not None:
            self.client.stop()
            self.client = None

    def opened(self, mode, agent, group, watched):
        require(self.client is None and get_ident() == self.ident, "overlap or wrong thread")
        self.mode = mode
        self.watched = watched
        if mode in "AS":
            self.client, hint = attach(self.endpoint, agent, self.source, group,
                                       grant=self.view, input_approved=True)
        else:
            self.client, hint = begin(self.endpoint, agent, self.source, group, self.view,
                                      self.book if mode in "MC" else None, input_approved=True)
        self.watched.record(0, hint)
        self.token = self.client.identity

    def push(self, offset, items):
        b = self.client
        require(b is not None and get_ident() == self.ident, "no live consumer")
        if self.mode in "AS":
            hint = b.deliver(self.token, offset, entries(items))
        else:
            hint = packet(b, self.token, offset, items, approved=True)
        self.watched.record(offset+len(items), hint)

    def finish(self, run):
        require(self.client.count == 7 and close(self.client, run) == "observed", "terminal")
        self.stop()
        self.watched = None


def spawn(db, source, view):
    return Site(Controller(db, "airline", clock=lambda: 10), source, view)


def one_call(executor, futures, function, *args):
    if executor is None:
        function(*args)
    else:
        require(len(futures) < 5, "bounded FIFO")
        futures.append(executor.submit(function, *args))


async def one(mode, script, site, executor):
    from agents import RunConfig, Runner
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent

    first = "fixture_tick" if script == "same" else "fixture_scan"
    clock, received = Watch("P"), Watch("P")
    agent, hooks = fixture(clock, first)
    group = token_hex(32)
    offset = pending = completed = 0
    items, batch, futures = [], [], []
    observe = mode != "N"
    used, origin = cpu(), now()
    try:
        if observe:
            one_call(executor, futures, site.opened, mode, agent, group, received)
        run = Runner.run_streamed(agent, QUESTION, hooks=hooks, max_turns=3,
                                  run_config=RunConfig(tracing_disabled=True,
                                                       trace_include_sensitive_data=False))
        async for event in run.stream_events():
            if isinstance(event, RawResponsesStreamEvent):
                continue
            if isinstance(event, AgentUpdatedStreamEvent):
                require(event.new_agent is agent, "handoff")
                continue
            require(isinstance(event, RunItemStreamEvent), "unknown event")
            items.append(event)
            if event.name == "tool_called":
                pending += 1
            elif event.name == "tool_output":
                require(pending > 0, "extra result")
                pending -= 1
            else:
                require(event.name == "message_output_created" and not pending, "bad terminal")
            ready = event.name == "tool_output" and pending == 0
            terminal = event.name == "message_output_created"
            if observe:
                batch.append(event)
                if ready or terminal:
                    one_call(executor, futures, site.push, offset, tuple(batch))
                    offset += len(batch)
                    batch.clear()
            if ready:
                completed += 1
        drain = now()-origin
        agent.model.assert_complete()
        require(run.is_complete and run.interruptions == [] and run.checkpoint_reason is None
                and run.final_output == END and run._cancel_mode == "none", "host terminal")
        require([e.name for e in items] == ["tool_called"]*2+["tool_output"]*2+
                ["tool_called", "tool_output", "message_output_created"], "order")
        require(len(agent.model.calls) == 3 and
                all(c.streamed and c.tracing is ModelTracing.DISABLED for c in agent.model.calls),
                "tracing or model count")
        require([e.item.raw_item.name for e in items if e.name == "tool_called"] ==
                [first, "fixture_tick", "fixture_scan"], "changed decisions")
        require(clock.finished == {1, 2, 3} and completed == 2 and not batch and
                sorted(e.item.output for e in items if e.name == "tool_output")
                == [OUTPUT+str(i) for i in (1, 2, 3)], "changed results")
        if observe:
            require(offset == 7, "input delivery")
            one_call(executor, futures, site.finish, run)
            if executor is not None:
                require(len(futures) == 5, "missing event")
                for future in futures:
                    future.result(timeout=10)
    except BaseException:
        if observe:
            if executor is None:
                site.stop()
            else:
                executor.submit(site.stop).result(timeout=10)
        raise
    wall, duration = now()-origin, cpu()-used
    require(not observe or site.client is None, "consumer open")
    clock.hints = received.hints
    positions = [(deadlines["dispatch"]-origin, None if t is None else t-origin, hit)
                 for deadlines, t, hit in clock.actions(first)]
    return {"positions": positions, "wall": wall, "drain": drain, "cpu": duration}


async def main(n=12):
    total = now(), cpu()
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"state", "airline", create=True, clock=lambda: 10)) as host:
        study = Study(host)
        stages = {"setup": delta(total)}
        start = now(), cpu()
        require((await study.one("teacher"))["status"] == "learned", "teacher")
        frozen = state(host)
        stages["teacher"] = delta(start)
        start = now(), cpu()
        local = Site(host, study.source, study.view)
        stages["local"] = delta(start)
        start = now(), cpu()
        with ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(spawn, Path(td)/"state", study.source, study.view).result(timeout=10)
            try:
                require(worker.ident != local.ident, "same thread")
                stages["worker"] = delta(start)
                start = now(), cpu()
                entries_local = local.prepare()
                stages["compile_local"] = delta(start)
                start = now(), cpu()
                entries_thread = pool.submit(worker.prepare).result(timeout=10)
                stages["compile_worker"] = delta(start)
                require(entries_local == entries_thread and local.book.labels == worker.book.labels
                        and local.book.key == worker.book.key, "different snapshots")
                start = now(), cpu()
                warm = {}
                expected = {}
                for m in METHODS:
                    site, ex = (worker, pool) if m in "ATM" else (local, None)
                    warm[m] = await one(m, "same", site, ex)
                    require(state(host) == frozen, "changed at warmup")
                stages["warm"] = delta(start)
                rows = {}
                start = now(), cpu()
                for key in order(n):
                    k, s, m = key
                    site, ex = (worker, pool) if m in "ATM" else (local, None)
                    row = await asyncio.wait_for(one(m, s, site, ex), 15)
                    rows[key] = row
                    if m != "N":
                        marks = [(h is not None, hit) for _, h, hit in row["positions"]]
                        require(expected.setdefault(s, marks) == marks, "different decisions")
                    require(state(host) == frozen, "changed during observation")
                stages["panel"] = delta(start)
                start = now(), cpu()
                require(host.withdraw(study.source) == 2, "source withdrawal")
                local.withdraw()
                pool.submit(worker.withdraw).result(timeout=10)
                require(not local.book.labels and not worker.book.labels and not host._store._read()[2].any()
                        and not any(v[-1] for v in study.table.ledger()), "withdrawal incomplete")
                stages["withdraw"] = delta(start)
            finally:
                start = now(), cpu()
                pool.submit(worker.endpoint.host.close).result(timeout=10)
        stages["worker_close"] = delta(start)
    stages["total"] = delta(total)
    return dict(measured=len(rows), runners=len(rows)+len(METHODS)+1, repeats=n,
                sizes=[entries_local, entries_thread], withdrawn=2,
                stages=stages, panel=summarize(rows, n))


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(main()), sort_keys=True, separators=(",", ":")))
