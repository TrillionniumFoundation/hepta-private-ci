"""Decide only on entry to the second approved local lookup, after the first has returned."""
from time import sleep

from stream_owner import require
from ..agent import search
from ..market import METHOD
from ..cross import lookup


class Steps:
    def __init__(self,case,api,kind,table,gate,delay,prepared,*,approved=False,after=None):
        self.case,self.api,self.kind,self.table,self.gate = case,api,kind,table,gate
        self.delay,self.prepared,self.approved,self.after = delay,prepared,approved,after
        self.order,self.log,self.terminal = "-","",False

    def __len__(self):
        return 2

    def __getitem__(self,slot):
        # Used by the second SDK invocation of the original two-part control.
        require(slot+1==len(self.log),"tail order")
        return self.next(slot+1)

    def next(self,slot):
        require(self.approved is True and not self.terminal,"lookup permission")
        require(slot==len(self.log)<3 and "Y" not in self.log,"allowed prefix")
        if slot==0:
            return self.case[0]
        if slot==1:
            first = self.log[0]
            self.order = (self.gate.choose(first,self.kind=="guarded_hand") if self.gate
                          else self.table["EP".index(first)])
        return self.case[slot if self.order=="S" else 3-slot]

    def probe(self,query):
        require(self.approved is True and not self.terminal,"no unapproved probes")
        if self.delay:
            sleep(self.delay)
        item = self.prepared[query] if self.kind=="null" else lookup(self.api,query)
        self.log += item
        if self.after and len(self.log)==1:
            self.after(self)
        return item

    async def run(self):
        if self.terminal:
            return "duplicate"
        require(self.approved is True,"no authorization")
        if self.kind=="split":
            await search(self,self.case[:1],approved=True)
            if self.log!="Y":
                await search(self,self,approved=True)
        else:
            await single(self)
        if not self.approved:
            return "denied"
        require(self.log.endswith("Y") or len(self.log)==3,"no false negative")
        self.terminal = True
        return self.order,self.log


async def single(steps):
    from agents import Agent,Runner,RunConfig,function_tool
    from agents.models.interface import ModelTracing
    from agents.stream_events import AgentUpdatedStreamEvent,RawResponsesStreamEvent,RunItemStreamEvent
    from agents.testing import ScriptedModel,assistant_message
    from openai.types.responses import ResponseFunctionToolCall

    def call(index):
        return [ResponseFunctionToolCall(type="function_call",name=METHOD,status="completed",
                                         call_id=f"fixture_call_{index}",id=f"fixture_item_{index}",
                                         arguments='{"slot":'+str(index)+'}')]

    model = ScriptedModel([call(0)],emit_traces=False)

    @function_tool(name_override=METHOD,failure_error_function=None)
    async def inspect_option(slot:int) -> str:
        """Check one approved option for a direct flight under the requested ceiling."""
        item = steps.probe(steps.next(slot))
        if not steps.approved:
            model.enqueue([assistant_message("declined")])
        elif item=="Y" or len(steps.log)==3:
            model.enqueue([assistant_message(item if item=="Y" else "N")])
        else:
            model.enqueue(call(slot+1))
        return item

    agent = Agent(name="public_choices",model=model,tools=[inspect_option])
    run = Runner.run_streamed(agent,"approved_read_only_options",max_turns=4,
                              run_config=RunConfig(tracing_disabled=True,trace_include_sensitive_data=False))
    seen = 0
    async for item in run.stream_events():
        if isinstance(item,RawResponsesStreamEvent):
            continue
        if isinstance(item,AgentUpdatedStreamEvent):
            require(item.new_agent is agent,"handoff")
            continue
        require(isinstance(item,RunItemStreamEvent),"visible item")
        seen += 1
    model.assert_complete()
    require(all(x.streamed and x.tracing is ModelTracing.DISABLED for x in model.calls),"trace")
    expected = "declined" if not steps.approved else ("Y" if "Y" in steps.log else "N")
    require(run.final_output==expected and seen==1+2*len(steps.log),"terminal")
