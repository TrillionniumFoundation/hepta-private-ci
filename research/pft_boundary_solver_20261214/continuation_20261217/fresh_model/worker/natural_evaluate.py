"""Evaluate a hash-sealed selection. This module imports no fitting/selection code."""
import json
import pathlib
import time
import numpy as np
from natural_protocol import PROFILE,PROTOCOL_GIT_BLOB,SCIENTIFIC_TOKEN_UPPER_BOUND
from natural_runtime import (sha,array_sha,create_json,save_npz,verify_sources,input_manifest,
 load_split,set_threads,load_model,Observer,ParentIdentity,measures,common_parser)

def uniform_indices(length,count):
    if count<2 or length<count:
        raise ValueError("invalid audit subset")
    return np.asarray([j*(length-1)//(count-1) for j in range(count)],dtype=np.int64)

def trajectory(observer,context,stage,eos):
    prefix=list(map(int,context)); generated=[]
    for _ in range(12):
        _,z=observer.collect(np.asarray([prefix],dtype=np.int64),stage,batch_size=1)
        token=int(np.argmax(z[0]))
        generated.append(token)
        prefix.append(token)
        if token in eos:
            break
    return generated

def frozen_delta(root,selection,method,shape):
    if method=="parent" or (method in ("D","B") and selection["chosen"][method]=="parent"):
        return np.zeros(shape,dtype=np.float64),None
    if method=="C":
        record=selection["control"]
    else:
        matches=[r for r in selection["records"] if r["id"]==selection["chosen"][method]]
        if len(matches)!=1 or not matches[0]["eligible"]:
            raise ValueError("invalid selected candidate")
        record=matches[0]
    artifact=record["artifact"]
    name=artifact["file"]
    if pathlib.Path(name).name!=name:
        raise ValueError("invalid artifact path")
    path=pathlib.Path(root)/name
    if sha(path)!=artifact["sha256"]:
        raise ValueError("candidate artifact hash mismatch")
    with np.load(path,allow_pickle=False) as data:
        if not np.array_equal(data["classes"],selection["classes"]):
            raise ValueError("candidate writable rows mismatch")
        delta=data["delta"].copy()
        installed=data["installed_delta"].copy()
    if delta.shape!=shape or array_sha(installed)!=record["installation"]["installed_delta_sha256"]:
        raise ValueError("candidate installed update mismatch")
    return delta,record["installation"]["installed_delta_sha256"]

def run(args):
    started=time.perf_counter()
    set_threads()
    sources=verify_sources(args.source_manifest)
    selection_path=pathlib.Path(args.selection)
    if sha(selection_path)!=args.selection_sha256:
        raise ValueError("selection pin mismatch")
    selection=json.loads(selection_path.read_text())
    if selection["profile"]!=PROFILE or selection["protocol_blob"]!=PROTOCOL_GIT_BLOB:
        raise ValueError("selection profile mismatch")
    if selection["sources"]!=sources or not selection["no_final_test_loaded"]:
        raise ValueError("selection source/stage mismatch")
    if selection["input_manifest_sha256"]!=args.input_manifest_sha256:
        raise ValueError("selection input pin mismatch")
    inputs=input_manifest(args.inputs,args.input_manifest_sha256)
    out=pathlib.Path(args.out); out.mkdir(parents=True,exist_ok=False)
    create_json(out/"EVALUATION_STARTED.json",{"selection_sha256":args.selection_sha256,
      "sources":sources,"input_manifest_sha256":args.input_manifest_sha256,
      "selection_verified_before_test_load":True})
    test={role:load_split(args.inputs,inputs,role+"_test") for role in ("adaptation","protection")}
    model,model_meta=load_model(args)
    if model_meta["parent_parameter_sha256"]!=selection["model"]["parent_parameter_sha256"]:
        raise ValueError("evaluation parent differs from fitting parent")
    observer=Observer(model)
    classes=np.asarray(selection["classes"],dtype=np.int64)
    identity=ParentIdentity(model,classes)
    shape=(model.config.hidden_size,len(classes))
    generation_indices=uniform_indices(len(test["protection"]["labels"]),32)
    audit_indices=uniform_indices(len(test["adaptation"]["labels"]),16)
    configured_eos=model.config.eos_token_id
    eos=set() if configured_eos is None else ({int(configured_eos)} if isinstance(configured_eos,int) else set(map(int,configured_eos)))
    results={}
    arrays={}
    parent_logits=None
    parent_sequences=None
    arm_costs={}
    for method in ("parent","D","B","C"):
        arm_started=time.perf_counter()
        delta,installed_hash=frozen_delta(selection_path.parent,selection,method,shape)
        with identity.install(delta) as (installed,installation):
            if installed_hash is not None and array_sha(installed)!=installed_hash:
                raise ValueError("physical evaluation update differs from frozen installation")
            _,adapt_z=observer.collect(test["adaptation"]["contexts"],method+"_adaptation_test")
            _,protect_z=observer.collect(test["protection"]["contexts"],method+"_protection_test")
            if method=="parent":
                parent_logits=protect_z.copy()
            adaptation,adapt_arrays=measures(adapt_z,test["adaptation"]["labels"])
            protection,protect_arrays=measures(protect_z,test["protection"]["labels"],parent_logits)
            for key,value in adapt_arrays.items():
                arrays[method+"_adaptation_"+key]=value
            for key,value in protect_arrays.items():
                arrays[method+"_protection_"+key]=value

            sequences=[trajectory(observer,test["protection"]["contexts"][i],method+"_generation",eos)
                       for i in generation_indices]
            if method=="parent":
                parent_sequences=sequences
            divergence=[]
            for reference,current in zip(parent_sequences,sequences):
                if reference==current:
                    divergence.append(None)
                else:
                    common=min(len(reference),len(current))
                    divergence.append(next((j for j in range(common) if reference[j]!=current[j]),common))
            audit_contexts=test["adaptation"]["contexts"][audit_indices]
            _,batch1=observer.collect(audit_contexts,method+"_audit_batch1",batch_size=1)
            _,batch16=observer.collect(audit_contexts,method+"_audit_batch16",batch_size=16)
            main=adapt_z[audit_indices]
            audit={"indices":audit_indices.tolist(),"independent_batch1_executed":True,
              "independent_batch16_executed":True,"next_token_only":True,
              "main_batch_starts":((audit_indices//16)*16).tolist(),
              "batch1_vs_batch16_top1_changes":int(np.sum(batch1.argmax(1)!=batch16.argmax(1))),
              "batch16_vs_main_top1_changes":int(np.sum(batch16.argmax(1)!=main.argmax(1))),
              "batch1_vs_batch16_maximum_abs_logit_difference":float(np.max(np.abs(batch1.astype(np.float64)-batch16))),
              "batch16_vs_main_maximum_abs_logit_difference":float(np.max(np.abs(batch16.astype(np.float64)-main))),
              "batch1_top1":batch1.argmax(1).tolist(),"batch16_top1":batch16.argmax(1).tolist(),
              "main_top1":main.argmax(1).tolist(),
              "batch1_logits_sha256":array_sha(batch1),"batch16_logits_sha256":array_sha(batch16)}
            results[method]={"adaptation":adaptation,"protection":protection,"installation":installation,
              "generation":{"indices":generation_indices.tolist(),"generated_ids":sequences,
                 "first_divergence_from_parent":divergence,"changed_sequences":sum(x is not None for x in divergence),
                 "maximum_tokens":12,"eos_ids":sorted(eos)},
              "batch_audit":audit}
        arm_costs[method]=time.perf_counter()-arm_started
        create_json(out/(method+"_RESULT.json"),results[method])
        print(json.dumps({"arm_complete":method,"adaptation_nll":adaptation["nll"],
          "protection_nll_increase":protection["nll_increase"],
          "protection_mean_kl":protection["mean_kl_parent_to_candidate"],
          "seconds":arm_costs[method]}),flush=True)
    for method in ("D","B","C"):
        arrays[method+"_minus_parent_adaptation_nll"]=arrays[method+"_adaptation_nll"]-arrays["parent_adaptation_nll"]
    arrays["D_minus_B_adaptation_nll"]=arrays["D_adaptation_nll"]-arrays["B_adaptation_nll"]
    arrays["adaptation_labels"]=test["adaptation"]["labels"]
    arrays["protection_labels"]=test["protection"]["labels"]
    arrays["adaptation_row_ids"]=test["adaptation"]["row_ids"]
    arrays["protection_row_ids"]=test["protection"]["row_ids"]
    arrays_sha=save_npz(out/"PER_EXAMPLE_RESULTS.npz",**arrays)

    common_counts=selection["observer_counts"]
    fit_tokens=sum(x["input_token_visits"] for x in common_counts.values())
    evaluation_tokens=sum(x["input_token_visits"] for x in observer.counts.values())
    if fit_tokens!=376832 or fit_tokens+evaluation_tokens>SCIENTIFIC_TOKEN_UPPER_BOUND:
        raise ValueError("scientific forward accounting exceeded frozen workload")
    retention={}
    benefit={}
    for method in ("D","B","C"):
        p=results[method]["protection"]
        retention[method]=bool(p["nll_increase"]<=0.01 and p["mean_kl_parent_to_candidate"]<=0.01 and p["top1_changes"]<=1)
        benefit[method]=bool(retention[method] and results[method]["adaptation"]["nll"]<=results["parent"]["adaptation"]["nll"]-0.001)
    grid_complete=bool(selection["all_nine_B_converged"] and selection["all_nine_D_converged"])
    comparable=bool(grid_complete and selection["all_cross_bounds_pass"] and selection["chosen"]["B"]!="parent" and selection["chosen"]["D"]!="parent"
      and benefit["D"] and retention["B"] and results["D"]["adaptation"]["nll"]<=results["B"]["adaptation"]["nll"]+0.01)
    out_of_rows=~np.isin(test["adaptation"]["labels"],classes)
    total={"profile":PROFILE,"protocol_blob":PROTOCOL_GIT_BLOB,"selection_sha256":args.selection_sha256,
      "sources":sources,"input_manifest_sha256":args.input_manifest_sha256,"model":model_meta,
      "chosen":selection["chosen"],"results":results,"per_example_results_sha256":arrays_sha,
      "heldout_targets_outside_writable_classes":int(np.sum(out_of_rows)),
      "all_heldout_examples_in_primary_metric":True,"retention_threshold_pass":retention,
      "observed_adaptation_benefit_threshold_pass":benefit,
      "complete_predeclared_grid_converged":grid_complete,
      "cross_objective_verification_pass":selection["all_cross_bounds_pass"],
      "same_quality_grid_cost_comparison_eligible":comparable,
      "observed_D_minus_B_nll":results["D"]["adaptation"]["nll"]-results["B"]["adaptation"]["nll"],
      "final_arm_seconds":arm_costs,"method_search_seconds":selection["method_search_seconds"],
      "common_feature_seconds":selection["common_feature_seconds"],
      "common_statistics_seconds":selection["common_statistics_seconds"],
      "shared_fit_serialization_seconds":selection["shared_observation_serialization_seconds"],
      "fit_model_load_hash_qualification_seconds":selection["model"]["load_hash_qualification_seconds"],
      "evaluation_model_load_hash_qualification_seconds":model_meta["load_hash_qualification_seconds"],
      "numerical_control_seconds":selection["control"]["total_control_seconds"],
      "fit_observer_counts":common_counts,"evaluation_observer_counts":observer.counts,
      "scientific_input_token_visits":fit_tokens+evaluation_tokens,
      "scientific_input_token_upper_bound":SCIENTIFIC_TOKEN_UPPER_BOUND,
      "loader_qualification_input_token_visits_separate":64,
      "preparation_environment_transfer_costs":"recorded separately by preparation and execution receipts",
      "total_fit_worker_seconds":selection["total_fit_worker_seconds"],
      "total_evaluation_worker_seconds":time.perf_counter()-started,
      "scope":"New observations on pinned 14M frozen-backbone natural next-token adaptation; not general parameter recovery, full-model training, or decentralized speed."}
    identity.check_parent()
    if verify_sources(args.source_manifest)!=sources or sha(selection_path)!=args.selection_sha256:
        raise ValueError("source or sealed selection changed during evaluation")
    for role in ("adaptation","protection"):
        info=inputs["splits"][role+"_test"]
        if sha(pathlib.Path(args.inputs)/info["file"])!=info["sha256"]:
            raise ValueError("test input changed during evaluation")
    create_json(out/"FINAL_RESULTS.json",total)
    print(json.dumps({"final_results_sha256":sha(out/"FINAL_RESULTS.json"),
      "scientific_input_token_visits":fit_tokens+evaluation_tokens,
      "observed_adaptation_benefit_threshold_pass":benefit}),flush=True)

if __name__=="__main__":
    parser=common_parser(__doc__)
    parser.add_argument("--selection",required=True)
    parser.add_argument("--selection-sha256",required=True)
    run(parser.parse_args())
