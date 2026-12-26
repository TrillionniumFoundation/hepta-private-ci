"""Local SDK fixture. Synthetic, read-only and non-streaming. No API provider."""
import asyncio
from contextlib import closing
from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

from agents import (Agent, Model, ModelResponse, ModelSettings, RunConfig, Runner,
                    Usage, function_tool, set_tracing_disabled)
from agents.tracing import set_trace_provider
from agents.tracing.provider import DefaultTraceProvider
from openai.types.responses import (ResponseFunctionToolCall, ResponseOutputMessage,
                                    ResponseOutputText)

from agent_sdk import Arrival, Watch, prefix, require
from host.controller import Controller, LEARN, SHADOW

COMMAND = {"order": "get_order_details", "product": "get_product_details",
           "name": "get_user_details", "payment": "calculate"}
TOOLS = tuple(COMMAND.values())
MARK = "sdk-local-control-1709"
OFFLINE = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)


@dataclass(frozen=True)
class Request:
    keys: tuple
    noise: str

    @property
    def cues(self):
        return sorted((*self.keys, self.noise) if self.noise else self.keys)

    @property
    def plan(self):
        return tuple(COMMAND[key] for key in self.keys)


def problems(panel):
    require(panel in ("fit", "familiar", "compose"), "panel")
    for size in ((3, 4) if panel == "compose" else (1, 2)):
        for keys in combinations(COMMAND, size):
            for noise in (("", "help", "confirm", "yes") if panel == "fit" else ("status",)):
                yield Request(keys, noise)


class Books:
    """Private fixture oracle checks calls and values. It sees no model weights."""
    def __init__(self, number):
        self.values = {name: 1 + (number * 31 + 97 * i) % 503 for i, name in enumerate(TOOLS)}
        self.done = []
        self.tools = [self.tool(name) for name in TOOLS]

    def tool(self, name):
        @function_tool(name_override=name, failure_error_function=None)
        async def read(marker: str) -> str:
            """Read the local fixture value."""
            require(marker == MARK, "invalid marker")
            await asyncio.sleep(0)
            self.done.append(name)
            return json.dumps(dict(value=self.values[name], marker=MARK))
        return read

    def verify(self, request, result):
        return (not result.interruptions and sorted(self.done) == sorted(request.plan)
                and result.final_output == str(sum(self.values[n] for n in request.plan)))


def call(name, i):
    return ResponseFunctionToolCall(type="function_call", call_id=f"local{i}",
                                    name=name, arguments=json.dumps(dict(marker=MARK)))


def reply(total):
    text = ResponseOutputText(type="output_text", text=str(total), annotations=[])
    return ResponseOutputMessage(type="message", role="assistant", id="finish",
                                 content=[text], status="completed")


class Script(Model):
    def __init__(self, steps, barrier=None):
        self.steps, self.barrier, self.index = steps, barrier, 0

    def choose(self):
        return self.steps[self.index] if self.index < len(self.steps) else "reply"

    async def get_response(self, system_instructions, input, *args, **kwargs):
        if self.index == 0 and self.barrier is not None:
            await self.barrier.wait()
        action = self.choose()
        self.index += 1
        if action == "reply":
            values = [json.loads(row["output"])["value"] for row in input
                      if isinstance(row, dict) and row.get("type") == "function_call_output"]
            output = [reply(sum(values))]
        elif isinstance(action, tuple):
            output = [call(name, self.index*100+i) for i, name in enumerate(action)]
        else:
            output = [call(action, self.index)]
        return ModelResponse(output=output, usage=Usage(), response_id=None)

    async def stream_response(self, *args, **kwargs):
        raise RuntimeError("non-streaming fixture")
        yield


def actor(model, books):
    return Agent(name="local", model=model, instructions=MARK,
                 tools=books.tools, model_settings=ModelSettings(parallel_tool_calls=False))


async def execute(agent, watch=None):
    return await Runner.run(agent, MARK, hooks=watch, run_config=OFFLINE, max_turns=8)


def permits(host, until=20):
    source = secrets.token_hex(32)
    return (source, host.grant(source, LEARN, until=until, approved=True),
            host.grant(source, SHADOW, until=until, approved=True))


def observe(host, keys, unit, mode, request, agent):
    if mode == "off":
        return None, None
    require(mode in ("learn", "arrival", "shadow"), "mode")
    source, learn, shadow = keys
    def fresh():
        return host.start(source, unit, 0, learn=learn)
    if mode == "arrival":
        sink = Arrival(host, source, unit, 0, learn=learn)
    elif mode == "learn":
        sink = fresh()
    else:
        sink = host.start(source, unit, 0, shadow=shadow)
    return Watch(agent, agent.tools, request.cues, sink), fresh if mode == "arrival" else None


async def run(host, keys, unit, mode, request, number, *, backward=False, barrier=None, steps=None):
    ledger = Books(number)
    plan = request.plan[::-1] if backward else request.plan
    agent = actor(Script(plan if steps is None else steps, barrier), ledger)
    watch, fresh = observe(host, keys, unit, mode, request, agent)
    try:
        result = await execute(agent, watch)
        ok = ledger.verify(request, result)
        status = watch.finish(verified=ok, current=fresh) if watch else "off"
        return dict(verified=ok, status=status, calls=len(ledger.done),
                    actions=watch.attempts if watch else 0, hits=watch.hits if watch else 0,
                    offers=watch.offers if watch else 0)
    finally:
        if watch:
            watch.cancel()


def local(directory, clock=lambda: 1):
    set_trace_provider(DefaultTraceProvider())
    set_tracing_disabled(True)
    return closing(Controller(Path(directory)/"store", "retail", create=True, clock=clock))
