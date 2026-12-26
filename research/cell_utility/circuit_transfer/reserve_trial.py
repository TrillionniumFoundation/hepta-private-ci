"""Shadow-only ordered trials with an explicit label boundary and no cross-trial history."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from grow_trial import dump
from mode_scope import sources,original,load_mode,read,DOMAINS,MODES
from reserve_state import Online,POLICIES,CAPPED,ADAPTIVE,require,BALANCE
from roles_input import matrix
from roles_fit import run, predict
from teachers import HERE
from tele_data import TOPICS,key,project
from workflow_fit import AMOUNTS,PILOTS,TARGETS

LOCK="feaec6ea8a1da4961f40ec7842eebc1ce97b9d59ac3cf3a44a3abc7ca5e8b1ed"
BASE="b40f84ff99d0085de2233c0879b165f2274d2c5e1b056219f1a4889a06aad98e"
PLAN="53a9ddbdd20670d3182dba48e0a3deb531af9edafe08bf39fd46e9971a4612ae"
PRIMARY="workflow_op_128"
ORDER=("forward","reverse")


@dataclass(frozen=True)
class Frame:
    role: int
    proposal: int
    truth: int


def boundaries(folder,entry):
    d=read(folder/entry["name"],entry["size"],entry["sha"])
    per={}
    for ep in d["simulations"]:
        t=key(ep["task_id"])
        trial=ep["trial"]
        require((trial,t) not in per and type(trial) is int and 0<=trial<4,"trials")
        ids=tuple(r.sample for r in project(ep,entry["teacher"]))
        require(ids,"empty")
        per[trial,t]=ids
    require(len(per)==456,"archive")
    return per


def make(study,who,obs,by_trial,heads):
    ex=study.collect(who,2)
    x=matrix(ex,obs)
    first=predict(x,"U",heads["U"])
    second=predict(x,"T",heads["T"])
    d=np.where(x[:,0],second,first)
    # Only the frozen input projection is evaluated in bulk. The controller sees one item at a time.
    bank={r.sample:Frame(r.x[0],int(a),r.y) for r,a in zip(ex,d,strict=True)}
    tasks=sorted(study.blocks[2])
    result=[]
    for j in range(4):
        result.append([tuple(bank.pop(sid) for sid in by_trial[j,t]) for t in tasks])
    require(not bank and sum(len(x) for trial in result for x in trial)==len(ex),"coverage")
    return result


def replay(episodes):
    controllers={k:Online(k) for k in POLICIES}
    for episode in episodes:
        for obj in controllers.values():
            obj.start()
        for item in episode:
            for obj in controllers.values():
                obj.offer(item.role,item.proposal)
            truth=item.truth
            for obj in controllers.values():
                obj.observe(truth)
        for obj in controllers.values():
            obj.end()
    result={k:obj.result() for k,obj in controllers.items()}
    check(result)
    return result


def check(t):
    require(set(t)==set(POLICIES),"policies")
    a=t["ut"]
    n=a["n"]
    for k,v in t.items():
        require(v["n"]==n and v["episodes"]==a["episodes"] and
                v["fifths"]==5*v["correct"]-v["calls"] and
                n==v["hits"]+v["false"]+v["wrong"]+v["miss"],"metrics")
        require(v["correct"]<=a["correct"] and v["calls"]<=a["calls"] and
                v["false"]<=a["false"] and v["wrong"]<=a["wrong"],"subset")
        if k in CAPPED:
            require(v["floor"]>=-BALANCE and v["fifths"]>=-BALANCE*v["episodes"],"budget")
        if k in ADAPTIVE:
            require(v["updates"]==a["calls"] and
                    v["gap"]+v["fifths"]+v["foregone"]==v["oracle"] and
                    v["crossings"]<=v["gap"]<=4*v["crossings"],"identity")
    require(t["reply"]["fifths"]==t["reply"]["calls"]==0,"idle")
    b,l=t["both"],t["learn"]
    require(b["fifths"]+b["foregone"]==l["fifths"] and b["blocked"]==l["calls"]-b["calls"]
            and b["correct"]+b["foregone_hits"]==l["correct"] and
            all(b[k]==l[k] for k in ("gap","oracle","updates","addresses","crossings")),"coverage")
    require(t["limit"]["fifths"]+t["limit"]["foregone"]==a["fifths"] and
            b["oracle"]>=max(0,a["fifths"],t["role"]["oracle"],t["name"]["oracle"]) and
            t["reset"]["oracle"]>=b["oracle"],"hindsight")


def merge(trials):
    require(bool(trials),"empty")
    result={p:{k:(min if k=="floor" else sum)(x[p][k] for x in trials) for k in trials[0][p]}
            for p in POLICIES}
    check(result)
    return result


def compare(a,b):
    for k in ("ut","limit","reset","reply"):
        require(a[k]==b[k],"episode invariant")
    for k in ADAPTIVE:
        require(a[k]["oracle"]==b[k]["oracle"] and a[k]["addresses"]==b[k]["addresses"],"address invariant")


def fixed(v,ref):
    a=v["ut"]
    require(all(a[k]==ref[r] for k,r in (("correct","right_tool"),("false","false_tool"),
            ("wrong","wrong_name"),("miss","miss"),("hits","hits"),("calls","called"),("fifths","fifths"))),
            "frozen predictions")


def gate(total,folds):
    pass_by={k:sum(r["both"]["fifths"]>r[k]["fifths"] for r in folds.values()) for k in ("ut","reply")}
    b=total["both"]
    wins={k:b["fifths"]>total[k]["fifths"] for k in ("limit","reset","role","name","single")}
    retained=2*b["correct"]>=total["ut"]["correct"]
    return dict(by_fold=pass_by,overall=wins,retained=retained,
                passed=retained and all(wins.values()) and min(pass_by.values())==6)


def record(one):
    return {k:one[k] for k in ("fifths","calls","correct","false","wrong","miss","hits","losing","positive",
                                  "episodes","floor","oracle","gap","foregone","foregone_hits")}


def study_mode(studies,obs,trials,students,size,ref):
    total={o:{} for o in ORDER}
    for topic,teacher in product(TOPICS,TARGETS):
        fold=topic+"_"+teacher
        pieces={o:[] for o in ORDER}
        for pilot in PILOTS:
            heads=students[topic,pilot,size][0]
            streams=make(studies[topic],teacher,obs,trials[teacher],heads)
            for episodes in streams:
                a=replay(episodes)
                b=replay(reversed(episodes))
                compare(a,b)
                pieces["forward"].append(a)
                pieces["reverse"].append(b)
        for o in ORDER:
            res=merge(pieces[o])
            fixed(res,ref[fold]["scores"]["UT"])
            require(res["ut"]["episodes"]==8*ref[fold]["support"]["tasks"] and
                    res["ut"]["n"]==2*ref[fold]["support"]["n"],"fold support")
            total[o][fold]=res
    result={}
    for o,values in total.items():
        summary=merge(list(values.values()))
        small={k:{p:record(a) for p,a in v.items()} for k,v in values.items()}
        result[o]=dict(summary=summary,gate=gate(summary,values),folds=small)
    compare(result["forward"]["summary"],result["reverse"]["summary"])
    return result


def main(tele,wf,folder,out):
    catalog=sources()
    refs=original(tele,wf)
    students,_,_,lock=run(tele)
    require(sha256(lock).hexdigest()==LOCK and
            sha256((HERE/"RESERVE_PLAN.md").read_bytes()).hexdigest()==PLAN,"frozen")
    raw=(HERE/"mode_score.json").read_bytes()
    require(sha256(raw).hexdigest()==BASE,"baseline")
    manifest=json.loads(raw)
    data={}
    summary={}
    for domain in DOMAINS:
        for mode in MODES:
            studies,obs,_=load_mode(catalog,refs,folder,domain,mode)
            by_trial={t:boundaries(folder,catalog[domain,mode,t]) for t in TARGETS}
            for size in AMOUNTS:
                key=domain+"_"+mode+"_"+size
                src="mode_"+key+".json"
                prior=(HERE/src).read_bytes()
                require(sha256(prior).hexdigest()==manifest["files"][src],"fold results")
                result=study_mode(studies,obs,by_trial,students,size,json.loads(prior))
                data["reserve_"+key+".json"]=dump(result)
                summary[key]={o:v["gate"] for o,v in result.items()}
    data["reserve_score.json"]=dump(dict(frozen=LOCK,base=BASE,plan=PLAN,primary=PRIMARY,
                gates=summary,passed=summary[PRIMARY]["forward"]["passed"],
                code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                      ("reserve_state.py","reserve_trial.py","mode_scope.py")},
                files={k:sha256(raw).hexdigest() for k,raw in data.items()}))
    out.mkdir(exist_ok=True,parents=True)
    for name,data in data.items():
        with (out/name).open("xb") as f:
            f.write(data)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
