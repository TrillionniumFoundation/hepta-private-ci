"""Actual offline SDK tool calls. Precomputation alone cannot dispatch the normal query."""
from collections import Counter
from time import perf_counter_ns as now

from stream_owner import require
from .model import allow, decide
from .public import DIRECT, CONNECTION


async def invoke(method, handle):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    count = []

    @function_tool(name_override=method, failure_error_function=None)
    async def lookup() -> str:
        """Count matching alternatives for the one scoped public route."""
        require(not count, "one SDK call")
        count.append(handle())
        return str(count[0])

    call = ResponseFunctionToolCall(type="function_call", id="local_item", call_id="local_call",
                                    name=method, arguments="{}", status="completed")
    model = ScriptedModel([[call], [assistant_message("complete")]], emit_traces=False)
    agent = Agent(name="offline", model=model, tools=[lookup])
    result = await Runner.run(agent, "local test", max_turns=2, run_config=RunConfig(
        tracing_disabled=True, trace_include_sensitive_data=False))
    model.assert_complete()
    require(result.final_output == "complete" and len(count) == 1 and len(model.calls) == 2
            and all(c.tracing == ModelTracing.DISABLED for c in model.calls), "SDK terminal")
    require(len(result.new_items) == 3 and result.new_items[1].output == str(count[0]), "tool receipt")


async def episode(desk, clock, stage, index, slot, delay, name, model, selected, control=None):
    permission = allow()
    if control == "deny_direct":
        permission.direct = False
    if not permission.direct:
        return Counter(blocked=1)
    key, prefix = clock.call("next", stage, index)
    outcome, claim = [], []
    row = Counter(n=1)

    def direct():
        require(permission.direct and permission.audit, "approved normal read only")
        outcome.extend(desk.call("direct", slot, key, permission.direct, permission.audit))
        return outcome.pop()

    await invoke(DIRECT, direct)
    row["runners"] += 1
    origin = now()
    due = origin + delay
    clock.put("start", due)
    if control == "deny_prepare":
        permission.prepare = False
    if control == "withdraw_teacher":
        permission.learn = False
    x = tuple(outcome)+tuple(prefix)
    policy, send = decide(name, model, selected, x, permission)
    decision = now()
    if send:
        require(permission.prepare, "no prefetch scope")
        desk.put("prepare", slot, permission.prepare)
    issued = now()
    # Only the clock knows the continuation. No pipe read or readiness check until decision.
    revealed, demand = clock.get()
    seen = now()
    require(origin <= decision <= issued <= seen and due <= revealed <= seen, "noncausal")
    if control == "discard":
        permission.prepare = False
    if control == "deny_demand":
        permission.demand = False
    row.update(pred=int(send), demand=int(demand), hit=int(send and demand),
               stale=int(send and issued > due), waste=int(send and not demand),
               fallback=int(name != policy), decide=decision-origin, issue=issued-origin,
               clock=revealed-due, see=seen-due, empty=int(x[0] == 0),
               empty_hit=int(x[0] == 0 and demand))

    def take():
        require(demand and permission.demand, "demand not authorized")
        before = now()
        claim.extend(desk.call("take", slot, permission.demand, permission.prepare))
        after = now()
        used, count, done = claim
        require(seen <= before <= done <= after, "consumer order")
        require(used == (send and permission.prepare), "stale consumption")
        row.update(taken=int(used), delivered=1, lookup=after-before, output=after-due,
                   dispatch=before-due, service=done-due)
        return count

    if demand and permission.demand:
        await invoke(CONNECTION, take)
        row["runners"] += 1
        row["terminal"] = now()-due
    ready, closed, audit, audit_cpu = desk.call("end", slot)
    require((ready != 0) == send and closed >= issued, "ready mismatch")
    if ready:
        require(ready >= decision and ready <= closed, "preparation order")
        if claim and claim[0]:
            require(ready <= claim[2], "reused before ready")
    row.update(early=int(send and ready <= due), early_hit=int(send and ready <= due and demand),
               dropped=int(send)-row["taken"], scans=int(send)+row["delivered"]-row["taken"],
               close=closed-origin, audit=audit, audit_cpu=audit_cpu)
    return row


async def controls(desk, clock, metadata, model, selected):
    # Search for a witnessed demand through actual no-prefetch service. Separate from measurement.
    count = 0
    for stage, n, _ in metadata:
        for j in range(n):
            count += 1
            probe = await episode(desk, clock, stage, j, 1, 0, "D", model, selected)
            if probe["demand"]:
                break
        else:
            continue
        break
    else:
        return dict(scanned=count, positive=0)
    # Additional approved copies of that scope only, never new tasks.
    result = dict(scanned=count, positive=1)
    for i, name in enumerate(("deny_direct", "deny_prepare", "discard", "deny_demand", "withdraw_teacher")):
        arm = "M" if name == "withdraw_teacher" else "A"
        row = await episode(desk, clock, stage, j, 2+i, 0, arm, model, selected, name)
        result[name] = [row[k] for k in ("runners", "pred", "taken", "delivered", "scans", "fallback")]
    require(result["deny_direct"] == [0]*6 and result["deny_prepare"] == [2, 0, 0, 1, 1, 0]
            and result["discard"] == [2, 1, 0, 1, 2, 0]
            and result["deny_demand"] == [1, 1, 0, 0, 1, 0]
            and result["withdraw_teacher"][-1] == 1, "denial or withdrawal")
    return result
