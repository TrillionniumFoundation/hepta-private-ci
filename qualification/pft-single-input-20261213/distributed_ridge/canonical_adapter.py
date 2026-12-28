"""Explicit canonical-alpha adapter after the preserved 1-ULP strict rejection."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import time

import worker

ROOT = Path(__file__).resolve().parent
CANONICAL_SHA = "0e66ebe7aec0e7c9f7ec9682d10de72f7a11204f8cec22e0627348cdb0b77195"
WORKER_SHA = "0edccb55eb42a44e8d26dfe3ce098bb268a67640a52bac8c9affdacbd2673568"
if worker.sha_file(ROOT/"canonical_problem.json") != CANONICAL_SHA:
    raise ValueError("Canonical descriptor hash mismatch")
if worker.sha_file(ROOT/"worker.py") != WORKER_SHA:
    raise ValueError("Original Gram worker source changed")
CANONICAL = json.loads((ROOT/"canonical_problem.json").read_text())
ALPHA = CANONICAL["alpha"]
if ALPHA.hex() != "0x1.86ceaccdf2c5cp+7" or CANONICAL["alpha_hex"] != ALPHA.hex():
    raise ValueError("Unexpected coordinator binary64 alpha identity")
LOCAL = {}

def normalize(meta):
    if set(meta) != set(CANONICAL):
        raise ValueError("Problem metadata keys differ")
    for key in CANONICAL:
        if key not in ("alpha","alpha_hex") and meta[key] != CANONICAL[key]:
            raise ValueError("Non-alpha problem/source binding mismatch: "+key)
    a = meta["alpha"]
    if not isinstance(a,float) or not math.isfinite(a) or a.hex() != meta["alpha_hex"]:
        raise ValueError("Inconsistent local binary64 alpha encoding")
    if a not in (ALPHA, math.nextafter(ALPHA,-math.inf), math.nextafter(ALPHA,math.inf)):
        raise ValueError("Local alpha differs by more than the declared one-ULP allowance")
    return CANONICAL

original_problem = worker.problem
def canonical_problem(download=False):
    x,s,local_alpha,meta,seconds = original_problem(download=download)
    normalize(meta)
    LOCAL["alpha"] = local_alpha
    LOCAL["alpha_hex"] = local_alpha.hex()
    return x,s,ALPHA,copy.deepcopy(CANONICAL),seconds

def canonical_check(receipt, meta):
    normalize(meta)
    normalize(receipt.get("problem",{}))

worker.problem = canonical_problem
worker.check_problem = canonical_check

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["solve","recover","compare"])
    parser.add_argument("--side", choices=["left","right"])
    parser.add_argument("--owner", choices=["rog","mac"])
    args = parser.parse_args()
    started = worker.utc()
    begin = time.perf_counter()
    if args.stage == "solve":
        worker.solve()
        core_name = "dual.receipt.json"
        binding_name = "adapter_solve.receipt.json"
    elif args.stage == "recover":
        worker.recover(args.side,args.owner)
        core_name = "weights_"+args.side+".receipt.json"
        binding_name = "adapter_recover_"+args.side+".receipt.json"
    else:
        worker.compare()
        core_name = "comparison.json"
        binding_name = "adapter_compare.receipt.json"
    binding = {"state":"succeeded","stage":"canonical_alpha_adapter",
               "core_stage":args.stage,"side":args.side,"owner":args.owner or "rog",
               "adapter_sha256":worker.sha_file(__file__),
               "original_worker_sha256":WORKER_SHA,
               "canonical_problem_sha256":CANONICAL_SHA,
               "addendum_sha256":worker.sha_file(ROOT/"PROTOCOL_ADDENDUM.md"),
               "core_receipt_file":core_name,"core_receipt_sha256":worker.sha_file(ROOT/core_name),
               "canonical_alpha":ALPHA,"canonical_alpha_hex":ALPHA.hex(),
               "local_recomputed_alpha":LOCAL["alpha"],"local_recomputed_alpha_hex":LOCAL["alpha_hex"],
               "started_utc":started,"finished_utc":worker.utc(),
               "stage_seconds_including_input_binding_and_core_io":time.perf_counter()-begin,
               "note":"Observed one-ULP cross-platform reduction repaired explicitly; original Gram receipts untouched and kernels not rerun."}
    artifact = worker.write_json(ROOT/binding_name,binding)
    print(json.dumps({"stage":"adapter_binding","binding":artifact},sort_keys=True))

