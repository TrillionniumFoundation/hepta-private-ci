"""Complete random-STOP recursive-NDU actor qualification, with zero updates."""

import argparse
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode=True

from admission import dependencies,environment,preceding_actor
from common import disjoint_output,identity,inventory,read,require,sha,verify_source,write
from plan import cases,innovation_admission,protocol


def execute(args,root,p,registered,pins):
    import numpy as np
    import torch
    import PIL
    from actor_moments import PairedMoments
    from case_runner import run
    from components import run as pure_components
    from objective import LABELS
    from valuation import certificate
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import ACTIONS,FEES
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import (
        OperationLog,configure,global_random_identity,save_tensors,validate_model)
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from proper_joint_data_v1.contract import array_sha
    from proper_joint_learning_v1.data import LearningTargetTable
    out=args.output
    started,cpu=time.perf_counter(),time.process_time()
    operations=OperationLog(out);model=None;completed=[]
    context={"stage":"pure_components_and_same_backend_actor_admission","adapter":None}
    try:
        component=pure_components(out/"COMPONENTS.json")
        require(component==read(root/"COMPONENTS_LOCAL.json"),"Exact component population differs from its frozen zero-neural receipt")
        pins["preceding_actor_qualification"]=preceding_actor(args.actor_qualification,args.actor_source,p)
        before_rng=global_random_identity()
        context["stage"]="original_full_data_and_common_model_admission"
        require(sha(args.data/"RESULTS.json")==p["data_result_sha256"]
                and sha(args.data/"POSTERIOR.json")==p["posterior_sha256"],"Full original conditional target law changed")
        table=LearningTargetTable(args.data)
        entry=next(row for row in read(args.ancestors/"CHECKPOINTS.json")["checkpoints"] if row["label"]==p["ancestor"])
        require(entry["file_sha256"]==p["ancestor_file_sha256"] and entry["model_sha256"]==p["ancestor_model_sha256"],"The exact common original ancestor differs")
        model,imported=load_sampled_ancestor(args.ancestors,entry);configure(model)
        execution=validate_model(model)
        before,buffers=tensor_digest(model.state_dict()),tensor_digest(dict(model.named_buffers()))
        require(before==p["imported_model_sha256"] and model.config["core_profile"]==p["core_profile"],"Common initialization or core numerical law changed")
        enabled=[(name,parameter) for name,parameter in model.named_parameters() if parameter.requires_grad]
        actor=[(name,parameter) for name,parameter in enabled if name.startswith("actor.")]
        require(len(enabled)==p["requires_grad_blocks_for_qualified_forward"]==59
                and sum(x.numel() for _,x in enabled)==p["requires_grad_scalars_for_qualified_forward"]==978071
                and len(actor)==p["requested_actor_parameter_blocks"]==4
                and sum(x.numel() for _,x in actor)==p["actor_parameter_scalars"]==388103,
                "Forward-enabled or requested actor parameter population differs")
        names=[name for name,_ in actor]
        require(names==pins["preceding_actor_qualification"]["parameter_order"],"Original requested actor order differs")
        write(out/"ADMISSION.json",{"source_pins":pins,"environment":environment(),"pillow":PIL.__version__,
              "ancestor":imported,"model_sha256":before,"buffer_sha256":buffers,"execution":execution,
              "forward_requires_grad_blocks":59,"requested_actor_parameter_order":names,
              "generator_requested_derivatives":0,"optimizer_updates":0,
              "original_data_constructor_checks_all_bytes_but_is_not_an_OS_target_sandbox":True})
        inputs={}
        for mask in p["masks"]:
            declared=next(row for row in registered if row["mask"]==mask)
            arrays,provenance=table.public(mask,declared["input_seed"])
            require(set(arrays)=={"image","image_mask","audio","audio_mask","video","video_mask","tokens"},
                    "Only original public encoder fields are admitted")
            public={name:torch.from_numpy(value.copy()).unsqueeze(0) for name,value in arrays.items()}
            inputs[mask]=(arrays,public)
            directory=out/f"input-{mask:02d}";directory.mkdir()
            write(directory/"INPUT.json",provenance)
            write(directory/"BINDINGS.json",{"public_array_sha256":array_sha(arrays),"source_pins":pins,
                  "model_sha256":before,"public_mask":mask,"original_input_seed":declared["input_seed"],
                  "preference_income":p["income"],"preference_beta":p["beta"],"policy_information":p["actor_information_profile"],
                  "budget":p["initial_service_credits"],"horizon":p["horizon"],"full_Q_result_sha256":p["data_result_sha256"]})
            with (directory/"PUBLIC.npz").open("xb") as handle:np.savez_compressed(handle,**arrays)
        moments={mask:PairedMoments(names) for mask in p["masks"]}
        intervals,primary_ids=({mask:[] for mask in p["masks"]} for _ in range(2))
        for declared in registered:
            row,interval=run(model,declared,p,inputs,table,out,operations,moments,before,buffers,execution,context)
            completed.append(row)
            if declared["role"]=="PRIMARY":
                intervals[declared["mask"]].append(interval)
                primary_ids[declared["mask"]].append(declared["case_id"])
        context["stage"]="complete_registered_population_and_three_fixed_look_certificates"
        require([row["case_id"] for row in completed]==[row["case_id"] for row in registered],"Complete issued case order changed")
        for name in (*ACTIONS,"actor","encode","decoder","emission","delivery","target_readback","autograd","optimizer_step"):
            require(operations.counts.get(name+"_attempt",0)==operations.counts.get(name+"_returned",0),"An actual native operation never completed: "+name)
        count=lambda name:operations.counts.get(name+"_returned",0)
        outputs,cores,actors=count("delivery"),sum(count(a) for a in ACTIONS[:5]),count("actor")
        tariff=sum(FEES[name]*count(name) for name in FEES)
        require(sum(row["actual_complete_outputs"] for row in completed)==outputs
                and sum(row["actual_core_transitions"] for row in completed)==cores
                and sum(row["actual_actor_draws"] for row in completed)==actors
                and sum(row["actual_verify_decoders"] for row in completed)==count("verify")
                and sum(row["actual_execution_tariff"] for row in completed)==tariff
                and sum(row["actual_encoder_executions"] for row in completed)==count("encode")==32,
                "Retained complete case counts differ from actual original operation calls")
        require(count("stop")==count("decoder")==count("emission")==outputs
                and count("target_readback")==26 and count("autograd")==48 and count("optimizer_step")==0,
                "Complete terminal/target/gradient population differs")
        require(p["minimum_complete_outputs_including_references"]<=outputs<=p["maximum_complete_outputs_including_references"]
                and p["minimum_core_transitions_including_references"]<=cores<=p["maximum_core_transitions_including_references"]
                and p["minimum_stochastic_actor_draws"]<=actors<=p["maximum_stochastic_actor_draws"]
                and p["minimum_actual_fork_execution_tariff_credits"]<=tariff<=p["maximum_actual_fork_execution_tariff_credits"],
                "Actual stopped topology lies outside the full preregistered population bounds")
        summaries,certificates=[],[]
        for mask in p["masks"]:
            directory=out/f"summary-mask-{mask:02d}";directory.mkdir()
            summary=moments[mask].save(directory/"RAW_AND_CENTERED_FULL_ACTOR_MOMENTS.npz")
            require(summary["independent_replicates"]==8 and len(summary["blocks"])==4,"Complete descriptive actor gradient population differs")
            wanted=[row["case_id"] for row in registered if row["role"]=="PRIMARY" and row["mask"]==mask]
            require(primary_ids[mask]==wanted and len(wanted)==8,"A control or incomplete case entered the eight-root population")
            summary["statistical_scope"]="Descriptive paired eight independent stopped-tree vectors at one fixed input; all four actor blocks; no variance acceptance threshold or population-gradient claim"
            summaries.append({"mask":mask,"left":LABELS[0],"right":LABELS[1],"statistics":summary,
                              "raw_moments_sha256":sha(directory/"RAW_AND_CENTERED_FULL_ACTOR_MOMENTS.npz")})
            reading=certificate(intervals[mask],p)
            write(directory/"STOPPED_VALUE_CERTIFICATE.json",reading)
            certificates.append({"mask":mask,"primary_case_ids":wanted,"value_certificate":reading,
                                 "certificate_sha256":sha(directory/"STOPPED_VALUE_CERTIFICATE.json")})
        require(global_random_identity()==before_rng and tensor_digest(model.state_dict())==before
                and tensor_digest(dict(model.named_buffers()))==buffers and validate_model(model)==execution,
                "Global RNG, common model/buffers or execution contract changed")
        verify_source(args.source,p["parent_manifest_file"],pins["parent_manifest_sha256"])
        verify_source(args.cv_source,"SOURCE_MANIFEST.json",pins["cv_manifest_sha256"])
        verify_source(args.actor_source,"SOURCE_MANIFEST.json",pins["actor_manifest_sha256"])
        verify_source(root,"SOURCE_MANIFEST.json",pins["source_manifest_sha256"])
        write(out/"RESULTS.json",{"schema":p["schema"]+".result","status":"complete_registered_stopped_actor_NDU_qualification",
              "source_pins":pins,"environment":environment(),"pillow":PIL.__version__,"completed":completed,
              "actual_operations":operations.counts,"candidate_trees":29,"original_whole_path_references":3,
              "complete_actor_gradient_vectors":48,"actual_encoder_executions":32,"actual_complete_outputs":outputs,
              "actual_core_transitions":cores,"actual_actor_draws":actors,"actual_verify_decoders":count("verify"),
              "actual_media_files":4*outputs,"actual_execution_tariff":tariff,"summaries":summaries,
              "conditional_population_stopped_NDU_certificates":certificates,"model_unchanged_sha256":before,
              "buffer_unchanged_sha256":buffers,"actor_parameter_blocks":4,"forward_requires_grad_blocks":59,
              "gradient_target":p["gradient_target"],"population_NDU_gradient_equality_claimed":False,
              "optimizer_updates":0,"gradient_clipping_calls":0,"forced_controls_contribute_actor_gradient_vectors":0,
              "all_primary_variance_results_retained_without_threshold":True,
              "new_dynamic_policy_gain_or_training_improvement_claimed":False,
              "total_law_and_IID_innovations_remain_assumptions":True,
              "wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu})
        inventory(out)
    except BaseException as error:
        adapter=context["adapter"]
        if model is not None:
            save_tensors(out/"FAILED_MODEL.pt",{"model":model.state_dict(),"buffers":dict(model.named_buffers()),
                         "gradients":{name:parameter.grad for name,parameter in model.named_parameters()}})
        if adapter is not None and adapter.current_state is not None:
            save_tensors(out/"FAILED_ACTUAL_PREFIX_STATE.pt",adapter.current_state.tensors())
        write(out/"FAILED.json",{"stage":context["stage"],"source_pins":pins,
              "completed_case_ids":[row["case_id"] for row in completed],"actual_operations":operations.counts,
              "last_native_operation":None if adapter is None else adapter.last,
              "issued_case":None if adapter is None else adapter.case,
              "completed_native_events_in_current_tree":[] if adapter is None else adapter.events,
              "exception":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
              "automatic_retry_or_replacement":False,"failed_prefix_is_not_a_complete_population":True})
        if not (out/"ALL_FILES.json").exists():inventory(out)
        raise


def main():
    parser=argparse.ArgumentParser()
    for name in ("source","cv-source","actor-source","ancestors","data","actor-qualification","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    for name in vars(args):setattr(args,name,getattr(args,name).resolve())
    root=Path(__file__).resolve().parent;p=protocol();registered=cases()
    pins=dependencies(args,root)
    disjoint_output(args.output,[root,args.source,args.cv_source,args.actor_source,args.ancestors,args.data,args.actor_qualification])
    args.output.mkdir(parents=True,exist_ok=False)
    write(args.output/"PLAN.json",{"cases":registered,"source_pins":pins,"innovation_admission":innovation_admission(),
          "random_topology_preinspected":False,"original_whole_path_parity_reuses_only_declared_old_streams":True})
    for directory in (args.cv_source,args.source,args.actor_source,root/"numeric"):
        sys.path.insert(0,str(directory))
    sys.path.insert(0,str(root))
    try:
        import torch
        torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
        execute(args,root,p,registered,pins)
    except BaseException as error:
        if not (args.output/"FAILED.json").exists():
            write(args.output/"BOOTSTRAP_FAILURE.json",{"stage":"runtime_import_or_bootstrap","source_pins":pins,
                  "exception":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
                  "no_success_claim":True,"automatic_retry":False})
        if not (args.output/"ALL_FILES.json").exists():inventory(args.output)
        raise


if __name__=="__main__":main()
