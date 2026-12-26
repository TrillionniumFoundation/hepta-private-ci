"""Causal retention, plus a model-based viability kernel for a fixed two-step law."""
import argparse
from functools import lru_cache
from math import log, fsum, exp
from pathlib import Path
import io
import json
import zipfile

from analyze import EVAL,TRAIN,COST,pooled
from saved import check,counts,decode,fraction,position
from prepare import sha,bound,write,dump


@lru_cache(maxsize=32768)
def closest(old,allowed):
    # The continuous optimum rescales allowed counts upwards. In the discrete case
    # the next increment at n costs >1 and the increment ending at n costs <1.
    new = [int(ok)*k for ok,k in zip(allowed,old)]
    if not sum(new):
        return (0,)*5
    def marginal(i):
        v = new[i]
        return (v+1)*log((v+1)/old[i])-v*log(v/old[i])
    legal = [i for i,k in enumerate(new) if k]
    while sum(new)<16:
        new[min(legal,key=marginal)] += 1
    return tuple(new)


def decide(ok,old):
    live = list(ok)
    policy = [None]*9
    for i in reversed(range(9)):
        allowed = tuple(live[i*8+1+2*k] and live[i*8+2+2*k] for k in range(4))+(ok[i],)
        policy[i] = closest(old[i],allowed)
        live[i] = any(allowed)
    return policy,live


def mass(p):
    z = [0]*73
    z[0] = p[0][4]*64
    for i in range(1,9):
        first = p[0][(i-1)//2]
        z[i] = 2*first*p[i][4]
        for m in range(8):
            z[8*i+1+m] = first*p[i][m//2]
    check(sum(z)==1024,"complete count law")
    return z


def graph(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        gen = z.read("GENERATION.json")
        t = json.loads(gen)
        valid,present = [],[]
        for p in t["payloads"]:
            m = p["mode_index"]
            x = decode(m,bound(z.read(p["original_file"]),p["sha256"]))
            valid.append(x is not None)
            present.append(bool(x) if m==0 else False)
        nodes = t["policy_nodes"]
        old = [tuple(counts(n)) for n in nodes]
        caches,paid = [None]*73,[0]*73
        for leaf in t["leaves"]:
            i = position(leaf["private_path"])
            check(caches[i] is None,"unique path")
            caches[i] = leaf["state"]["payload_cache"]
            paid[i] = leaf["count"]
        check(len(caches)==73 and mass(old)==paid,"input law")
    retained,ok = [],[]
    for i,c in enumerate(caches):
        valid_all = all(valid[x] for x in c)
        ok.append(valid_all and present[c[0]])
        retained.append(i if present[c[0]] else retained[(i-1)//8] if i else None)
    causal = [k is not None and all(valid[x] for x in c[1:]) for k,c in zip(retained,caches)]
    policy,live = decide(ok,old)
    public = {}
    for i,n in enumerate(nodes):
        key = n["state"]["public_key_sha256"]
        check(public.setdefault(key,policy[i])==policy[i],"observable decision")
    safe = mass(policy) if live[0] else None
    check(safe is None or all(k==0 or usable for k,usable in zip(safe,ok)),"viability")
    return dict(generation=sha(gen),original=paid,legal=safe,prior=retained,
                valid=ok,causal=causal,unreachable=live[:9].count(False),
                changed_nodes=sum(a!=b for a,b in zip(old,policy)),
                changed_law=(paid!=safe),order=[position(v["private_path"]) for v in t["leaves"]])


def record(g,score,method):
    check(score["generation_sha256"]==g["generation"],"score binding")
    weights = g["legal"] if method=="legal" else g["original"]
    if weights is None:
        return None
    qs = [None]*73
    for k,r in zip(g["order"],score["leaves"],strict=True):
        qs[k] = list(map(fraction,r["modal_quality"]))
    gross = []
    for i,q in enumerate(qs):
        if method=="retain" and g["prior"][i] is not None:
            q = [qs[g["prior"][i]][0],*q[1:]]
        gross.append(float(sum(q)/8+min(q)/2))
    ok = g["causal"] if method=="retain" else g["valid"]
    return dict(ce=-log(fsum(p*exp(c-v) for p,c,v in zip(weights,COST,gross))/1024),
                quality=fsum(p*v for p,v in zip(weights,gross))/1024,
                fee=fsum(p*c for p,c in zip(weights,COST))/1024,
                failed=sum(p for p,v in zip(weights,ok) if not v))


def calculate(train,ev,offline,seal):
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),
                                        json.loads((offline/"index.json").read_bytes())["archive"]["sha256"])))
    registry = {d:json.loads((d/"generated.json").read_bytes()) for d in (train,ev)}
    def get(m,i,ending):
        if m==15:
            return full.read(f"11_{i:02d}."+ending)
        d = train if i in TRAIN else ev
        base = f"{m:02d}_{i:02d}"
        b = (d/(base+"."+ending)).read_bytes()
        return bound(b,registry[d][base]) if ending=="zip" else b
    decisions = {(m,i):graph(get(m,i,"zip")) for m in range(1,16) for i in range(16)}
    write(seal,dump({f"{m}_{i}":v for (m,i),v in decisions.items()}))
    out = {}
    for label,cases in [("train",TRAIN),("evaluation",EVAL)]:
        batch = {k:g for k,g in decisions.items() if k[1] in cases}
        scores = {(m,i):json.loads(get(m,i,"json")) for m,i in batch}
        result = dict(trees=len(batch),live_nodes=len(batch)*9,
                      without_solution=sum(g["unreachable"] for g in batch.values()),
                      changed_nodes=sum(g["changed_nodes"] for g in batch.values()),
                      changed_law=sum(g["changed_law"] for g in batch.values()))
        for method in ("original","retain","legal"):
            rows = [record(g,scores[k],method) for k,g in batch.items()]
            good = [r for r in rows if r is not None]
            failed = sum(r["failed"] if r else 1024 for r in rows)
            result[method] = dict(failure_numerator=failed,denominator=1024*len(rows),
                                  completion=1-failed/(len(rows)*1024),refused=len(rows)-len(good),
                                  affected_trees=sum(r is None or bool(r["failed"]) for r in rows),
                                  pooled_nonrefused=pooled(good) if good else None,
                                  **{k:fsum(r[k] for r in good)/len(good) if good else None
                                     for k in ("fee","quality")})
        check(result["retain"]["fee"]==result["original"]["fee"],"action cost consistency")
        out[label] = result
    return out


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for key in ("train","evaluation","offline","seal","result"):
        p.add_argument(key,type=Path)
    a = p.parse_args()
    ans = calculate(a.train,a.evaluation,a.offline,a.seal)
    with a.result.open("x") as f:
        print(json.dumps(ans,indent=2,allow_nan=False,sort_keys=True),file=f)
