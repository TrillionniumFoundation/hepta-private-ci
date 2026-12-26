"""The direct and local SDK paths feed identical projections to independent controllers."""
from collections import Counter
from importlib.metadata import version
import json

from .......data import require
from .policy import Dialogue


def direct(service, arm, table):
    host = Dialogue(arm, table)
    while host.pending is not None:
        host.advance(service.step(host.pending))
    service.close()
    require(host.history == service.control.history, "same approved direct procedure")
    return host


async def approved(service, arm, table):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "fixed offline SDK")
    fees = Counter(tasks=1, permissions=1)
    host = Dialogue(arm, table)
    issued = permit = None
    name = "approved_offline_diagnosis"

    @function_tool(name_override=name, failure_error_function=None, needs_approval=True)
    async def invoke(ctx: ToolContext, step: int) -> str:
        """One individually approved public mock tool with its permitted reply."""
        nonlocal issued, permit
        require(issued == permit == (ctx.tool_call_id, step) and step == host.pending, "one matching approval")
        issued = permit = None
        fees["entered"] += 1
        host.advance(service.step(step))
        return "recorded"

    def propose(call):
        nonlocal issued
        require(call.tracing is ModelTracing.DISABLED and issued is None, "offline control")
        fees["model_calls"] += 1
        if host.pending is None:
            return [assistant_message("closed")]
        tag = str(fees["model_calls"])
        issued = ("pending_"+tag, host.pending)
        return [ResponseFunctionToolCall(type="function_call", status="completed", id="item_"+tag,
                name=name, call_id=issued[0], arguments=json.dumps({"step": host.pending}))]

    agent = Agent(name="local_simulated_diagnosis", tools=[invoke], model=ScriptedModel(
        [ModelStep.respond(propose) for _ in range(24)], emit_traces=False))
    state = "begin"
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    while True:
        result = await Runner.run(agent, state, max_turns=24, run_config=config)
        require(fees["approved"] == fees["entered"], "one invocation per grant")
        if not result.interruptions:
            break
        item, = result.interruptions
        tool = item.raw_item
        require(tool.name == item.tool_name == name and json.loads(tool.arguments) == {"step": host.pending}
                and issued == (tool.call_id, host.pending) and permit is None, "current local request")
        state = result.to_state()
        state.approve(item, always_approve=False)
        permit = issued
        fees.update(approved=1, interruptions=1)
    service.close()
    require(host.pending is None and result.final_output == "closed" and issued is permit is None
            and fees["entered"] == fees["model_calls"]-1 == host.costs["entered"]
            and host.history == service.control.history, "end of isolated simulation")
    return host, fees
