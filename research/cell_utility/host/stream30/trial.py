"""Run in an isolated interpreter. Only local generated constants and SDK ScriptedModel."""
import asyncio
from collections import Counter
from contextlib import closing, contextmanager, ExitStack
from importlib.metadata import version
import json
import os
from pathlib import Path
from secrets import token_hex
import socket
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

import numpy as np
from host import Controller, LEARN, SHADOW
from host.adapter.live import VisibleRun
from host.adapter.receiver import Endpoint
from stream_owner import require
from .observer import attach

NAMES = {"fixture_tick": "get_flight_status", "fixture_scan": "list_all_airports"}
QUESTION = "offline_fixture_question_490"
OUTPUT = "offline_fixture_value_207"
END = "offline_fixture_closure_973"
REFERENCE = {0: NAMES["fixture_tick"], 4: NAMES["fixture_scan"], 6: "reply"}


@contextmanager
def offline():
    """Tripwires are checks in this one synthetic process, not isolation for other applications."""
    require(all(os.environ.get(k) == "1" for k in ("OPENAI_AGENTS_DISABLE_TRACING",
            "OPENAI_AGENTS_DONT_LOG_MODEL_DATA", "OPENAI_AGENTS_DONT_LOG_TOOL_DATA")), "offline flags")
    require(version("openai-agents") == "0.30.0" and version("openai") == "3.76.1"
            and version("numpy") == "2.3.5", "pinned local versions")
    with ExitStack() as stack:
        for obj, key in ((socket, "getaddrinfo"), (socket.socket, "connect"),
                         (socket.socket, "connect_ex"), (socket.socket, "sendto")):
            stop = stack.enter_context(patch.object(obj, key, side_effect=AssertionError("no external call")))
            stack.callback(stop.assert_not_called)
        from agents import set_trace_processors
        set_trace_processors([])
        yield


def entries(events):
    return tuple((True, lambda e=e: e) for e in events)


def close(observer, run, approved=True):
    return observer.finish(lambda: run, terminal_approved=approved, success=True, drained=True,
                           cancelled=False)


def state(host):
    _, revision, stats, _ = host._store._read()
    seen = host._store.db.execute("SELECT count(*) FROM seen").fetchone()[0]
    return [revision, stats.tobytes(), seen]


def boundaries(mask):
    n = 0
    for end in range(1, 8):
        if end == 7 or mask & (1 << (end-1)):
            yield n, end
            n = end


class Study:
    def __init__(self, host):
        self.host = host
        self.table = Endpoint(host, NAMES)
        self.source, self.group = token_hex(32), token_hex(32)
        self.fit = self.table.grant(self.source, LEARN, approved=True, until=80)
        self.view = self.table.grant(self.source, SHADOW, approved=True, until=80)
        self.costs = Counter()

    def start(self, agent, group, teach=False):
        return attach(self.table, agent, self.source, group, grant=self.fit if teach else self.view,
                      teach=teach, input_approved=True)

    def grid(self, agent, run, events):
        """Repeated delivery of one sealed episode, not a collection of new examples."""
        require(len(events) == 7, "event count")
        before = state(self.host)
        meter = Counter()
        shadow_group = token_hex(32)
        for mask in range(64):
            for teach in (False, True):
                batch, first = self.start(agent, self.group if teach else shadow_group, teach)
                try:
                    require((first is None) if teach else first.label == REFERENCE[0], "first")
                    meter["shadow_hints"] += int(first is not None)
                    for previous, end in boundaries(mask):
                        begin = max(previous-1, 0)
                        payload = entries(events[begin:end])
                        result = batch.deliver(batch.identity, begin, payload)
                        require(batch.count == end, "offset lost")
                        if not teach and end in REFERENCE:
                            require(result is not None and result.label == REFERENCE[end], "wrong label")
                            meter["shadow_hints"] += 1
                        else:
                            require(result is None, "premature or stale suggestion")
                        require(batch.deliver(batch.identity, begin, payload) is None, "echo")
                        meter.update(packets=2, supplied=2*len(payload))
                    status = close(batch, run)
                    require(status == ("duplicate" if teach else "observed"), "unexpected receipt")
                    meter.update(unique_items=batch.count, retry_items=batch.retry_items)
                    meter[status] += 1
                finally:
                    batch.stop()
                require(state(self.host) == before, "changed on re-delivery")
        require(meter["supplied"] == meter["unique_items"]+meter["retry_items"], "accounting")
        return meter

    async def one(self, case):
        from agents import Agent, Runner, RunConfig, function_tool
        from agents.models.interface import ModelTracing
        from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
        from agents.testing import ScriptedModel, assistant_message
        from openai.types.responses import ResponseFunctionToolCall

        both = asyncio.Event()
        release = asyncio.Event()
        cancelling = case in ("immediate", "after_turn")
        if not cancelling:
            release.set()
        started, finished = [], []

        async def work(slot):
            require(slot in (1, 2, 3) and slot not in started, "unexpected synthetic tool")
            started.append(slot)
            if slot != 3:
                if len(started) == 2:
                    both.set()
                await asyncio.wait_for(both.wait(), 10)
                await asyncio.wait_for(release.wait(), 10)
            else:
                require(sorted(finished) == [1, 2], "second round before both results")
            finished.append(slot)
            return OUTPUT+str(slot)

        @function_tool(name_override="fixture_tick", failure_error_function=None)
        async def tick(slot: int) -> str:
            """Return a fixed synthetic value."""
            return await work(slot)

        @function_tool(name_override="fixture_scan", failure_error_function=None)
        async def scan(slot: int) -> str:
            """Return a fixed synthetic value from a different synthetic tool."""
            return await work(slot)

        def call(slot, alias):
            return ResponseFunctionToolCall(type="function_call", id="item"+str(slot),
                                            call_id="slot"+str(slot), name=alias,
                                            arguments=json.dumps({"slot": slot}), status="completed")

        first = "fixture_scan" if case == "contrary" else "fixture_tick"
        model = ScriptedModel([[call(1, first), call(2, "fixture_tick")],
                               [call(3, "fixture_scan")], [assistant_message(END)]], emit_traces=False)
        agent = Agent(name="Offline", model=model, tools=[tick, scan])
        teach = case not in ("shadow", "contrary")
        group = self.group if case in ("teacher", "repeat") else token_hex(32)
        if case == "teacher":
            old = self.table.start(self.source, token_hex(32), 0, shadow=self.view)
            try:
                VisibleRun.for_sdk(old, agent)
            except ValueError:
                require(old.phase == "closed", "old reader")
                self.costs["old_version_refusal"] += 1
            else:
                raise ValueError("unexpected compatibility claim")
        consumer, hint = self.start(agent, group, teach)
        hints = {} if hint is None else {0: hint.label}
        seen = []
        status = None
        task = None
        try:
            run = Runner.run_streamed(agent, QUESTION, max_turns=3,
                                      run_config=RunConfig(tracing_disabled=True,
                                                           trace_include_sensitive_data=False))
            self.costs["runners"] += 1
            if cancelling:
                async def cancel_at_overlap():
                    await asyncio.wait_for(both.wait(), 10)
                    consumer.stop()
                    run.cancel(mode=case)
                    release.set()
                task = asyncio.create_task(cancel_at_overlap())
            async for event in run.stream_events():
                if isinstance(event, RawResponsesStreamEvent):
                    continue
                if isinstance(event, AgentUpdatedStreamEvent):
                    require(event.new_agent is agent, "handoff")
                    continue
                require(isinstance(event, RunItemStreamEvent), "expected item")
                seen.append(event)
                if cancelling and both.is_set():
                    continue
                if status is not None:
                    continue
                if len(seen) == 2 and case == "stop_observation":
                    consumer.stop()
                    status = "stopped"
                    continue
                if len(seen) == 2 and case == "withdraw":
                    require(self.host.withdraw(self.source) == 2, "withdraw both purposes")
                permit = not (case == "decline" and len(seen) == 2)
                try:
                    output = consumer.deliver(consumer.identity, len(seen)-1, ((permit, lambda: event),))
                except (ValueError, PermissionError) as error:
                    expected = {"withdraw": PermissionError, "decline": ValueError}
                    require(case in expected and type(error) is expected[case] and len(seen) == 2,
                            "unexpected refusal")
                    status = "denied"
                else:
                    if output is not None:
                        hints[len(seen)] = output.label
            if task:
                await task
            self.costs.update(tool_started=len(started), tool_completed=len(finished),
                              overlapping=int(both.is_set()), model_turns=len(model.calls))
            require(both.is_set() and all(c.streamed and c.tracing is ModelTracing.DISABLED
                                          for c in model.calls), "concurrency or tracing")
            if cancelling:
                require(len(model.calls) == 1 and 3 not in started and run.final_output is None, "cancellation")
                require(run._cancel_mode == case and consumer.channel.phase == "closed",
                        "host and observer cancellation")
                if case == "after_turn":
                    require(len(finished) == 2, "graceful drain")
                return dict(started=len(started), finished=len(finished), complete=bool(run.is_complete),
                            items=len(seen), status="cancelled")
            model.assert_complete()
            require(run.final_output == END and run.is_complete and run.interruptions == []
                    and run.checkpoint_reason is None and len(model.calls) == 3, "host rejected terminal")
            require([e.name for e in seen] == ["tool_called"]*2+["tool_output"]*2+
                    ["tool_called", "tool_output", "message_output_created"], "delivery order")
            require(sorted(finished) == [1, 2, 3] and
                    sorted(e.item.output for e in seen if e.name == "tool_output")
                    == [OUTPUT+str(i) for i in (1, 2, 3)], "host verification")
            if case == "terminal_refusal":
                try:
                    close(consumer, run, False)
                except ValueError:
                    status = "denied"
                else:
                    raise ValueError("unexpected acceptance")
            if status is None:
                status = close(consumer, run)
            if teach:
                require(not hints, "teaching suggestion")
            expected = {**REFERENCE, 0: NAMES[first]}
            require(set(hints) <= expected.keys(), "partial output")
            if case == "shadow":
                require(hints == REFERENCE, "shadow coverage")
                self.grid_result = self.grid(agent, run, seen)
            if case == "contrary":
                require(0 in hints and hints[0] != expected[0], "expected first-action miss")
            return dict(status=status, items=len(seen), hints=len(hints),
                        right=sum(v == expected[k] for k, v in hints.items()))
        finally:
            release.set()
            consumer.stop()
            if task and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


async def study():
    wall, cpu = perf_counter_ns(), process_time_ns()
    with TemporaryDirectory() as folder, closing(Controller(
            Path(folder)/"model.db", "airline", create=True, clock=lambda: 10)) as host:
        demo = Study(host)
        reports = {}
        for case in ("teacher", "repeat", "shadow", "contrary", "decline", "terminal_refusal",
                     "stop_observation", "immediate", "after_turn", "withdraw"):
            before = state(host)
            reports[case] = await asyncio.wait_for(demo.one(case), timeout=30)
            after = state(host)
            require(after[2] == 1, "unexpected terminal write")
            wanted = {"repeat": "duplicate", "teacher": "learned", "shadow": "observed",
                      "contrary": "observed", "decline": "denied", "terminal_refusal": "denied",
                      "stop_observation": "stopped", "immediate": "cancelled",
                      "after_turn": "cancelled", "withdraw": "denied"}
            require(reports[case]["status"] == wanted[case], "outcome")
            if case == "teacher":
                require(reports[case]["status"] == "learned", "failed to learn")
                require(host._store._read()[2][:, 64, 64].sum() == 3, "three action positions")
            elif case == "withdraw":
                require(not np.any(host._store._read()[2]), "not cleared")
            else:
                require(before == after, "unexpected change")
        require(reports["repeat"]["status"] == "duplicate", "duplicate")
        require(not any(v[-1] for v in demo.table.ledger()), "active lease")
        rows = "\n".join(host._store.db.iterdump())
        require(all(s not in rows and s.encode().hex().upper() not in rows for s in
                    (QUESTION, END, OUTPUT, "slot1", *NAMES, demo.fit, demo.view)), "fixture content retained")
        return dict(cases=reports, aggregate=demo.costs, partitions=demo.grid_result,
                    learned=1, action_rows=3, ending_rows=0, seen=1, active=0,
                    elapsed_ns=perf_counter_ns()-wall, cpu_ns=process_time_ns()-cpu,
                    sdk=version("openai-agents"), python=sys.version.split()[0])


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(study()), sort_keys=True, separators=(",", ":")))
