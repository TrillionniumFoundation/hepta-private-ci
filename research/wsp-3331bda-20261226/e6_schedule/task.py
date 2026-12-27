"""Public rules and prior decoders. No physical evaluation object in the planner."""
from pathlib import Path
from hashlib import sha256
import sys,os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
if not __debug__:
    raise RuntimeError('Do not disable assertions')
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PINS={'actuation_e6/policy.py':'ed817a7733eee5dd6d3584686a824d29b9b568d54034e73c6476f8e42d39b88d',
      'actuation_e6/certificate.py':'b0bd95ee996700076d7d0b1e0b8c5e6e3654bcc6a0da3b70ff2dc996b62c0d98',
      'innovation_e6/edits.py':'a93bd83674023619045579efc9b3ad493badcb046b5ab3ccd4bd12be67a56978',
      'neuron_evidence/experiment.py':'2c115f0bf53766671f0e6ca73ebddd11bdf59778dcc6f5c63ce79a208289e19c',
      'e6_schedule/PROTOCOL.md':'523fc6567b887ef4209f5cc8f228374764ea82073cbd8b93ac0da260ba8c28d6'}
def digest(path):
    return sha256(path.read_bytes()).hexdigest()
for filename,h in PINS.items():
    assert digest(ROOT/filename)==h
sys.path.insert(0,str(ROOT/'actuation_e6'))
from certificate import (F,BASE,MODEL,CTX,NONE,FAIL,LABELS,channel,action,interval,choose,weight,
                         next_state,Counter,codec,context,np,itertools,json,orbit)
from edits import worlds,BASE_WORDS,inputs
from typing import NamedTuple
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
assert 'nominal_raw' not in MODEL and F is Fraction
E6='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
DEV=173459841


class Trace(NamedTuple):
    path:tuple
    q:F
    fee:F

    @property
    def n(self):
        return 1+len(self.path)

    @property
    def ticks(self):
        return tuple(j for j,(_,e) in enumerate(self.path,1) if e!=NONE)


def present(p,actor=BASE):
    """Plain execution. No calls to the previous state guards."""
    rows=[]
    def visit(s,path):
        pred=actor.predict(p,s)
        a=action(p,s,pred)
        if a in LABELS:
            rows.append(Trace(path,F(a-4),F(s['charges'])))
            return
        assert a in (1,2,3)
        for e in events(p,s,a):
            visit(next_state(p,s,a,e),path+((a,e),))
    visit(CTX.initial(p),())
    return tuple(rows)


def events(p,s,a):
    return (NONE,) if CTX.due_request(p,s,a) is None else (FAIL,0,1)


def baseline(p):
    """Original, early agreement and the full randomized Actuation certificate."""
    def visit(s):
        pred=BASE.predict(p,s)
        a=action(p,s,pred)
        if a in LABELS:
            leaf=(Trace((),F(a-4),F(s['charges'])),)
            return [leaf]*3
        assert a in (1,2,3)
        result=[[],[],[]]
        for e in events(p,s,a):
            child=next_state(p,s,a,e)
            for batch,subtree in zip(result,visit(child),strict=True):
                batch.extend(Trace(((a,e),)+r.path,r.q,r.fee) for r in subtree)
        result=list(map(tuple,result))
        charge=F(s['charges'])
        leaves=[(r.path,int(r.q),r.fee-charge) for r in result[0]]
        positive={label for path,label,fee in leaves if weight(p,path)>0}
        if len(positive)==1:
            q=F(next(iter(positive)))
            result[1]=(Trace((),q,charge),)
        else:
            lo,hi=interval(p,s,leaves,Counter())
            q=choose(lo,hi,pred['belief'])
        if q is not None:
            result[2]=(Trace((),q,charge),)
        return result
    return tuple(visit(CTX.initial(p)))


def check(p,tree):
    """Replay and verify a complete causal tree, including impossible failures."""
    states={():CTX.initial(p)}
    decisions={}
    terminals={}
    for tr in tree:
        key=()
        for a,e in tr.path:
            s=states[key]
            assert key not in terminals and decisions.setdefault(key,a)==a
            assert a in (1,2,3) and CTX.legal(p,s)[a]
            key+=((a,e),)
            if key not in states:
                states[key]=next_state(p,s,a,e)
        assert key not in decisions and key not in terminals
        assert F(states[key]['charges'])==tr.fee and 0<=tr.q<=1 and tr.n<=7
        terminals[key]=tr.q
    for key,a in decisions.items():
        assert all(key+((a,e),) in states for e in events(p,states[key],a))
    assert set(states)==decisions.keys()|terminals.keys()
    return states,decisions,terminals


def retime(p,rows):
    """Cheapest fee for the same arrivals. Only a READ-WAIT / WAIT-READ exchange."""
    out=[]
    for tr in rows:
        path=list(tr.path)
        for t in range(1,len(path)):
            (a,u),(b,e)=path[t-1:t+1]
            if (e==NONE or u!=NONE or {a,b}!={1,2} or
                p['read_delay'][t-1:t+1]!=[2,1]):
                continue
            x,y=p['read_price'][t-1:t+1]
            if (a==2 and x>y) or (a==1 and x<y):
                path[t-1:t+1]=[(b,u),(a,e)]
        s=CTX.initial(p)
        for a,e in path:
            s=next_state(p,s,a,e)
        assert F(s['charges'])<=tr.fee
        out.append(Trace(tuple(path),tr.q,F(s['charges'])))
    check(p,out)
    return tuple(out)


def deterministic(tree):
    """Sample a single uniform before the first query to implement all leaf coins."""
    ks=sorted({F(0),F(1)}|{r.q for r in tree})
    return tuple((h-l,tuple(Trace(r.path,F(int(r.q>l)),r.fee) for r in tree))
                 for l,h in zip(ks,ks[1:]))


def singleton(t):
    return ((F(1),t),)


def trace_dump(tree):
    return [(r.path,str(r.q),str(r.fee)) for r in tree]


def serial(policy):
    return [(str(w),trace_dump(tree)) for w,tree in policy]


def tag(obj):
    return sha256(codec.canonical(obj)).hexdigest()


def emissions(tree):
    return set(t for r in tree for t in r.ticks)


def alternatives(p):
    """At most one delivered read, cheapest request for a fixed due date."""
    for q in (0,1):
        yield (Trace((),F(q),F(0)),)
    dates={}
    for t,d in enumerate(p['read_delay']):
        due=t+d
        if due>6:
            continue
        pre=tuple((2 if k==t else 1,NONE) for k in range(due-1))
        src=2 if t==due-1 else 1
        s=CTX.initial(p)
        for a,e in pre:
            s=next_state(p,s,a,e)
        fee=F(next_state(p,s,src,FAIL)['charges'])
        key=(fee,t,pre,src)
        dates[due]=min(dates.get(due,key),key)
    for due,(fee,t,pre,src) in sorted(dates.items()):
        for code in itertools.product((0,1),repeat=3):
            yield tuple(Trace(pre+((src,e),),F(q),fee)
                        for e,q in zip((FAIL,0,1),code,strict=True))
