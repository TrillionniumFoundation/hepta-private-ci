"""Fixed synthetic single-agent timing study. Only the local user can opt into teaching."""
import asyncio
from contextlib import closing
import json
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, process_time_ns as cpu

from host import Controller
from stream_owner import require
from ..trial import (END, NAMES, OUTPUT, QUESTION, REFERENCE, Study, close, entries, offline, state)
from .metrics import BUDGET, MODES, NS, schedule, summarize


class Watch:
    """Signals carry no action or suggestion. Every path has the same host-ready notification."""
    def __init__(self, pace):
        self.pace = pace
        self.ready = [asyncio.Event(), asyncio.Event()]
        self.hooks, self.dispatch, self.compute, self.output = [], [], [], []
        self.waits, self.timeouts = [], 0
        self.starts, self.finished = {}, set()
        self.hints = {}

    async def gate(self):
        self.hooks.append(now())
        turn = len(self.hooks)-1
        if self.pace == "G" and turn:
            start = now()
            if not self.ready[turn-1].is_set():
                try:
                    await asyncio.wait_for(self.ready[turn-1].wait(), BUDGET/1e9)
                except TimeoutError:
                    self.timeouts += 1
            self.waits.append(now()-start)

    async def timed(self, original, turn):
        try:
            if self.pace == "L" and turn:
                start = now()
                await asyncio.sleep(5*NS/1e9)
                self.waits.append(now()-start)
            self.compute.append(now())
            async for event in original:
                if len(self.output) == turn:
                    self.output.append(now())
                yield event
        finally:
            await original.aclose()

    def record(self, index, hint):
        stamp = now()
        if hint is not None:
            require(index in REFERENCE and index not in self.hints, "invalid opportunity")
            self.hints[index] = stamp, hint.label

    def actions(self, first):
        require(len(self.compute) == len(self.dispatch) == len(self.output) == 3, "model count")
        require(len(self.hooks) == (3 if self.pace in "KG" else 0), "hook count")
        expected = {**REFERENCE, 0: NAMES[first]}
        values = []
        for turn, position in enumerate((0, 4, 6)):
            d, c, o = self.dispatch[turn], self.compute[turn], self.output[turn]
            require(d <= c <= o, "model clock")
            deadlines = dict(dispatch=d, compute=c, output=o)
            if self.hooks:
                require(self.hooks[turn] <= d, "late hook")
                deadlines["hook"] = self.hooks[turn]
            if turn != 2:
                f = min(self.starts[1], self.starts[2]) if turn == 0 else self.starts[3]
                require(o <= f, "tool before first event")
                deadlines["function"] = f
            h, label = self.hints.get(position, (None, None))
            values.append((deadlines, h, h is not None and label == expected[position]))
        return values


def fixture(clock, first):
    from agents import Agent, RunHooks, function_tool
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    class Start(RunHooks):
        async def on_llm_start(self, *args, **kwargs):
            await clock.gate()

    class Local(ScriptedModel):
        def stream_response(self, *args, **kwargs):
            clock.dispatch.append(now())
            return clock.timed(super().stream_response(*args, **kwargs), len(clock.dispatch)-1)

    both = asyncio.Event()

    async def work(slot):
        require(slot in (1, 2, 3) and slot not in clock.starts, "unexpected tool")
        clock.starts[slot] = now()
        if slot == 3:
            require(clock.finished == {1, 2}, "tool order")
        else:
            if len(clock.starts) == 2:
                both.set()
            await asyncio.wait_for(both.wait(), 10)
        clock.finished.add(slot)
        return OUTPUT+str(slot)

    @function_tool(name_override="fixture_tick", failure_error_function=None)
    async def tick(slot: int) -> str:
        """Return a fixed synthetic value."""
        return await work(slot)

    @function_tool(name_override="fixture_scan", failure_error_function=None)
    async def scan(slot: int) -> str:
        """Return the same fixed synthetic value."""
        return await work(slot)

    def call(slot, alias):
        return ResponseFunctionToolCall(type="function_call", id="item"+str(slot),
                                        call_id="slot"+str(slot), name=alias,
                                        arguments=json.dumps({"slot": slot}), status="completed")

    model = Local([[call(1, first), call(2, "fixture_tick")], [call(3, "fixture_scan")],
                   [assistant_message(END)]], emit_traces=False)
    return (Agent(name="Offline", model=model, tools=[tick, scan]),
            Start() if clock.pace in "KG" else None)


async def one(study, script, pace, mode):
    from agents import RunConfig, Runner
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent

    begin, used = now(), cpu()
    first = "fixture_tick" if script == "same" else "fixture_scan"
    clock = Watch(pace)
    agent, hooks = fixture(clock, first)
    group = token_hex(32)
    channel = None
    packets = offset = pending = completed = 0
    items, batch = [], []
    try:
        if mode != "N":
            channel, hint = study.start(agent, group)
            clock.record(0, hint)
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
            if channel is not None:
                batch.append(event)
                if (mode == "E" or terminal or (mode == "B" and len(batch) == 3)
                        or (mode == "R" and ready)):
                    hint = channel.deliver(channel.identity, offset, entries(batch))
                    clock.record(len(items), hint)
                    packets += 1
                    offset += len(batch)
                    batch.clear()
            if ready:
                clock.ready[completed].set()
                completed += 1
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
        if channel is not None:
            require(close(channel, run) == "observed" and offset == 7, "failed to observe")
    finally:
        if channel is not None:
            channel.stop()
    wall, duration = now()-begin, cpu()-used
    require(packets == {"E": 7, "N": 0, "B": 3, "R": 3}[mode], "packet count")
    return dict(actions=clock.actions(first), packets=packets, cpu=duration, wall=wall,
                timeouts=clock.timeouts, waits=clock.waits)


def delta(start):
    return {"wall": now()-start[0], "cpu": cpu()-start[1]}


async def measure(n=8):
    total = now(), cpu()
    with TemporaryDirectory() as td, closing(Controller(
            Path(td)/"state", "airline", create=True, clock=lambda: 10)) as host:
        study = Study(host)
        stages = {"setup": delta(total)}
        t = now(), cpu()
        require((await study.one("teacher"))["status"] == "learned", "teacher")
        frozen = state(host)
        stages["teacher"] = delta(t)
        t = now(), cpu()
        for mode in MODES:
            await one(study, "same", "P", mode)
            require(frozen == state(host), "warmup changed model")
        stages["warmup"] = delta(t)
        rows = {}
        t = now(), cpu()
        for key in schedule(n):
            k, script, pace, mode = key
            rows[key] = await asyncio.wait_for(one(study, script, pace, mode), 15)
            require(frozen == state(host), "model changed")
        stages["panel"] = delta(t)
        t = now(), cpu()
        require(host.withdraw(study.source) == 2, "withdraw")
        require(not host._store._read()[2].any() and not any(v[-1] for v in study.table.ledger()),
                "withdrawn statistics")
        stages["withdraw"] = delta(t)
    stages["total"] = delta(total)
    return dict(repeats=n, measured=len(rows), runners=len(rows)+5, withdrawn=2,
                stages=stages, panel=summarize(rows, n))


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(measure()), sort_keys=True, separators=(",", ":")))
