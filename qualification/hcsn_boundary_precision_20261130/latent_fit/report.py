"""Aggregate paired seed outcomes and independently re-evaluate serialized models."""
import json
import sys
from pathlib import Path
import numpy as np
from transfer import data_for
from train import BIT_NP

ROOT=Path(__file__).resolve().parent
def independent(p,q,windows):
    acc=0.
    for t in range(0,len(windows),8192):
        block=windows[t:t+8192];x=block[:,:6];y=block[:,6]
        # Independent left-to-right tree sum, unlike logarithmic design construction in train.py.
        prob=np.ones((len(block),1))
        for j in range(6):
            s=p[x[:,j,None]]
            prob=np.stack((prob*(1-s),prob*s),axis=-1).reshape(len(block),-1)
        acc-=np.log2((prob*q.T[y]).sum(1)).sum()
    return acc/len(windows)

def run():
    all_data={}
    error=0.
    for name,dataset in zip(("shakespeare","ptb"),map(Path,sys.argv[1:])):
        _,_,test=data_for(dataset);groups={}
        for method in ("em","online","adam"):
            rows=[]
            for seed in (17,41,73):
                stem=ROOT/"transfer_runs"/name/f"{method}-{seed}"
                d=json.loads(stem.with_suffix(".json").read_text())
                with np.load(stem.with_suffix(".npz"),allow_pickle=False) as z:
                    loss=independent(z["p"],z["q"],test)
                error=max(error, float(abs(loss-d["test_bits"])))
                rows.append(d)
            groups[method]=dict(test_mean=float(np.mean([r["test_bits"] for r in rows])),
                test_by_seed=[r["test_bits"] for r in rows],
                gate_02_median=float(np.median([r["gates"]["0.2"]["elapsed_from_preimports"] for r in rows])),
                gate_02_epochs=[r["gates"]["0.2"]["epoch"] for r in rows],
                gate_02_fit_med=float(np.median([r["gates"]["0.2"]["fit_seconds"] for r in rows])),
                final_fitting_median=float(np.median([r["gates"]["final"]["fit_seconds"] for r in rows])),
                final_cold_export_median=float(np.median([r["gates"]["final"]["elapsed_from_preimports"] for r in rows])),
                max_native_abs=max(max(y["native_max_error"] for y in r["gates"].values()) for r in rows))
        all_data[name]=groups
    if error>1e-10:raise ValueError(error)
    (ROOT/"summary.json").write_text(json.dumps(dict(corpora=all_data,
        max_independent_test_difference_bits=error),indent=2)+"\n")
if __name__=="__main__":
    run()
