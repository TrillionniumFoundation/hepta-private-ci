"""Run 54 independent processes and validate all same-quality clocks."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time


def main():
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("out",type=Path);args=p.parse_args()
    methods=("direct","analytic_lbfgs","autograd_lbfgs")
    groups=list(itertools.product(("libras","pebble"),(17,41,73),range(3)));random.Random(67193).shuffle(groups)
    rows=[]
    env={**os.environ,**{v:"1" for v in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
    with tempfile.TemporaryDirectory() as tmp:
        for ds,seed,rep in groups:
            series={}
            for method in methods[rep:]+methods[:rep]:
                path=Path(tmp)/(method+".json")
                start=time.perf_counter()
                subprocess.run([sys.executable,str(Path(__file__).with_name("clock_fit.py")),str(args.data),ds,str(seed),method,str(path)],
                               check=True,env=env)
                cold=time.perf_counter()-start
                values=json.loads(path.read_text())
                digest=hashlib.sha256(json.dumps([s["word_scores"] for s in values],separators=(",",":")).encode()).hexdigest()
                series[method]={"cold_seconds":cold,"stages":values,"word_scores_sha256":digest}
            baseline=series["direct"]["stages"]
            for m in methods:
                info=series[m]
                checks=[]
                for z,b in zip(info["stages"],baseline):
                    a,bv=z["word_scores"],b["word_scores"]
                    err=max(abs(x-y) for u,v in zip(a,bv) for x,y in zip(u,v))
                    pred=all(max(range(len(u)),key=u.__getitem__)==max(range(len(v)),key=v.__getitem__) for u,v in zip(a,bv))
                    dn=abs(z["held"]["nll"]-b["held"]["nll"]);dg=z["train"]["obj"]-b["train"]["obj"]
                    checks.append(dict(max_word_deviation=err,same_word_predictions=pred,nll_difference=dn,risk_gap=dg,
                                       passed=err<=1e-4 and pred and dn<=1e-5 and abs(dg)<=1e-6))
                info["checks"]=checks;info["same_quality"]=all(c["passed"] for c in checks)
            for m in methods:
                for z in series[m]["stages"]:del z["word_scores"]
            rows.append(dict(dataset=ds,seed=seed,repeat=rep,methods=series))
    args.out.write_text(json.dumps(rows,sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":main()
