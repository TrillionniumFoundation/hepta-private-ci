"""One deterministic GEPA replay per group, cache scoped to that fit, then complete B."""
import contextlib
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys

from group_credit import BlockReplay,LOCK,MENU,PIN,decide,engine,first,fit,mapped,second
from weekly_swap import select
from weekly_verify import HERE,choose,cost,fingerprint,prices,read_json,require


def replay(module,rank,g,lines,requests,source):
    cache = {}
    calls = []
    def measure(name,i):
        require(name in MENU and type(i)==int and 0<=i<111,"address")
        key = name,i
        calls.append(key)
        if key not in cache:
            week,j = divmod(i,37)
            x,y,p,parent = requests[3*j+week]
            scores = lines[name][j,week].tolist()
            action,_ = select(rank,scores,[0]*28,parent)
            require(action==choose(scores,parent),"key")
            cache[key] = cost(x,y,p,action)[0]
        return cache[key]
    alg = BlockReplay(module,measure)
    with contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
        r = module.optimize(seed_candidate={"memory":MENU[0]},adapter=alg,trainset=list(range(74)),
                            valset=list(range(74,111)),reflection_minibatch_size=74,
                            stop_callbacks=lambda state:len(alg.proposals)>=17,skip_perfect_score=False,
                            max_metric_calls=3182,track_best_outputs=False,display_progress_bar=False,seed=71+g)
    accepted = [v["memory"] for v in r.candidates]
    expected = {(a,i) for a in MENU for i in range(111 if a in accepted else 74)}
    require(set(cache)==set(calls)==expected,"visible support")
    require(alg.proposals==source["proposals"] and accepted==source["accepted"] and
            r.best_candidate["memory"]==source["best"] and alg.records.hexdigest()==source["trace"],"trajectory")
    n = len(calls)
    u = len(cache)
    require(r.total_metric_calls==n==source["calls"] and n-u==1184,"budget")
    for a in MENU:
        for i in range(111):
            if (a,i) not in cache:
                require(a not in accepted and i>=74,"tail only")
                measure(a,i)
    require(len(cache)==1998 and len(calls)==n+1998-u,"complete")
    fees = {a:[sum(cache[a,i] for i in range(s,s+37)) for s in (0,37,74)] for a in MENU}
    require(all(v[:2]==source["early"][a] for a,v in fees.items()),"early")
    require(all(fees[a][2]==source["tail"][a] for a in accepted),"observed")
    def tie(name):
        return name!=source["best"],MENU.index(name)
    f = min(MENU,key=lambda a:(sum(fees[a]),tie(a)))
    v = min(MENU,key=lambda a:(fees[a][2],tie(a)))
    raw = [cache[k,i] for k in MENU for i in range(111)]
    digest = sha256(json.dumps(raw,separators=(",",":")).encode()).hexdigest()
    extra = {k:fees[k][2] for k in MENU if k not in accepted}
    return dict(calls=n,unique=u,completion=1998-u,keys=len(cache)*28,F=f,V=v,added=extra,trace=digest)


def complete(parts,label,w,weekly,native,folder):
    require(label in ("retention","coverage") and w in range(3),"scope")
    parse = first if label=="retention" else second
    a = parse(parts,w,"A",140)
    b = parse(parts,w,"B",112)
    old = f"group_credit_{label}{w}.json"
    source = read_json(old)
    require(source["code"]==fingerprint(HERE/"group_credit.py"),"implementation")
    scores,tasks,models,predictions = fit(a,b,prices(a))
    require((models,predictions)==(source["models"],source["predictions"]),"frozen prediction")
    module = engine(folder)
    handles = []
    try:
        rank = mapped(weekly,LOCK,"weekly",handles)["weekly_key"]
        native_score = mapped(native,PIN,"group_credit",handles)["group_cost"]
        records = [replay(module,rank,g,scores[g],tasks[g],v) for g,v in enumerate(source["groups"])]
        expanded = []
        for v,r in zip(source["groups"],records,strict=True):
            require(set(r["added"]).isdisjoint(v["tail"]) and set(v["tail"])|set(r["added"])==set(MENU),"overlap")
            expanded.append(dict(v,accepted=list(MENU),tail={**v["tail"],**r["added"]}))
        count = decide(expanded,native_score)
        require(count==10*11*18,"credit calls")
        for row,g in zip(records,expanded,strict=True):
            row["picks"] = g["picks"]
            require(row["F"]==row["picks"][0],"mean")
    finally:
        while handles:
            os.close(handles.pop())
    return dict(code=fingerprint(Path(__file__)),parent=fingerprint(HERE/old),wave=w,label=label,
                hia=count,groups=records)


if __name__=="__main__":
    parts,label,w,week,native,folder = sys.argv[1:]
    answer = complete(Path(parts),label,int(w),Path(week),Path(native),Path(folder))
    print(json.dumps(answer,sort_keys=True,separators=(",",":")))
