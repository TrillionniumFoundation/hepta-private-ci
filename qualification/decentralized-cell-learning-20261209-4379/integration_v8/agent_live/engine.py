"""Actual SDK runs with a deterministic local model and isolated mock functions."""
import asyncio,sys,json,os,importlib.metadata
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
from collections import Counter
from uuid import uuid4

NETWORK=Counter()
def offline(event,args):
    if event in ('socket.getaddrinfo','socket.connect','socket.sendto'):
        NETWORK[event]+=1
        raise RuntimeError('offline fixture')
sys.addaudithook(offline)
os.environ['OPENAI_AGENTS_DISABLE_TRACING']='1'
from agents import (Agent,Runner,RunConfig,Model,ModelResponse,Usage,function_tool,set_tracing_disabled)
from agents.tracing import set_trace_provider
from agents.tracing.provider import DefaultTraceProvider
from agents.tool_context import ToolContext
from openai.types.responses import ResponseOutputMessage,ResponseOutputText,ResponseFunctionToolCall
set_trace_provider(DefaultTraceProvider())
set_tracing_disabled(True)
from observer import Hooks,Permission,project,unpack
from learning import ROSTER,need,feature,exact,forward,Inadmissible
PINS={
 'lifecycle.py':'675de02d36e3d6e6200a01048fbb275adf3df2fd37e7614b9fe209032c695805',
 'run.py':'361a333a47bd0dd10d10b3c0bfa6586edc2ca711f7cbd46de5d40669b0049f82',
 'tool.py':'77b745bd4153c45c2ac5e0815b85fc3bb8a483708e68f514415810a16f738800',
 'run_state.py':'ef2244b706c49cfe1a26b260d60a158207932c3ae5e9b36d9c94a82ec8aac9c3',
 'tool_context.py':'a57365b16f9be9568532a1ab40985eb7f8f57b172bc5319e2899337fc9f29c27'}
def verify_source():
    import agents
    root=Path(agents.__file__).parent
    for name,pin in PINS.items():need(sha256((root/name).read_bytes()).hexdigest()==pin,'SDK pin')
    need(importlib.metadata.version('openai')=='2.19.0' and
         importlib.metadata.version('openai-agents')=='0.10.0','SDK version')
    return True

@dataclass(frozen=True)
class Case:
    number:int
    group:str
    value:int
    mode:str='ordinary'
    @property
    def pattern(self):
        return {'reverse':(True,True),'partial':(False,True),'reject':(False,)}.get(self.mode,(True,))

class Tracker:
    def __init__(self):
        self.current=self.peak=self.executions=0
        self.marker=uuid4().hex
        self.alias=uuid4().hex
        self.reply_marker=uuid4().hex

class LocalModel(Model):
    def __init__(self,session,student=None):
        self.session=session
        self.turn=0
        self.student=student
    async def get_response(self,**args):
        self.turn+=1
        s=self.session
        s.h.physical(args['tools'],args['input'])
        await asyncio.sleep(0)
        if self.turn==1:
            n=project(args['input'])
            if self.student is None:
                k='twice' if n<6 else 'power'
                if s.case.mode=='wrong_tool':k=ROSTER[1-ROSTER.index(k)]
            else:
                def choice(cut):
                    scores,skip=forward(self.student.head,feature(n))
                    need(not skip and scores[0]!=scores[1],'unavailable student')
                    return ROSTER[scores.index(max(scores))]
                k=s.store.apply_current(self.student.cut,choice)
            # Identical tool name and arguments may occur twice. Different sessions
            # intentionally reuse the same opaque call ids. No id leaves memory.
            items=[ResponseFunctionToolCall(call_id=s.tracker.alias+str(i),type='function_call',
                   name=k,arguments=json.dumps({'n':n})) for i in range(len(s.case.pattern))]
        else:
            need(self.turn==2,'unexpected model turn')
            items=[ResponseOutputMessage(id='m',type='message',role='assistant',status='completed',
                   content=[ResponseOutputText(type='output_text',annotations=[],text=s.tracker.reply_marker)])]
        return ModelResponse(output=items,usage=Usage(),response_id=None)
    def stream_response(self,*a,**kw):raise NotImplementedError('non-streaming only')

class FixtureHooks(Hooks):
    async def on_tool_end(self,context,agent,tool,result):
        try:await super().on_tool_end(context,agent,tool,result)
        finally:
            if self.control and context.tool_call_id.endswith('1'):self.control.set()

class Session:
    def __init__(self,store,case,grant,tracker,student=None):
        self.store=store
        self.case=case
        self.grant=grant
        self.tracker=tracker
        self.control=asyncio.Event() if case.mode=='reverse' else None
        self.h=FixtureHooks(store,grant,'episode-'+str(case.number))
        self.h.control=self.control
        self.results=[]
        self.rejections=Counter()
        @function_tool(needs_approval=True,failure_error_function=None,use_docstring_info=False)
        async def twice(context:ToolContext,n:int)->str:
            return await self.tool(context,'twice',n,n*2)
        @function_tool(needs_approval=True,failure_error_function=None,use_docstring_info=False)
        async def power(context:ToolContext,n:int)->str:
            return await self.tool(context,'power',n,n**2)
        self.agent=Agent(name='offline',tools=[twice,power],model=LocalModel(self,student))
        self.kw=dict(hooks=self.h,run_config=RunConfig(tracing_disabled=True,trace_include_sensitive_data=False))
    async def tool(self,ctx,k,n,value):
        t=self.tracker
        t.executions+=1
        t.current+=1
        t.peak=max(t.current,t.peak)
        try:
            if self.case.mode=='withdraw_in_flight':self.h.revoke()
            if self.control and ctx.tool_call_id==t.alias+'0':
                await asyncio.wait_for(self.control.wait(),timeout=5)
            await asyncio.sleep(0)
            value+=int(self.case.mode=='wrong')
            self.results.append((k,n,value))
            return json.dumps({'v':value,'ignored':t.reply_marker})
        finally:t.current-=1
    async def pause(self):
        query=json.dumps(dict(v=self.case.value,ignored=self.tracker.marker))
        self.paused=await Runner.run(self.agent,query,**self.kw)
        self.state=self.paused.to_state()
        need(len(self.paused.interruptions)==len(self.case.pattern) and not self.results,'approval barrier')
        need(not self.h.events['tool_start'],'tool executed before approval')
        if self.case.mode=='reverse':
            a=self.paused.interruptions[0].raw_item
            for kind,args in [('id',('absent',a.name,a.arguments)),('argument',(a.call_id,a.name,json.dumps({'n':2}))),
                              ('method',(a.call_id,'twice',a.arguments))]:
                try:self.h.bind(*args)
                except Inadmissible:self.rejections[kind]+=1
                else:raise AssertionError('accepted wrong binding')
    def decide(self):
        if self.case.mode=='withdraw_pending':self.h.revoke()
        for item in self.paused.interruptions:
            idx=int(item.raw_item.call_id[-1])
            accepted=self.case.pattern[idx]
            if accepted:self.state.approve(item)
            else:self.state.reject(item)
            self.h.decision(item,accepted)
        need(not self.h.events['tool_start'] and not self.results,'approval is not execution')
    async def resume(self):
        r=await Runner.run(self.agent,self.state,**self.kw)
        need(len(r.interruptions)==0 and r.final_output==self.tracker.reply_marker,'SDK resume')
        need(len(self.results)==sum(self.case.pattern),'wrong dispatch count')
        need(self.h.events['llm_start']==self.h.events['llm_end']==self.h.events['physical']==2,'model hooks')
        need(self.h.events['tool_start']==self.h.events['tool_end']==len(self.results),'tool hooks')
        if self.case.mode=='reverse':
            need(self.h.raw_starts==[0,1] and self.h.raw_ends==[1,0],'completion order')
        if self.case.mode=='partial':
            need(self.h.raw_starts==[1] and self.h.raw_ends==[1],'selective execution')
