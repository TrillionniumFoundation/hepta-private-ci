"""Resume whole missing panels from the unchanged registered correlated protocol."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

parser = argparse.ArgumentParser()
parser.add_argument("--work", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
source = args.work / "source"
correlated = source / "tools/hcsn/correlated_credit_20261225"
original = correlated / "results"
manifest = json.loads((args.work/"SOURCE_MANIFEST.json").read_text())
for relative, identity in manifest.items():
    actual = hashlib.sha256((source/relative).read_bytes()).hexdigest()
    if actual != identity["sha256"]:
        raise RuntimeError("frozen source hash mismatch: "+relative)
first_execution = json.loads((args.work/"EXECUTION.json").read_text())
fit_stage = [r for r in first_execution["commands"] if r["name"] == "correlated_fit"]
if len(fit_stage) != 1 or not fit_stage[0].get("timed_out"):
    raise RuntimeError("resume requires a recorded original fit timeout")
for name in ("correlated_check", "torch_check"):
    if not any(r["name"] == name and r.get("exit_code") == 0 for r in first_execution["commands"]):
        raise RuntimeError("gradient prerequisites missing")
args.out.mkdir(parents=True, exist_ok=False)
sys.path.insert(0, str(correlated))
fit = importlib.import_module("fit")
import torch
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
plan = json.loads((original/"plan.json").read_text())
for key, value in fit.PLAN.items():
    if plan[key] != value:
        raise RuntimeError("registered plan mismatch: "+key)
shutil.copyfile(original/"plan.json", args.out/"plan.json")
expected = [(s,r,n) for s in fit.PLAN["seeds"] for r in fit.PLAN["rho"]
            for n in fit.PLAN["training_samples"]]
receipt = dict(scope="resume whole missing panels only; all scientific source and plan bytes unchanged",
    original_execution_sha256=hashlib.sha256((args.work/"EXECUTION.json").read_bytes()).hexdigest(),
    runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    copied=[], resumed=[], complete=False,
    threads={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS")})
started=time.perf_counter()
try:
    for seed,rho,n in expected:
        filename="seed_%s_rho_%s_n_%s.json"%(seed,rho,n)
        previous=original/filename
        if previous.exists():
            value=json.loads(previous.read_text())
            if (value["seed"],value["rho"],value["n"]) != (seed,rho,n):
                raise RuntimeError("completed panel identity mismatch")
            if sorted(r["method"] for r in value["results"]) != sorted(fit.PLAN["methods"]):
                raise RuntimeError("completed panel method mismatch")
            shutil.copyfile(previous,args.out/filename)
            receipt["copied"].append(dict(file=filename,sha256=hashlib.sha256(previous.read_bytes()).hexdigest()))
    for seed,rho,n in expected:
        filename="seed_%s_rho_%s_n_%s.json"%(seed,rho,n)
        if (args.out/filename).exists():
            continue
        begin=time.perf_counter()
        result=fit.run(seed,rho,n,fit.PLAN["iterations"])
        content=json.dumps(result,indent=2,allow_nan=False)+"\n"
        (args.out/filename).write_text(content)
        record=dict(file=filename,seconds=time.perf_counter()-begin,sha256=hashlib.sha256(content.encode()).hexdigest())
        receipt["resumed"].append(record)
        print(json.dumps(record),flush=True)
    receipt["complete"]=len(receipt["copied"])+len(receipt["resumed"])==len(expected)
except BaseException as error:
    receipt["error"]=dict(type=type(error).__name__,message=str(error))
    raise
finally:
    receipt["elapsed_seconds"]=time.perf_counter()-started
    (args.out/"CONTINUATION.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
