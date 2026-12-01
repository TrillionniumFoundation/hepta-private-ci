"""Replay every serialized GPU fit with the original un-interpolated native formulas."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"deep-native-direct"))
from native_graph import graph
from study import metrics,object_,BOUNDS

def verify(raw_path):
    d=json.loads(Path(raw_path).read_bytes())
    public=np.load(HERE/"fixture.npz")
    assert d["fixture_sha256"]==hashlib.sha256((HERE/"fixture.npz").read_bytes()).hexdigest()
    reference=json.loads((HERE.parent/"deep-native-direct"/"results.json").read_bytes())
    items={}
    for key,v in d["rows"].items():
        seed,n=map(int,key.split("_"));source=reference["rows"][f"{seed}/{n}"]
        assert v["train_sha"]==source["train_count_sha256"] and v["held_sha"]==source["held_count_sha256"]
        lp0=public[key+"_lph"];s=public[key+"_test"];yh=public[key+"_held"]
        for name,f in v["methods"].items():
            x=np.asarray(f["theta"])
            assert np.all(x>=BOUNDS[:,0]-1e-8) and np.all(x<=BOUNDS[:,1]+1e-8)
            m=metrics(lp0,graph(x,s),yh,256)
            m["training_nll"]=object_(x,public["S"],public[key+"_y"],n)[0]
            m["seconds"]=f["fit_seconds"]
            m["gpu_metric_error"]=max(abs(m[a]-f[b]) for a,b in [("held_true_cross_entropy","held_ce"),("observed_held_nll","held_nll"),("probability_rmse","prob_rmse")])
            m["signed_held_CE_gap_vs_original_CPU_LBFGSB"]=m["held_true_cross_entropy"]-source["methods"]["likelihood_bp"]["held_true_cross_entropy"]
            assert m["gpu_metric_error"]<3e-8
            items.setdefault(key,{})[name]=m
    groups={}
    for n in (32,2048):
        rows=[r for k,r in items.items() if int(k.split("_")[1])==n]
        for name in d["methods"]:
            rec=[r[name] for r in rows]; full=[r["bp24"] for r in rows]
            dif=[r["held_true_cross_entropy"]-b["held_true_cross_entropy"] for r,b in zip(rec,full)]
            sec=[r["seconds"] for r in rec]
            groups.setdefault(str(n),{})[name]=dict(mean_CE=float(np.mean([r["held_true_cross_entropy"] for r in rec])),mean_NLL=float(np.mean([r["observed_held_nll"] for r in rec])),mean_RMSE=float(np.mean([r["probability_rmse"] for r in rec])),median_fit_ms=float(np.median(sec)*1000),mean_signed_CE_gap=float(np.mean(dif)),max_signed_CE_gap=float(max(dif)),at_most_1e_minus4=int(sum(t<=1e-4 for t in dif)),absolute_within_1e_minus4=int(sum(abs(t)<=1e-4 for t in dif)),median_paired_bp24_seconds_over_method=float(np.median([b["seconds"]/r["seconds"] for r,b in zip(rec,full)])))
    return dict(device=d["device"],source_artifact_sha256=hashlib.sha256(Path(raw_path).read_bytes()).hexdigest(),held_signed_gap_definition="method CE minus bp24 CE; negative favors method",maximum_gpu_to_native_metric_error=max(m["gpu_metric_error"] for r in items.values() for m in r.values()),groups=groups,rows=items)

if __name__=="__main__":
    out=verify(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print(json.dumps(out["groups"],indent=2))
