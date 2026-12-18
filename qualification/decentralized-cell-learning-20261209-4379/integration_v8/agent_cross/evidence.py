"""One typed projection per native callback stream. Only the observer adjudicates."""
import os,sys,json,asyncio
from pathlib import Path
from dataclasses import dataclass
from uuid import uuid4
from collections import Counter
from hashlib import sha256
from world import N,OPS,step,direct
D=Path(__file__).resolve().parent
LIVE=D.parent/'agent_live'
for f,pin in {'engine.py':'5218f68a825b35719d47a620a798013a9bb950dffd87b5cd1314a2bd421372bc',
             'learning.py':'5c25db04fbf40c5a12733d5ea73d36777e6da61176d3bc8af7c29943c981125d',
             'observer.py':'34c8c66b9fd00fe93983689b832c216aa6303c1b5fa6cb6e815c082473c86b19'}.items():
    if sha256((LIVE/f).read_bytes()).hexdigest()!=pin:raise ValueError('adapter drift')
sys.path.insert(0,str(LIVE))
os.environ['LANGSMITH_TRACING']='false'
os.environ['LANGCHAIN_TRACING_V2']='false'
os.environ['LANGSMITH_OTEL_ENABLED']='false'
from engine import NETWORK,verify_source,Permission
from learning import Epoch,Store,need,Q,digest,Inadmissible,fit,identity,forward
from local_owner import Cut,Propensity

DOMAIN='cross:simulated-public-register'
def epoch(model):
    return Epoch('cross:local',model,digest(['ordered-pair-indicators',N]),1,N*N,OPS,
                 digest([DOMAIN,OPS,'pre-approved-executed-adjudicated']),"simulated_teacher")
EPOCHS={k:epoch(v) for k,v in [('O','openai-offline'),('L','langgraph-offline')]}
JOINT=epoch('explicitly-pooled-offline')
def pair(s,t):
    need(type(s)==type(t)==int and 0<=s<N and 0<=t<N,'bounded task')
    return s,t

def encode(s,t):
    row=[0]*(N*N)
    row[s*N+t]=Q
    return tuple(row)
def action(s,k):
    need(type(s)==int and 0<=s<N and k in OPS,'bound operation')
    return digest([DOMAIN,k,s])

class Source:
    def __init__(self,base,host,label,allow):
        self.host=host
        self.store=Store(base/(host+'-'+label+'.sqlite'),EPOCHS[host])
        self.permission=Permission('permission-'+host+'-'+label,DOMAIN,allow)
        self.permission.register(self.store)
        self.label=label
        self.live=allow
    def withdraw(self):
        self.permission.withdraw(self.store)
        self.live=False

class Failed(Exception):pass

@dataclass(frozen=True)
class Ticket:
    owner:str
    state:int
    op:str
    value:int|None
    failed:bool

class Service:
    """Shared execution only inside one explicit synthetic batch, never between users."""
    def __init__(self,count=1,fail=False,hold=False):
        self.count=count
        self.fail=fail
        self.hold=hold
        self.ready=asyncio.Event()
        self.first=asyncio.Event()
        self.gate=asyncio.Event()
        self.queue=[]
        self.task=None
        self.executions=0
        self.ticket=None
        self.certified=None
        self.bound=None
    async def apply(self,who,s,k):
        self.executions+=1
        await self.gate.wait()
        await asyncio.sleep(0)
        self.ticket=Ticket(who,s,k,None if self.fail else step(s,k),self.fail)
        if self.fail:raise Failed('simulated failure')
        return self.ticket.value
    async def invoke(self,who,s,k):
        if self.task is None:
            self.bound=(s,k)
            self.task=asyncio.create_task(self.apply(who,s,k))
        need((s,k)==self.bound and who not in self.queue,'shared request identity')
        self.queue.append(who)
        self.first.set()
        if len(self.queue)==self.count:
            self.ready.set()
            if not self.hold:self.gate.set()
        return await asyncio.shield(self.task)

class Observation:
    def __init__(self,host,rid,s,target,actor,source=None,service=None,approve=True,distort=False):
        self.host=host
        self.rid=host+'-'+rid
        self.pid='attempt-'+self.rid
        self.alias=digest(['call',self.rid,0])
        self.did='dispatch-'+self.alias
        self.source=source
        self.service=service or Service()
        self.s,self.target=pair(s,target)
        self.actor=actor
        self.approve=approve
        self.distort=distort
        self.marker=uuid4().hex
        self.wire='ephemeral-'+self.marker
        self.events=Counter()
        self.code=None
        self.pre=None
        self.value=None
        self.failure=False
        self.accepted=False
        self.seq=[]
        self.runtime_id=None
    def record(self,tag):
        self.seq.append(tag)
        self.events[tag]+=1
    @property
    def live(self):
        return self.source is not None and self.source.live
    def query(self):
        return json.dumps(dict(s=self.s,t=self.target,ignored=self.marker))
    def view(self,raw):
        z=json.loads(raw)
        need(pair(z['s'],z['t'])==(self.s,self.target),'input projection')
    def before(self,raw):
        self.record('pre')
        self.view(raw)
        if not self.live:return
        opts=[(k,action(self.s,k)) for k in OPS]
        with self.source.store.tx() as u:
            self.pre=u.begin(self.rid,self.source.permission.grant,DOMAIN,self.rid,
                digest([DOMAIN,self.s,self.target]),digest(opts),opts,encode(self.s,self.target))
    def model(self,raw,roster):
        self.record('model')
        self.view(raw)
        need(tuple(roster)==OPS and self.seq==['pre','model'],'physical input evidence')
        if self.live:
            with self.source.store.tx() as u:
                u.attempt(self.rid,self.pid,self.pre,EPOCHS[self.host].model,digest([self.host,self.pre,roster]))
        return self.actor(self.s,self.target)
    def proposal(self,k,args,call_id):
        self.record('proposal')
        need(call_id==self.wire and args=={'v':self.s} and k in OPS,'output mapping')
        self.code=k
        if self.live:
            with self.source.store.tx() as u:
                value=action(self.s,k)
                h=u.item(self.pid,0,digest([self.pid,self.alias,k,value]),
                         proposal=(self.alias,k,value,digest(['decision',self.pid,self.alias,value])))
                u.finish(self.pid,'complete',digest([h]))
                u.terminal(self.rid,[self.pid],self.pid)
    def pause(self):
        need(self.seq==['pre','model','proposal'],'pause ordering')
        self.record('pause')
        if self.live:
            rows=[s for s in self.source.store.current().rows if s.provider_attempt==self.pid]
            need(len(rows)==1 and not rows[0].verified,'no approval credit')
    def decide(self):
        self.record('approve' if self.approve else 'reject')
    def start(self,k,args,call_id,run_id):
        need(self.seq[-1]=='approve' and self.approve and k==self.code and
             call_id==self.wire and args=={'v':self.s},'execution binding')
        self.record('dispatch')
        self.runtime_id=run_id
        if self.live:
            with self.source.store.tx() as u:
                content=action(self.s,k)
                u.dispatch(self.did,self.pid,0,self.alias,k,content,content,digest(['approval',self.alias]))
    async def run(self,k,v,call_id):
        need(k==self.code and v==self.s and call_id==self.wire and self.seq[-1]=='dispatch','physical tool')
        self.record('tool')
        y=await self.service.invoke(self.rid,v,k)
        # No callback can make its own claim count. Deliberately wrong return used in one probe.
        return json.dumps(dict(next=(y+int(self.distort))%N,claimed_valid=True,ignored=self.marker))
    def end(self,run_id,call_id,result=None,error=False):
        need(self.seq[-1]=='tool' and self.runtime_id==run_id and call_id==self.wire,'result binding')
        self.record('failed' if error else 'returned')
        self.failure=error
        if not error:
            self.value=json.loads(result)['next']
            need(type(self.value)==int and 0<=self.value<N,'bounded result')
    def finish(self):
        if self.approve:
            need(self.seq[-1] in ('returned','failed'),'missing return')
        else:need(self.seq[-1]=='reject','rejected call executed')
        if not self.live:return
        with self.source.store.tx() as u:
            dispatches=[]
            if self.approve:
                t=self.service.ticket
                need(t and t.state==self.s and t.op==self.code,'tool receipt')
                dispatches=[self.did]
                executed=t.owner==self.rid
                status='not_executed' if not executed else ('unknown' if self.failure or t.failed else 'executed')
                result=digest(['checked',self.value,self.failure])
                u.outcome(self.did,[self.pid,0,self.alias],status,result)
                if status=='executed':
                    # Only this local evaluator has an independent transition relation and
                    # the producer receipt. SDK success or a returned flag is insufficient.
                    verified=(self.value==t.value==self.target and direct(self.s,self.target)==self.code)
                    u.evaluate(self.did,self.rid,action(self.s,self.code),result,verified,
                               digest(['service-owner',t.owner,self.pid,verified]))
                    if verified:
                        need(self.service.certified is None,'double supervision')
                        self.service.certified=self.rid
                        self.accepted=True
            u.seal(self.rid,dispatches)
        self.record('sealed')

class Pool:
    def __init__(self,sources):
        self.sources=sources
        self.marks=tuple(s.store.current() for s in sources)
        rows=[]
        for source,cut in zip(sources,self.marks):
            need(source.permission.scope==DOMAIN and cut.epoch==digest(vars(EPOCHS[source.host])),'joint contract')
            rows.extend(r for r in cut.rows if r.verified)
        rows=tuple(sorted(rows,key=lambda r:r.decision))
        need(len({r.decision for r in rows})==len(rows) and
             all(r.propensity is Propensity.UNKNOWN for r in rows),'distinct verified data')
        self.cut=Cut(digest(vars(JOINT)),digest([m.frontier for m in self.marks]),rows)
        self.head=fit(self.cut,JOINT,identity,verified=True)['head'] if rows else None
    def guard(self):
        need(tuple(s.store.current() for s in self.sources)==self.marks,'stale combined fit')
    def graph(self):
        self.guard()
        edges={}
        if not self.head:return edges
        for s in range(N):
            for t in range(N):
                if s==t:continue
                scores,skip=forward(self.head,encode(s,t))
                a,b=sorted(scores,reverse=True)[:2]
                if skip or a-b<Q//4:continue
                k=OPS[scores.index(a)]
                need((s,k) not in edges,'ambiguous inverse')
                edges[s,k]=t
        return edges
    def memory(self):
        graph={}
        for r in self.cut.rows:
            j=r.features.index(Q)
            s,t=divmod(j,N)
            graph[s,OPS[r.action_index]]=t
        return graph
