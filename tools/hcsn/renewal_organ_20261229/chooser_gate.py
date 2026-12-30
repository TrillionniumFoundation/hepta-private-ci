"""Causal selector between two frozen binary-feedback policies.
The live interface is begin, next_query / observe, finish. No target is passed to it.
"""
from hashlib import sha256
import random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
PINS={'bijection.py':'fd0d6c0e304887513e51b334b53bc2f061c4e6123457d6cd71c0ba665f2fe167',
    'local_edit.py':'323f4bf9c0692958da17a5ea02a7487ceeeb8105d6c14b7b97129a045e37b48d',
    'local_opt.py':'bca840b483ca3d3634601a1917f0e2bc9809a61b8bcf24f8dece362312e72873',
    'hia_q38.py':'98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268',
    'hia_q38.hepta':'f2416a13149f9db2c482b11ef8094d6c8fdc9938be20255bb4297b12cea1c3f5'}
for name,digest in PINS.items():
    if sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError('frozen policy identity')
from local_opt import Transfer
from bijection import Learner
import hia_q38 as h
Q,S=h.Q,h.S
NO_CARRY=(0,)*20


def need(ok,what):
    if not ok:raise ValueError(what)


def valid(parent):
    parent=tuple(parent)
    need(all(type(x) is int for x in parent) and sorted(parent)==list(range(7)),'bijection')
    return parent


def launch(parent,action):
    return Transfer(parent,lies=1,guard=True) if action else Learner(lies=1)


def simulate(parent,action,certified,flip=0):
    # Only deterministic retrospective replay. No calls to any external environment.
    model=launch(parent,action)
    while model.next_query() is not None:
        i,j=model.next_query()
        model.observe((certified[i]==j)^(model.calls+1==flip))
    need(model.mapping()==certified and model.candidate_count()==1,'replay certificate')
    return model.calls


def infer(parent,action,trial,mode):
    """Construct a feedback record using only the queried trajectory."""
    need(trial.next_query() is None and trial.candidate_count()==1,'unfinished policy')
    child=trial.mapping()
    flips=[k for k,(i,j,y) in enumerate(trial.history,1) if (child[i]==j)!=bool(y)]
    need(len(flips)<=1,'incompatible feedback')
    at=flips[0] if flips else 0
    length=trial.calls
    obs=dict(action=action,child=child,cost=length,observed_flip=at,
             local=sum(x!=y for x,y in zip(child,parent))<=2)
    if mode=='bandit':
        return dict(obs,replayed_runs=0,replayed_queries=0)
    need(mode in ('truth','early','late'),'feedback model')
    if mode=='truth':need(at==0,'unexpected error')
    if mode=='early':need(1<=at<=7,'missing early error')
    lengths=[simulate(parent,1-action,child,at)]
    if mode=='late' and not at:
        # A single common error could lie beyond this arm's stopping time.
        honest_other=lengths[0]
        for k in range(length+1,honest_other+1):
            lengths.append(simulate(parent,1-action,child,k))
    lo,hi=min(lengths),max(lengths)
    mid=(lo+hi)//2
    # D = fresh cost minus transfer cost.
    d=(mid-length) if action else (length-mid)
    return dict(obs,replayed_runs=len(lengths),replayed_queries=sum(lengths),
                interval=[lo,hi],plug_in=lengths[0],estimated_d=d,
                radius=max(mid-lo,hi-mid))


class IntegerCheck:
    """An explicit exact-integer control, used only for additional seed sweeps."""
    def __init__(self):self.calls=0

    def step(self,x,rows,carry):
        self.calls+=1
        parts=[divmod(a*x[i]+b*x[j]+d*Q+r,S) for (i,j,a,b,d),r in zip(rows,carry)]
        return tuple(map(tuple,zip(*parts)))


class Gate:
    """Probability rows are persistent editable parameters, not cached logits."""
    def __init__(self,seed=193,bandit=False,engine=None,M=None):
        self.engine=h.CarryAssembly() if engine is None else engine
        self.decision_rng=random.Random(seed)
        self.rounding_rng=random.Random(seed^0x57B1)
        self.bandit=bandit
        self.M=(256 if bandit else 64) if M is None else M
        need(type(self.M) is int and 8<=self.M<=2**22 and self.M&(self.M-1)==0,'dyadic scale')
        self.D=max(512,self.M)
        self.floor=self.M//8 if bandit else 0
        self.rows=self.compile(self.M//2)
        self.pending=None

    def compile(self,w):
        a=w*(S//self.M)
        return ((0,1,a,S-a,0),(0,1,S-a,a,0),(2,3,S//2,S//2,0))+((0,)*5,)*17

    def _step(self,level,delta):
        x=(Q,0,level*(Q//self.D),(delta+192)*(Q//self.D))+(0,)*28
        y,r=self.engine.step(x,self.rows,NO_CARRY)
        need(not any(r) and y[0]+y[1]==Q and not any(y[3:]),'Q38 carry')
        return y

    def choose(self):
        need(self.pending is None,'unsettled selection')
        y=self._step(0,0)
        w=y[0]//(Q//self.M)
        need(self.rows==self.compile(w) and y[0]==w*(Q//self.M),'stored coefficient')
        draw=self.decision_rng.randrange(self.M)
        action=int(draw<w)
        self.pending=(action,w,draw)
        return action

    def update(self,record):
        need(self.pending is not None,'missing decision')
        arm,w,draw=self.pending
        need(record['action']==arm and 0<=record['cost']<=40,'action or budget')
        if self.bandit:
            # Unbiased stochastic integer rounding, independent of the current action.
            numerator=(20-record['cost'] if arm else record['cost']-20)*self.M
            denominator=w if arm else self.M-w
            base,rem=divmod(numerator,denominator)
            delta=base+int(self.rounding_rng.randrange(denominator)<rem)
        else:
            delta=record['estimated_d']
        need(type(delta) is int and abs(delta)<=160,'signed increment')
        y=self._step(w,delta)
        proposal=y[2]//(Q//(2*self.D))-192
        need(proposal==w+delta,'Q38 addition')
        updated=max(self.floor,min(self.M-self.floor,proposal))
        self.rows=self.compile(updated)
        self.pending=None
        return dict(record,level=w,M=self.M,draw=draw,delta=delta,new_level=updated)


class Selector:
    def __init__(self,parent,mode='bandit',seed=193,engine=None,M=None):
        need(mode in ('truth','early','late','bandit'),'mode')
        self.mode=mode
        self.parent=valid(parent)
        self.gate=Gate(seed,mode=='bandit',engine,M)
        self._running=None
        self._arm=None

    def begin(self):
        need(self._running is None,'round already open')
        self._arm=self.gate.choose()
        self._running=launch(self.parent,self._arm)
        return self._arm

    def next_query(self):
        need(self._running is not None,'begin required')
        return self._running.next_query()

    def observe(self,bit):
        need(self._running is not None,'begin required')
        self._running.observe(bit)

    def finish(self):
        need(self._running is not None,'begin required')
        info=infer(self.parent,self._arm,self._running,self.mode)
        record=self.gate.update(info)
        self.parent=info['child']
        self._running=None
        return record

    def hia_rows(self):
        return self.gate.rows
