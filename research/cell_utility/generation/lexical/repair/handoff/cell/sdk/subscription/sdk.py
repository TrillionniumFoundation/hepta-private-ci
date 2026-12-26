"""Same pinned SDK approvals as marginal.sdk, optionally skipping one redundant request."""
from collections import Counter
from importlib.metadata import version
import json

from .......data import require
from ..marginal.protocol import ASK, ALLOW, SEARCH, BASE, OUTER, CHECK, COMPLETE, NO_CONSENSUS, DENIED

NAME = "offline_fixture_step"


async def service(reader, site, compact):
    # Imported only within offline().
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "pinned offline SDK")
    stats = Counter()
    revision = reader.revision
    queue = [ASK]
    issued = permit = stop = None
    consent = False

    @function_tool(name_override=NAME, failure_error_function=None, needs_approval=True)
    async def one(ctx: ToolContext, slot: int) -> str:
        """Run the approved step on this public offline simulation only."""
        nonlocal issued, permit, stop, consent
        require(issued == permit == (ctx.tool_call_id, slot) and slot == queue.pop(0)
                and reader.revision == revision and stop is None, "one approved current step")
        stats["entered"] += 1
        issued = permit = None
        if slot == ASK:
            code, preference, consent = site.ask()
            if not consent:
                # The scripted permission denial will block this at the SDK interruption.
                queue.append(ALLOW)
                return "not_permitted"
            status, result = reader.serve([code], tuple)
            require(status == "committed", "active local reader")
            value, = result
            if value < 0:
                stop = NO_CONSENSUS
            else:
                queue.append(ALLOW)
                if not compact:
                    queue.append(SEARCH)
                queue.extend(BASE+i for i in range(9) if value & (1 << i))
                if not preference:
                    queue.append(OUTER)
                queue.append(CHECK)
        else:
            require(consent, "explicit user assent")
            site.effect(slot)
            if slot == CHECK:
                require(not queue, "final user check")
                stats["checks"] += 1
                stop = COMPLETE
            else:
                stats["writes"] += 1
        return "recorded"

    def propose(call):
        nonlocal issued
        require(call.tracing is ModelTracing.DISABLED, "disabled tracing")
        stats["model_calls"] += 1
        if stop is not None:
            return [assistant_message("done")]
        require(issued is None and permit is None and queue, "one pending action")
        code = str(stats["model_calls"])
        issued = ("local_"+code, queue[0])
        return [ResponseFunctionToolCall(type="function_call", status="completed", id="x_"+code,
                name=NAME, call_id=issued[0], arguments=json.dumps({"slot": queue[0]}))]

    model = ScriptedModel([ModelStep.respond(propose) for _ in range(18)], emit_traces=False)
    agent = Agent(name="local_public_mock", tools=[one], model=model)
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    state = "begin_mock"
    while True:
        result = await Runner.run(agent, state, max_turns=18, run_config=config)
        require(stats["approved"] == stats["entered"], "one invocation per approval")
        if not result.interruptions:
            break
        item, = result.interruptions
        raw = item.raw_item
        require(raw.name == item.tool_name == NAME and json.loads(raw.arguments) == {"slot": queue[0]}
                and issued == (raw.call_id, queue[0]) and permit is None, "matching SDK request")
        stats["interruptions"] += 1
        state = result.to_state()
        if queue[0] != ASK and not consent:
            require(queue[0] == ALLOW and stats["writes"] == 0, "refuse before first effect")
            state.reject(item, always_reject=False, rejection_message="not_authorized")
            stats["denied"] += 1
            issued = None
            stop = DENIED
        else:
            state.approve(item, always_approve=False)
            permit = issued
            stats["approved"] += 1
    require(result.final_output == "done" and permit is None and issued is None
            and stop is not None and stats["interruptions"] == stats["approved"]+stats["denied"]
            and stats["model_calls"] == stats["interruptions"]+1, "final SDK accounting")
    return stop, stats
