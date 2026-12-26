"""Exact finite on-demand routing by first-error constraints. No test labels during selection."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
import json

import numpy as np

from choice_eval import load
from federated_eval import rounds
from federated_peer import D,Q,digest
from lexical_eval import frozen
from lexical_fit import predict
from dialogue_model import select
from method_data import NONE,relation,join,sha
from method_eval import timeline,reopen
from method_model import score
from prefix import HERE,require

NAMES = ("pair","bp","newton")
K = 16
ALL = (1<<K)-1
BUDGETS = ("0","1/8","1/3","1/2","2/3","1")
MASKS = np.arange(1<<K,dtype=np.int32)
BITS = (MASKS[:,None]>>np.arange(K,dtype=np.int32))&1
WEIGHT = BITS.sum(axis=1)
SEED = 52837


def recover(work):
    cert = json.loads((HERE/"fedref.json").read_text())["models"]
    with np.load(work/"fed28"/"ref"/"words.npz",allow_pickle=False) as f:
        def checked(n):
            k = "all_"+str(n)
            z = f[k]
            require(digest(z.astype("<i8").tobytes())==cert[k]["digest"] and
                    sum(abs(int(v)) for v in z)*Q<2**62,"Q36 reference")
            return z
        base,full = checked(85),checked(95)
    return base,dict(pair=full,bp=reopen(work)["bp"],newton=load(work)["newton"])


def gate_dev(panel,work):
    info,p = frozen(work)
    x = panel.wide.astype(float)
    u = predict("logistic512",x,p["logistic512","picked"])
    ref = dict(info["logistic512"]["chosen"])
    ref.pop("step")
    require(ref==select(panel.y,u),"dev gate")
    return u>=ref["threshold"]/100


def rank(x,w):
    return rounds(x.astype(np.int64)@w)


def basic(base,w):
    labels,margin = [],[]
    for j in range(0,len(base),512):
        q = rank(base[j:j+512],w)
        top = np.partition(q,-2,axis=1)[:,-2:]
        labels.append(q.argmax(axis=1))
        margin.append(top[:,1]-top[:,0])
    return np.concatenate(labels),np.concatenate(margin)


def cuts(base,w):
    _,margin = basic(base,w)
    boundary = np.sort(margin)[np.arange(1,4)*len(margin)//4]
    require(np.all(np.diff(boundary)>0),"distinct confidence bins")
    return boundary.tolist()


def edge(base,rel,prior,p):
    ids = []
    for j in range(0,len(base),512):
        raw = join(base[j:j+512],rel,prior[j:j+512])
        q = rank(raw,p) if isinstance(p,np.ndarray) else score(raw,p)
        ids.append(q.argmax(axis=1))
    return np.concatenate(ids) if ids else np.array([],int)


@dataclass
class Control:
    gate: np.ndarray
    baseline: np.ndarray
    key: np.ndarray
    eligible: np.ndarray
    weight: np.ndarray
    volume: np.ndarray
    batches: list
    rel: np.ndarray


def control(base,group,depth,catalog,gate,w,threshold):
    require(gate.dtype==np.bool_ and len(base)==len(gate),"timing")
    pick,margin = basic(base,w)
    bins = np.searchsorted(threshold,margin,side="right")
    tx = np.array([a.transactional for a in catalog],int)
    last_time = np.full(int(group.max())+1,-1,np.int32)
    last = np.empty(len(group),np.int32)
    batches = timeline(group,depth)
    for ix in batches:
        last[ix] = last_time[group[ix]]
        update = ix[gate[ix]]
        last_time[group[update]] = depth[update]
    eligible = gate&(last>=0)
    key = (bins+4*tx[pick]+8*(last==depth-1)).astype(np.int32)
    weight = np.where(eligible,1<<key,0).astype(np.int32)
    volume = np.bincount(key[eligible],minlength=K).astype(np.int32)
    return Control(gate,pick,key,eligible,weight,volume,batches,relation(catalog))


def conditions(group,y,c,active):
    """Compile teacher-history constraints. Return on/off masks and infeasible cases per dialogue."""
    call = y!=NONE
    n = int(group.max())+1
    def any_bad(mask):
        return np.bincount(group[mask],minlength=n)>0
    timed = any_bad(call!=c.gate)
    base_ok = c.baseline==y
    live_ok = active==y
    unavoidable = any_bad(call&c.gate&~base_ok&(~c.eligible|~live_ok))
    def collect(indices):
        arr = np.zeros(n,np.int32)
        np.bitwise_or.at(arr,group[indices],c.weight[indices])
        return arr
    on = collect(call&c.eligible&~base_ok&live_ok)
    off = collect(call&c.eligible&base_ok&~live_ok)
    blocked = (on&off)!=0
    feasible = ~(timed|unavoidable|blocked)
    delta = live_ok.astype(np.int32)-base_ok.astype(np.int32)
    gain = np.bincount(c.key[c.eligible],weights=delta[c.eligible],minlength=K).astype(np.int32)
    initial = int(np.sum(np.where(c.gate,c.baseline,NONE)==y))
    summary = dict(timing=int(timed.sum()),local_impossible=int((~timed&unavoidable).sum()),
                   conflict=int((~timed&~unavoidable&blocked).sum()),possible=int(feasible.sum()))
    require(sum(summary.values())==n,"breakdown")
    return feasible,on,off,initial,gain,summary


@dataclass
class Family:
    volume: np.ndarray
    cost: np.ndarray
    complete: np.ndarray
    logged: np.ndarray
    feasible: np.ndarray
    on: np.ndarray
    off: np.ndarray
    summary: dict


def family(groups,y,c,active):
    feasible,on,off,initial,gain,why = conditions(groups,y,c,active)
    complete = np.zeros(len(MASKS),np.int32)
    cells = Counter(zip(on[feasible].tolist(),off[feasible].tolist(),strict=True))
    for (a,b),count in cells.items():
        complete += (((MASKS&(a|b))==a)*count).astype(np.int32)
    cost = BITS@c.volume
    logged = initial+BITS@gain
    require(cost[-1]==c.eligible.sum() and complete.max()<=feasible.sum(),"enumeration")
    return Family(c.volume,cost,complete,logged,feasible,on,off,
                  dict(**why,patterns=len(cells),action_gain=gain.tolist(),initial=initial))


def choose(f,key,metric):
    t = Fraction(key)
    eligible = MASKS[f.cost*t.denominator<=int(f.cost[-1])*t.numerator]
    a = f.complete if metric=="dialogue" else f.logged
    best = eligible[a[eligible]==a[eligible].max()]
    best = best[f.cost[best]==f.cost[best].min()]
    best = best[WEIGHT[best]==WEIGHT[best].min()]
    m = int(best.min())
    return dict(mask=m,reads=int(f.cost[m]),edges=m.bit_count(),
                perfect=int(f.complete[m]),logged=int(f.logged[m]))


def info(f):
    return dict(buckets=f.volume.tolist(),digest=[sha(v) for v in (f.cost,f.complete,f.logged)],
                diagnosis=f.summary,maximum=int(f.complete.max()),eligible=int(f.cost[-1]),
                no_reads=int(f.complete[0]),all_reads=int(f.complete[-1]),
                selected={b:{m:choose(f,b,m) for m in ("dialogue","position")} for b in BUDGETS})


def families(d,c,heads,reverse=False):
    ix = np.flatnonzero(c.eligible)
    for key in NAMES[::-1] if reverse else NAMES:
        z = c.baseline.copy()
        z[ix] = edge(d.base[ix],c.rel,d.prev[ix],heads[key])
        yield key,family(d.group,d.label,c,z)


def live(base,group,c,p,mask):
    """No annotation inputs. Evaluate the history-dependent head only when the edge fires."""
    require(type(mask) is int and 0<=mask<=ALL,"edge configuration")
    last = np.full(int(group.max())+1,NONE,int)
    decisions = np.full(len(group),NONE,int)
    used = np.zeros(len(group),bool)
    for ix in c.batches:
        rows = ix[c.gate[ix]]
        decisions[rows] = c.baseline[rows]
        active = rows[(c.weight[rows]&mask)!=0]
        if len(active):
            h = last[group[active]]
            require(np.all(h>=0),"no empty reads")
            decisions[active] = edge(base[active],c.rel,h,p)
            used[active] = True
        last[group[rows]] = decisions[rows]
    return decisions,used
