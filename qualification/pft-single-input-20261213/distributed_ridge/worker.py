"""One frozen two-host, column-sharded ridge qualification; Python >=3.9."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import urllib.request

import numpy as np
import static_head

RUN = "pft-dist-ridge-20261214-r0-rho001-v1"
DATA_SHA = "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82"
STATIC_SHA = "b8104668f5f5c6efa4e47fcc217e9a44586136bc1fd0a578379998bbe56a922a"
DATA_URL = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/eb2b6f88976e225af4990f8b0408251a4d9d27e3/qualification/pft-single-input-20261213/evidence/r1/fresh_training.npz"
SHARDS = {"left": ("rog", 0, 256), "right": ("mac", 256, 512)}
ROOT = Path(__file__).resolve().parent

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha_file(path):
    return sha_bytes(Path(path).read_bytes())

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def array_meta(a):
    a = np.ascontiguousarray(a)
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "bytes": a.nbytes, "sha256": sha_bytes(a.tobytes(order="C"))}

def write_json(path, body):
    data = (json.dumps(body, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as f:
        f.write(data)
    return {"file": Path(path).name, "bytes": len(data), "sha256": sha_bytes(data)}

def save_array(name, a):
    path = ROOT/name
    with path.open("xb") as f:
        np.save(f, a, allow_pickle=False)
    return {"file": name, "file_bytes": path.stat().st_size,
            "file_sha256": sha_file(path), "array": array_meta(a)}

def runtime():
    pools = None
    try:
        from threadpoolctl import threadpool_info
        pools = [{k: p.get(k) for k in ("internal_api","num_threads","version","architecture")}
                 for p in threadpool_info()]
    except ImportError:
        pass
    return {"python": platform.python_version(), "numpy": np.__version__,
            "system": platform.system(), "machine": platform.machine(),
            "hostname_sha256": sha_bytes(platform.node().encode()),
            "requested_thread_environment": {k: os.environ.get(k) for k in
                ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS")},
            "observed_threadpools": pools}

def problem(download=False):
    path = ROOT/"fresh_training.npz"
    download_seconds = 0.0
    if not path.exists():
        if not download:
            raise FileNotFoundError(str(path))
        started = time.perf_counter()
        with urllib.request.urlopen(DATA_URL, timeout=90) as response:
            data = response.read()
        if len(data) != 862163 or sha_bytes(data) != DATA_SHA:
            raise ValueError("Pinned NPZ hash/size mismatch")
        with path.open("xb") as f:
            f.write(data)
        download_seconds = time.perf_counter()-started
    if sha_file(path) != DATA_SHA or sha_file(ROOT/"static_head.py") != STATIC_SHA:
        raise ValueError("Frozen input or solver source mismatch")
    with np.load(path, allow_pickle=False) as z:
        observed = {k: z[k] for k in z.files}
    x, s, alpha, basis, classes = static_head.problem(observed, 0, 0.001)
    if x.shape != (268,512) or s.shape != (268,46) or basis.shape != (0,512):
        raise ValueError("Frozen problem dimensions changed")
    if not np.isfinite(x).all() or not np.isfinite(s).all():
        raise ValueError("Nonfinite problem")
    meta = {"run": RUN, "data_sha256": DATA_SHA, "static_head_sha256": STATIC_SHA,
            "worker_sha256": sha_file(__file__), "protocol_sha256": sha_file(ROOT/"PROTOCOL.md"),
            "rank": 0, "rho": 0.001, "alpha": alpha, "alpha_hex": alpha.hex(),
            "x": array_meta(x), "s": array_meta(s), "classes": array_meta(classes),
            "n": 268, "d": 512, "q": 46}
    return x, s, alpha, meta, download_seconds

def check_problem(receipt, meta):
    if receipt.get("problem") != meta:
        raise ValueError("Problem/source/version binding mismatch")

def load_array_from(descriptor):
    name = descriptor["file"]
    if Path(name).name != name:
        raise ValueError("Only bound local artifact basenames are accepted")
    path = ROOT/name
    if path.stat().st_size != descriptor["file_bytes"] or sha_file(path) != descriptor["file_sha256"]:
        raise ValueError("Array file byte/hash mismatch")
    a = np.load(path, allow_pickle=False)
    if array_meta(a) != descriptor["array"] or not np.isfinite(a).all():
        raise ValueError("Array descriptor/nonfinite mismatch")
    return a

def load_json(name):
    return json.loads((ROOT/name).read_text())

def validate_pair(receipts, meta, stage):
    if len(receipts) != 2:
        raise ValueError("Exactly two shards required")
    seen = set()
    for r in receipts:
        check_problem(r, meta)
        side = r.get("side")
        if side not in SHARDS or side in seen:
            raise ValueError("Unknown or duplicate shard")
        seen.add(side)
        owner, start, stop = SHARDS[side]
        if r.get("stage") != stage or r.get("owner") != owner or r.get("columns") != [start, stop]:
            raise ValueError("Wrong stage, owner or column coverage")
        if r.get("state") != "succeeded":
            raise ValueError("Unsuccessful shard")
        if stage == "gram" and r.get("regularizer_applied_count") != 0:
            raise ValueError("A shard already added regularization")
    if seen != set(SHARDS):
        raise ValueError("Missing shard")
    return {r["side"]: r for r in receipts}

def gram(side, owner):
    if SHARDS[side][0] != owner:
        raise ValueError("Owner/shard mismatch")
    started_wall = utc()
    x, s, alpha, meta, download_seconds = problem(download=True)
    _, start, stop = SHARDS[side]
    xk = np.ascontiguousarray(x[:,start:stop])
    started = time.perf_counter()
    g = xk @ xk.T
    kernel_seconds = time.perf_counter()-started
    if not np.isfinite(g).all():
        raise ValueError("Nonfinite Gram")
    desc = save_array("gram_"+side+".npy", g)
    receipt = {"stage": "gram", "state": "succeeded", "side": side, "owner": owner,
               "columns": [start,stop], "problem": meta, "x_shard": array_meta(xk),
               "regularizer_applied_count": 0, "artifact": desc, "runtime": runtime(),
               "kernel_seconds": kernel_seconds, "download_seconds": download_seconds,
               "started_utc": started_wall, "finished_utc": utc()}
    out = write_json(ROOT/("gram_"+side+".receipt.json"), receipt)
    print(json.dumps({"stage": "gram", "side": side, "receipt": out,
                      "kernel_seconds": kernel_seconds, "artifact": desc}, sort_keys=True))

def solve():
    x,s,alpha,meta,_ = problem()
    pair = validate_pair([load_json("gram_"+side+".receipt.json") for side in SHARDS], meta, "gram")
    g = {side: load_array_from(pair[side]["artifact"]) for side in SHARDS}
    if any(a.shape != (268,268) for a in g.values()):
        raise ValueError("Gram shape mismatch")
    started = time.perf_counter()
    combined = g["left"]+g["right"]
    system = combined.copy()
    system.flat[::len(system)+1] += alpha
    combine_seconds = time.perf_counter()-started
    started = time.perf_counter()
    cholesky = np.linalg.cholesky(system)
    dual = np.linalg.solve(cholesky.T, np.linalg.solve(cholesky,s))
    solve_seconds = time.perf_counter()-started
    dual_residual = float(np.linalg.norm(system@dual-s)/np.linalg.norm(s))
    if not np.isfinite(dual).all():
        raise ValueError("Nonfinite dual")
    desc = save_array("dual.npy", dual)
    receipt = {"stage": "dual", "state": "succeeded", "owner": "rog", "problem": meta,
               "regularizer_applied_count": 1, "artifact": desc,
               "gram_artifacts": {side: pair[side]["artifact"] for side in SHARDS},
               "gram_receipt_sha256": {side: sha_file(ROOT/("gram_"+side+".receipt.json")) for side in SHARDS},
               "gram_sum": array_meta(combined), "system": array_meta(system),
               "dual_relative_residual": dual_residual,
               "combine_seconds": combine_seconds, "solve_seconds": solve_seconds,
               "runtime": runtime(), "finished_utc": utc()}
    out = write_json(ROOT/"dual.receipt.json", receipt)
    print(json.dumps({"stage": "dual", "receipt": out, "artifact": desc,
                      "dual_relative_residual": dual_residual, "solve_seconds": solve_seconds}, sort_keys=True))

def recover(side, owner):
    if SHARDS[side][0] != owner:
        raise ValueError("Owner/shard mismatch")
    x,s,alpha,meta,_ = problem()
    receipt = load_json("dual.receipt.json")
    check_problem(receipt,meta)
    if receipt.get("stage") != "dual" or receipt.get("state") != "succeeded" or receipt.get("regularizer_applied_count") != 1:
        raise ValueError("Invalid coordinator receipt")
    own = load_json("gram_"+side+".receipt.json")
    check_problem(own,meta)
    if (receipt["gram_artifacts"].get(side) != own["artifact"] or
        receipt["gram_receipt_sha256"].get(side) != sha_file(ROOT/("gram_"+side+".receipt.json"))):
        raise ValueError("Returned dual does not bind own submitted Gram")
    dual = load_array_from(receipt["artifact"])
    if dual.shape != (268,46):
        raise ValueError("Dual dimensions mismatch")
    _,start,stop = SHARDS[side]
    xk = np.ascontiguousarray(x[:,start:stop])
    if array_meta(xk) != own["x_shard"]:
        raise ValueError("Shard input changed")
    started = time.perf_counter()
    weights = xk.T @ dual
    kernel_seconds = time.perf_counter()-started
    if not np.isfinite(weights).all():
        raise ValueError("Nonfinite recovered weights")
    desc = save_array("weights_"+side+".npy",weights)
    output = {"stage": "recover", "state": "succeeded", "side": side, "owner": owner,
              "columns": [start,stop], "problem": meta, "x_shard": array_meta(xk),
              "dual_artifact": receipt["artifact"], "dual_receipt_sha256": sha_file(ROOT/"dual.receipt.json"),
              "artifact": desc, "kernel_seconds": kernel_seconds, "runtime": runtime(),
              "finished_utc": utc()}
    out = write_json(ROOT/("weights_"+side+".receipt.json"),output)
    print(json.dumps({"stage": "recover", "side": side, "receipt": out,
                      "artifact": desc, "kernel_seconds": kernel_seconds},sort_keys=True))

def compare():
    x,s,alpha,meta,_ = problem()
    dual_receipt = load_json("dual.receipt.json")
    check_problem(dual_receipt,meta)
    pair = validate_pair([load_json("weights_"+side+".receipt.json") for side in SHARDS],meta,"recover")
    pieces = []
    for side in SHARDS:
        r = pair[side]
        if r["dual_artifact"] != dual_receipt["artifact"] or r["dual_receipt_sha256"] != sha_file(ROOT/"dual.receipt.json"):
            raise ValueError("Mixed dual versions")
        a = load_array_from(r["artifact"])
        if a.shape != (256,46):
            raise ValueError("Weight shard dimensions mismatch")
        pieces.append(a)
    distributed = np.vstack(pieces)
    started = time.perf_counter()
    central = static_head.direct(x,s,alpha)
    central_seconds = time.perf_counter()-started
    true_residual = static_head.residual(x,s,alpha,distributed)
    central_residual = static_head.residual(x,s,alpha,central)
    obj = static_head.objective(x,s,alpha,distributed)
    central_obj = static_head.objective(x,s,alpha,central)
    delta = distributed-central
    rel = float(np.linalg.norm(delta)/np.linalg.norm(central))
    objective_rel = float(abs(obj-central_obj)/max(abs(central_obj),np.finfo(float).tiny))
    prediction_delta = x@distributed-x@central
    rhs = x.T@s
    per_output = np.linalg.norm(x.T@(x@distributed-s)+alpha*distributed,axis=0)/np.maximum(np.linalg.norm(rhs,axis=0),np.finfo(float).tiny)
    dist32 = distributed.astype(np.float32)
    central32 = central.astype(np.float32)
    fp32diff = dist32.astype(np.float64)-central32.astype(np.float64)
    artifacts = {"distributed": save_array("weights_distributed.npy",distributed),
                 "central": save_array("weights_central.npy",central)}
    gram_pair = [load_json("gram_"+side+".receipt.json") for side in SHARDS]
    import copy
    mutations = {}
    mutations["missing_shard"] = copy.deepcopy(gram_pair[:1])
    mutations["duplicate_shard"] = copy.deepcopy([gram_pair[0],gram_pair[0]])
    for name in ("wrong_run","wrong_source","wrong_target","wrong_columns","double_regularizer"):
        altered = copy.deepcopy(gram_pair)
        if name == "wrong_run": altered[1]["problem"]["run"] += "-wrong"
        elif name == "wrong_source": altered[1]["problem"]["worker_sha256"] = "0"*64
        elif name == "wrong_target": altered[1]["problem"]["s"]["sha256"] = "0"*64
        elif name == "wrong_columns": altered[1]["columns"] = [255,512]
        else: altered[1]["regularizer_applied_count"] = 1
        mutations[name] = altered
    controls = {}
    for name, mutated in mutations.items():
        try:
            validate_pair(mutated,meta,"gram")
            controls[name] = {"rejected":False}
        except ValueError as e:
            controls[name] = {"rejected":True,"reason":str(e)}
    result = {"stage":"compare","state":"succeeded","problem":meta,"artifacts":artifacts,
              "distributed_relative_primal_residual": true_residual,
              "central_relative_primal_residual": central_residual,
              "distributed_per_output_relative_residual": per_output.tolist(),
              "distributed_objective": obj, "central_objective": central_obj,
              "relative_objective_difference": objective_rel,
              "relative_parameter_difference": rel, "max_abs_parameter_difference": float(np.max(np.abs(delta))),
              "relative_prediction_difference": float(np.linalg.norm(prediction_delta)/np.linalg.norm(x@central)),
              "max_abs_prediction_difference": float(np.max(np.abs(prediction_delta))),
              "fp32_delta_only": {
                  "word_count": int(dist32.size),
                  "bitwise_different_words": int(np.count_nonzero(dist32.view(np.uint32)!=central32.view(np.uint32))),
                  "max_abs_difference": float(np.max(np.abs(fp32diff))),
                  "relative_difference": float(np.linalg.norm(fp32diff)/np.linalg.norm(central32.astype(np.float64))),
                  "distributed_primal_residual": static_head.residual(x,s,alpha,dist32.astype(np.float64)),
                  "central_primal_residual": static_head.residual(x,s,alpha,central32.astype(np.float64)),
                  "scope":"FP32 conversion of learned B only; no parent model was loaded"},
              "central_kernel_seconds":central_seconds,
              "qualification_passed":bool(true_residual<=1e-8 and central_residual<=1e-8 and objective_rel<=1e-8 and rel<=1e-6),
              "logical_mutation_controls":controls,
              "runtime":runtime(),"finished_utc":utc()}
    out = write_json(ROOT/"comparison.json",result)
    print(json.dumps({"stage":"compare","receipt":out,
                      "qualification_passed": result["qualification_passed"],
                      "distributed_residual":true_residual,"central_residual":central_residual,
                      "relative_parameter_difference":rel,"fp32_different_words":result["fp32_delta_only"]["bitwise_different_words"],
                      "central_kernel_seconds":central_seconds},sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=["gram","solve","recover","compare"])
    parser.add_argument("--side",choices=list(SHARDS))
    parser.add_argument("--owner",choices=["rog","mac"])
    args = parser.parse_args()
    if args.stage == "gram": gram(args.side,args.owner)
    elif args.stage == "solve": solve()
    elif args.stage == "recover": recover(args.side,args.owner)
    else: compare()

