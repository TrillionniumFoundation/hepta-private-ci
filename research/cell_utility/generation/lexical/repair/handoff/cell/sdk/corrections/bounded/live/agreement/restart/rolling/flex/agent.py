"""Public, sequential SDK function calls. No access to fares beyond the requested predicate."""
from collections import Counter
from time import perf_counter_ns as wall, process_time_ns as cpu

from host.native_cell.exercise import offline
from prefix import root
from stream_owner import require
from .market import METHOD, Market, cases


async def search(market, options, record=None, *, approved=False):
    from agents import Agent, Runner, RunConfig, function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
    from agents.testing import ScriptedModel, assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    require(approved is True and 1 <= len(options) <= 2, "explicit sequential reads")
    history = []

    def call(index):
        return [ResponseFunctionToolCall(type="function_call",name=METHOD,status="completed",
                                         call_id=f"fixture_call_{index}",id=f"fixture_item_{index}",
                                         arguments='{"slot":'+str(index)+'}')]

    model = ScriptedModel([call(0)],emit_traces=False)

    @function_tool(name_override=METHOD,failure_error_function=None)
    async def inspect_option(slot:int) -> str:
        """Read eligibility for this slot of the approved public schedule."""
        require(approved is True and slot == len(history) < len(options)
                and "Y" not in history, "approved cursor")
        actual = market.probe(options[slot])
        history.append(actual)
        if actual == "Y" or len(history) == len(options):
            model.enqueue([assistant_message(actual if actual == "Y" or len(options)==1 else "N")])
        else:
            model.enqueue(call(slot+1))
        return actual

    agent = Agent(name="flight_options",model=model,tools=[inspect_option])
    observer = record(agent) if record else None
    count = 0
    try:
        if observer:
            observer.begin(accepted=True)
        config = RunConfig(tracing_disabled=True,trace_include_sensitive_data=False)
        run = Runner.run_streamed(agent,"read_approved_options",max_turns=3,run_config=config)
        async for item in run.stream_events():
            if isinstance(item,RawResponsesStreamEvent):
                continue
            if isinstance(item,AgentUpdatedStreamEvent):
                require(item.new_agent is agent,"no handoff")
                continue
            require(isinstance(item,RunItemStreamEvent),"visible item")
            if observer:
                observer.push(lambda:item,accepted=True)
            count += 1
        model.assert_complete()
        require(all(c.streamed and c.tracing is ModelTracing.DISABLED for c in model.calls),
                "streaming without traces")
        expected = history[-1] if len(options)==1 else ("Y" if "Y" in history else "N")
        require(count == 1+2*len(history) and run.final_output == expected,"verified final answer")
        if observer:
            require(observer.finish(lambda:run,accepted=True,success=True) == "learned", "SDK update")
        return "".join(history)
    finally:
        if observer:
            observer.abort()


async def run_panel(directory, side, router, *, approved=False, teaching=None, revoke=None):
    require(approved is True,"permission denied before lookup")
    tasks = cases(side,directory=="--synthetic")
    begin,c0 = wall(),cpu()
    market = Market(directory,side,approved=approved)
    t,c = wall(),cpu()
    audit = []
    result = Counter()
    by_group = {label:Counter() for label in ("E","P")}
    try:
        for index,case in enumerate(tasks):
            first = await search(market,case[:1],approved=approved)
            if first == "Y":
                audit.append(["-",first])
                result.update(tasks=1,first=1,early=1,found=1)
                continue
            if revoke is not None:
                revoke()
                revoke = None
            direction = router(first,index)
            require(direction in ("S","D"), "permitted priorities")
            order = case[1:] if direction == "S" else case[:0:-1]

            def record(agent):
                owner,grant = teaching[first+direction]
                return owner.start(grant[0],root(["public-query",side,index]),0,
                                   agent,learn=grant[1],approval=grant[2])
            tail = await search(market,order,record if teaching else None,approved=approved)
            audit.append([direction,first+tail])
            third = int(len(tail)==2)
            result.update(tasks=1,miss=1,third=third,early=1-third,
                          found=int("Y" in tail),no_match=int("Y" not in tail))
            by_group[first].update({direction:1,direction+"_third":third,
                                    "later":int(third and tail[-1]=="Y")})
        main_ns,cpu_ns = wall()-t,cpu()-c
    finally:
        traffic = market.close()
    require(traffic["host"]["requests"] == result["tasks"]+result["miss"]+result["third"],
            "search cost identity")
    return dict(tasks=result,by_group=by_group,wire=traffic,service_ns=main_ns,cpu_ns=cpu_ns,
                total_ns=wall()-begin,total_cpu_ns=cpu()-c0),audit
