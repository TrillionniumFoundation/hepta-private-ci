"""Use external reference keys only after every generated prediction is sealed."""
from pathlib import Path
from collections import Counter
import sys,json,re
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent)]
from replay import (ARMS,MAIN,OLD_P,OLD_SEAL,OLD_MAP,OLD_Q,lock,checked,pack,sha,display,F,need)

def verify_streams(out,digest):
    meta=json.loads(checked(out/"SEALED.json",digest))
    need(meta["main"]==MAIN and meta["prior"]==OLD_P and meta["plan"]==lock())
    sets={}
    for key in ("synthetic","seen"):
        report=meta[key]
        need(set(report["runs"])==set(ARMS))
        sets[key]={}
        for arm,r in report["runs"].items():
            raw=checked(out/key/(arm+".json"),r["digest"])
            x=json.loads(raw)
            need(type(x) is list and pack(x)==raw and len(x)==report["n"])
            need(all(v is None or str(F(v))==v for v in x))
            need(sum(v is not None for v in x)==r["issued"])
            sets[key][arm]=x
        z=sets[key]
        need(z["math"]==z["parent"] and not any(z["disabled"]))
        need(z[MAIN]==[a if a is not None else v for a,v in zip(z["old"],z["math"],strict=True)])
    need(sha(pack(sets["seen"]["old"]))==OLD_P)
    return meta,sets

def stats(streams,truth,ids,synthetic=False):
    valid=[i for i in ids if truth[i] is not None]
    neg=[i for i in ids if truth[i] is None]
    active=valid if synthetic else ids
    report={}
    for arm,row in streams.items():
        yes=sum(row[i] is not None and row[i]==truth[i] for i in active)
        bad=sum(row[i] is not None and row[i]!=truth[i] for i in active)
        report[arm]=[yes,bad,len(active)-yes-bad,yes-4*bad,sum(row[i] is not None for i in neg)]
    old,current=streams["old"],streams[MAIN]
    changes=Counter()
    for i in active:
        if old[i]==current[i]:continue
        need(old[i] is None)
        changes["new_correct" if current[i]==truth[i] else "new_wrong"]+=1
    return dict(n=len(ids),defined=len(valid),missing_or_invalid=len(neg),changes=changes,arms=report)

def grade(w,out,digest):
    meta,sets=verify_streams(out,digest)
    held=json.loads(checked(D/"HOLDOUT.json",meta["holdout"]))
    key=json.loads(checked(w/"quantity_math/private/goals.json",held["goals"]))
    need(len(key)==meta["synthetic"]["n"]==held["n"])
    truth=[v for k,v in key]
    synth={"all":stats(sets["synthetic"],truth,list(range(len(key))),True)}
    for tag in sorted(set(x[0] for x in key)):
        synth[tag]=stats(sets["synthetic"],truth,[i for i,t in enumerate(key) if t[0]==tag],True)
    sm=synth["all"]["arms"]["math"]
    synthetic_gate=not (sm[1] or sm[2] or sm[4])
    from quantity_tal.assess import recover
    from prepare import rows,choices
    from fixed import paths
    receipt,links,qs,prev,_=recover(w,OLD_MAP,OLD_SEAL)
    need(prev["complete"]==sets["seen"]["old"] and sha(pack(qs))==OLD_Q)
    source,raw=rows(paths(w)[0],labels=True)
    need(raw==receipt["source"])
    labels=[]
    for q,row in zip(qs,links,strict=True):
        r=source[row["at"]]
        need(q==r["problem"])
        options=choices(r["answer_option_list"]) if r["qtype"]=="single_choice" else None
        need((options is not None)==row["numeric"])
        key=r["answer_value"]
        labels.append(options.get(key.strip()) if options and type(key) is str else None)
    n=len(labels)
    tex=[bool(re.search(r"\\[a-z]+|\$",q)) for q in qs]
    panels={"projected":list(range(n)),"numeric":[i for i in range(n) if labels[i] is not None],
            "numeric_tex":[i for i in range(n) if tex[i] and labels[i] is not None],
            "non_numeric":[i for i in range(n) if labels[i] is None]}
    need(len(panels["numeric_tex"])==918)
    for s in sets["seen"].values():s.extend([None]*(2000-n))
    labels.extend([None]*(2000-n))
    panels["all"]=list(range(2000))
    seen={k:stats(sets["seen"],labels,idx) for k,idx in panels.items()}
    return dict(sealed=digest,columns=["correct","wrong","empty","net","unscoreable_or_invalid_issued"],
                synthetic_gate=synthetic_gate,synthetic=synth,seen=seen,seen_is_new_test=False)

if __name__=="__main__":
    _,w,out,digest=sys.argv
    sys.stdout.buffer.write(display(grade(Path(w).resolve(),Path(out).resolve(),digest)))
