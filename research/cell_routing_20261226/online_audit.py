"""Summarize paired online trials and check source withdrawal and one-tick sensitivity."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from ticket_env import runtime,need,body
from ticket_fit import SEEDS
from ticket_online import (HERE,METRICS,WIDTHS,STREAMS,apply_batch,descriptor,restore,setup,inspect,name)
from online_run import TEST,locked
from ticket_proof import local


def read(stem):
    return json.loads((HERE/(stem+".json")).read_bytes())


def totals(rows,lock,tests):
    def column(j):
        return sum(r[0][j] for r in rows)
    ids = [r[5] for r in rows]
    out = dict(zip(METRICS,[column(j) for j in range(len(METRICS))],strict=True))
    out["distinct"] = len(set(ids))
    out["strict"] = sum(lock["models"][k]["proof"]["strict"] for k in ids)
    out["affected"] = sorted({lock["models"][k]["affected"] for k in ids})
    out["panels"] = {p:[sum(t["summary"][k][0][j] for k in ids) for j in range(len(t["fields"]))]
                     for p,t in tests.items()}
    return out


def contradiction(a,b):
    # a strictly above b imposes a displacement of at least b-a+1.
    # Requiring b strictly above the same a imposes at most b-a-1.
    return int(b)-int(a)+1,int(b)-int(a)-1


def replay(api):
    readers,lock = locked(api)
    _,mapper,bench = setup(api)
    tests = {p:read("online_"+p) for p in TEST}
    need(tests["long"]["ids"]==tests["retry"]["ids"],"not paired")
    need(len({q["ids"] for q in tests.values()})==3,"range")
    for p,t in tests.items():
        need(set(t["summary"])==set(readers),"policy census")
        for k,(v,bits,h) in t["summary"].items():
            need(v[0]==256 and v[1]==int(bits,16).bit_count(),"counts")
            need(not v[-1] and len(h)==64,"scope")
    runs = {s:read("online_sessions_"+str(s)) for s in (*SEEDS,0)}
    joint = {}
    for seed in SEEDS:
        g = runs[seed]
        for width in WIDTHS:
            active = g[f"active_{width}"]
            for r in ("last","all"):
                for a,b in zip(active,g[f"{r}_{width}"],strict=True):
                    need(a[5]==b[5],"same final state")
            for i,t in enumerate(active):
                need(t[0][METRICS.index("success")]+t[0][METRICS.index("queries")]==64,
                     "this stream invariant")
        for k,v in g.items():
            joint.setdefault(k,[]).extend(v)
    results = {key:totals(rows,lock,tests) for key,rows in joint.items()}
    results["direct"] = totals(runs[0]["none_1"],lock,tests)
    ledger = read("online_sources")
    counts = {}
    checked = {}
    for seed in SEEDS:
        for width in WIDTHS:
            c = Counter()
            for i in range(STREAMS):
                rows = [dict(x) for x in ledger[f"{seed}_{width}_{i}"]]
                state = apply_batch({},rows)
                code = runs[seed][f"active_{width}"][i][5]
                need(name(descriptor(seed,False,state))==code,"join")
                need(len(state)==2 and lock["models"][code]["proof"]["strict"],"two witnesses")
                for j,r in enumerate(rows):
                    if not r:
                        continue
                    c["proposers"] += 1
                    other = apply_batch({},rows[:j]+rows[j+1:])
                    c["changes"] += int(other!=state)
                    need(apply_batch(other,[r])==state,"restore")
                for k,v in state.items():
                    subset = [r for r in rows if k not in r]
                    removed = apply_batch({},subset)
                    need(removed=={j:z for j,z in state.items() if k!=j},"remove all support")
                    c["groups"] += 1
                    if code not in checked:
                        checked[code] = {}
                    if k in checked[code]:
                        continue
                    altered = dict(state)
                    altered[k] -= 1
                    read_one = restore(descriptor(seed,False,altered),bench,mapper)
                    test = inspect(read_one)
                    need(not test["strict"] and test["worst"][1][-1]==0,"one tick")
                    worst = test["worst"][1]
                    _,g,old,eq,retry,target,_ = worst
                    x = local(g,old,bool(eq),failure=bool(retry))
                    need(int(read_one(x).argmax())==0 and int(readers[code](x).argmax())==target,
                         "tie stops")
                    a = bench[seed](x)
                    lower,upper = contradiction(a[target],a[0])
                    need(lower==v and upper==v-2,"opposite expert")
                    checked[code][k] = [v,upper,g]
            counts[f"{seed}_{width}"] = dict(c)
    e = [v for k,v in lock["models"].items() if v["proof"]["strict"]]
    mismatch = [k for k,v in lock["models"].items()
                if not v["proof"]["strict"] and all(t["summary"][k][0][1]==256 for t in tests.values())]
    return dict(fields=tests["long"]["fields"],policies=len(readers),strict=len(e),
                empirical_without_certificate=mismatch,summary=results,withdrawal=counts,
                incompatible_bounds=checked)


if __name__=="__main__":
    print(body(replay(runtime(sys.argv[1]))).decode())
