"""Execute read-only calls and seal the complete paths before separate scoring."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from flex_data import routes
from flight_env import Environment,Judge,minimum,split
from grow_trial import dump
from paid_policy import CABINS,MODES,Policy,better,check,fit,rank

HERE=Path(__file__).parent
PLAN="cefc556926dd37fbd36f1ed06d3a289b0b1fe49309f1c3f2b32eb88151879750"
DAYS=(17,20,23,26,29)
BASE=("stop","always","sample","bucket","cut")
BASIC=("stop","always","bucket","cut","cold","audit")
SAMPLED=("serve","hide","sample")
FIELDS=("n","ok","mandatory","opportunities","improvable","chosen","probes","feedback",
        "learned","delivered","hits","probe_hits","served_hits","calls","fifths","reference")


def fingerprint(data):
    return sha256(dump(data)).hexdigest()


def requests(pairs):
    items=[(*d,day,c,n) for p in pairs for d,day,c,n in
           product((p,p[::-1]),DAYS,CABINS,(2,3))]
    check(len(set(items))==len(items)==60*len(pairs),"duplicates")
    return sorted(items,key=rank)


def groups(env,folder):
    check(sha256((HERE/"PAID_PLAN.md").read_bytes()).hexdigest()==PLAN,"preregistration")
    _,exposed=routes(folder)
    a,b=split(env.airports,exposed)
    check((len(a),len(b))==(44,88) and not set(a)&set(b),"allocation")
    return requests(a),[requests(b[j::4]) for j in range(4)]


def query(q,d):
    a,b,day,c,n=q
    return a,b,f"2024-05-{day+d:02d}",c,n


def run(env,cases,policy):
    out=[]
    before=env.calls[1]
    bills=0
    for q in cases:
        first=env.connection(query(q,0))
        if first is None:
            chosen=probe=False
            deliver=True
        else:
            chosen,probe,deliver=policy.decide(q,first)
        lookup=chosen or probe or first is None
        second=env.connection(query(q,1)) if lookup else None
        if first is not None:
            policy.settle(better(first,second) if lookup else None)
        answer=minimum(first,second if deliver else None)
        bills+=1+int(lookup)
        out.append((q,first,chosen,probe,deliver,second,answer))
    policy.close()
    check(env.calls[1]-before==bills,"call count")
    sealed=tuple(out)
    return sealed,fingerprint(sealed)


def score(judge,cases,witness,mode):
    rows,digest=witness
    check(digest==fingerprint(rows) and tuple(r[0] for r in rows)==tuple(cases),"seal")
    result=Counter()
    for q,first,choice,probe,deliver,second,answer in rows:
        primary=judge.solve(query(q,0))[1]
        alternative=judge.solve(query(q,1))[1]
        forced=primary is None
        check(not (choice and probe) and all(type(v) is bool for v in
            (choice,probe,deliver)) and (not forced or not (choice or probe)),"decision")
        check(deliver==(forced or choice or (probe and mode in ("serve","sample"))),"release")
        selected=choice or probe
        observed=forced or selected
        check(first==primary and second==(alternative if observed else None),"call mismatch")
        check(answer==minimum(first,second if deliver else None) and
              (answer is not None or (forced and observed)),"invalid answer")
        correct=answer==minimum(primary,alternative)
        improve=not forced and better(primary,alternative)
        check(correct==(not improve or deliver),"terminal")
        result.update(dict(n=1,ok=int(correct),mandatory=int(forced),opportunities=int(not forced),
            improvable=int(improve),chosen=int(choice),probes=int(probe),feedback=int(selected),
            learned=int(selected and mode in ("cold","serve","hide","audit")),
            delivered=int(deliver and not forced),hits=int(choice and improve),
            probe_hits=int(probe and improve),served_hits=int(deliver and improve),
            calls=1+int(observed),fifths=5*int(correct)-1-int(observed),reference=2))
    check(result["calls"]==result["n"]+result["mandatory"]+result["feedback"] and
          result["ok"]==result["n"]-result["improvable"]+result["served_hits"] and
          result["fifths"]==5*result["ok"]-result["calls"],"identity")
    return dict(**{k:result[k] for k in FIELDS},seal=digest,
                path=fingerprint([r[:4]+(r[5],) for r in rows]))


def calibrate(folder,env,cases):
    witness=run(env,cases,Policy("always",None,0))
    report=score(Judge(folder),cases,witness,"always")
    examples=[(q[3],p,better(p,v)) for q,p,_,_,_,v,_ in witness[0] if p is not None]
    return dict(parameters=fit(examples),source=report)


def batch(folder,env,groups,parameters,order,seed,methods):
    ordered=[rows if order=="forward" else rows[::-1] for rows in groups]
    witnesses={name:[run(env,rows,Policy(name,parameters,seed)) for rows in ordered]
               for name in methods}
    # The independent enumerator is constructed only after closing every policy in this batch.
    judge=Judge(folder)
    results={}
    for name,paths in witnesses.items():
        parts=[score(judge,qs,w,name) for qs,w in zip(ordered,paths,strict=True)]
        total={k:sum(p[k] for p in parts) for k in FIELDS}
        results[name]=dict(parts=parts,total=total,worst=min(p["fifths"] for p in parts))
    if "serve" in methods:
        for a,b in zip(results["serve"]["parts"],results["hide"]["parts"],strict=True):
            check(a["path"]==b["path"] and
                  a["fifths"]-b["fifths"]==5*a["probe_hits"],"paired probe")
    if "cold" in methods:
        check(results["cold"]==results["stop"],"cold start")
    return results


def gate(r):
    def margin(get):
        return get(r["serve"])["fifths"]-max(get(r[k])["fifths"] for k in BASE)
    all_delta=margin(lambda v:v["total"])
    parts=[margin(lambda v:v["parts"][i]) for i in range(4)]
    return dict(total=all_delta,parts=parts,passed=min(all_delta,*parts)>0)


def main(folder,output):
    check(not output.exists(),"existing receipts")
    output.mkdir()
    env=Environment(folder)
    train,panels=groups(env,folder)
    cal=calibrate(folder,env,train)
    files={}
    counts=Counter()
    def save(name,value):
        raw=dump(value)
        with (output/name).open("xb") as f:
            f.write(raw)
        files[name]=sha256(raw).hexdigest()
    gates={}
    for order in ("forward","reverse"):
        fixed=batch(folder,env,panels,cal["parameters"],order,0,BASIC)
        save("paid_"+order+"_fixed.json",fixed)
        for x in fixed.values():
            counts.update(x["total"])
        for seed in range(8):
            sampled=batch(folder,env,panels,cal["parameters"],order,seed,SAMPLED)
            key=order+"_"+str(seed)
            gates[key]=gate({**fixed,**sampled})
            save("paid_"+key+".json",sampled)
            for x in sampled.values():
                counts.update(x["total"])
            print(key,gates[key],flush=True)
    env.unchanged()
    check(env.calls==[0,counts["calls"]+cal["source"]["calls"]],"physical calls")
    pins={s:sha256((HERE/s).read_bytes()).hexdigest() for s in (
        "paid_policy.py","paid_study.py","flight_env.py","flex_data.py","flight_study.py")}
    report=dict(plan=PLAN,code=pins,files=files,gates=gates,calibration=cal,
                signature=fingerprint(panels),simulator_calls=env.calls[1],
                evaluation={k:counts[k] for k in ("n","calls","reference")})
    save("paid_result.json",report)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
