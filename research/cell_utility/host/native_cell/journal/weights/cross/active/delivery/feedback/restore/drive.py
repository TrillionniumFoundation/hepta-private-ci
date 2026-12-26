"""Native pause with in-memory state reconstruction before seeking consent."""
from time import perf_counter_ns as clock

from stream_owner import require
from .......bridge import METHOD
from .scope import Scope


async def restore(adapter, market, meter, *, after=None, incomplete=False, learned=None):
    """RunState stays in memory. Neither event data nor state goes to the approval peer."""
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    scope = Scope()

    def call(n):
        return [scope.call(n)]

    model = ScriptedModel([call(1)], emit_traces=False)
    order = ("D", "S") if adapter.first else ("S", "D")
    history, receipts = [], []

    @function_tool(name_override=METHOD, needs_approval=True, failure_error_function=None)
    async def read(slot: int) -> str:
        """Read one approved option of the local fixture."""
        adapter.meter.update(callbacks=1)
        require(slot == len(history)+1 == len(receipts) and slot in (1, 2),
                "unexpected resumed invocation")
        scope.consume(receipts[-1], slot)
        outcome = adapter.invoke(slot, lambda: market.probe(order[slot-1]))
        require(outcome in ("E", "Y") and (slot == 1 or outcome == "Y"), "no authorized outcome")
        history.append(outcome)
        model.enqueue(call(2) if outcome == "E" else [assistant_message("Y")])
        return outcome

    try:
        if not adapter.reserve():
            return
        agent = Agent(name="flight_options", model=model, tools=[read])
        adapter.begin(agent)
        config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
        state = "read_approved_options"
        rejected = False
        proposals = 0
        for turn in range(3):
            t = clock()
            run = Runner.run_streamed(agent, state, max_turns=3, run_config=config)
            async for event in run.stream_events():
                if isinstance(event, RawResponsesStreamEvent):
                    continue
                if isinstance(event, AgentUpdatedStreamEvent):
                    require(event.new_agent is agent, "no handoff")
                    continue
                require(isinstance(event, RunItemStreamEvent), "visible event required")
                adapter.item(lambda: event)
            meter.update({"initial_ns" if turn == 0 else "resume_ns": clock()-t})
            if not run.interruptions:
                break
            require(turn < 2 and len(run.interruptions) == 1, "one pending action")
            pending, = run.interruptions
            require(pending.agent is agent and pending.tool_name == METHOD, "task scope")
            proposals += 1
            meter.update(interruptions=1, complete_but_pending=int(run.is_complete))
            state, pending = await scope.restore(run, agent, proposals, meter)
            s = clock()
            allowed = not rejected and adapter.schedule(proposals)
            if allowed:
                state.approve(pending, always_approve=False)
                receipts.append(scope.issue(pending.raw_item, proposals))
                meter.update(approvals=1)
                if after is not None:
                    after(proposals)
                if not adapter.current():
                    meter.update(dropped=1, decide_ns=clock()-s)
                    return
            else:
                rejected = True
                state.reject(pending, always_reject=False)
                # A rejected call may still lead to a positive-looking message.
                model.enqueue([assistant_message("Y")])
                meter.update(rejections=1)
            meter.update(resumes=1, decide_ns=clock()-s)
        else:
            raise ValueError("too many turns")
        model.assert_complete()
        require(run.is_complete and not run.interruptions and 1 <= proposals <= 2
                and all(c.streamed and c.tracing is ModelTracing.DISABLED for c in model.calls),
                "closed simulation")
        require(run.final_output == "Y" and len(history) == len(receipts) == adapter.attempts,
                "unmatched actual calls")
        if rejected:
            require(len(history) < proposals, "rejection must not execute")
            meter.update(apparent_final=1)
            return
        require(history in (["Y"], ["E", "Y"]) and len(history) == proposals, "actual result")
        delivered = receipts[:-1] if incomplete else receipts
        adapter.complete(lambda: scope.final(run, agent, delivered, len(history), meter))
        if adapter.learned and learned is not None:
            learned()
    finally:
        adapter.close()
