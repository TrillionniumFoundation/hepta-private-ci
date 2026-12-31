"""Offline diagnostic after MODEL + PREDICTIONS locks. Output aggregate counts only."""
import json
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import sys

D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D)]
from apply import ARMS
from apply import read,lock,encode,PREVIOUS,Q,PHYSICAL
from quantity_symbolic import Solver,image

PREDICTIONS="717283106480e0a89edafe53dafd10fd1a7ed6110ccdd08471c0421edf8d336a"
LABELS="7429a6b8556b96dcdd89dc600ff57b8f121fc90d422a84a3092fa342ea8e765b"


def checked(path,digest,n):
    raw=read(path,digest)
    items=json.loads(raw)
    assert type(items) is list and len(items)==n and raw==encode(items)
    assert all(v is None or (type(v) is str and str(F(v))==v) for v in items)
    return items


def report(rows,values,target):
    n=len(rows)
    total=sum(values[i] is not None for i in rows)
    ok=sum(values[i]==target[i] for i in rows)
    same=sum(F(values[i])==F(target[i]) for i in rows if values[i] is not None)
    assert same==ok
    net=5*ok-4*total
    return dict(n=n,right=ok,wrong=total-ok,abstain=n-total,issued=total,net=net)


def main(work,folder):
    data=json.loads(read(D/"PREDICTIONS.json",PREDICTIONS))
    assert data["model"]==lock() and data["payload"]==PHYSICAL
    assert set(data["arms"])==set(ARMS)
    n=data["recorded"]
    r=work/"quantity_next"
    questions=json.loads(read(r/"heldout.json",Q))
    original=checked(r/"first/entity_protected.json",PREVIOUS,n)
    answers={a:checked(folder/(a+".json"),data["arms"][a]["sha256"],n) for a in ARMS}
    for arm,items in answers.items():
        assert sum(x is not None for x in items)==data["arms"][arm]["issued"]
    assert answers["symbolic"]==answers["direct"]
    for b,s,y in zip(original,answers["symbolic"],answers["protect_prior"],strict=True):
        assert y==(b if b is not None else s)
    # Reconstruct the mechanisms before any access to the evaluator's labels.
    groups={}
    touched={"host":[],"field":[]}
    for i,q in enumerate(questions):
        cell=Solver(image())
        value,family,status=cell.trace(q)
        assert value==answers["symbolic"][i]
        if value is not None:
            groups.setdefault(family,[]).append(i)
            touched["field" if cell.bank.access else "host"].append(i)
    labels=json.loads(read(r/"private/labels.json",LABELS))
    targets=[x["target"] for x in labels]
    assert n==len(targets) and all(str(F(t))==t for t in targets)
    bylang={k:[i for i,r in enumerate(labels) if r["lang"]==k] for k in ("en","zh")}
    assert [len(v) for v in bylang.values()]==[148,124]
    primary=answers["protect_prior"]
    plain=answers["symbolic"]
    base={**answers,"old":original}
    scores={a:{k:report(ids,vs,targets) for k,ids in bylang.items()} for a,vs in base.items()}
    passes={lang:(v["n"]>=30 and 20*v["issued"]>=3*v["n"] and v["net"]>0)
            for lang,v in scores["protect_prior"].items()}
    return dict(predictions=PREDICTIONS,development=True,scores=scores,
                passed_in_replay=passes,primary="protect_prior",
                changed_nonempty=sum(b is not None and b!=y for b,y in zip(original,primary,strict=True)),
                additions_by_family={k:report(vs,plain,targets) for k,vs in groups.items()},
                activity={k:report(vs,plain,targets) for k,vs in touched.items()},
                by_source={k:report([i for i,r in enumerate(labels) if r["kind"]==k],primary,targets)
                           for k in ("exercise","blank","mc_numeric")})


if __name__=="__main__":
    if not __debug__:raise RuntimeError()
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
