#!/usr/bin/env python3
"""Offline source binding and recorded-summary consistency; no model/sample/proof execution."""
import argparse,collections,gzip,hashlib,json,math,os,subprocess
from fractions import Fraction as F
from pathlib import Path
SNAPSHOT="bf0c17bac93e3cabe991dc5b399316f579554117"
REMAINING_SHA256="2e47d9f106d51e4197e8b4893f21d80578e7d9213871cf5d2d91bdb08641800b"
PRIOR_LEDGER_SHA256="353d3f4e5db51fd7ffb79bafecad9079dd84721992f7866089aff85f5b0c8b69"
def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(p,v):p.write_bytes(canonical(v))
def close(a,b):return math.isclose(float(a),float(b),rel_tol=1e-12,abs_tol=2e-15)
def main():
    ap=argparse.ArgumentParser(description=__doc__);here=Path(__file__).resolve().parent
    ap.add_argument("--repo",type=Path,required=True,help="Local worktree or bare repo; lazy fetch disabled")
    ap.add_argument("--ledger",type=Path,default=here/"SOURCE_REVIEW_LEDGER.json")
    ap.add_argument("--remaining",type=Path,default=here.parent/"evidence/REMAINING_RESEARCH.jsonl.gz")
    ap.add_argument("--prior-ledger",type=Path,default=here.parent/"semantic_batch2/SOURCE_REVIEW_LEDGER.json")
    ap.add_argument("--output",type=Path,required=True,help="Fresh output directory")
    a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    env=os.environ.copy();env["GIT_NO_LAZY_FETCH"]="1"
    def git(*args):return subprocess.check_output(["git","-C",str(a.repo),*args],env=env)
    ledger=json.loads(a.ledger.read_bytes())
    if len({x["path"] for x in ledger})!=len(ledger):raise ValueError("duplicate ledger path")
    raws={};bindings=[]
    for row in ledger:
        oid=git("rev-parse",row["commit"]+":"+row["path"]).decode().strip();b=git("cat-file","blob",oid)
        computed=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
        good=(row["commit"]==SNAPSHOT and oid==computed==row["git_blob"] and len(b)==row["bytes"] and digest(b)==row["sha256"])
        bindings.append({"id":row["id"],"path":row["path"],"git_blob":oid,"sha256":digest(b),"bytes":len(b),"matched":good})
        if not good:
            save(a.output/"SOURCE_BINDING_VERIFICATION.json",{"bindings":bindings,"all_matched":False})
            raise ValueError("source identity failed: "+row["path"])
        raws[row["id"]]=b
    save(a.output/"SOURCE_BINDING_VERIFICATION.json",{"snapshot":SNAPSHOT,"source_records":len(ledger),
        "source_bytes":sum(x["bytes"] for x in bindings),"all_matched":True,"git_lazy_fetch_enabled":False,"bindings":bindings})
    rb=a.remaining.read_bytes();pb=a.prior_ledger.read_bytes()
    if digest(rb)!=REMAINING_SHA256 or digest(pb)!=PRIOR_LEDGER_SHA256:raise ValueError("prior coverage identity")
    initial=[json.loads(x) for x in gzip.decompress(rb).splitlines()];paths={x["path"] for x in initial}
    if len(paths)!=len(initial):raise ValueError("duplicate remainder path")
    previous={x["path"] for x in json.loads(pb) if x["review_level"].startswith("semantic_")}&paths
    touched={x["path"] for x in ledger if x["review_level"].startswith("semantic_")}
    new=(touched&paths)-previous
    remaining=[x for x in initial if x["path"] not in previous|touched]
    payload=b"".join((json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode() for x in remaining)
    (a.output/"REMAINING_RESEARCH_AFTER_BATCH3.jsonl.gz").write_bytes(gzip.compress(payload,mtime=0))
    save(a.output/"SCOPE.json",{"snapshot":SNAPSHOT,"initial_remaining_paths":len(initial),
        "initial_remaining_unique_blobs":len({x["git_blob"] for x in initial}),"prior_new_semantic_paths_from_initial":len(previous),
        "this_batch_source_records":len(ledger),"this_batch_review_levels":dict(sorted(collections.Counter(x["review_level"] for x in ledger).items())),
        "this_batch_newly_touched_paths_from_initial":len(new),"this_batch_previously_touched_or_outside_remainder":sorted(touched-paths),
        "this_batch_selected_only_new_paths":sorted(x["path"] for x in ledger if x["review_level"]!="semantic_full_text" and x["path"] in new),
        "remaining_without_new_semantic_read":len(remaining),"remaining_is_not_claimed_full_semantic_coverage":True,
        "initial_remaining_sha256":REMAINING_SHA256,"prior_ledger_sha256":PRIOR_LEDGER_SHA256,
        "source_byte_binding_does_not_establish_execution_or_scientific_truth":True})
    data={sid:json.loads(raws[sid]) for sid in ("S09","S10","S12","S17","S18","S19","S20","S21","S22","S23","S24","S25","S26")}
    checks=[]
    def check(name,passed,details=None):checks.append({"name":name,"passed":bool(passed),"details":details})
    result,protocol,post=data["S09"],data["S10"],data["S12"]
    norms={k:F(v) for k,v in result["stored_delta_L2_squared"].items()}
    check("exact_disjoint_block_norm_addition",norms["composed"]==norms["Q46"]+norms["B17"] and norms["composed"]<1,{k:str(v) for k,v in norms.items()})
    check("frozen_evaluator_and_wrapper_source",
        protocol["evaluator_source"]=={"bytes":len(raws["S16"]),"sha256":digest(raws["S16"])}
        and protocol["cost_wrapper_source"]=={"bytes":len(raws["S11"]),"sha256":digest(raws["S11"])}
        and result["source"]==protocol["evaluator_source"])
    check("posthoc_source_result_binding",post["source_RESULT_sha256"]==digest(raws["S09"]))
    check("candidate_and_norm_protocol_binding",
        result["candidate_canonical_json_sha256"]==protocol["candidate_canonical_json_sha256"]
        and norms["composed"]==F(protocol["expected_norm_squared"])
        and result["changed_F64_words"]=={"Q46":46,"B17":17,"composed":63})
    c=result["counts"]
    check("composition_call_arithmetic",c["worlds_completed"]==128 and c["complete_world_PMFs"]==256
        and c["E6_flow_Actor_calls"]+c["E6_diagnostic_Actor_calls"]==c["E6_complete_Actor_calls"]==1395
        and c["composed_flow_Actor_calls"]+c["composed_diagnostic_Actor_calls"]==c["composed_complete_Actor_calls"]==1395
        and c["E6_complete_Actor_calls"]+c["composed_complete_Actor_calls"]==c["complete_Actor_calls"]==2790)
    check("composition_selected_aggregate_counts",
        len(result["actual_action_changes"])==post["union_support_action_changes"]==34
        and len(result["unexpected_action_changes"])==post["additional_union_action_changes"]==26
        and not result["missing_or_different_expected_changes"]
        and len(result["new_candidate_states"])==post["new_candidate_states"]==9
        and len(result["removed_parent_states"])==post["removed_parent_states"]==36
        and len(result["worlds_with_nonzero_joint_PMF_interaction"])==post["worlds_with_nonzero_joint_PMF_interaction"]==23
        and len(result["worlds_with_any_composed_metric_regression"])==len(post["regressions_by_world"])==8,
        "Array counts only; no independent state/PMF reconstruction")
    exact={k:F(v) for k,v in result["factorial_metric_interaction"].items()}
    check("exact_factorial_J_identity",exact["J"]==exact["mean"]-exact["risk"]/4-exact["calls"]/100)
    gains=result["improvements_display"]
    good=all(close(g["J"],g["mean"]+g["risk_reduction"]/4+g["calls_reduction"]/100) for g in gains.values())
    for key,signed in (("mean","mean"),("risk","risk_reduction"),("calls","calls_reduction"),("J","J")):
        v=gains["composed"][signed]-gains["Q46"][signed]-gains["B17"][signed]
        if key in ("risk","calls"):v=-v
        good=good and close(v,exact[key])
    check("rounded_display_consistency_only",good,{"relative_tolerance":1e-12,"absolute_tolerance":2e-15,"exact_PMFS_recomputed":False})
    check("positive_single_edits_do_not_pass_joint_mean",
        gains["Q46"]["mean"]>0 and gains["B17"]["mean"]>0 and gains["composed"]["mean"]<0
        and gains["composed"]["J"]>0 and not post["four_metric_TRAIN_quality_condition_passed"])
    check("composition_no_new_sample_or_adoption",
        all(result[k]==0 for k in ("new_holdout_reads","new_worlds","new_training_steps","new_HIA_calls"))
        and not result["population_quality_proven"] and not result["production_adoption"])
    cost=data["S17"]
    check("composition_cost_components",cost["exit_code"]==0 and not cost["forced_owned_group_kill"]
        and close(cost["child_total_CPU_seconds"],cost["child_user_CPU_seconds"]+cost["child_system_CPU_seconds"]))
    root,outer,aux,raw=data["S24"],data["S23"],data["S22"],data["S25"]
    identity={"bytes":len(raws["S24"]),"sha256":digest(raws["S24"])}
    check("root_result_receipt_binding",outer["worker_result"]==identity and aux["sources"]["worker"]==identity
        and raw["producer_result"]==identity and aux["sources"]["process"]=={"bytes":len(raws["S23"]),"sha256":digest(raws["S23"])})
    n,submit=root["counts"]["worlds_complete"],root["counts"]["root_submit_worlds"];predictions=n+4*submit
    check("root_record_count_arithmetic",n==32768 and submit==23374 and predictions==126264
        and predictions==raw["full_saved_prediction_records"] and predictions*50==raw["F64_words_decoded"]==6313200
        and 2*submit==raw["saved_endpoint_records"]==46748 and 6*n==root["counts"]["rng_choices"]==196608
        and (8*7+2*6)*n==2228224,"Recorded summary identities; no raw-observation/statistical recurrence replay")
    ratios=[]
    for row in aux["rows"]:
        label=row["label"];measured=F(root["Actor_counts"][label+"_predict_CPU_ns"],10**9*n)
        good=measured==F(row["child_predict_CPU_per_OOD_world_exact"]);ratio=row["conditional_beta_break_even_exact"]
        good=good and ((ratio is None and not row["registered_beta_lower_applicable"])
            or (ratio is not None and F(ratio)==F(1,10000)/measured))
        ratios.append({"label":label,"per_world_CPU_seconds_exact":str(measured),"beta_cost_ratio":ratio,
            "matched":good,"is_future_cost_upper_bound":False})
    check("auxiliary_cost_arithmetic_not_future_bounds",all(x["matched"] for x in ratios),ratios)
    check("root_preserved_scope",root["completed"] and root["conditional_model_passes"]==3
        and root["fixed_endpoint_only"] and not root["pass_latching"] and not root["production_eligible"]
        and not root["external_population_provenance_verified"] and not root["all_world_implementation_domain_proved"]
        and outer["successful_complete_process"] and outer["returncode"]==0 and not outer["wall_timeout"])
    native,integration,io=data["S21"],data["S20"],data["S19"];nc=native["counters"];ic=integration["checks"];gc=integration["graph_counts"]
    check("native_saved_replay_count_arithmetic",nc["saved_phase0_calls"]==n and nc["saved_phase1_calls"]==4*submit
        and nc["saved_phase0_calls"]+nc["saved_phase1_calls"]+nc["boundary_calls"]==nc["actual_native_calls"]==127458
        and native["raw_calls"]["bytes"]==8*8*nc["actual_native_calls"]
        and all(native[k]==0 for k in ("new_model_calls","new_worlds","new_random_draws","new_quality_alpha")))
    check("integration_count_and_result_binding",integration["completed"] and integration["failure"] is None
        and io["completed"] and io["exit_code"]==0
        and io["worker_result"]=={"bytes":len(raws["S20"]),"sha256":digest(raws["S20"])}
        and ic["graph_queries"]==gc["graph_queries"]==80 and ic["parent_SUBMIT_queries"]==42
        and 80+4*42==integration["actual_native_calls"]==ic["full_output_pairs_exact"]==248
        and ic["F64_word_pairs_exact"]==50*248 and integration["native_call_records"]["bytes"]==7*8*248
        and gc["encoder_invocations_source_bound"]==80+42
        and all(integration[k]==0 for k in ("new_worlds","new_endpoints","new_training","new_quality_alpha")))
    totals=data["S18"]
    check("known_native_costs_include_failed_build",totals["included_failed_build"]
        and totals["whole_child_costs"]["build_process_v1"]["exit_code"]==1
        and close(sum(x["CPU_seconds"] for x in totals["whole_child_costs"].values()),totals["known_total_child_CPU_seconds"]))
    output={"schema":"hepta.repository-semantic-batch3-summary-consistency.v1",
        "all_checks_passed":all(x["passed"] for x in checks),"checks":checks,
        "new_model_runs":0,"new_PMF_solves":0,"new_worlds":0,"new_HIA_calls":0,"new_proof_queries":0,
        "original_statistics_replayed":False,"compiled_ELF_refinement_proved_here":False,
        "scientific_results_are_existing_frozen_records":True}
    save(a.output/"OBSERVATION_CHECKS.json",output)
    print(json.dumps({"source_records":len(ledger),"new_remainder_paths":len(new),
        "remaining_no_new_semantic":len(remaining),"checks":len(checks),"all_checks_passed":output["all_checks_passed"]},sort_keys=True))
    if not output["all_checks_passed"]:raise SystemExit(1)
if __name__=="__main__":main()
