"""Audit transfer and cross-runtime replay using only the standard library."""
from hashlib import sha256
from pathlib import Path
import json
from statistics import mean

ROOT = Path(__file__).resolve().parent
GROUPS = {"synthetic":("same","shift","new"), "languages":("1","2","3")}
NAMES = ("zero","average","linear","initial","sgd","edit","after","equal")


def need(x):
    if not x:
        raise ValueError("unmatched joint transfer evidence")


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


def diff(a,b,key=""):
    if isinstance(a,dict):
        need(a.keys()==b.keys())
        for name in a:
            yield from diff(a[name],b[name],key+"/"+name)
    elif isinstance(a,list):
        for i,(l,r) in enumerate(zip(a,b,strict=True)):
            yield from diff(l,r,key+"/"+str(i))
    elif a!=b:
        if not key.startswith("/runtime/") and not key.endswith("/elapsed_seconds"):
            need(key.startswith("/gradient/finite_difference/"))
            yield abs(a-b)


def check(original):
    path = ROOT/"joint_transfer.json"
    baseline = ROOT/"joint_clock_replay.json"
    need(pin(path)=="ebd7697c3ce6c7659ce95998f7f9b97ee0f5b5594025051448e683128126578e")
    need(pin(baseline)=="a915be297e91ca330ca467febc04be8f416e2e5980703053200c326c1c7940da")
    d = json.loads(path.read_bytes())
    a,b = [json.loads(x.read_bytes()) for x in (original,baseline)]
    need(pin(original)==d["pin"] and d["source"]==pin(ROOT/"joint_transfer.py"))
    need(a["passed"] is True and b["passed"] is True)
    errors = list(diff(a,b))
    need(max(errors,default=0.)<1e-14)
    print("numerical differences",len(errors),max(errors,default=0.))
    for r,c in zip(d["synthetic"],b["finite_input_training"]["runs"],strict=True):
        need(r["history"]==[m["root_cost"] for m in c["history"]])
    for family,tasks in GROUPS.items():
        trials = d[family]
        need([x["seed"] for x in trials]==([281606,281607] if family=="synthetic"
                                           else [2801,2802,2803]))
        out = []
        for task in tasks:
            rows = [r["groups"][task] for r in trials]
            out.extend(rows)
            for row in rows:
                need(set(row)==set(NAMES))
                need(row["equal"]["spend_error"]<2e-14)
                for s in row.values():
                    need(abs(s["hidden"]-mean(s["masks"].values()))<1e-12)
                    need(s["worst"]==max(s["masks"].values()))
                    need(s["opposite_identity_error"]<1e-10)
                    need(abs(s["hidden"]+s["inverted"]-2*(s["energy"]+row["zero"]["hidden"]))<1e-10)
            print(family,task,*["%.6f"%mean(r[n]["hidden"] for r in rows) for n in NAMES])
        for l,r in (("sgd","initial"),("sgd","zero"),("sgd","equal"),("edit","sgd"),
                    ("edit","zero"),("edit","linear"),("after","zero"),("after","edit")):
            print(l,r,sum(int(v[l]["hidden"]<v[r]["hidden"]) for v in out),len(out))
        print("maximum allocation effect",max(abs(r["sgd"]["hidden"]-r["equal"]["hidden"])
                                              for r in out))


if __name__=="__main__":
    import sys
    check(Path(sys.argv[1]))
