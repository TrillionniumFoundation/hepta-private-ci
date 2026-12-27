"""200 paired synthetic trials. The only delays are explicit pauses in an offline script."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from threading import get_ident
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller
from stream_owner import require
from ..trial import END, NAMES, OUTPUT, QUESTION, Study, offline, state
from ..timing.measure import Watch, delta, fixture
from .cards import Desk, accounting
from .report import LAGS, PATHS, grid, summarize


class Timed(Watch):
    def __init__(self, wait):
        super().__init__("P")
        self.delay = wait

    async def timed(self, original, turn):
        if self.delay:
            t = now()
            await asyncio.sleep(self.delay/1000)
            self.waits.append(now()-t)
        async for event in super().timed(original, turn):
            yield event


def spawn(db, source, view):
    return Desk(Controller(db, "airline", clock=lambda: 10), source, view)


async def one(mode, script, wait, site, executor):
    from agents import RunConfig, Runner
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent

    first = "fixture_tick" if script == "same" else "fixture_scan"
    clock = Timed(wait)
    agent, hooks = fixture(clock, first)
    group = token_hex(32)
    offset = pending = completed = 0
    items, batch, futures = [], [], []
    observe = mode != "N"
    arrived = {}
    used, origin = cpu(), now()
    try:
        if observe:
            futures.append(executor.submit(site.register, mode, agent, group))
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
            if (event.name == "tool_called" and not pending) or event.name == "message_output_created":
                index = len(items)
                arrived[index] = now()
                name = NAMES[event.item.raw_item.name] if event.name == "tool_called" else "reply"
                if observe:
                    futures.append(executor.submit(site.demand, index, name, approved=True))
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
                    futures.append(executor.submit(site.outputs, offset, tuple(batch)))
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
            require(offset == 7 and len(futures) == 7, "wrong opportunities")
            futures.append(executor.submit(site.completed, run))
            answers = [future.result(timeout=10) for future in futures]
            clock.hints, done, report = answers[-1]
        else:
            done, report = {}, {}
    except BaseException:
        executor.submit(site.discard).result(timeout=10)
        raise
    wall, duration = now()-origin, cpu()-used
    stamps = []
    for pos, (bounds, t, right) in zip((0, 4, 6), clock.actions(first), strict=True):
        require(bounds["output"] <= arrived[pos], "before response")
        if observe:
            require(arrived[pos] <= done[pos], "early receipt")
        stamps.append(dict(dispatch=bounds["dispatch"]-origin, output=bounds["output"]-origin,
                           hint=t-origin if t is not None else None, right=right,
                           arrived=arrived[pos]-origin, verified=done[pos]-origin if observe else None))
    return dict(wall=wall, cpu=duration, drain=drain, sleep=sum(clock.waits), work=report, stamps=stamps)


async def main(n=5, lags=LAGS):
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
        with ThreadPoolExecutor(max_workers=1) as pool:
            worker = pool.submit(spawn, Path(td)/"state", study.source, study.view).result(timeout=10)
            try:
                require(worker.ident != get_ident() and pool.submit(worker.prepare).result(10) == 53,
                        "wrong worker or prefix table")
                stages["worker_and_table"] = delta(start)
                start = now(), cpu()
                pool.submit(worker.build_all).result(10)
                stages["bank"] = delta(start)
                start = now(), cpu()
                warm = {}
                for mode in PATHS:
                    warm[mode] = (await one(mode, "same", 0, worker, pool))["work"]
                    require(frozen == state(host), "changed during warmup")
                stages["warm"] = delta(start)
                rows, known = {}, {}
                start = now(), cpu()
                for key in grid(n, lags):
                    k, script, wait, mode = key
                    r = rows[key] = await asyncio.wait_for(one(mode, script, wait, worker, pool), 15)
                    require(frozen == state(host), "changed during trial")
                    if mode in "JPU":
                        marks = [(s["hint"] is not None, s["right"]) for s in r["stamps"]]
                        require(known.setdefault(script, marks) == marks, "different suggestions")
                stages["panel"] = delta(start)
                start = now(), cpu()
                bank = accounting(worker.bank.values())
                require(host.withdraw(study.source) == 2, "withdrawal")
                pool.submit(worker.revoke).result(10)
                require(not host._store._read()[2].any() and not any(v[-1] for v in study.table.ledger()),
                        "retained statistics or permits")
                stages["withdraw"] = delta(start)
            finally:
                start = now(), cpu()
                pool.submit(worker.endpoint.host.close).result(10)
        stages["close"] = delta(start)
    stages["total"] = delta(total)
    return dict(measured=len(rows), repeats=n, runners=len(rows)+6, pydantic=version("pydantic"),
                withdrawn=2, stages=stages, warm=warm, bank=bank, panel=summarize(rows, n, lags))


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(main()), sort_keys=True, separators=(",", ":")))
