"""A projected-feature ablation. All cases use exactly the same verified labels."""
import json
from pathlib import Path
import sys

import numpy as np

from ballot_learn import measure
from collect_stats import EPOCHS,body,digest,need
from open_decoder import BASE
from open_stream import select
from span_cert import certify,classify,compare,encoded,original
from span_inputs import banks,public,stamp
from three_audit import accepted,read
from three_learn import data,union


def cohorts(x,src):
    logs = accepted(read(src),json.loads((Path(src)/"three_ledger.json").read_bytes()))
    out = {}
    for epoch in EPOCHS:
        seq = list(union(logs,5 if epoch=="without_q" else 7))
        if epoch=="early":
            seq[64:] = [None]*64
        ids,_,y = data(x,seq)
        out[epoch] = ids,y
    need([len(q[0]) for q in out.values()]==[36,83,45],"unique acceptances")
    return out


def pack(rows):
    return "".join(format(sum(1<<"ABCD".index(c) for c in p),"x") for p in rows)


def audit(a,ids,y,held,box,baseline):
    # Ordinary floating predictions are not used to prove the decisions.
    z = a[ids]
    score = a[128:]@z.T@np.linalg.solve(z@z.T+4*np.eye(len(ids)),y)
    rounded = [select(s) for s in score]
    exact = ["".join(c for c,v in zip("ABCD",r,strict=True) if v>=0.5) for r in score]
    checks = {}
    for name,do_half,plan in (("rounded",False,rounded),("half",True,exact)):
        bits = classify(box,do_half)
        anchor = classify(baseline,do_half)
        unknown = bits==-1
        seen = np.asarray([[int(c in p) for c in "ABCD"] for p in plan])
        cert = ~unknown & (anchor!=-1)
        missed = np.flatnonzero((~unknown & (bits!=seen)).reshape(-1)).tolist()
        diff = ((bits!=anchor)&cert)
        checks[name] = dict(ambiguous=int(unknown.sum()),conflicts=missed,changed=int(diff.sum()),
                           matched=int((cert & ~diff).sum()),requests=int(diff.any(axis=1).sum()))
    l,h,unit = box
    width = int(np.max(h-l))
    bound = (width*10**24+unit-1)//unit
    tally = measure(rounded,held)
    half = measure(exact,held)
    out = dict(regular=tally,strict=half,cert=checks,diameter_1e24=bound,
               worst_delta_1e18=compare(baseline,box),plans=digest([rounded,exact]))
    return out,[pack(rounded),pack(exact)]


def run(src,dest):
    items,_,x,s,b,z = public()
    held = items[128:]
    ys = cohorts(x,src)
    base = original(x,128)
    truth = {k:certify(base,*q) for k,q in ys.items()}
    reports = {}
    plans = {}
    for name,t in banks(x,z):
        for precision in (0,8,16):
            v = t if not precision else np.rint(t*2**precision)/2**precision
            gram = encoded(v,128,precision)
            row = {}
            tag = name+"_"+str(precision)
            for k,(ids,y) in ys.items():
                box = certify(gram,ids,y)
                row[k],plans[tag+"_"+k] = audit(v,ids,y,held,box,truth[k])
            row["matrix"] = stamp(v)
            reports[tag] = row
            print(tag,[row[k]["regular"][1] for k in ys],row["full"]["worst_delta_1e18"],flush=True)
    for k,(ids,y) in ys.items():
        record,chosen = audit(x,ids,y,held,truth[k],truth[k])
        reports["kernel_"+k] = record
        plans["kernel_"+k] = chosen
    old = json.loads((Path(src)/"three_outputs.json").read_bytes())
    need(all(plans["wide_0_"+k][0]==old[j]["ridge"] for j,k in (("7","full"),("5","without_q"))),
         "prior wide decisions")
    prior = json.loads((Path(src)/"collect_plans.json").read_bytes())
    need(all(pack(prior["2_terms_"+k])==plans["random31_8_"+k][1] for k in EPOCHS),"prior Q8")
    report = dict(results=reports,plans=digest(plans))
    dest.mkdir(mode=0o700)
    for name,value in (("report",report),("rounded",{k:v[0] for k,v in plans.items()}),
                       ("half",{k:v[1] for k,v in plans.items()})):
        (dest/f"span_{name}.json").write_bytes(body(value)+b"\n")
    print(report["plans"])


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
