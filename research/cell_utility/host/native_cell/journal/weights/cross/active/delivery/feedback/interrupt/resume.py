"""Only the local host may reconcile approval receipts and resume an SDK call."""
from time import perf_counter_ns as clock

from stream_owner import require
from .......bridge import METHOD


def terminal(run, agent, receipts, executed, meter):
    """Called only from the permitted final getter. Preserve SDK structures by identity."""
    t = clock()
    require(run.is_complete is True and run.last_agent is agent and run.interruptions == [],
            "not final")
    require(len(receipts) == executed and executed in (1, 2)
            and len(run.new_items) == 3*executed+1, "missing approval receipt")
    projected = []
    for i, receipt in enumerate(receipts):
        call, decision, output = run.new_items[3*i:3*i+3]
        require(call.type == "tool_call_item" and decision.type == "tool_approval_item"
                and output.type == "tool_call_output_item", "unexpected item order")
        require(decision is receipt and receipt.agent is agent and receipt.tool_name == METHOD
                and call.agent is agent and decision.raw_item is call.raw_item, "approval mismatch")
        projected.extend((call, output))
    require(run.new_items[-1].type == "message_output_item", "missing final message")
    projected.append(run.new_items[-1])
    meter.update(checked=executed, projected=1, projection_ns=clock()-t)
    return dict(is_complete=run.is_complete, interruptions=run.interruptions,
                last_agent=run.last_agent, new_items=projected, raw_responses=run.raw_responses)


async def resume(adapter, market, meter, *, extra=False, after=None, incomplete=False,
                 audit_shape=False):
    """RunState stays in memory. Neither event data nor state goes to the approval peer."""
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    def call(n):
        return [ResponseFunctionToolCall(type="function_call", name=METHOD, status="completed",
                                         call_id=f"fixture_call_{n}", id=f"fixture_item_{n}",
                                         arguments='{"slot":'+str(n)+'}')]

    model = ScriptedModel([call(1)], emit_traces=False)
    order = ("D", "S") if adapter.first else ("S", "D")
    history, receipts = [], []

    @function_tool(name_override=METHOD, needs_approval=True, failure_error_function=None)
    async def read(slot: int) -> str:
        """Read one approved option of the local fixture."""
        adapter.meter.update(callbacks=1)
        require(slot == len(history)+1 == len(receipts) and slot in (1, 2),
                "unexpected resumed invocation")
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
        proposals = outputs = 0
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
                # An independent, explicit fixture-only grant counts control event types.
                if audit_shape is True:
                    outputs += int(event.name == "tool_output")
                adapter.item(lambda: event)
            meter.update({"initial_ns" if turn == 0 else "resume_ns": clock()-t})
            if not run.interruptions:
                break
            require(turn < 2 and len(run.interruptions) == 1, "one pending action")
            pending, = run.interruptions
            require(pending.agent is agent and pending.tool_name == METHOD, "task scope")
            proposals += 1
            meter.update(interruptions=1, complete_but_pending=int(run.is_complete))
            s = clock()
            state = run.to_state()
            allowed = not rejected and adapter.schedule(proposals)
            if allowed:
                state.approve(pending, always_approve=False)
                receipts.append(pending)
                meter.update(approvals=1)
                if after is not None:
                    after(proposals)
                if not adapter.current():
                    meter.update(dropped=1, decide_ns=clock()-s)
                    return
            else:
                rejected = True
                state.reject(pending, always_reject=False)
                # A denied call can still be followed by another proposal or a "Y" message.
                model.enqueue(call(2) if extra and proposals == 1 else [assistant_message("Y")])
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
            if audit_shape is True:
                require(outputs == proposals, "missing rejection output")
                meter.update(synthetic_outputs=outputs, absent=outputs-len(history))
            return
        require(history in (["Y"], ["E", "Y"]) and len(history) == proposals, "actual result")
        delivered = receipts[:-1] if incomplete else receipts
        adapter.complete(lambda: terminal(run, agent, delivered, len(history), meter))
    finally:
        adapter.close()
