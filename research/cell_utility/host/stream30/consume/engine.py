"""Local scripted Runner only. No execution decisions come from learned state."""
import asyncio
from dataclasses import dataclass
import json
from secrets import token_hex
from time import perf_counter_ns as now

from host.adapter.projection import field
from stream_owner import require
from ..observer import attach
from ..trial import close
from .local import Approval, Key, PREFETCH, legal
from .learn import ENTRIES, translate


@dataclass
class Context:
    pool: object
    service: object
    ticket: Approval
    context: int | None = None
    result: int | None = None
    latency: int | None = None


def catalog(sites, revision):
    from agents import RunContextWrapper, function_tool

    def channel(index):
        @function_tool(name_override=f"channel_{index}", failure_error_function=None)
        async def mark(ctx: RunContextWrapper[Context]) -> str:
            """Give a local synthetic instrument class."""
            obj = ctx.context
            require(obj.context is None and obj.ticket.version == revision, "bad first stage")
            obj.context = index
            return f"local_{index}"
        return mark

    def receiver(key):
        @function_tool(name_override=key.name, failure_error_function=None)
        async def handle(ctx: RunContextWrapper[Context], version: int, values: list[int]) -> str:
            """Check one generated batch and compute its local reduction."""
            start = now()
            obj = ctx.context
            require(legal(obj.context) and obj.result is None, "wrong service order")
            future = obj.pool.submit(obj.service.demand, obj.ticket, obj.context,
                                     key, version, values, start)
            obj.result = await asyncio.wrap_future(future)
            obj.latency = now()-start
            return str(obj.result)
        return handle

    return ([channel(i) for i in range(6)] +
            [receiver(Key(s, revision, i)) for s in range(sites) for i in range(6)])


def scripted(task, pause, tools):
    from agents import Agent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    def call(n, name, arguments):
        return ResponseFunctionToolCall(type="function_call", id=f"generated{n}", call_id=f"turn{n}",
                                        name=name, arguments=json.dumps(arguments), status="completed")

    class Delayed(ScriptedModel):
        async def stream_response(self, *args, **kwargs):
            if len(self.calls) == 1 and pause:
                await asyncio.sleep(pause/1000)
            async for event in super().stream_response(*args, **kwargs):
                yield event

    model = Delayed([[call(1, f"channel_{task.context}", {})],
                     [call(2, task.key.name, dict(version=task.key.version, values=task.points))],
                     [assistant_message("fixture_done")]], emit_traces=False)
    return Agent(name="Bench", model=model, tools=tools)


async def run(pool, service, mode, tools, task, wait, owner, teacher=None):
    from agents import Runner, RunConfig
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent

    agent = scripted(task, wait, tools)
    ticket = Approval(token_hex(32), task.key.site, task.key.version,
                      service=True, observe=mode in PREFETCH, until=now()+30_000_000_000)
    ctx = Context(pool, service, ticket)
    pool.submit(service.issue, ticket).result(10)
    observer = None
    if teacher is not None or mode == "S":
        source, grant = teacher if teacher is not None else (owner.source, owner.view)
        observer, _ = attach(owner.endpoint, agent, source, ticket.unit, grant=grant,
                             input_approved=True, teach=teacher is not None)
    sent = None
    channel = None
    items = []
    try:
        result = Runner.run_streamed(agent, "synthetic", max_turns=3, context=ctx,
                                     run_config=RunConfig(tracing_disabled=True,
                                                          trace_include_sensitive_data=False))
        async for event in result.stream_events():
            if isinstance(event, RawResponsesStreamEvent):
                continue
            if isinstance(event, AgentUpdatedStreamEvent):
                require(event.new_agent is agent, "handoff")
                continue
            require(isinstance(event, RunItemStreamEvent), "unknown high-level event")
            hint = None
            if observer is not None:
                hint = observer.deliver(observer.identity, len(items), ((True, lambda: event),))
            items.append(event)
            if len(items) == 1:
                alias = event.item.raw_item.name
                require(event.name == "tool_called" and alias in ENTRIES, "invalid channel")
                channel = tuple(ENTRIES).index(alias)
            if len(items) == 2 and mode in PREFETCH:
                require(ticket.observe and event.name == "tool_output" and
                        field(event.item.raw_item, "call_id") == items[0].item.raw_item.call_id and
                        event.item.output == f"local_{channel}", "unconfirmed channel")
                sent = pool.submit(service.propose, ticket, channel,
                                   translate(hint.label) if hint is not None else None)
        if sent is not None:
            sent.result(10)
        agent.model.assert_complete()
        require(result.is_complete and result.final_output == "fixture_done" and not result.interruptions
                and result.checkpoint_reason is None and result._cancel_mode == "none", "terminal")
        require(len(agent.model.calls) == 3 and
                all(c.streamed and c.tracing is ModelTracing.DISABLED for c in agent.model.calls),
                "local stream only")
        require([v.name for v in items] == ["tool_called", "tool_output"]*2+
                ["message_output_created"], "incomplete")
        require(ctx.context == channel == task.context and ctx.result == task.expected
                and items[1].item.output == f"local_{channel}" and
                items[2].item.raw_item.name == task.key.name and
                items[3].item.output == str(task.expected), "wrong service outcome")
        if observer is not None:
            require(close(observer, result) == ("learned" if teacher else "observed"), "receipt")
        return ctx.latency
    finally:
        if observer is not None:
            observer.stop()
