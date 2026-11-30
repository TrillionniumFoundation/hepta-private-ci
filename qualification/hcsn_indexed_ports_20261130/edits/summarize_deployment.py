"""Summarize complete per-run deployment and capacity results."""
import gzip
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

NAMES=("optdigits","mnist","usps")
def median(values):
    return float(np.median(values))
def summarize_e2e(name):
    arr=json.loads(Path("e2e_"+name+".json").read_text())
    if len(arr)!=96:
        return {"completed":len(arr)}
    groups={}
    s={}
    for method in ("q_boundary","q_arithmetic","bp_soft","bp_hard"):
        g=sorted([r for r in arr if r["method"]==method],key=lambda r:(r["seed"],r["reverse"]))
        assert len(g)==24
        s[method]=g
        groups[method]={"old":float(np.mean([r["scores"]["old"] for r in g])),
                        "new":float(np.mean([r["scores"]["new"] for r in g])),
                        "median_fresh_process_ms":median([r["fresh_process_ms"] for r in g]),
                        "median_child_ms":median([r["inclusive_child_ms"] for r in g]),
                        "median_bytes":median([r["serialized_bytes"] for r in g]),
                        "median_stage_ms":{k:median([r["stages"][k] for r in g]) for k in g[0]["stages"]}}
    comp={}
    q=s["q_boundary"]
    for method,g in s.items():
        if method=="q_boundary":continue
        rat=np.array([r["fresh_process_ms"]/c["fresh_process_ms"] for r,c in zip(g,q)])
        qok=np.array([all(c["scores"][t]>=r["scores"][t]-.01 for t in ("new","old")) for c,r in zip(q,g)])
        comp[method]={"median_paired_process_ratio_comparator_over_q":median(rat),
                      "paired_process_ratio_min_max":[float(rat.min()),float(rat.max())],
                      "within_1pp":int(qok.sum()),"q_faster":int((rat>1).sum()),
                      "within_1pp_and_q_faster":int((qok&(rat>1)).sum())}
    return {"n_runs":len(arr),"metrics":groups,"comparisons":comp}

def summarize_capacity(name,reference):
    arr=json.loads(Path("capacity_"+name+".json").read_text())
    if len(arr)!=24:return {"completed":len(arr)}
    s={}
    for method in arr[0]["methods"]:
        rows=[r["methods"][method] for r in arr]
        q=[v["methods"]["half"] for v in reference[name]["trials"]]
        s[method]={k:float(np.mean([r[k] for r in rows])) for k in ("new","old")}
        s[method]["median_fit_ms"]=median([r["fit_ms"] for r in rows])
        s[method]["q_within_1pp_both"]=sum(all(a[k]>=b[k]-.01 for k in ("new","old")) for a,b in zip(q,rows))
        if "actual_iters" in rows[0]:
            s[method]["converged_count"]=sum(r["converged"] for r in rows)
    return s

kind=sys.argv[1]
names=[n for n in NAMES if Path(kind+"_"+n+".json").exists()]
if kind=="e2e":
    res={n:summarize_e2e(n) for n in names}
else:
    ref=json.loads(Path("quadratic_results.json").read_text())
    res={n:summarize_capacity(n,ref) for n in names}
Path(kind+"_summary.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")
if len(names)==3 and all("completed" not in v for v in res.values()):
    raw=json.dumps({n:json.loads(Path(kind+"_"+n+".json").read_text()) for n in names},
                   separators=(",",":"),allow_nan=False).encode()
    archive=Path(kind+"_trials.json.gz")
    archive.write_bytes(gzip.compress(raw,mtime=0))
    print("archive",archive.stat().st_size,hashlib.sha256(archive.read_bytes()).hexdigest())
for n,v in res.items():
    if "completed" in v:
        print(n,v);continue
    if kind=="e2e":
        print(n,json.dumps(v["comparisons"]))
        for m,t in v["metrics"].items():
            s=t["median_stage_ms"]
            print(m,round(t["new"],4),round(t["old"],4),"total",round(t["median_fresh_process_ms"],2),
                  "decode",round(s["archive_hash_decode_pixels_ms"],2),"fit",round(s["fit_ms"],2),
                  "compile",round(s["compile_deployment_arrays_ms"],2),
                  "inference",round(s["reloaded_full_test_inference_ms"],2),
                  "fsync",round(s["write_fsync_ms"],2),"bytes",t["median_bytes"])
    else:
        print(n,json.dumps(v))
