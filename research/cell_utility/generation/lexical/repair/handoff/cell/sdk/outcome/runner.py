"""Scripted SDK driving a single preapproved mock step per interruption."""
from collections import Counter
from importlib.metadata import version
import json

from .......data import require
from . import protocol as p

NAME = "public_mock_step"


async def execute(pipe, arm, learner):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "fixed offline SDK")
    count = Counter(tasks=1, permissions=1)
    queue = [p.BIND, p.LOCATION, p.DETAILS]
    issued = permit = None
    values = {}
    closed = False

    @function_tool(name_override=NAME, failure_error_function=None, needs_approval=True)
    async def one(ctx: ToolContext, step: int) -> str:
        """Execute one authorized step within the isolated public simulation."""
        nonlocal issued, permit, closed
        require(not closed and arm != "deny" and issued == permit == (ctx.tool_call_id, step)
                and step == queue.pop(0), "one pending authorization")
        issued = permit = None
        count["entered"] += 1
        value = values[step] = pipe.one(step)
        if step == p.DETAILS:
            # Submit the proposal before seeing the guard's response.
            offered = p.decide(learner, arm, value, values[p.LOCATION])
            require(offered in range(4), "supported assistant menu")
            pipe.send(bytes([p.PROPOSE, offered]))
            allowed = pipe.read(1)[0]
            require(allowed & ~offered == 0, "only drop, never add")
            count.update(suggested=offered.bit_count(), blocked=(allowed ^ offered).bit_count(),
                         changed=int(allowed != offered))
            if allowed & 1:
                queue.append(p.ROAM)
            if allowed & 2:
                queue.extend((p.ASK, p.PRICE, p.CONFIRM))
            queue.extend([p.REPORT] if arm == "core" else [p.NETWORK, p.MODE, p.SAVER, p.LINK])
        elif step == p.CONFIRM:
            if value:
                queue.insert(0, p.REFUEL)
            else:
                count["declined"] += 1
        elif step == p.LINK:
            queue.extend(p.actions(values[p.LOCATION], values)+[p.REPORT])
        elif step == p.REPORT:
            require(not queue, "final check")
            closed = True
        if step == p.BIND:
            count["identities"] += 1
        elif step == p.DETAILS:
            count["reads"] += 1
        elif step in (p.ROAM, p.REFUEL):
            count["assistant_ops"] += 1
        elif step in p.DEVICES:
            count["device_ops"] += 1
        elif step in (p.ASK, p.PRICE, p.CONFIRM):
            count["quote_steps"] += 1
        elif step == p.REPORT:
            count["reports"] += 1
        else:
            count["questions"] += 1
        return "recorded"

    def propose(call):
        nonlocal issued
        require(call.tracing is ModelTracing.DISABLED and issued is None, "no tracing, one outstanding item")
        count["model_calls"] += 1
        if closed:
            return [assistant_message("closed")]
        token = str(count["model_calls"])
        issued = ("pending_"+token, queue[0])
        return [ResponseFunctionToolCall(type="function_call", status="completed", id="trial_"+token,
                name=NAME, call_id=issued[0], arguments=json.dumps({"step": queue[0]}))]

    model = ScriptedModel([ModelStep.respond(propose) for _ in range(24)], emit_traces=False)
    agent = Agent(name="public_simulation", tools=[one], model=model)
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    state = "begin"
    while True:
        result = await Runner.run(agent, state, max_turns=24, run_config=config)
        require(count["entered"] == count["approved"], "one invocation per approved step")
        if not result.interruptions:
            break
        item, = result.interruptions
        call = item.raw_item
        require(call.name == item.tool_name == NAME and json.loads(call.arguments) == {"step": queue[0]}
                and issued == (call.call_id, queue[0]) and permit is None, "matching current item")
        count["interruptions"] += 1
        state = result.to_state()
        if arm == "deny":
            require(not count["entered"] and queue[0] == p.BIND, "identity not approved")
            state.reject(item, always_reject=False, rejection_message="not_authorized")
            count["denied"] += 1
            issued = None
            closed = True
            queue.clear()
        else:
            state.approve(item, always_approve=False)
            count["approved"] += 1
            permit = issued
    require(closed and result.final_output == "closed" and not queue and issued is None and permit is None
            and count["interruptions"] == count["approved"]+count["denied"]
            and count["model_calls"] == count["interruptions"]+1, "matched SDK ending")
    pipe.send(bytes([p.SEAL, count["entered"], count["denied"]]))
    require(pipe.read(1) == b"K", "service receipt")
    return count
