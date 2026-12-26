"""Sequential needs_approval tool calls in an isolated local SDK Runner."""
from collections import Counter
from importlib.metadata import version
import json

from .......data import require
from .model import BIND, MISSING, MASK, reads

NAME = "approved_local_projection"


async def observe(query, consent, oracle):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    count = Counter(tasks=1)
    if query == "none":
        return 0, count
    queue = list(reads(query))
    count["user_permissions"] = 1
    issued = permit = None
    answer = 0

    @function_tool(name_override=NAME, failure_error_function=None, needs_approval=True)
    async def local(ctx: ToolContext, step: int) -> str:
        """Execute one approved offline observation only."""
        nonlocal permit, issued, answer
        require(consent and issued == permit == (ctx.tool_call_id, step)
                and step == queue.pop(0), "one current authorization")
        permit = issued = None
        count["entered"] += 1
        count["identification" if step == BIND else "queries"] += 1
        response = oracle(step)
        if response == MISSING:
            answer = MISSING
            queue.clear()
            count["unavailable"] += 1
        else:
            require(response & ~MASK[query] == 0 and (step != BIND or response == 0), "permitted projection")
            answer |= response
        return "recorded"

    def propose(call):
        nonlocal issued
        require(call.tracing is ModelTracing.DISABLED and issued is None, "one step, no tracing")
        count["model_calls"] += 1
        if not queue:
            return [assistant_message("closed")]
        tag = str(count["model_calls"])
        issued = ("step_"+tag, queue[0])
        return [ResponseFunctionToolCall(type="function_call", status="completed", id="item_"+tag,
                                         call_id=issued[0], name=NAME, arguments=json.dumps({"step": queue[0]}))]

    model = ScriptedModel([ModelStep.respond(propose) for _ in range(5)], emit_traces=False)
    agent = Agent(name="local_simulation_only", tools=[local], model=model)
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    state = "begin"
    while True:
        result = await Runner.run(agent, state, max_turns=5, run_config=config)
        require(count["approved"] == count["entered"], "one read per approval")
        if not result.interruptions:
            break
        item, = result.interruptions
        call = item.raw_item
        require(call.name == item.tool_name == NAME and json.loads(call.arguments) == {"step": queue[0]}
                and issued == (call.call_id, queue[0]) and permit is None, "matching pending observation")
        count["interruptions"] += 1
        state = result.to_state()
        if not consent:
            require(queue[0] == BIND and count["entered"] == 0, "reject before identification")
            state.reject(item, always_reject=False, rejection_message="not_authorized")
            count["denied"] += 1
            issued = None
            answer = MISSING
            queue.clear()
        else:
            state.approve(item, always_approve=False)
            count["approved"] += 1
            permit = issued
    require(result.final_output == "closed" and issued is None and permit is None and not queue
            and count["interruptions"] == count["approved"]+count["denied"]
            and count["model_calls"] == count["interruptions"]+1, "final SDK receipt")
    if answer != MISSING:
        count["reply_bits"] = MASK[query].bit_count()
    return answer, count
