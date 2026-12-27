#!/usr/bin/env python3
"""Frozen design-only experiment; one solver and at most one full Actor replay."""
import argparse
import copy
import ctypes
import datetime
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
from fractions import Fraction as F
from io import BytesIO
import numpy as np
import scipy
import scipy.optimize  # Bind both NumPy and SciPy numerical images in profile.
from joint_curvature_compiler import (
    canonical, read_json, write_json, head, compile_problem,
    save_problem, exact_check, frac, dot,
)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def load_npz(b):
    with np.load(BytesIO(b), allow_pickle=False) as a:
        return {k: a[k].copy() for k in a.files}

def active_profile(vendor):
    sys.path.insert(0, str(vendor))
    from original import numeric_profile
    profile = numeric_profile(np)
    if sys.platform != "linux" or sys.float_info.radix != 2 or sys.float_info.mant_dig != 53:
        raise ValueError("frozen Linux IEEE binary64 profile required")
    libc = ctypes.CDLL(None)
    fegetround = libc.fegetround
    fegetround.argtypes = []
    fegetround.restype = ctypes.c_int
    mode = int(fegetround())
    if mode != 0:
        raise ValueError("Linux FE_TONEAREST must be active")
    profile.update({"scipy": scipy.__version__, "float_radix": sys.float_info.radix,
                    "float_mant_dig": sys.float_info.mant_dig,
                    "float_max_exp": sys.float_info.max_exp,
                    "active_fegetround": mode, "fe_tonearest_linux_abi": 0})
    return profile

def action_q(law, V, i, a):
    if a in (0, 4, 5):
        return law["rewards"][i][a]
    return sum((p*(V[ch]-fee) for p, ch, fee in law["edges"][i][a]), F(0))

def freeze_candidate(out, model, theta, parent_model):
    candidate = copy.deepcopy(model)
    matrix = np.asarray(theta).reshape(4, 49)
    candidate["network"]["w2"] = matrix[:, :48].tolist()
    candidate["network"]["b2"] = matrix[:, 48].tolist()
    # No change outside the 196 head words relative to the frozen reference.
    for k in model:
        if k != "network" and candidate[k] != model[k]:
            raise ValueError("non-head artifact change")
    for k in ("w1", "b1"):
        if candidate["network"][k] != model["network"][k]:
            raise ValueError("representation change")
    raw = gzip.compress(canonical(candidate), mtime=0)
    p = out / "CANDIDATE_FROZEN_PRIVATE.json.gz"
    with p.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    w1_delta = np.asarray(model["network"]["w1"]) - np.asarray(parent_model["network"]["w1"])
    w1norm2 = sum((frac(v)**2 for v in w1_delta.ravel()), F(0))
    receipt = {
        "path": p.name, "bytes": len(raw), "sha256": sha(raw),
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "actor_calls_before_freeze": 0, "new_seed_draws": 0, "test_worlds_read": 0,
        "head_words": 196, "fixed_deleted_w1_column": 3,
        "fixed_w1_edit_norm_squared_exact": str(w1norm2),
        "radius_applies_to": "196 head words only, not total model",
    }
    write_json(out / "CANDIDATE_FREEZE.json", receipt)
    return candidate, receipt

def scientific(root, protocol, out, began):
    inp = root / "inputs"
    manifest_raw = (root / "INPUT_MANIFEST.json").read_bytes()
    if sha(manifest_raw) != protocol["input_manifest_sha256"]:
        raise ValueError("input manifest identity mismatch")
    manifest = json.loads(manifest_raw)
    blobs = {}
    for item in manifest["files"]:
        rel = item["path"]
        if rel in blobs or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("invalid input mapping")
        raw = (inp/rel).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("input identity mismatch: "+rel)
        blobs[rel] = raw
    profile = active_profile(inp/"private/source/vendor")
    expected = json.loads((root/"NUMERIC_PROFILE_FROZEN.json").read_bytes())
    if profile != expected:
        raise ValueError("numeric profile changed from frozen preflight")
    write_json(out/"NUMERIC_PROFILE_ACTUAL.json", profile)
    if os.statvfs(root).f_bavail * os.statvfs(root).f_frsize < 256*1024*1024:
        raise ValueError("insufficient frozen free-disk reserve")
    parent = json.loads(gzip.decompress(blobs["private/source/private/fit_53_A.json.gz"]))
    reference = json.loads(gzip.decompress(blobs[
        "factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz"]))
    if sha(blobs["private/source/private/fit_53_A.json.gz"]) != protocol["parent_gzip_sha256"]:
        raise ValueError("parent mismatch")
    if sha(blobs["factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz"]) != protocol["reference_gzip_sha256"]:
        raise ValueError("reference mismatch")
    if set(parent) != set(reference) or set(parent["network"]) != {"w1","b1","w2","b2"}:
        raise ValueError("artifact key mismatch")
    for k in parent:
        if k != "network" and parent[k] != reference[k]:
            raise ValueError("reference changes non-network core")
    pw1, rw1 = np.asarray(parent["network"]["w1"]), np.asarray(reference["network"]["w1"])
    if not np.all(rw1[:,3] == 0) or not np.array_equal(np.delete(pw1,3,axis=1),np.delete(rw1,3,axis=1)):
        raise ValueError("reference W1 edit outside declared charge column")
    if parent["network"]["b1"] != reference["network"]["b1"]:
        raise ValueError("reference b1 changed")
    rep = load_npz(blobs["diagnostics_v1/DESIGN_REPRESENTATIONS.npz"])
    metadata = json.loads(blobs["diagnostics_v1/STATE_METADATA.json"])
    choices = json.loads(blobs["factorial_safeset_v1/closest_highest/WITNESS_CHOICES_PRIVATE.json"])
    cache = load_npz(blobs["safeset_q147_v1/FROZEN_FULL_CALIBRATION_FORWARD.npz"])
    prior = json.loads(blobs["results/design33/PRE_SOLVER_RECEIPT.json"])
    if len(metadata) != 13452 or len(prior["inputs"]) != 33:
        raise ValueError("design scope mismatch")
    parent_actions = cache["parent_actions"]
    if parent_actions.shape != (13452,):
        raise ValueError("parent actions extent mismatch")
    from fixed_value_core import prepare_law, evaluate
    from original import load_context
    cost = {"new_seed_draws": 0, "new_worlds": 0, "test_worlds_read": 0,
            "actor_calls": 0, "solver_calls": 0}
    worlds = []
    all_safe = []
    offset = 0
    for wi, item in enumerate(prior["inputs"]):
        if item["phase"] not in ("old","train","validation"):
            raise ValueError("forbidden phase")
        rel = "private/worlds/%s_%02d_inputs.json.gz" % (item["phase"], item["index"])
        if sha(blobs[rel]) != item["sha256"]:
            raise ValueError("frozen design world mismatch")
        world = json.loads(gzip.decompress(blobs[rel]))
        n = len(world["states"])
        masks = np.asarray(world["masks"],dtype=bool)
        if not np.array_equal(rep["masks"][offset:offset+n],masks):
            raise ValueError("cached mask mismatch")
        pa = list(map(int,parent_actions[offset:offset+n]))
        if not np.array_equal(np.where(masks,cache["parent_q"][offset:offset+n],-np.inf).argmax(axis=1),pa):
            raise ValueError("cached parent first-argmax mismatch")
        if set(world["raw_laws"]) != {"independent","learned"}:
            raise ValueError("two fixed laws required")
        laws, baseline = {}, {}
        for name in ("independent","learned"):
            law = prepare_law(world["raw_laws"][name],world["states"],world["masks"],cost)
            laws[name] = law
            baseline[name] = evaluate(law,pa,cost,132,53808)
        for i in range(n):
            safe = [int(a) for a in np.flatnonzero(masks[i]) if all(
                action_q(laws[name],baseline[name],i,int(a)) >= baseline[name][i]
                for name in ("independent","learned"))]
            md = metadata[offset+i]
            if safe != list(md["safe"]) or int(md["parent_action"]) != pa[i]:
                raise ValueError("safe-set evidence does not match exact parent continuation values")
            all_safe.append(set(safe))
        worlds.append({"input":world,"item":item,"offset":offset,"n":n,
                       "laws":laws,"baseline":baseline,"parent_actions":pa})
        offset += n
    if offset != 13452:
        raise ValueError("complete design extent required")
    for choice in choices:
        common = set.intersection(*(all_safe[int(i)] for i in choice["members"]))
        if common != set(choice["safe"]):
            raise ValueError("frozen common safe-set mismatch")
    p = compile_problem(rep["hidden49"], rep["masks"], choices, head(reference), head(parent))
    save_problem(out,p)
    reference_check = exact_check(p,p["reference"])
    write_json(out/"REFERENCE_PRIMAL_EXACT.json",reference_check)
    if not reference_check["primal_pass"]:
        return {"status":"reference_not_feasible_for_declared_inner_problem","cost":cost,
                "reference":reference_check,"actor_calls":0,"solver_calls":0}
    write_json(out/"PRE_SOLVER_RECEIPT.json",{
        "comparison_constraints":len(p["rows"]),
        "all_constraints":len(p["rows"])+2*len(p["H"])+1,
        "design_worlds":33,"design_states":13452,"groups":8202,
        "reference_primal_pass":True,"profile_sha256":sha(canonical(profile)),
        "elapsed_seconds":time.monotonic()-began,"cost":cost,
    })
    # Exactly one worker. It has no child processes; kill terminates native threads.
    cost["solver_calls"] = 1
    with (out/"SOLVER.stdout").open("xb") as sout, (out/"SOLVER.stderr").open("xb") as serr:
        proc = subprocess.Popen([sys.executable,str(root/"source/solver_worker.py"),
                                 "--directory",str(out)],stdout=sout,stderr=serr)
        try:
            rc = proc.wait(timeout=180)
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = proc.wait()
            write_json(out/"SOLVER_TIMEOUT.json",{"hard_wall_limit_seconds":180,
                       "returncode":rc,"same_outer_process_group":True})
            return {"status":"solver_hard_timeout","cost":cost,"actor_calls":0}
    if rc != 0:
        return {"status":"solver_process_failure","returncode":rc,"cost":cost,"actor_calls":0}
    solver = read_json(out/"SOLVER_RESULT.json")
    proposal = load_npz((out/"SOLVER_OUTPUT.npz").read_bytes())
    check = exact_check(p,proposal["theta"],proposal["multipliers"],512)
    write_json(out/"PROPOSAL_PRIMAL_DUAL_EXACT.json",check)
    if not (solver["success"] and check["primal_pass"] and check["reference_objective_not_exceeded_exact"]):
        return {"status":"proposal_rejected_before_actor","solver":solver,
                "exact_check":check,"cost":cost,"actor_calls":0}
    candidate, freeze = freeze_candidate(out,reference,proposal["theta"],parent)
    pins0 = json.loads(blobs["private/source/original_sources/ORIGINAL_SOURCE_PINS.json"])
    pins = {k:{"bytes":v["bytes"],"sha256":v["sha256"]} for k,v in pins0.items()}
    ctx, Actor, *_ = load_context(np,inp/"private/source/original_sources",pins,cost)
    actor = Actor(candidate)
    replay_summary = []
    group_safe = [None]*13452
    for choice in choices:
        for i in choice["members"]:
            group_safe[int(i)] = set(choice["safe"])
    any_unsafe = False
    all_values_nonnegative = True
    improved_state_law_count = 0
    changed_actions = 0
    replay_dir = out/"replay"
    replay_dir.mkdir()
    for wi, ww in enumerate(worlds):
        world, off, n = ww["input"],ww["offset"],ww["n"]
        rows = []
        for state in world["states"]:
            rows.append(actor.predict(world["public"],state))
            cost["actor_calls"] += 1
            if cost["actor_calls"] > 13452:
                raise ValueError("Actor call cap exceeded")
        q=np.asarray([r["q"] for r in rows],dtype=np.float64)
        if q.shape != (n,6) or not np.isfinite(q).all():
            raise ValueError("Actor nonfinite/full-forward failure")
        masks=np.asarray(world["masks"],dtype=bool)
        actions=np.where(masks,q,-np.inf).argmax(axis=1).tolist()
        bad=[i for i,a in enumerate(actions) if a not in group_safe[off+i]]
        any_unsafe |= bool(bad)
        changes=sum(a!=b for a,b in zip(actions,ww["parent_actions"]))
        changed_actions+=changes
        prefix="%02d_%s_%02d"%(wi,ww["item"]["phase"],ww["item"]["index"])
        with (replay_dir/(prefix+"_forward.npz")).open("xb") as f:
            np.savez_compressed(f,q=q,actions=np.asarray(actions),
                belief=np.asarray([r["belief"] for r in rows]),
                logit=np.asarray([r["logit"] for r in rows]),
                mass=np.asarray([r["mass"] for r in rows]),
                bank=np.asarray([r["bank"] for r in rows]))
        values = {}
        law_summary = {}
        for name in ("independent","learned"):
            v=evaluate(ww["laws"][name],actions,cost,132,53808)
            pv=ww["baseline"][name]
            delta=[a-b for a,b in zip(v,pv)]
            badv=[i for i,d in enumerate(delta) if d<0]
            all_values_nonnegative &= not bool(badv)
            improved_state_law_count += sum(d>0 for d in delta)
            root_index=int(world["root"])
            values[name]={"parent":[str(t) for t in pv],"candidate":[str(t) for t in v],
                          "delta":[str(t) for t in delta]}
            law_summary[name]={"root_delta_exact":str(delta[root_index]),
                               "minimum_state_delta_exact":str(min(delta)),
                               "negative_state_indices":badv,
                               "improved_states":sum(d>0 for d in delta)}
        write_json(replay_dir/(prefix+"_values.json.gz"),values,True)
        row={"world":wi,"phase":ww["item"]["phase"],"index":ww["item"]["index"],
             "states":n,"unsafe_actor_state_indices":bad,"changed_actions":changes,"laws":law_summary}
        replay_summary.append(row)
        write_json(replay_dir/(prefix+"_summary.json"),row)
    if active_profile(inp/"private/source/vendor") != profile:
        raise ValueError("numerical profile changed during actual replay")
    if cost["actor_calls"] != 13452 or cost["fresh_value_passes"] != 132:
        raise ValueError("full declared verification not completed")
    result={
        "status":"design_candidate_verified" if not any_unsafe and all_values_nonnegative else "actual_actor_or_value_gate_failed",
        "solver":solver,"exact_check":check,"candidate_freeze":freeze,
        "all_actual_actions_in_common_safe_sets":not any_unsafe,
        "all_state_values_nondecreasing_both_laws":all_values_nonnegative,
        "design_worlds":33,"design_states":13452,
        "changed_actions":changed_actions,"improved_state_law_count":improved_state_law_count,
        "world_summaries":replay_summary,"cost":cost,
        "claim":"design-only fixed-witness conservative convex repair; no fresh generalization or NDU global optimum",
    }
    return result

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True)
    ap.add_argument("--protocol-sha256",required=True)
    a=ap.parse_args()
    root=Path(a.root).resolve()
    b=(root/"PROTOCOL_FROZEN.json").read_bytes()
    if sha(b)!=a.protocol_sha256:
        raise ValueError("frozen protocol mismatch")
    protocol=json.loads(b)
    if str(root)!=protocol["fixed_root"]:
        raise ValueError("wrong root for one-run identity")
    smraw=(root/"SOURCE_MANIFEST.json").read_bytes()
    if sha(smraw)!=protocol["source_manifest_sha256"]:
        raise ValueError("source manifest mismatch")
    for item in json.loads(smraw)["files"]:
        raw=(root/item["path"]).read_bytes()
        if len(raw)!=item["bytes"] or sha(raw)!=item["sha256"]:
            raise ValueError("source identity mismatch")
    for name,key in (("NUMERIC_PROFILE_FROZEN.json","numeric_profile_sha256"),
                     ("INTERVAL_QUALIFICATION.json","interval_qualification_sha256"),
                     ("COMPILER_QUALIFICATION.json","compiler_qualification_sha256")):
        if sha((root/name).read_bytes())!=protocol[key]:
            raise ValueError("frozen qualification/profile mismatch")
    claim=root/"REQUEST_CLAIM.json"
    with claim.open("x") as f:
        json.dump({"protocol_sha256":a.protocol_sha256,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "attempts":1,"new_seeds":0},f,sort_keys=True)
        f.flush();os.fsync(f.fileno())
    out=root/"output"
    out.mkdir(exist_ok=False)
    began=time.monotonic()
    cpu=time.process_time()
    try:
        result=scientific(root,protocol,out,began)
    except BaseException as e:
        result={"status":"failed","error_type":type(e).__name__,"error":str(e),
                "traceback":traceback.format_exc(),"new_seed_draws":0,"test_worlds_read":0}
        write_json(out/"EXCEPTION.json",result)
    result.update({"protocol_sha256":a.protocol_sha256,
                   "wall_seconds":time.monotonic()-began,"main_process_cpu_seconds":time.process_time()-cpu,
                   "new_seed_draws":0,"test_worlds_read":0})
    write_json(out/"RESULT.json",result)
    print(json.dumps({"status":result["status"],"wall_seconds":result["wall_seconds"],
                      "result_sha256":sha((out/"RESULT.json").read_bytes())},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
