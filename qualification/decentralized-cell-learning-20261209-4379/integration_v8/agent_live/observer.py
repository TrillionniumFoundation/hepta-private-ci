"""A typed, non-streaming synthetic tool observer driven by genuine SDK callbacks."""
import json
from dataclasses import dataclass, field
from weakref import WeakSet
from collections import Counter
from agents import RunHooks
from agents.tool_context import ToolContext
from openai.types.responses import ResponseFunctionToolCall
from learning import EPOCH,ROSTER,digest,feature,exact,need

@dataclass(frozen=True)
class Permission:
    grant:str
    scope:str
    accept:bool
    listeners:WeakSet=field(default_factory=WeakSet,init=False,compare=False,repr=False)
    def register(self,store):
        need(type(self.accept)==bool,'explicit consent')
        if self.accept:
            with store.tx() as u:u.allow(self.grant,self.scope,digest(['simulated-choice',self.grant,self.scope,True]))
    def withdraw(self,store):
        need(self.accept,'no grant')
        with store.tx() as u:u.revoke(self.grant)
        # This fixture shares one Permission per grant in one asyncio loop.
        for h in tuple(self.listeners):h.stop_learning()

def project(items):
    # Whitelist a single small numeric field. Never store content, account data,
    # tool payloads, or even a hash of the ignored text.
    need(len(items)>0 and items[0]['role']=='user','visible typed request')
    n=json.loads(items[0]['content'])['v']
    feature(n)
    return n

def unpack(args):
    obj=json.loads(args)
    need(type(obj)==dict and set(obj)=={'n'},'tool schema')
    n=obj['n']
    feature(n)
    return n

def content(k,n):
    need(k in ROSTER,'registered tool')
    feature(n)
    return digest(['synthetic-tool',k,n])

@dataclass
class Link:
    ordinal:int
    alias:str
    action:str
    semantic:str
    approval:bool|None=None
    started:bool=False
    ended:bool=False

class Hooks(RunHooks):
    """One object per SDK run. Host must supply a validated permission separately."""
    def __init__(self,store,permission,request):
        self.store=store
        self.permission=permission
        self.rid=request
        self.pid='physical-'+request
        self.links={}
        self.events=Counter()
        self.raw_starts=[]
        self.raw_ends=[]
        self.dispatch=[]
        self.n=None
        permission.listeners.add(self)
        self.live=permission.accept
        self.pre=None
    def stop_learning(self):
        self.live=False
        self.links.clear()
        self.pre=None
        self.n=None
    def revoke(self):
        self.permission.withdraw(self.store)
    async def on_agent_start(self,context,agent):
        self.events['agent_start']+=1
    async def on_agent_end(self,context,agent,output):
        self.events['agent_end']+=1
    async def on_llm_start(self,context,agent,system_prompt,input_items):
        self.events['llm_start']+=1
        if not self.live or self.events['llm_start']!=1:return
        need(tuple(t.name for t in agent.tools)==ROSTER,'declared tools')
        self.n=project(input_items)
        opts=[(k,content(k,self.n)) for k in ROSTER]
        with self.store.tx() as u:
            self.pre=u.begin(self.rid,self.permission.grant,self.permission.scope,self.rid,
                  digest(['visible-field-only',self.n]),digest(['bindings',opts]),opts,feature(self.n))
    def physical(self,tools,inputs):
        # Called from the deterministic custom Model.get_response. Hooks alone cannot
        # attest the provider's HTTP attempts or even the actual post-filter roster.
        self.events['physical']+=1
        if not self.live or self.events['physical']!=1:return
        names=tuple(t.name for t in tools)
        need(names==ROSTER and self.pre and self.n==project(inputs),'observed model view')
        with self.store.tx() as u:
            u.attempt(self.rid,self.pid,self.pre,EPOCH.model,digest(['model-input',names,self.n]))
    async def on_llm_end(self,context,agent,response):
        self.events['llm_end']+=1
        if not self.live:return
        if self.events['llm_end']>1:
            need(all(x.type=='message' for x in response.output),'unsupported additional action turn')
            return
        items=[]
        links={}
        with self.store.tx() as u:
            for j,item in enumerate(response.output):
                need(isinstance(item,ResponseFunctionToolCall) and item.call_id and
                     item.call_id not in links,'first turn must have distinct function calls')
                n=unpack(item.arguments)
                need(n==self.n,'marked proposal changed numeric input')
                value=content(item.name,n)
                alias=digest(['slot',self.rid,j])
                links[item.call_id]=Link(j,alias,item.name,value)
                decision=digest(['choice',self.pid,j,value])
                items.append(u.item(self.pid,j,digest(['projection',j,item.name,n]),
                                     proposal=(alias,item.name,value,decision)))
            need(len(items)>0,'proposal missing')
            u.finish(self.pid,'complete',digest(items))
            u.terminal(self.rid,[self.pid],self.pid)
        self.links=links
    def bind(self,raw,k,args):
        need(raw in self.links,'unknown call')
        link=self.links[raw]
        need(k==link.action and content(k,unpack(args))==link.semantic,'changed binding')
        return link
    def decision(self,approval,accepted):
        # The host calls this after RunState.approve/reject. No dispatch is presumed.
        self.events['approved' if accepted else 'declined']+=1
        if not self.live:return
        r=approval.raw_item
        link=self.bind(r.call_id,r.name,r.arguments)
        need(link.approval is None and type(accepted)==bool,'one decision per call')
        link.approval=accepted
    async def on_tool_start(self,context,agent,tool):
        need(isinstance(context,ToolContext),'tool context')
        self.events['tool_start']+=1
        if not self.live:return
        link=self.bind(context.tool_call_id,tool.name,context.tool_arguments)
        need(link.approval is True and not link.started,'unapproved or duplicated execution')
        did='read-'+link.alias
        with self.store.tx() as u:
            u.dispatch(did,self.pid,link.ordinal,link.alias,link.action,link.semantic,
                       link.semantic,digest(['approved-by-simulation',self.rid,link.alias,link.semantic]))
        link.started=True
        self.raw_starts.append(link.ordinal)
        self.dispatch.append(did)
    async def on_tool_end(self,context,agent,tool,result):
        self.events['tool_end']+=1
        if not self.live:return
        link=self.bind(context.tool_call_id,tool.name,context.tool_arguments)
        need(link.started and not link.ended,'callback order')
        payload=json.loads(result)
        v=payload['v']
        need(type(v)==int and abs(v)<=1000,'bounded output')
        expected=ROSTER[int(self.n>5)]
        ok=link.action==expected and v==exact(expected,self.n)
        key=digest(['checked-value',v])
        did='read-'+link.alias
        with self.store.tx() as u:
            u.outcome(did,[self.pid,link.ordinal,link.alias],'executed',key)
            u.evaluate(did,self.rid,link.semantic,key,ok,digest(['independent-arithmetic-v1',ok]))
        link.ended=True
        self.raw_ends.append(link.ordinal)
        self.events['checks_ok' if ok else 'checks_wrong']+=1
    def seal(self):
        if not self.live:return
        need(all(z.approval is not None and z.started==z.ended==z.approval for z in self.links.values()),
             'incomplete dispatch receipts')
        with self.store.tx() as u:u.seal(self.rid,self.dispatch)
        self.links.clear()
