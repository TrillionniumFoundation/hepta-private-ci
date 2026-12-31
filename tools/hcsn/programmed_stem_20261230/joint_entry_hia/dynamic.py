"""One native injected step, then 34 unchanged matrix steps for every dynamic row."""
from pathlib import Path
from fractions import Fraction as F
import base64
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from entry_runtime import E,WORK,save
from entry_common import (inputs,matrix,M,N,T,Q,K,CAP,DRIFTS,Bridge,ROW,enter,path,backward,
                         check,sha,pinned,carry_bound,save_records,PROTOCOL,MANIFEST,FIELDS)
from entry_native import build

SOURCE = WORK/"entry31"
LOCKS = {
    "POINTS.json":"81472c3ed7488cbedc44b72bc7059da4278d9ad62ddde9f5b34fab8b21d7f305",
    "ROWS.json":"4baf81df7b3e2ca9b191bd7a1919f9e0af7871a9da906e684bdf196f4eccf0dd",
    "RESULTS.json":"5d98884791f89bf489fcbebdeaf0d284a1799f72ff3ac5ad2bb8afdf2037b49f",
    "START.json":"c0b2797690b0ab31dcaf2846afc46645ea888dc06e7627a32499c7df35995dce"
}
DEVELOPMENT = (300,1900,7100,14300,31700,52100,76500,111700,175300,245700,373300,399300)
FRESH = (1,7,43,201,852,1317,2468,3789,4213,6287,10991,19973,42979,80911,
         130087,206641,294649,361777,397901,399999)
SPLITS = {"old":DEVELOPMENT,"new":FRESH}
GRID = sorted([F(i,24) for i in range(1,96,2)]+[F(".25"),F(".45"),F(".85"),F("1.25")])
ATOMS = [GRID.index(F(z)) for z in (".25",".45",".85","1.25")]


def get_data():
    for name,fingerprint in LOCKS.items():
        pinned(SOURCE/name,fingerprint)
    section = json.loads((SOURCE/"START.json").read_bytes())
    pinned(E/"joint_entry/entry.py",section["source"])
    for name,fingerprint in section["pins"].items():
        pinned(WORK/"spacehold31"/name,fingerprint)
    evidence = json.loads((SOURCE/"POINTS.json").read_bytes())
    parent = json.loads((SOURCE/"RESULTS.json").read_bytes())
    entries = json.loads((SOURCE/"ROWS.json").read_bytes())
    _,_,held = inputs()
    legacy = {(u,d*100,t):values for t,d,*values,u in held["quadratic"][1]}
    check(len(legacy)==360)
    rows = {}
    for u,d,t,a,b,c,z,interp,chain in evidence:
        key = (u,d,t)
        check(key not in rows and 0<=a<=b and 0<=c<=z and interp+chain-z in (0,1))
        if d in DEVELOPMENT:
            check(legacy[key]==[c,z,interp,chain],"previous interpolation trace")
        rows[key] = (a,b,c,z,interp,chain)
    check(len(rows)==960 and len(entries)==160)
    return rows,entries,parent


def load_one(entries,i,d):
    filename = f"e{i}_{d}.row"
    raw = (SOURCE/filename).read_bytes()
    check(len(raw)==480 and sha(raw)==entries[filename]["sha"])
    check(base64.b64decode(entries[filename]["data"],validate=True)==raw)
    x = ROW.unpack(raw)
    check(sum(x[:M])==Q and x[59]==x[52]+x[53] and not any(x[54:58]))
    check(all(x[j]==0 for j in ATOMS))
    return raw


def summarize(rows,parent):
    def upper_info(i):
        return dict(passed=sum(z[i+1]<=CAP for z in rows),sum_abs=sum(z[i] for z in rows),
            max_abs=max(z[i] for z in rows),max_bound=max(z[i+1] for z in rows))
    check(upper_info(3)==parent["entry"] and upper_info(5)==parent["linear"])
    check(parent["n"]==len(rows) and parent["worse"]==sum(z[3]>z[5] for z in rows))
    facts = dict(sum_abs_lo=sum(z[12] for z in rows),sum_abs_hi=sum(z[13] for z in rows),
                 max_abs_lo=max(z[12] for z in rows),max_abs_hi=max(z[13] for z in rows),
                 max_bound=max(z[14] for z in rows),passed=sum(z[14]<=CAP for z in rows),
                 numerical=max(z[10] for z in rows),numerical_bound=max(z[11] for z in rows))
    ref = parent["linear"]
    better = sum(z[13]<z[5] for z in rows)
    worse = sum(z[12]>z[5] for z in rows)
    strict = [facts["sum_abs_hi"]<ref["sum_abs"],facts["max_abs_hi"]<ref["max_abs"],
              facts["max_bound"]<ref["max_bound"]]
    return dict(count=len(rows),before=parent,transferred=facts,better=better,worse=worse,
                inconclusive=len(rows)-better-worse,strict=strict,
                fits_and_improves=facts["passed"]==len(rows) and all(strict))


def replay(fn,direct):
    fields,_,_ = inputs()
    rows,entries,parent = get_data()
    evaluated = {k:[] for k in SPLITS}
    case_info = []
    for i,u in enumerate(DRIFTS):
        b,p,r = matrix(fields,"quadratic",i)
        bridge = Bridge(fn,b,M,1)
        table = backward(p,r)
        for group,values in SPLITS.items():
            for d in values:
                raw = load_one(entries,i,d)
                start = enter(direct,b,raw)
                points,trace,words = path(bridge,p,r,table,initial=start)
                check(points[0]==(1,ROW.unpack(raw)[-1]*Q,0,0))
                check(words==34*(4*M+5))
                for t,cumulative,delta,upper in points:
                    a,cert,c,base,init,carry = rows[u,d,t]
                    evaluated[group].append([u,d,t,a,cert,c,base,init,carry,cumulative,
                                              delta,upper,*carry_bound(a,cert,delta,upper)])
                case_info.append([u,d,sha(raw),trace])
        print(i,"complete",flush=True)
    summaries = {k:summarize(data,parent[k]) for k,data in evaluated.items()}
    return evaluated,summaries,case_info


if __name__=="__main__":
    with build() as (fn,direct,receipt):
        rows,summary,cases = replay(fn,direct)
    code = save_records("ENTRY_POINTS.z.b64",rows)
    out = dict(protocol=PROTOCOL,scale=K,hold_manifest=MANIFEST,hold_fields=FIELDS,
               source=LOCKS,build=receipt,points=code,summary=summary,cases=cases)
    save("ENTRY.json",out)
    print(json.dumps(summary,sort_keys=True))
