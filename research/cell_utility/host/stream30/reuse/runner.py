"""A scripted Runner emits every original position and consumes the exact granted projection."""
import asyncio
from collections import Counter
from dataclasses import astuple
import json

from prefix import encoded
from stream_owner import require
from ..connection.model import begin, elapsed
from ..connection.public import DIRECT, CONNECTION, answer


async def run_batch(wire, scope, seq, group, db, *, confirm=True):
    from agents import Agent, RunConfig, Runner, function_tool
    from agents.testing import ScriptedModel, assistant_message
    from agents.models.interface import ModelTracing
    from openai.types.responses import ResponseFunctionToolCall

    require(scope.read and scope.review, "consent before SDK start")
    arrived, values, sent = set(), [], {}
    entered = asyncio.Event()
    totals = Counter(calls=len(group), runners=1)
    released = False

    async def receive(method, slot):
        require(0 <= slot < len(group) and slot not in arrived and group[slot][0] == method,
                "one authorized slot")
        arrived.add(slot)
        if len(arrived) == len(group):
            t = begin()
            output, charge = wire.call("read", astuple(scope), seq, group)
            values.extend(output)
            totals["rpc"], totals["rpc_cpu"] = elapsed(t)
            for k, val in zip(("scans", "prior", "same", "lookup", "lookup_cpu"), charge, strict=True):
                totals[k] += val
            entered.set()
        await asyncio.wait_for(entered.wait(), timeout=10)
        # Reconcile by slot even if the SDK resumes waiters out of order.
        await asyncio.sleep(0)
        sent[slot] = values[slot]
        return values[slot]

    def tool(name):
        @function_tool(name_override=name, failure_error_function=None)
        async def lookup(slot: int) -> str:
            """Return the scoped read-only lookup result."""
            return await receive(name, slot)
        return lookup

    calls = [ResponseFunctionToolCall(type="function_call", id="item"+str(i),
             name=key[0], call_id="slot"+str(i), status="completed",
             arguments=json.dumps({"slot": i})) for i, key in enumerate(group)]
    model = ScriptedModel([calls, [assistant_message("local_done")]], emit_traces=False)
    agent = Agent(name="offline", model=model, tools=[tool(DIRECT), tool(CONNECTION)])
    try:
        start = begin()
        result = await Runner.run(agent, "local fixture", max_turns=2,
                                  run_config=RunConfig(tracing_disabled=True,
                                                       trace_include_sensitive_data=False))
        totals["sdk"], totals["sdk_cpu"] = elapsed(start)
        model.assert_complete()
        require(result.final_output == "local_done" and len(model.calls) == 2
                and all(c.tracing is ModelTracing.DISABLED for c in model.calls), "completion")
        start = begin()
        delivered = [item for item in result.new_items if item.type == "tool_call_output_item"]
        require(len(delivered) == len(group) == len(values) == len(sent), "complete batch")
        visible = {item.raw_item["call_id"]: item.output for item in delivered}
        for i, key in enumerate(group):
            expected = answer(db, key[1:], connect=key[0] == CONNECTION)
            totals["empty"] += int(not expected)
            want = len(expected) if scope.contract == "count" else expected
            require(visible.get("slot"+str(i)) == sent[i] == encoded(want).decode("ascii"),
                    "response mismatch")
        totals["verify"], totals["verify_cpu"] = elapsed(start)
        start = begin()
        slots, size = wire.call("settle", astuple(scope), seq, confirm)
        released = True
        totals["settle"], totals["settle_cpu"] = elapsed(start)
        totals["slots"], totals["size"] = slots, size
        return totals
    finally:
        if not released:
            wire.call("close")
