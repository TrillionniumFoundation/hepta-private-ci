"""Offline ScriptedModel. A refused operation is never enqueued."""
from stream_owner import require
from .......bridge import METHOD


async def serve(adapter, market):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    history = []
    order = ("D", "S") if adapter.first else ("S", "D")
    model = ScriptedModel([], emit_traces=False)

    def enqueue(n):
        if not adapter.schedule(n):
            return False
        model.enqueue([ResponseFunctionToolCall(type="function_call", name=METHOD,
                      status="completed", call_id=f"fixture_call_{n}", id=f"fixture_item_{n}",
                      arguments='{"slot":'+str(n)+'}')])
        return True

    @function_tool(name_override=METHOD, failure_error_function=None)
    async def read(slot: int) -> str:
        """Read the approved option of this synthetic local schedule."""
        require(slot == len(history)+1 and slot in (1, 2), "schedule")
        adapter.meter.update(callbacks=1)
        raw = adapter.invoke(slot, lambda: market.probe(order[slot-1]))
        if raw is None:
            model.enqueue([assistant_message("X")])
            return "X"
        history.append(raw)
        require(raw in ("E", "Y") and (slot == 1 or raw == "Y"), "domain")
        if raw == "Y":
            model.enqueue([assistant_message("Y")])
        elif not enqueue(2):
            model.enqueue([assistant_message("X")])
        return raw

    try:
        if not adapter.reserve():
            return
        agent = Agent(name="flight_options", model=model, tools=[read])
        adapter.begin(agent)
        if not enqueue(1):
            return
        config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)
        run = Runner.run_streamed(agent, "read_approved_options", max_turns=3, run_config=config)
        async for item in run.stream_events():
            if isinstance(item, RawResponsesStreamEvent):
                continue
            if isinstance(item, AgentUpdatedStreamEvent):
                require(item.new_agent is agent, "no handoff")
                continue
            require(isinstance(item, RunItemStreamEvent), "visible events only")
            adapter.item(lambda: item)
        model.assert_complete()
        require(run.is_complete and not run.interruptions and
                all(c.streamed and c.tracing is ModelTracing.DISABLED for c in model.calls),
                "closed simulation")
        if run.final_output == "Y":
            require(history in (["Y"], ["E", "Y"]), "successful schedule")
            adapter.complete(lambda: run)
        else:
            require(run.final_output == "X" and history in ([], ["E"]), "blocked")
    finally:
        adapter.close()
