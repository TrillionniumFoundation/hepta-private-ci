"""Recompute the paired inference and robust policy bounds from the 24 released inputs.

Run python3 -I -B reproduce.py. Requires NumPy. Never writes model, data or result files.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys


HERE=Path(__file__).resolve().parent
JOBS=(
    ("reprice_check",("5","6","7"),"portable_all"),
    ("exhaustive",(),"exhaustive"),
    ("mixing_bound",(),"mixing_bound"),
    ("check_mixing",(),"check_mixing"),
    ("conditional_tail",("--check",),"conditional_eval"),
    ("conditional_eval",(),"conditional_eval"),
    ("tail_cap",(),"tail_cap"),
    ("tail_integer",(),"tail_integer"),
)


def compare(x,y,name):
    if type(x)!=type(y):
        raise ValueError((name,"type"))
    if isinstance(x,dict):
        if x.keys()!=y.keys():
            raise ValueError((name,"keys"))
        return max((compare(x[k],y[k],name+"/"+k) for k in x),default=0.)
    if isinstance(x,list):
        if len(x)!=len(y):
            raise ValueError((name,"length"))
        return max((compare(a,b,name+"/"+str(j)) for j,(a,b) in enumerate(zip(x,y))),default=0.)
    if isinstance(x,float):
        if not (math.isfinite(x) and math.isfinite(y)) or abs(x-y)>2.e-13:
            raise ValueError((name,x,y))
        return abs(x-y)
    if x!=y:
        raise ValueError((name,x,y))
    return 0.


def run():
    manifest=json.loads((HERE/"portable_inputs_v1.json").read_bytes())
    files=manifest["files"]
    if len(files)!=24 or set(name+".py" for name,_,_ in JOBS)!={k for k in files if k.endswith(".py")}:
        raise ValueError("manifest")
    for name,rec in files.items():
        if Path(name).name!=name:
            raise ValueError("path")
        raw=(HERE/name).read_bytes()
        if len(raw)!=rec["size"] or hashlib.sha256(raw).hexdigest()!=rec["sha256"]:
            raise ValueError(("input",name))
    env={k:v for k,v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONNOUSERSITE="1")
    scores={}
    for name,args,target in JOBS:
        # Local imports are needed for the scripts that share the aggregate reader.
        cp=subprocess.run([sys.executable,"-B",str(HERE/(name+".py")),*args],
                          env=env,cwd=HERE,check=True,stdout=subprocess.PIPE,text=True)
        computed=([json.loads(row) for row in cp.stdout.splitlines()]
                  if name=="reprice_check" else json.loads(cp.stdout))
        expected=json.loads((HERE/(target+"_v1.json")).read_bytes())
        if name=="conditional_tail":
            expected=expected["certificate"]
        scores[name]=compare(computed,expected,name)
    return {"inputs":len(files),"jobs":len(scores),"max_abs":scores,"snapshot":manifest["snapshot"]}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
