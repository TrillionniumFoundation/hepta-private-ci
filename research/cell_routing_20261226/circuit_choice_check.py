"""Check fixed native score histories, test every contact policy, and validate chosen HIA calls."""
from base64 import b64decode
from collections import Counter,defaultdict
from hashlib import sha256
import json
from math import factorial
from pathlib import Path
from struct import unpack
import sys

from circuit_choose import DENSE,FIXED,FOUR,MENU,NONE,OPTIONS,decision,initial,size
from circuit_panel import prepare,questions
from four_audit import one_head,score,tally
from four_input import mask
from four_sum import Four
from open_decoder import BASE,body,require

PATCHES = ("script","single")


def check(p,prior,record,mode):
    require(sha256(body(p)+b"\n").hexdigest()==record["input"] and
            p["view"]==prior["view"]==record["view"],"source")
    x = p["base"]["words"]
    labels = [s or q for s,q in p["base"]["train"][mode]]
    streams = []
    audit = []
    for j,c in zip(FOUR,record["panels"][mode]["cells"],strict=True):
        original = prior["panels"][mode]["cells"][j]["panels"][3]
        values = unpack("<512i",b64decode(c["scores"],validate=True))
        w,_,h = one_head(x,labels,j)
        require(c["tool"]==j and c["receipt"][:3]==original[:3] and
                h==original[2] and c["receipt"][-1]==0,"frozen head")
        expected = [score(w,v) for v in p["queries"]]
        require(expected==list(values),"exact replay")
        streams.append(values)
        audit.append([j,h,sha256(body(values)).hexdigest(),c["receipt"][3],c["receipt"][5]])
    return list(zip(*streams,strict=True)),audit


def weight(goal):
    return 24//factorial(goal.bit_count())


def counts(expected,pred,links):
    raw = tally(expected,pred)
    n = sum(map(weight,expected))
    good = sum(weight(g) for g,p in zip(expected,pred,strict=True) if g==p)
    return dict(raw=raw,weight=n,good=good,net=100*good-n*links)


def metrics(goals,pred,links):
    require(len(goals)==len(pred)==512,"all requests")
    n = counts(goals,pred,links)
    groups = [counts(goals[i:i+64],pred[i:i+64],links) for i in range(0,512,64)]
    by_size = []
    for k in range(1,5):
        rows = [(g,p) for g,p in zip(goals,pred,strict=True) if g.bit_count()==k]
        g,p = zip(*rows,strict=True)
        by_size.append(counts(g,p,links))
    require(n["weight"]==2880 and all(r["weight"]==360 for r in groups),"balance")
    return dict(**n,links=links,groups=groups,sizes=by_size)


def fixed(rows,route,engine):
    result = []
    for mat in rows:
        masked = [[v if route[k]>>j&1 else 0 for k,v in enumerate(row)] for j,row in enumerate(mat)]
        plan,_ = engine.score(masked,15)
        require(plan==decision(mat,route),"compiled plan")
        result.append(plan)
    return result


def attainable(rows,goals,groups,route):
    # The following diagnostic policies can see test answers. They never enter the SDK runs.
    signatures = defaultdict(Counter)
    for g,w in zip(goals,groups,strict=True):
        signatures[w][g] += weight(g)
    ceiling = sum(max(z.values()) for z in signatures.values())
    choices = {(k,m):[sum(v[j][k] for j in FOUR if m>>j&1)>0 for v in rows]
               for k in FOUR for m in MENU}
    bases = {(k,m):sum((int(v)==int(g>>k&1))<<i for i,(v,g) in enumerate(
                     zip(b,goals,strict=True))) for (k,m),b in choices.items()}
    targets = [sum((g.bit_count()==n)<<i for i,g in enumerate(goals)) for n in range(1,5)]
    def value(bits):
        return sum((bits&m).bit_count()*(24//factorial(j)) for j,m in enumerate(targets,1))
    results = []
    identity = None
    union = 0
    for opt in OPTIONS:
        good = bases[0,opt[0]]&bases[1,opt[1]]&bases[2,opt[2]]&bases[3,opt[3]]
        union |= good
        v = value(good)
        item = [100*v-size(opt)*2880,v,good.bit_count(),size(opt),opt]
        results.append(item)
        if opt==route:
            identity = item
    # The empty route only arises if no training successes exist.
    if identity is None:
        require(route==NONE,"reference")
        identity = [0,0,0,0,NONE]
    matched = [e for e in results if e[3]==identity[3]]
    require(value(union)<=2880 and max(r[1] for r in results)<=ceiling,"bound")
    return dict(signatures=len(signatures),indistinguishable=ceiling,per_position=value(union),
                fixed=max(results,key=lambda e:e[1]),net=max(results,key=lambda e:e[0]),
                primary=identity,same_size=len(matched),
                better=sum(a[0]>identity[0] for a in matched),ties=sum(a[0]==identity[0] for a in matched),
                range=[min(a[1] for a in matched),max(a[1] for a in matched)] if matched else [])


def study(frames,prior,received,engine,mode,lock,items):
    goals = [mask(y) for _,_,y in items]
    words = list(zip(*(p["queries"] for p in frames),strict=True))
    inputs,audits = zip(*(check(p,old,r,mode) for p,old,r in zip(frames,prior,received,strict=True)),
                         strict=True)
    mat = list(zip(*inputs,strict=True))
    routes = {a:tuple(lock[mode][a]["route"]) for a in ("primary","shared","simple")}
    routes.update(dense=DENSE,two=FIXED,empty=NONE)
    if mode=="single":
        routes["stale"] = tuple(lock["stale"]["primary"]["route"])
    measures,plan = {},{}
    for name,route in routes.items():
        plan[name] = fixed(mat,route,engine)
        measures[name] = metrics(goals,plan[name],size(route))
    measures["always_all"] = metrics(goals,[15]*len(goals),0)
    blind = [all(v==1 for v in w) for w in words]
    alt = [0 if t else y for t,y in zip(blind,plan["primary"],strict=True)]
    # Keep the same stated cost for the rejection diagnostic.
    measures["abstain"] = metrics(goals,alt,size(routes["primary"]))
    upper = attainable(mat,goals,words,routes["primary"])
    top = measures["primary"]
    require(upper["primary"][:3]==[top["net"],top["good"],top["raw"][1]],"matched")
    gaps = {}
    for key in ("dense","two","shared","empty","always_all"):
        alt = measures[key]
        margin = top["net"]-alt["net"]
        omit = [margin-(a["net"]-b["net"]) for a,b in zip(top["groups"],alt["groups"],strict=True)]
        gaps[key] = dict(margin=margin,drop_min=min(omit),
                         sizes=[a["net"]-b["net"] for a,b in zip(top["sizes"],alt["sizes"],strict=True)])
    return dict(measures=measures,bound=upper,gaps=gaps,
                clear=all(min(v["margin"],v["drop_min"])>0 for v in gaps.values()),
                zero=sum(blind),audit=audits),plan


def main(inputs,base,remote,prefix,lib,out):
    items = questions()
    frames = [prepare(inputs,i) for i in FOUR]
    prior = [json.loads((base/f"ram_{i}.json").read_bytes()) for i in FOUR]
    lock = initial([v["base"] for v in frames],prior)
    require(body(lock)+b"\n"==(BASE/"circuit_choice_lock.json").read_bytes(),"lock")
    received = [json.loads((remote/f"{prefix}_{i}.json").read_bytes()) for i in FOUR]
    engine = Four(lib)
    results,plans = {},{}
    for mode in PATCHES:
        stats,choices = study(frames,prior,received,engine,mode,lock,items)
        results[mode] = stats
        plans[mode] = {k:choices[k] for k in ("primary","dense")}
    info = dict(families=[items[i][0] for i in range(0,512,64)],requests=sha256(body(items)).hexdigest(),
                plans=sha256(body(plans)).hexdigest(),runs=results)
    out.mkdir(mode=0o700)
    (out/"summary.json").write_bytes(body(info)+b"\n")
    (out/"plans.json").write_bytes(body(plans)+b"\n")


if __name__=="__main__":
    a,b,c,p,d,e = sys.argv[1:]
    main(Path(a),Path(b),Path(c),p,Path(d),Path(e))
