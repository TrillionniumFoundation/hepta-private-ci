from fractions import Fraction as F

import numpy as np

from prefix import read,split,task_root
from stream_owner import require
from ..direct_outcome.fit import authorized
from ..direct_outcome.score import switching
from .model import PRICES,PRIMARY,decisions,forecasts


SEED = 26131102
DRAWS = 20000
COMPARE = ("constant","local","mix16_risk")
STRATA = ("identical","same_bits","different_bits","unavailable")


def first_text(ep,bits,*,approved=False):
    require(approved is True,"separate public equality approval")
    for event in ep["messages"]:
        if event["role"]=="user":
            require(authorized(lambda:event,accepted=True)==bits,"projection mismatch")
            text = event.get("content")
            require(text is None or type(text) is str,"public initial prompt")
            return None if text is None else text.encode("utf-8")
    require(bits is None,"missing input")
    return None


def classify(a,b,x,y):
    if None in (a,b,x,y):
        return 3
    if a==b:
        require(x==y,"inconsistent identical input")
        return 0
    return 1 if x==y else 2


def audit(archive,d,t,u,first,second):
    """Compare locally in the separate offline audit after fixing every decision."""
    def inventory(teacher):
        roster,entries = read(archive,d,teacher)
        held = set(split(roster)[1])
        return {(k,e["trial"]):e for e in entries if (k:=task_root(d,e["task_id"])) in held}
    a,b = inventory(t),inventory(u)
    require(a.keys()==b.keys(),"teacher keys")
    marks = []
    for idx,trial in enumerate(first):
        key,j = trial["task"],trial["trial"]
        require(j==idx%4,"trial order")
        x = trial["bits"]
        original = first_text(a[key,j],x,approved=True)
        pair = []
        for shift in (0,1):
            partner = second[(idx//4)*4+(j-shift)%4]
            require((partner["task"],partner["trial"])==(key,(j-shift)%4),"pairing")
            y = partner["bits"]
            alternate = first_text(b[key,partner["trial"]],y,approved=True)
            pair.append(classify(original,alternate,x,y))
        marks.append(pair)
    return np.array(marks,int).T.reshape(2,-1,4)


def stratified(mark,gate,y,z,price):
    result = {}
    for j,key in enumerate(STRATA):
        selected = mark==j
        n = selected.sum(axis=1)
        m = int(selected.sum())
        used = gate*selected
        wins,losses = [int((used*((z-y)==i)).sum()) for i in (1,-1)]
        units = used*(100*(z-y)-price)
        indices = n>0
        conditional = float(np.mean(units[indices].sum(axis=1)/(100*n[indices]))) if m else None
        result[key] = dict(tasks=int(indices.sum()),trials=m,switches=int(used.sum()),wins=wins,losses=losses,
                           conditional=conditional,contribution=float(units.sum())/(100*y.size))
    require(sum(s["trials"] for s in result.values())==y.size,"strata")
    return result


def resample(utility):
    task = np.column_stack([(utility["mix"]-utility[key]).sum(axis=1) for key in COMPARE])
    rng = np.random.default_rng(SEED)
    ids = rng.integers(0,len(task),(DRAWS,len(task)))
    samples = task[ids].mean(axis=1)/400
    interval = np.quantile(samples,[.025/18,1-.025/18],axis=0)
    return {k:dict(delta=float(v.mean()/400),wins=int((v>0).sum()),losses=int((v<0).sum()),
                   interval=ci.tolist()) for k,v,ci in zip(COMPARE,task.T,interval.T,strict=True)}


def panel(archive,d,t,u,first,second,params,old):
    raw = forecasts(first,params)
    choices = {price:decisions(raw,params,price) for price in PRICES}
    strata = audit(archive,d,t,u,first,second)
    vector = lambda items,k:np.array([v[k] for v in items],int).reshape(-1,4)
    y,base,prefix = [vector(first,k) for k in ("success","turns","before")]
    alt,turns = [vector(second,k) for k in ("success","turns")]
    outcomes,matching = {},{}
    for price in PRICES:
        runs = {}
        for shift,case in enumerate(("same","shift")):
            utility,policies = {},{}
            z = np.roll(alt,shift,axis=1)
            extra = np.roll(turns,shift,axis=1)
            for k,g in choices[price].items():
                event = switching(g,y,z,base,prefix,extra)
                gross = y+g*(z-y)
                utility[k] = 100*gross-price*g
                charge = F(price*int(g.sum()),100*y.size)
                net = F(int(utility[k].sum()),100*y.size)
                policies[k] = {key:event[key] for key in ("count","saved","lost","frequency","opening_on_switch",
                               "second_turns","avoided_original_turns","net_assistant_turns","delta_uniform",
                               "delta_within","break_even")}
                policies[k].update(launches=int(y.size+g.sum()),gross=float(gross.mean()),cost=float(charge),
                                   net=float(net),net_gain=float(net-F(int(y.sum()),y.size)))
                if k=="mix_risk":
                    require(all(old["switch"]["mix"][case][field]==v for field,v in event.items()),"risk gate")
            if price==PRIMARY:
                matching[case] = stratified(strata[shift],choices[price]["mix"],y,z,price)
                require(abs(sum(x["contribution"] for x in matching[case].values())-
                            policies["mix"]["net_gain"])<1e-13,"net by stratum")
                if not shift:
                    contrasts = resample(utility)
            runs[case] = policies
        outcomes[price] = runs
    return dict(other=u,tasks=len(y),trials=y.size,base=float(y.mean()),outcomes=outcomes,
                prompts=matching,compared=contrasts)
