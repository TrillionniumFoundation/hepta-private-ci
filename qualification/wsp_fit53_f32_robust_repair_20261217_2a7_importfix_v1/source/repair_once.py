"""Single robust shared-head proposal, one F32 rounding, original Actor gate."""
import argparse
import copy
import datetime
import json
from fractions import Fraction as F
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import numpy as np
from tensor_io import canonical, sha, read_json, write_json, physical_template, from_safetensors, encode_f32, active_profile
from original import load_context
from fixed_value_core import prepare_law, evaluate, verify_baseline
from joint_curvature_compiler import head, compile_problem, save_problem, exact_check, frac

SOLVE_MARGIN = F(1, 1 << 14)
DEPLOY_MARGIN = F(1, 1 << 15)
MAX_CAST_ERROR = F(1, 1 << 22)

def npz(path):
    with np.load(path, allow_pickle=False) as stream:
        return {k: stream[k].copy() for k in stream.files}

def verify_manifest(root, filename):
    for row in read_json(root/filename)["files"]:
        path=Path(row["path"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("relative frozen input required")
        raw=(root/path).read_bytes()
        if len(raw)!=row["bytes"] or sha(raw)!=row["sha256"]:
            raise ValueError("frozen bytes changed: "+row["path"])

def action_q(law, values, index, action):
    if action in (0,4,5):return law["rewards"][index][action]
    return sum((p*(values[ch]-fee) for p,ch,fee in law["edges"][index][action]), F(0))

def value_delta(values, baseline, root):
    delta=[v-b for v,b in zip(values,baseline)]
    return {"negative_states":sum(d<0 for d in delta), "positive_states":sum(d>0 for d in delta),
        "minimum_delta_exact":str(min(delta)),"root_delta_exact":str(delta[root]),"root_delta":float(delta[root])}

def scientific(root, protocol, out):
    start=time.monotonic()
    profile=active_profile()
    if profile!=read_json(root/"NUMERIC_PROFILE_FROZEN.json"):
        raise ValueError("numeric profile changed")
    write_json(out/"NUMERIC_PROFILE_ACTUAL.json",profile)
    parent64=read_json(root/"inputs/models/parent_fp64.json.gz")
    reference64=read_json(root/"inputs/models/reference_fp64.json.gz")
    manifest=read_json(root/"inputs/f32_artifacts/ARTIFACT_MANIFEST.json")
    pins_art={item["arm"]:item for item in manifest["arms"]}
    parent=from_safetensors(parent64,root/"inputs/f32_artifacts/parent_f32.safetensors",pins_art["parent_f32"]["sha256"])
    carrier=from_safetensors(reference64,root/"inputs/f32_artifacts/reference_f32.safetensors",pins_art["reference_f32"]["sha256"])
    if canonical(physical_template(parent))!=canonical(physical_template(carrier)):
        raise ValueError("physical templates differ")
    cost={"new_worlds":0,"new_seed_draws":0,"fresh_holdout_reads":0,"solver_calls":0,
        "representation_calls":0,"actor_predict_calls":0,"neural_backprop_calls":0,
        "reference_safe_action_law_checks":0,"actual_score_comparisons":0}
    pins0=read_json(root/"inputs/original_sources/ORIGINAL_SOURCE_PINS.json")
    pins={k:{"bytes":v["bytes"],"sha256":v["sha256"]} for k,v in pins0.items()}
    _,Actor,*_=load_context(np,root/"inputs/original_sources",pins,cost)
    feature_actor=Actor(carrier)
    order=read_json(root/"inputs/DESIGN_ORDER.json")["inputs"]
    states_safe=read_json(root/"inputs/REFERENCE_STATE_SAFE_SETS_PRIVATE.json.gz")
    choices=read_json(root/"inputs/REFERENCE_GROUP_CHOICES_PRIVATE.json")
    saved_parent=npz(root/"inputs/parent_full_forward.npz")
    if len(order)!=33 or len(states_safe)!=13452 or len(choices)!=8202:
        raise ValueError("full exposed design scope")
    common_safe=[None]*13452
    for choice in choices:
        for index in choice["members"]:
            if common_safe[index] is not None or states_safe[index]["reference_action"]!=choice["witness"]:
                raise ValueError("fixed group witness or partition mismatch")
            common_safe[index]=set(choice["safe"])
    if any(value is None for value in common_safe):raise ValueError("complete group partition")
    hidden,all_masks,worlds=[],[],[]
    offset=0
    for item in order:
        if item["phase"] not in ("old","train","validation"):
            raise ValueError("only exposed design phases")
        prefix="%s_%02d"%(item["phase"],item["index"])
        path=root/("inputs/worlds/"+prefix+".json.gz")
        if sha(path.read_bytes())!=item["sha256"]:
            raise ValueError("world identity")
        world=read_json(path);n=len(world["states"])
        previous=npz(root/("inputs/prior_f32_replay/"+prefix+".npz"))
        previous_v=read_json(root/("inputs/prior_f32_replay/"+prefix+".values.json.gz"))
        reference_forward=npz(root/("inputs/reference/"+prefix+".npz"))
        reference_values=read_json(root/("inputs/reference/"+prefix+".values.json.gz"))
        mask=np.asarray(world["masks"],dtype=bool)
        ref_actions=reference_forward["candidate_actions"].tolist()
        if not np.array_equal(np.where(mask,reference_forward["candidate_q"],-np.inf).argmax(1),ref_actions):
            raise ValueError("cached reference argmax")
        for i,state in enumerate(world["states"]):
            mass,bank,pub=feature_actor.represent(world["public"],state)
            cost["representation_calls"]+=1
            if cost["representation_calls"]>13452:raise ValueError("representation budget")
            if not (np.array_equal(mass,previous["mass"][i]) and np.array_equal(bank,previous["bank"][i])):
                raise ValueError("F32 carrier changed physical state representation")
            net=feature_actor.network
            h=np.tanh(net["w1"] @ np.r_[pub,mass,bank]+net["b1"])
            if not np.isfinite(h).all() or np.max(np.abs(h))>1:
                raise ValueError("hidden bounded by one required")
            hidden.append(np.r_[h,1.])
        all_masks.extend(world["masks"])
        laws,values={},{}
        for name in ("independent","learned"):
            law=prepare_law(world["raw_laws"][name],world["states"],world["masks"],cost)
            ref_v=list(map(F,reference_values[name]["candidate_values"]))
            par_v=list(map(F,reference_values[name]["parent_values"]))
            prior_v=list(map(F,previous_v[name]["v2_f32"]))
            verify_baseline(law,ref_actions,ref_v,cost)
            verify_baseline(law,saved_parent["parent_actions"][offset:offset+n].tolist(),par_v,cost)
            verify_baseline(law,previous["v2_f32_actions"].tolist(),prior_v,cost)
            laws[name]=law;values[name]={"reference":ref_v,"parent":par_v,"prior_v2_f32":prior_v}
        for i in range(n):
            safe=[]
            for action in map(int,np.flatnonzero(mask[i])):
                ok=True
                for name in ("independent","learned"):
                    cost["reference_safe_action_law_checks"]+=1
                    if cost["reference_safe_action_law_checks"]>161424:raise ValueError("safe action check budget")
                    ok &= action_q(laws[name],values[name]["reference"],i,action)>=values[name]["reference"][i]
                if ok:safe.append(action)
            stored=states_safe[offset+i]
            if safe!=stored["safe_reference"] or stored["reference_action"]!=ref_actions[i]:
                raise ValueError("retained reference safe sets differ")
        worlds.append({"prefix":prefix,"item":item,"world":world,"n":n,"offset":offset,
            "laws":laws,"values":values,"reference_actions":ref_actions,
            "prior_actions":previous["v2_f32_actions"].tolist()})
        offset+=n
    if offset!=13452 or cost["baseline_residual_rows"]!=80712:
        raise ValueError("complete reference proof inputs")
    H=np.asarray(hidden,dtype=np.float64);masks=np.asarray(all_masks,dtype=bool)
    with (out/"F32_HIDDEN.private.npz").open("xb") as stream:
        np.savez_compressed(stream,hidden49=H,masks=masks)
    problem=compile_problem(H,masks,choices,head(reference64),head(parent))
    if any(F(row["margin"])!=SOLVE_MARGIN for row in problem["rows"]):
        raise ValueError("every unsafe action must get the same positive storage margin")
    save_problem(out,problem)
    write_json(out/"PRE_SOLVER_RECEIPT.json",{"worlds":33,"states":13452,"groups":8202,
        "comparison_constraints":len(problem["rows"]),"solve_margin_exact":str(SOLVE_MARGIN),
        "head_center":"parent_f32 head","trust_center":"original reference_fp64 head",
        "representation":"original represent plus exact original single-state F32-carrier W1/b1 hidden operation sequence",
        "new_hidden_sha256":sha((out/"F32_HIDDEN.private.npz").read_bytes()),"cost":cost.copy()})
    cost["solver_calls"]=1
    with (out/"SOLVER.stdout").open("xb") as sout,(out/"SOLVER.stderr").open("xb") as serr:
        proc=subprocess.Popen([sys.executable,str(root/"source/solver_worker.py"),"--directory",str(out)],stdout=sout,stderr=serr)
        try:rc=proc.wait(timeout=protocol["solver_wall_seconds"])
        except subprocess.TimeoutExpired:
            proc.kill();rc=proc.wait()
            return {"status":"solver_timeout","returncode":rc,"cost":cost}
    if rc:return {"status":"solver_failed","returncode":rc,"cost":cost}
    solver=read_json(out/"SOLVER_RESULT.json")
    numeric=npz(out/"SOLVER_OUTPUT.npz")
    check=exact_check(problem,numeric["theta"],numeric["multipliers"],512)
    write_json(out/"CONTINUOUS_PRIMAL_DUAL_EXACT.json",check)
    if not (solver["success"] and check["primal_pass"] and check.get("fixed_problem_gap_le_1e_minus_8",False)):
        return {"status":"continuous_math_gate_failed","solver":solver,"continuous_exact_check":check,"cost":cost}
    continuous=copy.deepcopy(carrier)
    matrix=numeric["theta"].reshape(4,49)
    continuous["network"]["w2"]=matrix[:,:48].tolist()
    continuous["network"]["b2"]=matrix[:,48].tolist()
    write_json(out/"CONTINUOUS_MODEL.private.json.gz",continuous)
    raw,mapping=encode_f32(continuous)
    path=out/"CANDIDATE_FROZEN.safetensors"
    with path.open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    candidate=from_safetensors(carrier,path,sha(raw))
    rounded=head(candidate)
    errors=[abs(frac(a)-frac(b)) for a,b in zip(rounded,numeric["theta"])]
    if not (max(errors)<=MAX_CAST_ERROR and np.max(np.abs(numeric["theta"]))<8):
        raise ValueError("predeclared F32 half-ULP domain exceeded")
    bound=98*MAX_CAST_ERROR
    if not SOLVE_MARGIN-bound>=DEPLOY_MARGIN:
        raise ValueError("static rounding margin proof")
    deployment=dict(problem)
    deployment["rows"]=[{**row,"margin":str(DEPLOY_MARGIN),
        "k_exact":str(F(row["k_exact"])+SOLVE_MARGIN-DEPLOY_MARGIN)} for row in problem["rows"]]
    deployment["k"]=problem["k"]+float(SOLVE_MARGIN-DEPLOY_MARGIN)
    rounded_check=exact_check(deployment,rounded)
    rounded_check["declared_deployment_margin_exact"]=str(DEPLOY_MARGIN)
    rounded_check["continuous_solver_margin_exact"]=str(SOLVE_MARGIN)
    write_json(out/"ROUNDED_DEPLOYMENT_PRIMAL_EXACT.json",rounded_check)
    rounding={"maximum_actual_head_cast_error_exact":str(max(errors)),"head_words":196,
        "maximum_word_error_bound_exact":str(MAX_CAST_ERROR),"maximum_hidden_absolute_bound_exact":"1",
        "maximum_exact_score_difference_perturbation_bound":str(bound),
        "ideal_score_margin_after_bound_exact":str(SOLVE_MARGIN-bound),
        "required_deployment_margin_exact":str(DEPLOY_MARGIN),
        "proof":"Each Q is an affine 49-word readout; each terminal +/-tanh(z/2) is globally 1/2-Lipschitz in its 49-word logit. Every pair is bounded by 98 times max word error when |hidden|<=1. Actual FP64 original Actor still separately verified.",
        "not_claimed":"global optimality on the discrete F32 parameter lattice"}
    write_json(out/"ROUNDING_BOUND.json",rounding)
    frozen={"sha256":sha(raw),"bytes":len(raw),"path":path.name,"network_tensors":4,"network_words":4324,
        "tensor_map":mapping,"actor_predict_calls_before_freeze":0,"new_seed_draws":0,
        "physical_template_sha256":sha(canonical(physical_template(candidate))),
        "non_network_equal_to_parent":physical_template(candidate)==physical_template(parent),
        "utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write_json(out/"CANDIDATE_FREEZE.json",frozen)
    write_json(out/"CANDIDATE_MODEL.private.json.gz",candidate)
    if not rounded_check["primal_pass"]:
        return {"status":"rounded_deployment_math_gate_failed","solver":solver,"continuous_exact_check":check,
            "rounded_exact_check":rounded_check,"cost":cost,"candidate_freeze":frozen}
    actor=Actor(candidate)
    replay=out/"replay.private";replay.mkdir(exist_ok=False)
    reports=[]
    minimum_actual=None
    for stored in worlds:
        world,n,offset=stored["world"],stored["n"],stored["offset"]
        predictions=[]
        for state in world["states"]:
            predictions.append(actor.predict(world["public"],state))
            cost["actor_predict_calls"]+=1
            if cost["actor_predict_calls"]>13452:raise ValueError("Actor budget")
        q=np.asarray([row["q"] for row in predictions],dtype=np.float64)
        mask=np.asarray(world["masks"],dtype=bool)
        if q.shape!=(n,6) or not np.isfinite(q).all():raise ValueError("finite original Actor scores")
        actions=np.where(mask,q,-np.inf).argmax(1).tolist()
        unsafe=[]
        for i,action in enumerate(actions):
            safe=common_safe[offset+i]
            if action not in safe:unsafe.append(i)
            witness=states_safe[offset+i]["reference_action"]
            for bad in map(int,np.flatnonzero(mask[i])):
                if bad in safe:continue
                cost["actual_score_comparisons"]+=1
                if cost["actual_score_comparisons"]>80712:raise ValueError("actual score comparison budget")
                gap=F(float(q[i,witness]))-F(float(q[i,bad]))
                minimum_actual=gap if minimum_actual is None else min(minimum_actual,gap)
        with (replay/(stored["prefix"]+".npz")).open("xb") as stream:
            np.savez_compressed(stream,q=q,actions=np.asarray(actions),
                belief=np.asarray([p["belief"] for p in predictions]),logit=np.asarray([p["logit"] for p in predictions]))
        summaries,exact_values={},{}
        for name in ("independent","learned"):
            values=evaluate(stored["laws"][name],actions,cost,66,26904)
            summaries[name]={baseline:value_delta(values,base,world["root"])
                for baseline,base in stored["values"][name].items()}
            exact_values[name]={baseline:list(map(str,base)) for baseline,base in stored["values"][name].items()}
            exact_values[name]["candidate"]=list(map(str,values))
        write_json(replay/(stored["prefix"]+".values.json.gz"),exact_values)
        reports.append({"phase":stored["item"]["phase"],"index":stored["item"]["index"],"states":n,
            "unsafe_actions":unsafe,"changed_from_reference":sum(a!=b for a,b in zip(actions,stored["reference_actions"])),
            "changed_from_prior_v2_f32":sum(a!=b for a,b in zip(actions,stored["prior_actions"])),"laws":summaries})
    if (cost["representation_calls"]!=13452 or cost["actor_predict_calls"]!=13452
            or cost["fresh_value_passes"]!=66 or cost["fresh_value_updates"]!=26904):
        raise ValueError("complete original Actor/value verification")
    if active_profile()!=profile:raise ValueError("numeric profile changed after verification")
    safe=all(not row["unsafe_actions"] for row in reports)
    preserves=all(row["laws"][name]["reference"]["negative_states"]==0 for row in reports for name in ("independent","learned"))
    actual_margin=minimum_actual is not None and minimum_actual>=DEPLOY_MARGIN
    return {"status":"f32_robust_reference_preserving_candidate_verified" if safe and preserves and actual_margin else "actual_deployment_gate_failed",
        "cost":cost,"solver":solver,"continuous_exact_check":check,"rounded_exact_check":rounded_check,
        "rounding_bound":rounding,"candidate_freeze":frozen,"actual_all_actions_reference_safe":safe,
        "actual_minimum_witness_unsafe_score_margin_exact":str(minimum_actual),
        "actual_margin_ge_2_pow_minus_15":actual_margin,"all_state_values_ge_reference_both_laws":preserves,
        "worlds":reports,"scientific_seconds":time.monotonic()-start,
        "scope":"One previously exposed design33 F32 repair; no fresh generalization, native execution, or production deployment"}

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--root",required=True);parser.add_argument("--protocol-sha256",required=True)
    args=parser.parse_args();root=Path(args.root).resolve()
    raw=(root/"PROTOCOL_FROZEN.json").read_bytes()
    if sha(raw)!=args.protocol_sha256:raise ValueError("protocol digest")
    protocol=json.loads(raw)
    if str(root)!=protocol["fixed_root"]:raise ValueError("one fixed execution root")
    for name,key in (("SOURCE_MANIFEST.json","source_manifest_sha256"),("INPUT_MANIFEST.json","input_manifest_sha256"),("NUMERIC_PROFILE_FROZEN.json","numeric_profile_sha256")):
        if sha((root/name).read_bytes())!=protocol[key]:raise ValueError("manifest digest")
    verify_manifest(root,"SOURCE_MANIFEST.json");verify_manifest(root,"INPUT_MANIFEST.json")
    with (root/"SCIENTIFIC_CLAIM.json").open("x") as stream:
        stream.write(canonical({"protocol_sha256":args.protocol_sha256,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}).decode()+"\n")
        stream.flush();os.fsync(stream.fileno())
    out=root/"output";out.mkdir(exist_ok=False);start=time.monotonic()
    try:
        result=scientific(root,protocol,out)
        verify_manifest(root,"SOURCE_MANIFEST.json");verify_manifest(root,"INPUT_MANIFEST.json")
        result["frozen_source_and_inputs_unchanged_after_run"]=True
    except BaseException as exc:
        result={"status":"failed","error":str(exc),"traceback":traceback.format_exc()}
    result.update({"wall_seconds":time.monotonic()-start,"protocol_sha256":args.protocol_sha256})
    write_json(out/"RESULT.json",result)
    print({"status":result["status"],"wall_seconds":result["wall_seconds"],"result_sha256":sha((out/"RESULT.json").read_bytes())},flush=True)

if __name__=="__main__":main()
