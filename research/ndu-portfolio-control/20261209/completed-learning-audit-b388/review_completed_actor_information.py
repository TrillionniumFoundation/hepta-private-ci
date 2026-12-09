"""Independent actual-journal and retained-array review; zero neural execution."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np


BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / "ndu-dynamic-actor-learning"
EVIDENCE = BASE / "runtime_observation_20261209/actor-study-ai395-v1"
METRICS = ("joint", "marginal", "mean_service_credits", "mean_path_cpu_seconds", "mean_path_wall_seconds")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def check(value, message):
    if not value:
        raise ValueError(message)


def training_case(protocol, index, rep):
    def seed(role, address, purpose, replicate=0, particle=0, step=0):
        return int(identity([protocol["schema"], role, address, purpose, replicate, particle, step])[:16], 16) % 2**63
    value = {"role": "TRAIN", "index": index, "training_replicate": rep, "mask": index % 15 + 1,
        "fit_input_index": index % 30, "input_seed": seed("FIT_INPUT", index % 30, "input"),
        "target_seeds": [seed("TRAIN", index, "target", rep, i) for i in range(2)],
        "particles": [{"index": i, "actor_seeds": [seed("TRAIN", index, "actor", rep, i, t) for t in range(3)],
            "core_seeds": [seed("TRAIN", index, "core", rep, i, t) for t in range(3)],
            "emission_seed": seed("TRAIN", index, "emission", rep, i)} for i in range(4)]}
    return identity(value)


def fixed_words():
    result = []
    def visit(prefix, spent):
        result.append([*prefix, "stop"])
        if len(prefix) < 3:
            for name, fee in zip(("shared", "image", "audio", "video", "text", "verify"), (40,25,25,25,25,30), strict=True):
                if spent + fee + 55 <= 190 and not (prefix and prefix[-1] == name == "verify"):
                    visit((*prefix, name), spent + fee)
    visit((), 10)
    check(len(result) == 247 and len({tuple(x) for x in result}) == 247, "Fixed family differs")
    return result


def preconfirmation(final_journal=False):
    p, m = read(SOURCE / "PROTOCOL.json"), read(SOURCE / "SOURCE_MANIFEST.json")
    for name, digest in m["files"].items():
        check(sha(SOURCE / name) == digest, "Changed original source: " + name)
    source_sha = sha(SOURCE / "SOURCE_MANIFEST.json")
    check(source_sha == "401e9b1136a7fa33415df3fd7db5699b9ac518ced99a00615ef98a760199b4dc", "Unexpected source")
    registration, platform = read(SOURCE / "REGISTRATION.json"), read(EVIDENCE / "PLATFORM_REGISTRATION.json")
    frozen, selection = read(EVIDENCE / "freeze/FROZEN.json"), read(EVIDENCE / "freeze/FIT_SELECTION.json")
    pins = frozen["source_pins"]
    check(pins["source_manifest_sha256"] == platform["source_manifest_sha256"] == source_sha
          and pins["protocol_sha256"] == registration["protocol_sha256"] == sha(SOURCE / "PROTOCOL.json")
          and pins["population_sha256"] == registration["population_sha256"] == platform["registered_population_sha256"]
          and sha(EVIDENCE / "ENTRY.py") == platform["entry_sha256"], "Source/population/dispatcher binding differs")
    runs = [f"{profile}-seed{rep}" for profile, rep in itertools.product(p["information_profiles"],p["training_replicates"])]
    endpoints = ["ancestor-"+name for name in p["information_profiles"]] + runs + ["FIT-selected-fixed-word"]
    pre = {f"FIT/group-{i:03d}" for i in range(62)} | {f"TRAIN/{run}/{i}" for run in runs for i in range(8)}
    confirm = {f"CONFIRMATION/{name}/{i}" for name in endpoints for i in range(2)}
    check(set(frozen["all_preconfirmation_shards"]) == pre and len(pre) == 94
          and frozen["complete_fixed_candidates"] == 247 and frozen["complete_fixed_FIT_cases"] == 7410
          and frozen["fixed_FIT_paths"] == 29640 and frozen["actual_optimizer_updates"] == 480
          and frozen["before_any_confirmation"] and not frozen["selection_used_confirmation"], "94 complete denominator differs")
    check([x["run_id"] for x in frozen["trained_endpoints"]] == runs
          and p["gradient_enabled_blocks"] == 59 and p["optimized_parameter_blocks"] == 4
          and p["optimized_parameter_scalars"] == 388103, "Actor optimization population differs")
    finals = []
    for row in frozen["trained_endpoints"]:
        run = row["run_id"]
        folder = EVIDENCE / "blocks/TRAIN" / run / "7"
        final, result, restored = [read(folder/name) for name in ("FINAL.json","RESULTS.json","RESTORED.json")]
        check(sha(folder/"FINAL.json") == result["final_receipt_sha256"] == row["final_receipt_sha256"]
              and sha(folder/"RESULTS.json") == row["result_sha256"] == frozen["all_preconfirmation_shards"][f"TRAIN/{run}/7"]["result_sha256"]
              and final["sha256"] == result["final_checkpoint_sha256"] == row["final_checkpoint_sha256"]
              and sha(folder/"RESTORED.json") == result["restored_receipt_sha256"], "Original final receipt binding differs")
        check(final["completed_updates"] == result["completed_updates"] == 120
              and len(final["optimizer_step_counts"]) == 4 and all(n.startswith("actor.") for n in final["optimizer_step_counts"])
              and set(final["optimizer_step_counts"].values()) == {120}
              and final["optimizer_step_counts"] == restored["optimizer_step_counts"] and restored["same_actual_state"]
              and restored["model_sha256"] == row["model_sha256"]
              and restored["completed_case_ids"] == [training_case(p,i,int(run.split("-seed")[1])) for i in range(120)],
              "The actual full120-update actor prefix differs")
        check(result["status"] == "complete_training_block" and result["actual_optimizer_updates"] == result["actual_autograd_calls"] == 15
              and len(result["updates"]) == 15 and [x["case_id"] for x in result["updates"]] == restored["completed_case_ids"][-15:]
              and result["ancestor_frozen_generator_sha256"] == frozen["ancestor_frozen_generator_sha256"], "Final shard/generator differs")
        finals.append({**row,"completed_updates":120,"actual_optimized_actor_blocks":4,
                       "restore_receipt_sha256":sha(folder/"RESTORED.json"),"tensor_tree_sha256":final["tensor_tree_sha256"]})
    means, words = selection["all_fit_mean_joint_risks"], fixed_words()
    winner = min(range(247),key=lambda i:(means[i],i))
    check(len(means)==247 and all(math.isfinite(x) for x in means) and selection["candidate_count"]==247
          and selection["complete_cases_per_candidate"]==30 and selection["selected_index"]==winner
          and selection["selected_actions"]==words[winner] and not selection["selection_used_TEST"]
          and not selection["population_optimality_or_confirmed_dynamic_gain_claimed"]
          and sha(EVIDENCE/"freeze/FIT_SELECTION.json")==frozen["fit_selection_sha256"], "All247 FIT selection differs")
    journal_name="DISPATCH_JOURNAL.jsonl" if final_journal else "DISPATCH_JOURNAL_PRE_ANALYSIS.jsonl"
    journal=[json.loads(s) for s in (EVIDENCE/journal_name).read_text().splitlines()]
    check([r["sequence"] for r in journal]==list(range(1,len(journal)+1)),"Journal order differs")
    launches=[r for r in journal if r["event"]=="launch_once"]
    terminals=[r for r in journal if r["event"]=="terminal"]
    freezes=[r for r in journal if r["event"]=="all_94_complete_and_global_freeze_verified"]
    check(len(launches)==len(terminals)==108 and len(freezes)==1
          and {r["job_id"] for r in launches}=={r["job_id"] for r in terminals}==pre|confirm
          and all(r["state"]=="complete" and r["scientific_complete"] for r in terminals),"Actual108 jobs differ")
    started,done=({r["job_id"]:r for r in rows} for rows in (launches,terminals))
    event=freezes[0]; last=max(done[n]["observed_unix"] for n in pre); first=min(started[n]["start_unix"] for n in confirm)
    check(last<event["observed_unix"]<first and event["freeze_sha256"]==sha(EVIDENCE/"freeze/FROZEN.json")
          and event["FIT_selection_sha256"]==sha(EVIDENCE/"freeze/FIT_SELECTION.json"),"Confirmation preceded actual94 freeze")
    for run in runs:
        for i in range(1,8):
            check(done[f"TRAIN/{run}/{i-1}"]["observed_unix"]<started[f"TRAIN/{run}/{i}"]["start_unix"],"Training predecessor not complete")
    audit={"source_manifest_sha256":source_sha,"source_members_rehashed":len(m["files"]),
        "freeze_sha256":sha(EVIDENCE/"freeze/FROZEN.json"),"selection_sha256":sha(EVIDENCE/"freeze/FIT_SELECTION.json"),
        "journal_file":journal_name,"journal_sha256":sha(EVIDENCE/journal_name),"complete_original_jobs":108,
        "complete_preconfirmation_shards":94,"complete_confirmation_shards_after_freeze":14,
        "last_preconfirmation_terminal_unix":last,"freeze_verified_unix":event["observed_unix"],"first_confirmation_start_unix":first,
        "strict_actual_order_and_all_training_chain_orders_verified":True,"four_actual_final_receipts":finals,
        "all247_FIT_means_retained":True,"selected_actions":words[winner],"selected_index":winner,"selected_FIT_mean_joint":means[winner],
        "FIT_all7410_case_means_recomputed_locally":False,"full_large_model_tensors_or_raw_media_recomputed_locally":False,
        "review_neural_executions":0}
    return {"audit":audit,"protocol":p,"frozen":frozen,"selection":selection,"runs":runs,"endpoints":endpoints,"jobs":pre|confirm}


def full(prior):
    analysis = EVIDENCE / "analysis"
    result,execution=read(analysis/"RESULTS.json"),read(EVIDENCE/"EXECUTION.json")
    p,frozen,endpoints=prior["protocol"],prior["frozen"],prior["endpoints"]
    complete={r["job_id"]:r for r in result["complete_jobs"]}
    check(result["status"]=="complete_registered_descriptive_study" and set(complete)==prior["jobs"] and len(complete)==108
          and not result["failed_jobs"] and not result["missing_jobs"] and result["source_pins"]==frozen["source_pins"],"Final complete population differs")
    check(execution["complete"] and execution["analysis_exit_code"]==0
          and execution["analysis_result_sha256"]==sha(analysis/"RESULTS.json")
          and set(execution["jobs"])==prior["jobs"] and all(x["state"]=="complete" for x in execution["jobs"].values()),"Execution/result binding differs")
    check(result["arrays_sha256"]==sha(analysis/"ALL_ENDPOINTS_AND_BOOTSTRAP.npz")
          and result["all_frozen_before_confirmation_sha256"]==prior["audit"]["freeze_sha256"]
          and result["fit_selection_sha256"]==prior["audit"]["selection_sha256"] and result["fit_selection"]==prior["selection"],"Retained arrays/freeze differs")
    for name,row in frozen["all_preconfirmation_shards"].items():
        check(complete[name]["result_sha256"]==row["result_sha256"] and complete[name]["inventory_sha256"]==row["inventory_sha256"],"Preconfirmation changed after freeze")
    totals=result["actual_complete_shard_totals"]
    check(totals["complete_student_paths"]==34920 and totals["media_files"]==139680
          and totals["actual_optimizer_updates"]==totals["actual_autograd_calls"]==480,"Complete path/update totals differ")
    check([r["endpoint"] for r in result["endpoints"]]==endpoints and set(result["endpoint_model_sha256"])==set(endpoints)
          and result["frozen_generator_sha256"]==frozen["ancestor_frozen_generator_sha256"],"Endpoint population differs")
    for row in frozen["trained_endpoints"]:
        check(result["endpoint_model_sha256"][row["run_id"]]==row["model_sha256"],"Endpoint selection changed")
    for name in ("ancestor-input_history","ancestor-live_state","FIT-selected-fixed-word"):
        check(result["endpoint_model_sha256"][name]==p["ancestor_full_imported_state_sha256"],"Ancestor baseline changed")
    check(not result["endpoint_selection_on_confirmation_performed"] and not result["familywise_policy_improvement_claimed"]
          and not result["fixed_family_population_optimality_claimed"] and not result["broad_training_seed_uncertainty_estimated"],"Inference scope overstated")
    with np.load(analysis/"ALL_ENDPOINTS_AND_BOOTSTRAP.npz",allow_pickle=False) as a:
        check(set(a.files)=={f"endpoint_{i:02d}" for i in range(7)}|{"common_stratified_bootstrap_indices"},"Array population differs")
        arrays={name:a[f"endpoint_{i:02d}"] for i,name in enumerate(endpoints)}; indices=a["common_stratified_bootstrap_indices"]
    check(indices.dtype==np.int64 and np.array_equal(indices,np.random.default_rng(p["bootstrap_seed"]).integers(0,8,size=(2000,15,8))),"Shared bootstrap does not regenerate")
    check(all(a.shape==(15,8,5) and a.dtype==np.float64 and np.isfinite(a).all() for a in arrays.values()),"Complete seven120-case arrays missing")
    errors=[]
    def match(a,b):
        delta=abs(float(a)-float(b));errors.append(delta);check(delta<=1e-12,"Independent arithmetic discrepancy exceeds1e-12")
    for row in result["endpoints"]:
        a=arrays[row["endpoint"]]
        for c,metric in enumerate(METRICS):
            match(math.fsum(map(float,a[:,:,c].flat))/120,row["uniform_mask_means"][metric])
            for mask in range(15):
                check(row["by_mask"][mask]["mask"]==mask+1,"Mask order differs")
                match(math.fsum(map(float,a[mask,:,c]))/8,row["by_mask"][mask][metric])
    pairs=[("primary_live_minus_input_history",f"live_state-seed{rep}",f"input_history-seed{rep}") for rep in p["training_replicates"]]
    pairs += [("trained_minus_own_ancestor_policy",run,"ancestor-"+run.split("-seed")[0]) for run in prior["runs"]]
    pairs += [("policy_minus_FIT_selected_complete_word_family",name,"FIT-selected-fixed-word") for name in endpoints[:-1]]
    check(len(result["comparisons"])==60 and {(r["family"],r["left"],r["right"],r["metric"]) for r in result["comparisons"]}
          =={(fam,left,right,metric) for fam,left,right in pairs for metric in METRICS},"Registered comparison omitted")
    for row in result["comparisons"]:
        c=METRICS.index(row["metric"]);d=arrays[row["left"]][:,:,c]-arrays[row["right"]][:,:,c]
        match(math.fsum(map(float,d.flat))/120,row["mean_left_minus_right"])
        for mask in range(15):match(math.fsum(map(float,d[mask]))/8,row["mask_mean_differences"][mask])
        distribution=sorted(math.fsum(float(d[m,int(i)]) for m in range(15) for i in draw[m])/120 for draw in indices)
        for prob,claimed in zip((.025,.975),row["nominal_percentile_95_interval"],strict=True):
            position=prob*(len(distribution)-1);lo=math.floor(position)
            match(distribution[lo]+(position-lo)*(distribution[lo+1]-distribution[lo]),claimed)
        check(row["fixed_mask_weights"]==["1/15"]*15 and row["descriptive_not_familywise_confirmatory"]
              and row["physical_time_scheduler_dependence_not_removed_by_pairing"]==row["metric"].endswith("seconds"),"Bootstrap/cost scope differs")
    return {"status":"complete_original_population_and_all60_numeric_comparisons_verified","preconfirmation":prior["audit"],
        "evidence_sha256":{n:sha(EVIDENCE/n) for n in ("analysis/RESULTS.json","analysis/ALL_ENDPOINTS_AND_BOOTSTRAP.npz","EXECUTION.json","DISPATCH_JOURNAL.jsonl")},
        "actual_complete_shard_totals":totals,"independent_numeric_reconstruction":{"endpoint_means":35,"endpoint_mask_means":525,
            "paired_comparisons":60,"paired_mask_differences":900,"nominal_intervals":60,"bootstrap_replicates_each":2000,
            "same_bootstrap_indices_regenerated":True,"max_absolute_discrepancy":max(errors),"absolute_tolerance":1e-12,
            "author_analysis_functions_called":False},
        "all_original_endpoint_means":result["endpoints"],"all_original60_descriptive_comparisons":result["comparisons"],
        "scope":{"actor_endpoints":4,"optimized_actor_blocks_each":4,"requires_grad_blocks_not_equal_to_optimized_blocks":59,
            "actor_updates_each":120,"confirmation_cases_each":120,"new_neural_reviewer_executions":0,
            "actual_tensor_model_reload_or_native_media_rederivation_by_reviewer":False,
            "full_raw_scientific_audit_done_by_original_analyzer_not_repeated_locally":True,
            "live_contrast_includes_representation_and_computation_not_only_stochastic_information":True,
            "bootstrap_is_frozen_endpoint_case_uncertainty_not_retraining_uncertainty":True,
            "familywise_dynamic_gain_natural_generalization_or_global_NDU_claimed":False}}


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--complete",action="store_true");args=parser.parse_args()
    prior=preconfirmation(args.complete)
    value=full(prior) if args.complete else {"status":"actual108_journal_all94_freeze_and_four120_actor_endpoints_verified",
        "preconfirmation":prior["audit"],"all60_analysis_not_yet_reviewed":True}
    path=Path(__file__).parent/("ACTOR_COMPLETED_STUDY_INDEPENDENT_REVIEW.json" if args.complete else "ACTOR_PRECONFIRMATION_ACTUAL_REVIEW.json")
    with path.open("x") as handle:json.dump(value,handle,indent=2,sort_keys=True,allow_nan=False);handle.write("\n")
    print(json.dumps({"output":str(path),"sha256":sha(path),"status":value["status"]}))


if __name__=="__main__":main()
