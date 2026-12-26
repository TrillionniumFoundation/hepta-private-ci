"""One local, individually approved public simulation step at a time."""
from collections import Counter
from importlib.metadata import version
import json

from .......data import require
from ..outcome import protocol as p
from .learner import AFTER, ASK_LIMIT, COMMIT, LIMIT, choose

NAME = "local_public_quantity"


async def episode(pipe, method, table):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, ModelStep, assistant_message
    from agents.tool_context import ToolContext
    from openai.types.responses import ResponseFunctionToolCall
    require(version("openai-agents") == "0.28.0", "same offline SDK")
    fees = Counter(tasks=1, permissions=1)
    queue, values = [p.BIND, p.LOCATION, p.DETAILS], {}
    issued = permit = guess = None

    def commit(answer):
        nonlocal guess
        require(guess is None and (method in AFTER) == (p.ASK in values), "order")
        guess = choose(method, table, answer)
        require(guess in range(3), "menu")
        pipe.send(bytes([COMMIT, guess]))
        require(pipe.read(1) == b"C", "proposal registered")
        fees["proposals"] += 1

    @function_tool(name_override=NAME, failure_error_function=None, needs_approval=True)
    async def invoke(ctx: ToolContext, step: int) -> str:
        """Execute exactly one approved public simulation step."""
        nonlocal issued, permit
        require(issued == permit == (ctx.tool_call_id, step) and step == queue.pop(0)
                and step not in values, "one pending local request, no retries")
        issued = permit = None
        fees["entered"] += 1
        value = values[step] = pipe.one(step)
        if step == p.DETAILS:
            need = p.needed(values[p.LOCATION], value & 1, value & 2)
            require(need & 2, "active, due and in scope")
            pipe.send(bytes([p.PROPOSE, need]))
            require(pipe.read(1)[0] == need, "locally eligible")
            if need & 1:
                queue.append(p.ROAM)
            if method in ASK_LIMIT:
                queue.append(LIMIT)
            elif method not in AFTER:
                commit(0)
            queue.append(p.ASK)
            queue.extend([p.NETWORK, p.MODE, p.SAVER, p.LINK])
        if step == LIMIT and method not in AFTER:
            commit(value)
        if step == p.ASK:
            if method in AFTER:
                commit(value)
            if guess == value and value:
                queue[:0] = [p.PRICE, p.CONFIRM]
        if step == p.CONFIRM:
            if value:
                queue.insert(0, p.REFUEL)
            else:
                fees["refusals"] += 1
        if step == p.LINK:
            queue.extend(p.actions(values[p.LOCATION], values)+[p.REPORT])
        if step == p.REPORT:
            require(not queue, "visible report is last")
        key = {p.BIND: "identity", p.LOCATION: "location", p.DETAILS: "line",
               p.ROAM: "roaming", LIMIT: "limits", p.ASK: "amounts", p.PRICE: "prices",
               p.CONFIRM: "confirmations", p.REFUEL: "applied", p.REPORT: "reports"}
        fees[key.get(step, "devices" if step in p.DEVICES else "diagnostics")] += 1
        return "recorded"

    def propose(call):
        nonlocal issued
        require(call.tracing is ModelTracing.DISABLED and issued is None, "local scripted action only")
        fees["model_calls"] += 1
        if not queue:
            return [assistant_message("closed")]
        tag = str(fees["model_calls"])
        issued = ("pending_"+tag, queue[0])
        return [ResponseFunctionToolCall(type="function_call", status="completed", id="item_"+tag,
                name=NAME, call_id=issued[0], arguments=json.dumps({"step": queue[0]}))]

    model = ScriptedModel([ModelStep.respond(propose) for _ in range(24)], emit_traces=False)
    agent = Agent(name="synthetic_quantity", tools=[invoke], model=model)
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
    state = "begin"
    while True:
        result = await Runner.run(agent, state, max_turns=24, run_config=config)
        require(fees["approved"] == fees["entered"], "matching invocations")
        if not result.interruptions:
            break
        item, = result.interruptions
        tool = item.raw_item
        require(tool.name == item.tool_name == NAME and json.loads(tool.arguments) == {"step": queue[0]}
                and issued == (tool.call_id, queue[0]) and permit is None, "current call")
        fees["interruptions"] += 1
        state = result.to_state()
        state.approve(item, always_approve=False)
        permit = issued
        fees["approved"] += 1
    require(not queue and issued is permit is None and result.final_output == "closed"
            and p.REPORT in values and fees["interruptions"] == fees["approved"] == fees["model_calls"]-1
            and fees["proposals"] == 1, "complete SDK receipt")
    pipe.send(bytes([p.SEAL, fees["entered"]]))
    require(pipe.read(1) == b"K", "service closure")
    if method == "demo":
        delivered, = pipe.read(1)
        require(delivered == values[p.ASK] and p.REFUEL in values and delivered in (1, 2), "valid example")
        return fees, (values[LIMIT], values[p.ASK], delivered)
    return fees, None
