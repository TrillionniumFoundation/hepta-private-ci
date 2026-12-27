#!/usr/bin/env python3
"""v2 precheck only: frozen reference value safety; no solver or Actor."""
import argparse
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from fractions import Fraction as F
from io import BytesIO
import numpy as np
from joint_curvature_compiler import (
    canonical, head, compile_problem, exact_check, save_problem, write_json,
)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def arr(b):
    with np.load(BytesIO(b),allow_pickle=False) as n:
        return {k:n[k].copy() for k in n.files}

def gz(b):
    return json.loads(gzip.decompress(b))

def action_q(law,V,i,a):
    if a in (0,4,5):return law["rewards"][i][a]
    return sum((p*(V[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0))

def precheck(root,out):
    imraw=(root/"INPUT_MANIFEST.json").read_bytes()
    manifest=json.loads(imraw)
    blobs={}
    for item in manifest["files"]:
        rel=item["path"]
        if rel in blobs or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("invalid frozen input mapping")
        b=(root/"inputs"/rel).read_bytes()
        if len(b)!=item["bytes"] or sha(b)!=item["sha256"]:
            raise ValueError("input identity mismatch: "+rel)
        blobs[rel]=b
    vendor=root/"inputs/base/private/source/vendor"
    sys.path.insert(0,str(vendor))
    from fixed_value_core import prepare_law,verify_baseline
    parent=gz(blobs["base/private/source/private/fit_53_A.json.gz"])
    refkey="base/factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz"
    ref=gz(blobs[refkey])
    if sha(blobs[refkey])!="b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870":
        raise ValueError("wrong reference bytes")
    old_result=json.loads(blobs["base/factorial_safeset_v1/closest_highest/RESULT.json"])
    if old_result["candidate_sha256"]!=sha(blobs[refkey]):
        raise ValueError("reference recorded replay binding mismatch")
    prior=json.loads(blobs["base/results/design33/PRE_SOLVER_RECEIPT.json"])
    original_groups=json.loads(blobs["base/factorial_safeset_v1/closest_highest/WITNESS_CHOICES_PRIVATE.json"])
    representations=arr(blobs["base/diagnostics_v1/DESIGN_REPRESENTATIONS.npz"])
    if len(prior["inputs"])!=33 or len(original_groups)!=8202:
        raise ValueError("wrong design scope")
    old_stats={(x["phase"],x["world"]):x for x in old_result["worlds"]}
    cost={"solver_calls":0,"Actor_calls":0,"new_worlds":0,"new_seeds":0,"test_worlds_read":0}
    safe_ref=[]
    ref_actions=[]
    state_records=[]
    offset=0
    world_rows=[]
    for wi,item in enumerate(prior["inputs"]):
        phase,index=item["phase"],item["index"]
        if phase not in ("old","train","validation"):raise ValueError("forbidden phase")
        prefix="%s_%02d"%(phase,index)
        world=gz(blobs["base/private/worlds/"+prefix+"_inputs.json.gz"])
        raw_values=gz(blobs["reference/"+prefix+"_exact_values.json.gz"])
        forward=arr(blobs["reference/"+prefix+"_full_replay.npz"])
        n=len(world["states"])
        masks=np.asarray(world["masks"],dtype=bool)
        q=forward["candidate_q"]
        if forward["candidate_actions"].dtype.kind not in ("i","u"):
            raise ValueError("recorded reference actions must be integers")
        actions=forward["candidate_actions"].astype(np.int64).tolist()
        if len(actions)!=n or any(a<0 or a>5 for a in actions):
            raise ValueError("recorded action extent/domain mismatch")
        if q.shape!=(n,6) or not np.isfinite(q).all():
            raise ValueError("bad reference forward extent")
        if not np.array_equal(np.where(masks,q,-np.inf).argmax(1),actions):
            raise ValueError("reference recorded first-max mismatch")
        if not np.array_equal(representations["masks"][offset:offset+n],masks):
            raise ValueError("frozen state order/mask mismatch")
        laws={};V={}
        for name in ("independent","learned"):
            law=prepare_law(world["raw_laws"][name],world["states"],world["masks"],cost)
            values=list(map(F,raw_values[name]["candidate_values"]))
            parent_values=list(map(F,raw_values[name]["parent_values"]))
            if len(values)!=n or len(parent_values)!=n:
                raise ValueError("incomplete reference value vector")
            verify_baseline(law,actions,values,cost)
            if any(a<b for a,b in zip(values,parent_values)):
                raise ValueError("reference unexpectedly below parent")
            old=old_stats[(phase,index)]["laws"][name]
            if values[int(world["root"])]-parent_values[int(world["root"])]!=F(old["root_delta_exact"]):
                raise ValueError("reference root receipt mismatch")
            laws[name]=law;V[name]=values
        hist={}
        for i in range(n):
            safe=[int(a) for a in np.flatnonzero(masks[i]) if all(
                action_q(laws[name],V[name],i,int(a))>=V[name][i]
                for name in ("independent","learned"))]
            if actions[i] not in safe:
                raise ValueError("reference action must satisfy its exact Bellman equality")
            safe_ref.append(set(safe))
            ref_actions.append(actions[i])
            hist[str(len(safe))]=hist.get(str(len(safe)),0)+1
            state_records.append({"world":wi,"phase":phase,"index":index,"state":i,
                                  "reference_action":actions[i],"safe_reference":safe})
        world_rows.append({"world":wi,"phase":phase,"index":index,"states":n,
                           "safe_set_size_histogram":hist})
        offset+=n
    if offset!=13452 or cost["baseline_residual_rows"]!=26904:
        raise ValueError("not all 33 design worlds checked")
    choices=[]
    empty=[];nonuniform=[];safe_not_subset_parent=[]
    for old in original_groups:
        members=list(map(int,old["members"]))
        common=set.intersection(*(safe_ref[i] for i in members))
        observed=sorted({ref_actions[i] for i in members})
        if not common:empty.append(int(old["group"]))
        if len(observed)!=1:nonuniform.append({"group":int(old["group"]),"actions":observed})
        if not common.issubset(set(old["safe"])):
            safe_not_subset_parent.append(int(old["group"]))
        if common and len(observed)==1:
            witness=observed[0]
            if witness not in common:raise ValueError("common actual reference action lost")
            choices.append({"group":int(old["group"]),"members":members,
                            "safe":sorted(common),"witness":witness})
    write_json(out/"REFERENCE_STATE_SAFE_SETS_PRIVATE.json.gz",state_records,True)
    write_json(out/"REFERENCE_GROUP_CHOICES_PRIVATE.json",choices)
    summary={"kind":"new reference-value baseline, not a v1 retry",
        "scope":"33 existing design worlds only","worlds":33,"states":13452,"groups":8202,
        "empty_common_safe_groups":empty,"nonuniform_reference_action_groups":nonuniform,
        "groups_with_safe_actions_outside_prior_parent_safe":len(safe_not_subset_parent),
        "witness_rule":"single common recorded reference actual action; any nonuniform group stops compilation",
        "no_automatic_witness_or_margin_search":True,"world_summaries":world_rows,"cost":cost,
        "candidate_or_solver_created":False,
        "limitation":"empty S_ref would fail this one-step certificate; not a theorem excluding all future-improving policies"}
    if empty or nonuniform:
        summary["status"]="precheck_group_witness_blocked"
        return summary
    p=compile_problem(representations["hidden49"],representations["masks"],
                      choices,head(ref),head(parent))
    save_problem(out,p)
    check=exact_check(p,head(ref))
    write_json(out/"REFERENCE_STRONG_MARGIN_PRIMAL_EXACT.json",check)
    negative=[]
    for i in check["negative_constraint_indices"]:
        if i>=len(p["rows"]):
            raise ValueError("reference cannot violate its centered trust or preverified radius")
        row=p["rows"][i]
        negative.append({"constraint":i,**row})
    write_json(out/"NEGATIVE_REFERENCE_MARGIN_ROWS_PRIVATE.json",negative)
    summary.update({"status":"precheck_completed",
        "comparison_rows":len(p["rows"]),"all_constraints":len(p["rows"])+16405,
        "reference_primal_pass":check["primal_pass"],
        "reference_negative_comparison_count":len(negative),
        "reference_minimum_comparison_slack_exact":check["minimum_comparison_slack_exact"],
        "reference_objective_exact":check["reference_objective_exact"],
        "reference_norm_cap_is_engineering_acceptance_rule":True,
        "negative_margin_rows_do_not_prove_QCQP_infeasible":True,
        "future_solver_requires_separate_source_protocol_freeze_and_authorization":True})
    return summary

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True)
    ap.add_argument("--protocol-sha256",required=True)
    args=ap.parse_args()
    root=Path(args.root).resolve()
    raw=(root/"PRECHECK_PROTOCOL_FROZEN.json").read_bytes()
    if sha(raw)!=args.protocol_sha256:raise ValueError("protocol hash mismatch")
    protocol=json.loads(raw)
    if str(root)!=protocol["fixed_root"]:raise ValueError("wrong fixed root")
    if sha((root/"INPUT_MANIFEST.json").read_bytes())!=protocol["input_manifest_sha256"]:
        raise ValueError("input manifest mismatch")
    sm=(root/"SOURCE_MANIFEST.json").read_bytes()
    if sha(sm)!=protocol["source_manifest_sha256"]:raise ValueError("source manifest mismatch")
    for item in json.loads(sm)["files"]:
        b=(root/item["path"]).read_bytes()
        if len(b)!=item["bytes"] or sha(b)!=item["sha256"]:raise ValueError("source pin mismatch")
    with (root/"PRECHECK_CLAIM.json").open("x") as f:
        json.dump({"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "protocol_sha256":args.protocol_sha256,"one_attempt":True,
                   "solver_calls":0,"Actor_calls":0},f,sort_keys=True)
        f.flush();os.fsync(f.fileno())
    out=root/"precheck";out.mkdir(exist_ok=False)
    began=time.monotonic()
    try:result=precheck(root,out)
    except BaseException as e:
        result={"status":"failed","error":str(e),"error_type":type(e).__name__,
                "traceback":traceback.format_exc(),"solver_calls":0,"Actor_calls":0,
                "new_worlds":0,"new_seeds":0,"test_worlds_read":0}
    result.update({"wall_seconds":time.monotonic()-began,"protocol_sha256":args.protocol_sha256})
    write_json(out/"RESULT.json",result)
    print(json.dumps({k:result[k] for k in ("status","wall_seconds","reference_primal_pass",
          "reference_negative_comparison_count","comparison_rows") if k in result},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
