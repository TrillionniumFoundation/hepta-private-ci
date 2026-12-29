"""Only descriptors, the visible window and settled outcomes reach the prediction interface."""
from collections import deque
from hashlib import sha256
from math import isfinite, sumprod
import os
from pathlib import Path
from struct import Struct
import sys

HOME = Path(__file__).resolve().parents[3]
SRC = Path(os.environ.get("EXCHANGE31_ROOT",HOME))/"tools"/"hcsn"/"exchange31_20261229"
PREV = Path(os.environ.get("EXCHANGE32_ROOT",HOME))/"tools"/"hcsn"/"exchange32_20261229"
PINS = {
    "exchange.py": "fdbb99a532049d02ade6007a9823d89a7f57efdd05906db0b0f4e90726fc5a2b",
    "family.py": "4978dfe68a9b4bd8093deff5d8d98a4978c54b8c1154a469d5d37653cc576fe4",
    "linear.py": "194d03beb2db470a880bcf2aa79a5bea02b152365b88ae501f3a9eda82d0efa1",
    "source.py": "559b906e4ddeaeab7b5a3276cdb80ee52c2b9b1a6f3ece303c66bb35ba1b40af"
}
PINS["protection.py"] = "5c8fc0f15c6ea11ced7700104d7e11e243c7e6b72dfb7be0a48c54c58709bbc2"
for name,sig in PINS.items():
    p = (PREV if name=="protection.py" else SRC)/name
    if p.is_symlink() or sha256(p.read_bytes()).hexdigest()!=sig:
        raise ValueError("dependency")
sys.path[:0] = [str(SRC),str(PREV)]

from exchange import BASE, CONTROL, TAGS, TOL, inverse, panel, summary
from family import Context, TRIALS, augment, experts
from linear import H, VARIANTS, check, clip, direction, squash
from protection import Risk
from source import dump, row_score, sha

ROW = Struct("<56d")
LEADS = (10,60,240)
PORTS = {
    ("recover",0,("event","version"),LEADS):"archive",
    ("appliances",600,("hidden1024",),LEADS):"old",
    ("meter",600,("DateTime","Zone 1 Power Consumption"),LEADS):"transfer",
    ("station",600,("date","T (degC)"),LEADS):"transfer"}
PROFILE = {
    "weather":("station",600,("date","T (degC)"),LEADS),
    "tetuan":("meter",600,("DateTime","Zone 1 Power Consumption"),LEADS)}
CHECKPOINT = "f578c28e670cc94fd5bad38d8dfbe4e34065683f7f5a363a8d0c8fa055cde0c4"


def dispatch(descriptor):
    check(descriptor in PORTS,"unregistered contract")
    return PORTS[descriptor]


def read_immutable(descriptor,minutes,store,value):
    # A read never receives the other mode's store or an update proposal.
    check(minutes in LEADS,"unregistered lead")
    k = LEADS.index(minutes)
    if dispatch(descriptor)=="archive":
        check(len(store)==628*12 and type(value) is int and 0<=value<628,"archive key")
        return Struct("<f").unpack_from(store,value*12+4*k)[0]
    check(dispatch(descriptor)=="old" and len(store)==3*4100 and
          type(value) is tuple and len(value)==1024 and all(map(isfinite,value)),"old input")
    old = Struct("<1025f").unpack_from(store,4100*k)
    pred = sumprod(old[:-1],value)+old[-1]
    return clip(Struct("<f").unpack(Struct("<f").pack(pred))[0])


def acceptance(new,scores):
    out = {}
    def better(a,b):
        return all(x+TOL<y for x,y in zip(a["full"],b["full"],strict=True))
    for tag in TAGS:
        p = new[tag+".I1"]
        raw = {k:better(p,scores[tag+"."+k]) for k in ("I0",*CONTROL)}
        guarded = {k:better(p,new[tag+"."+k]) for k in raw if k!="static"}
        experts0 = {k:better(p,scores[k]) for k in BASE}
        early = {prefix+k:p["first"][3]+TOL<table[tag+"."+k]["first"][3]
                 for prefix,table in (("raw.",scores),("guarded.",new))
                 for k in ("I0","search1","frozen")}
        out[tag] = dict(raw=raw,guarded=guarded,early=early,experts=experts0,
                       predictive=all(all(x.values()) for x in (raw,guarded,early)))
    out["joint"] = better(new["M1.I1"],new["M0.I0"])
    out["descriptive"] = out["joint"] and all(out[m]["predictive"] for m in TAGS)
    return out


class Buffer:
    def __init__(self):
        self.chain = sha256()
        self.payload = bytearray()
        self.n = 0

    def issue(self,model,w,features,z):
        data = ROW.pack(*model,*w)
        self.payload.extend(data)
        self.chain.update(data)
        self.n += 1
        v = ROW.unpack(data)
        return clip(row_score(v[:36],features)+sumprod(v[36:],z))

    def take(self):
        b = bytes(self.payload)
        self.payload.clear()
        check(len(b)==54*ROW.size,"per-step budget")
        return self.chain.hexdigest(),b


def controller(descriptor,models,rules):
    # There is no source path, future suffix, input hash, dataset length or label provider here.
    check(dispatch(descriptor)=="transfer","route")
    cache = [deque(maxlen=28) for h in H]
    sides = {(m,v):[Context() for h in H] for m in TAGS for v in (False,True)}
    all_agents = panel(rules)
    vals = {k:[] for k in (*BASE,*all_agents,"M0.static","M1.static")}
    state = sha256()
    gateset = {key:[Risk(key.endswith(".reset")) for _ in H] for key in all_agents}
    guarded = {name:[] for name in all_agents}
    store = Buffer()
    for j in range(TRIALS):
        request = yield ("history",j)
        check(type(request) is tuple and len(request)==4032 and all(map(isfinite,request)),"window")
        mu,scale,raw_x = experts(request)
        is_anchor = j%32==31
        x = [augment(r,q) for r,q in zip(raw_x,cache)]
        probes = {name:[] for name in all_agents}
        predicted = {name:[r[k] for r in x] for k,name in enumerate(BASE)}
        hints = {}
        contexts = {m:[] for m in TAGS}
        for tag,model in zip(TAGS,models,strict=True):
            hints[tag] = []
            predicted[tag+".static"] = []
            for static in (False,True):
                for k,c in enumerate(sides[tag,static]):
                    a = augment(raw_x[k],[]) if static else x[k]
                    credit = sumprod(model[k][:12],a)
                    m = c.observe(a,credit)
                    # No auxiliary measurements or fresh hidden states in either test family.
                    features = [u-.5 for u in a]+m+[0.]*16
                    base = row_score(model[k],features)
                    if static:
                        predicted[tag+".static"].append(clip(base))
                        continue
                    hints[tag].append(credit)
                    z = direction(a,m)
                    contexts[tag].append((features,z))
                    for kind in VARIANTS:
                        name = tag+"."+kind
                        probes[name].append(all_agents[name][k].issue(j,base,z))
        predicted.update({name:[clip(v[0]) for v in rows] for name,rows in probes.items()})
        check(set(vals)==set(predicted),"panel")
        # The digest contains all model coefficients and optimizer state even for failed arms.
        state.update(dump({k:[[a.w,a.gain,a.stats] for a in aa] for k,aa in all_agents.items()}))
        issued,policy = {},{}
        for name,aa in all_agents.items():
            tag = name.split(".")[0]
            ref = tag+".I0"
            issued[name],policy[name] = [],[]
            for k,a in enumerate(aa):
                control = all_agents[ref][k]
                risk = gateset[name][k]
                w,log = risk.propose(j,probes[ref][k][0],probes[name][k][0],control.w,a.w)
                r = store.issue(models[TAGS.index(tag)][k],w,*contexts[tag][k])
                risk.approve(r)
                issued[name].append(r)
                policy[name].append(log)
        digest,body = store.take()
        check(all(predicted[m+".I0"]==issued[m+".I0"] for m in TAGS),"reference changed")
        record = [mu,scale,predicted,probes,state.hexdigest(),issued,policy,digest]
        obs = yield ("issued",j,dump(record),body)
        check(type(obs) is tuple and len(obs)==3 and all(map(isfinite,obs)),"outcome")
        y = [squash(v,mu,scale) for v in obs]
        for key,ps in issued.items():
            for gate,p,t in zip(gateset[key],ps,y,strict=True):
                gate.settle(j,p,t)
            loss = [(p-v)**2 for p,v in zip(ps,y,strict=True)]
            units = [(inverse(p,mu,scale)-v)**2 for p,v in zip(ps,obs,strict=True)]
            guarded[key].append(loss+units)
        for key,ps in predicted.items():
            loss = [(p-v)**2 for p,v in zip(ps,y,strict=True)]
            units = [(inverse(p,mu,scale)-v)**2 for p,v in zip(ps,obs,strict=True)]
            vals[key].append(loss+units)
        for aa in all_agents.values():
            for a,label in zip(aa,y,strict=True):
                a.settle(j,label,is_anchor)
        for k,label in enumerate(y):
            if not is_anchor:
                cache[k].append([(v-label)**2 for v in raw_x[k]])
            for tag in TAGS:
                sides[tag,False][k].err = 0. if is_anchor else label-hints[tag][k]
    cost = {name:[a.finish() for a in aa] for name,aa in all_agents.items()}
    terminal = {name:[dict(gain=a.gain,model=sha(dump(a.w)),improver=sha(dump(a.stats)))
                      for a in aa] for name,aa in all_agents.items()}
    for name,rows in cost.items():
        for v in rows:
            check(v["deployed_reads"]==156 and v["anchor_scores"]==4 and v["supervised_scores"]==152
                  and v["raw_revisits"]==0,"supervision")
            if name.endswith(".frozen"):
                check(v["writes"]==v["probe_rows"]==0,"frozen")
            else:
                check(v["writes"]==152 and v["probe_rows"]==608 and v["probe_reads"]==604
                      and v["probe_scores"]==588 and v["stats_updates"]==147,
                      "matched outcome budget")
                if name.split(".")[1] in ("I0","I1","search0","search1"):
                    check(v["grid_scores"]==735 and
                          v["quadratic_evaluations"]+v["grid_evaluations"]==760,
                          "parameter selection budget")
    scores = {k:summary(rows) for k,rows in vals.items()}
    new = {k:summary(rows) for k,rows in guarded.items()}
    credit = {k:[a.finish() for a in aa] for k,aa in gateset.items()}
    check(store.n==8424,"readouts")
    yield ("done",dict(scores=scores,protected=new,tests=acceptance(new,scores),
                       counts=cost,risk=credit,terminal=terminal,model_chain=state.hexdigest(),
                       nrows=store.n,row_chain=store.chain.hexdigest()))
