"""Single stream owner. No script data leave this process. The receiver must answer before generation."""
import asyncio
from contextlib import contextmanager
from secrets import token_hex
import select
import subprocess
import sys
import json
import time

from host import LEARN, SHADOW
from host.adapter.live import VisibleRun
from host.native_cell.exercise import ALIAS
from prefix import Q, encoded
from stream_owner import require
from .reader import catalog


def enroll(owner, purpose, source=None, *, native=True):
    src = token_hex(32) if source is None else source
    lease = owner.endpoint.grant(src, purpose, approved=True, until=int(time.time())+3600)
    if not native:
        return lease
    return src, lease, owner.approve(src, lease, purpose, approved=True)


class Link:
    def __init__(self, child):
        self.child = child
        self.bytes = {}
        self.elapsed = []
        self.read_ns = []

    def rpc(self, kind, msg):
        wire = encoded(msg)+b"\n"
        self.child.stdin.write(wire)
        self.child.stdin.flush()
        require(select.select([self.child.stdout], [], [], 30)[0], "receiver timeout")
        response = self.child.stdout.readline(32768)
        require(response.endswith(b"\n"), "receiver incomplete")
        totals = self.bytes.setdefault(kind, [0, 0, 0])
        totals[0] += 1
        totals[1] += len(wire)
        totals[2] += len(response)
        return json.loads(response)

    def predict(self, state, hint):
        start = time.perf_counter_ns()
        prepare, value, duration = self.rpc("predict", ["predict", state, hint])
        self.elapsed.append(time.perf_counter_ns()-start)
        self.read_ns.append(duration)
        require(prepare == int(value > Q//2) and 0 <= value <= Q, "receipt")
        return prepare, value


@contextmanager
def reader(owner, path, shadow, feedback):
    start = time.perf_counter_ns()
    with subprocess.Popen([sys.executable, "-B", "-m", "host.native_cell.utility.reader"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        pipe = Link(child)
        try:
            require(pipe.rpc("control", dict(path=str(path), domain=owner.endpoint.domain,
                        worker=str(owner.worker), shadow=shadow, feedback=feedback,
                        approved=True)) is True, "independent reader")
            pipe.start_ns = time.perf_counter_ns()-start
            yield pipe
            if child.poll() is None:
                require(pipe.rpc("control", ["close"]) is True, "reader shutdown")
        finally:
            child.stdin.close()
            require(child.wait(timeout=30) == 0, "reader status")


async def score(owner, shadow, link, batches):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    permits = asyncio.Queue(maxsize=1)
    receipts, turns = [], []
    released = 0

    class Gated(ScriptedModel):
        async def stream_response(self, *args, **kwargs):
            nonlocal released
            i = await asyncio.wait_for(permits.get(), timeout=30)
            require(i == released == len(self.calls) and i+1 == len(receipts), "before model")
            released += 1
            async for item in super().stream_response(*args, **kwargs):
                yield item

    @function_tool(name_override=ALIAS, failure_error_function=None)
    async def inert(slot: int) -> str:
        """Local synthetic marker."""
        await asyncio.sleep(0)
        return "fixture_response_marker"

    def call(i, j):
        return ResponseFunctionToolCall(type="function_call", status="completed", name=ALIAS,
            call_id=f"fixture_call_{i}_{j}", id=f"fixture_item_{i}_{j}", arguments='{"slot":0}')

    script = [[call(i, j) for j in range(n)] for i, n in enumerate(batches)]
    model = Gated([*script, [assistant_message("fixture_answer_marker")]], emit_traces=False)
    agent = Agent(name="synthetic", model=model, tools=[inert])
    channel = owner.endpoint.start(shadow[0], token_hex(32), 0, shadow=shadow[1])
    observer = VisibleRun.for_sdk(channel, agent)

    def predict(hint):
        require(not channel.remaining and not observer.pending
                and len(receipts) == released == len(turns), "no partial prefix")
        binary = -1
        if hint is not None:
            require(hint.label == "reply" or hint.label in catalog(owner.endpoint.domain).values(), "unexpected label")
            binary = int(hint.label != "reply")
        state = 0 if not turns else turns[-1]+2*int(len(turns) > 1)
        receipts.append(link.predict(state, binary))
        permits.put_nowait(released)

    try:
        predict(observer.begin(accepted=True))
        config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
        run = Runner.run_streamed(agent, "fixture_question_marker", max_turns=65, run_config=config)
        async for item in run.stream_events():
            if isinstance(item, RawResponsesStreamEvent):
                continue
            if isinstance(item, AgentUpdatedStreamEvent):
                require(item.new_agent is agent, "handoff")
                continue
            require(isinstance(item, RunItemStreamEvent), "visible item type")
            hint = observer.push(lambda: item, accepted=True)
            if item.name == "tool_output" and not channel.remaining:
                turns.append(min(2, len(observer.turns[-1])))
                predict(hint)
            elif item.name == "message_output_created":
                turns.append(0)
            else:
                require(hint is None, "partial result")
        model.assert_complete()
        require(all(c.streamed and c.tracing is ModelTracing.DISABLED for c in model.calls), "tracing")
        require(turns == [*batches, 0] and released == len(turns) == len(model.calls) == len(receipts)
                and run.final_output == "fixture_answer_marker", "terminal coverage")
        require(observer.finish(lambda: run, accepted=True, success=True) == "observed", "terminal")
        rows = link.rpc("settle", ["settle", turns, True])
        require(type(rows) is list and len(rows) == len(turns), "feedback acknowledgment")
        for (_, _, p, y, loss), (prepare, value), actual in zip(rows, receipts, turns, strict=True):
            require(p["cell"] == value and y == int(actual != 0) and loss == int(prepare != y),
                    "prediction changed")
        return rows
    except BaseException:
        if link.child.poll() is None:
            link.rpc("control", ["abort"])
        raise
    finally:
        observer.abort()
