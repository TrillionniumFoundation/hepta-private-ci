"""Each planned READ must stop at a real offline SDK interruption before invocation."""
from collections import Counter
from importlib.metadata import version
import json

from .......data import require
from ..observation.model import BIND, USAGE, DETAILS, MISSING
from .model import RECOVER, REFERENCE, ENCODERS

PLAN, MISS, DONE = 14, 254, 100
NAME = "approved_simulated_read"


def sequence(arm, selection):
    if arm == "none" or (arm == "C" and selection == "none"):
        return ()
    if arm == "setup":
        return BIND, DETAILS, PLAN
    if arm == "two":
        return BIND, USAGE, DETAILS
    return BIND, USAGE if arm == "C" and selection == "U" else DETAILS


async def observe(arm, selection, read):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    queue = list(sequence(arm, selection))
    tally = Counter(tasks=1)
    if not queue:
        return 0, tally
    tally["permissions"] = 1
    if arm == "setup":
        tally["cache_grants"] = 1
    issued = permit = None
    answer = 0

    @function_tool(name_override=NAME, failure_error_function=None, needs_approval=True)
    async def local(ctx: ToolContext, step: int) -> str:
        """Request one preapproved projection from a public mock database."""
        nonlocal permit, issued, answer
        require(arm != "deny" and issued == permit == (ctx.tool_call_id, step)
                and step == queue.pop(0), "one authorized local observation")
        issued = permit = None
        tally["entered"] += 1
        tally[{BIND: "identify", USAGE: "usage", DETAILS: "line", PLAN: "plan"}[step]] += 1
        result = read(step)
        if result == MISSING:
            queue.clear()
            tally["unavailable"] += 1
            answer = MISSING
        elif result == MISS:
            require(arm in RECOVER+("limited",) and step == DETAILS and not queue, "invalid tariff")
            tally["miss"] += 1
            if arm == "limited":
                answer = MISSING
            else:
                queue.append(USAGE)
        else:
            require(result in range(8) and (not queue or result == 0), "one final projection")
            if arm in ENCODERS:
                require(result < 2, "one-bit model")
            answer = result
        return "recorded"

    def propose(call):
        nonlocal issued
        require(call.tracing is ModelTracing.DISABLED and issued is None, "one step without tracing")
        tally["model_calls"] += 1
        if not queue:
            return [assistant_message("closed")]
        tag = str(tally["model_calls"])
        issued = ("step_"+tag, queue[0])
        return [ResponseFunctionToolCall(type="function_call", status="completed", id="item_"+tag,
                name=NAME, call_id=issued[0], arguments=json.dumps({"step": queue[0]}))]

    model = ScriptedModel([ModelStep.respond(propose) for _ in range(5)], emit_traces=False)
    agent = Agent(name="local_simulation_only", tools=[local], model=model)
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    state = "begin"
    while True:
        result = await Runner.run(agent, state, max_turns=5, run_config=config)
        require(tally["entered"] == tally["approved"], "authorization count")
        if not result.interruptions:
            break
        item, = result.interruptions
        call = item.raw_item
        require(call.name == item.tool_name == NAME and json.loads(call.arguments) == {"step": queue[0]}
                and issued == (call.call_id, queue[0]) and permit is None, "current request")
        tally["interruptions"] += 1
        state = result.to_state()
        if arm == "deny":
            require(queue[0] == BIND and tally["entered"] == 0, "before identification")
            state.reject(item, always_reject=False, rejection_message="not_authorized")
            tally["denied"] += 1
            issued = None
            answer = MISSING
            queue.clear()
        else:
            state.approve(item, always_approve=False)
            permit = issued
            tally["approved"] += 1
    require(result.final_output == "closed" and issued is None and permit is None and not queue
            and tally["interruptions"] == tally["approved"]+tally["denied"]
            and tally["model_calls"] == tally["interruptions"]+1, "SDK receipt")
    if answer != MISSING and arm != "setup":
        tally["reply_bits"] += 1 if arm in ENCODERS+REFERENCE else 3
    return answer, tally
