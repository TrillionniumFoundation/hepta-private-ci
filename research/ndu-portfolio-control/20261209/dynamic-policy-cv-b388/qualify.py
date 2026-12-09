"""Complete predeclared dynamic-policy qualification; zero optimizer updates."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode=True

from components import run as exact_components
from fixed_family import words
from plan import cases, controls, identity, protocol


def require(condition,message):
    if not condition:raise ValueError(message)


def read(path):return json.loads(Path(path).read_bytes())


def sha(path):
    state=hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""):state.update(block)
    return state.hexdigest()


def write(path,value):
    with Path(path).open("x") as handle:
        json.dump(value,handle,indent=2,sort_keys=True,allow_nan=False);handle.write("\n")


def verify_source(root,manifest,expected=None):
    digest=sha(root/manifest)
    require(expected is None or digest==expected,"Source seal differs")
    declared=read(root/manifest)["files"]
    require(not any(p.is_symlink() for p in root.rglob("*"))
            and {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}==set(declared)|{manifest},
            "Source has extra, missing or aliased members")
    for name,value in declared.items():require(sha(root/name)==value,"Changed source member: "+name)
    return digest


def prior_qualification(root,p,environment):
    result,admission,component,kernel=(read(root/name) for name in
        ("RESULTS.json","ADMISSION.json","COMPONENTS.json","KERNEL_V5_QUALIFICATION.json"))
    require(result["status"]=="complete_fixed_parameter_qualification" and result["complete_student_paths"]==195
            and result["gradient_vectors"]==96 and result["optimizer_updates"]==result["clipping_calls"]==0,
            "The preceding same-runtime complete numerical-v5 CV qualification is required")
    require(admission["parent_source_manifest_sha256"]==p["parent_manifest_sha256"]
            and admission["source_manifest_sha256"]==p["cv_manifest_sha256"]
            and admission["environment"]==environment and component["status"]==kernel["status"]=="passed"
            and admission["kernel_profile"]==result["kernel_profile"]==kernel["kernel_profile"]==p["kernel_profile"]
            and admission["core_profile"]==result["core_profile"]==p["core_profile"]
            and admission["kernel_qualification_sha256"]==result["kernel_unit_qualification_sha256"]
            ==sha(root/"KERNEL_V5_QUALIFICATION.json"),"Prior profile, environment or qualification binding differs")
    return {name:sha(root/name) for name in ("RESULTS.json","ADMISSION.json","COMPONENTS.json","KERNEL_V5_QUALIFICATION.json")}


def inventory(out):
    files={p.relative_to(out).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p)}
           for p in sorted(out.rglob("*")) if p.is_file()}
    write(out/"ALL_FILES.json",{"files":files,"file_count":len(files),
                               "bytes_excluding_this_inventory":sum(v["bytes"] for v in files.values())})


def execute(args,out,root,p,pins):
    import numpy as np
    import torch
    from moments import PairedMoments
    from objective import build_dynamic, parent_factors
    from path import complete_path
    from cv_path import complete_path_with_cv_factors
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import ACTIONS, FEES, UNIT
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import (
        OperationLog, configure, global_random_identity, validate_model)
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from proper_joint_learning_v1.data import LearningTargetTable
    from proper_joint_rb_v1.gradients import _logit_check
    from proper_joint_rb_v1.loss import build_forms
    from fixed_family import FEES as DECLARED_FEES

    started,cpu=time.perf_counter(),time.process_time()
    stage="exact_components";completed=[];model=None;actual_paths=0;actual_core=0;actual_actor=0;verify_calls=0
    operations=OperationLog(out)
    try:
        exact_components(out/"DYNAMIC_COMPONENTS.json")
        require(all(FEES[k]==v for k,v in DECLARED_FEES.items()),"Original service tariff differs from the enumerated fixed family")
        write(out/"ALL_FIXED_WORDS.json",{str(b):words(b,p["horizon"]) for b in p["initial_service_budgets"]})
        before_rng=global_random_identity()
        entry=next(r for r in read(args.ancestors/"CHECKPOINTS.json")["checkpoints"] if r["label"]==p["ancestor"])
        require(entry["file_sha256"]==p["ancestor_file_sha256"] and entry["model_sha256"]==p["ancestor_model_sha256"],
                "Original generator ancestor changed")
        stage="actual_model_and_original_data_admission"
        model,imported=load_sampled_ancestor(args.ancestors,entry);configure(model)
        require(model.config["observation"]=="full_public" and model.config["core_profile"]==p["core_profile"],"Wrong dynamic model profile")
        named=[(n,t) for n,t in model.named_parameters() if t.requires_grad]
        require(len(named)==p["trainable_blocks"] and sum(t.numel() for _,t in named)==p["trainable_scalars"],
                "The complete actor+generator parameter population changed")
        before=tensor_digest(model.state_dict());execution=validate_model(model)
        table=LearningTargetTable(args.data)
        write(out/"ADMISSION.json",{"source_pins":pins,"ancestor":imported,"actual_actor_used_after_explicit_import":True,
             "model_sha256":before,"execution":execution,"parameter_order":[n for n,_ in named]})
        public_cache={}
        for mask in p["masks"]:
            address=next(c["input_seed"] for c in cases() if c["mask"]==mask)
            arrays,provenance=table.public(mask,address)
            public={n:torch.from_numpy(v.copy()).unsqueeze(0) for n,v in arrays.items()}
            public_cache[mask]=(arrays,public)
            destination=out/f"input-{mask:02d}";destination.mkdir()
            write(destination/"INPUT.json",provenance)
            np.savez_compressed(destination/"PUBLIC.npz",**arrays)
        stage="fixed_structural_paths"
        structural=[]
        for index,control in enumerate(controls()):
            destination=out/f"control-{index:02d}";destination.mkdir()
            arrays,public=public_cache[control["mask"]]
            particle=control["particle"]
            obs,factors,receipt,means,latents=complete_path(model,public,particle,destination/"candidate",operations,control["mask"],
                initial_credits=control["initial_credits"],horizon=p["horizon"],fixed_actions=control["actions"])
            actual_paths+=1;actual_core+=receipt["actual_core_transitions"];verify_calls+=receipt["actual_verification_decoder_calls"]
            if control["kind"]=="same_profile_three_shared_parity_pair":
                reference=complete_path_with_cv_factors(model,public,particle,destination/"reference",operations,control["mask"])
                rr=reference[2]
                for field in ("kernel_score_hex","emission_score_hex","observation_sha256","media_sha256","service_account","stop_receipt"):
                    require(receipt[field]==rr[field],"Original/fixed dynamic-path parity changed: "+field)
                for field in ("initial_state","stopped_state","decoder","emission"):
                    require(receipt[field]["tensor_tree_sha256"]==rr[field]["tensor_tree_sha256"],"Original full packet parity changed")
                require(all(a["raw"]["tensor_tree_sha256"]==b["raw"]["tensor_tree_sha256"]
                            for a,b in zip(receipt["core_transitions"],rr["core_transitions"],strict=True)),"Original complete core parity changed")
                actual_paths+=1;actual_core+=3
                del reference
            else:
                require(receipt["actual_verification_decoder_calls"]==control["actions"].count("verify"),"A paid verification disappeared")
            structural.append({"control":control,"candidate_path_sha256":sha(destination/"candidate/PATH.json"),
                               "completed_actual_paths":control["actual_paths"],"status":"passed"})
            write(destination/"RESULTS.json",structural[-1])
            del obs,factors,receipt,means,latents
        summaries=[];actor_diagnostic=None
        registered=cases()
        for budget in p["initial_service_budgets"]:
            for mask in p["masks"]:
                destination=out/f"budget-{budget:03d}-mask-{mask:02d}";destination.mkdir()
                moment=PairedMoments([n for n,_ in named]);arrays,public=public_cache[mask]
                for case in [c for c in registered if c["initial_credits"]==budget and c["mask"]==mask]:
                    stage={"case":case["case_id"],"operation":"actual_adapted_paths"}
                    here=destination/f"rep-{case['replicate']:02d}";here.mkdir();write(here/"CASE.json",case)
                    observations,factors,means,latents,receipts,costs=[],[],[],[],[],[]
                    for particle in case["particles"]:
                        folder=here/f"particle-{particle['index']:02d}"
                        observed,factor,receipt,mean,latent=complete_path(model,public,particle,folder,operations,mask,
                            initial_credits=budget,horizon=p["horizon"])
                        observations.append(observed);factors.append(factor);means.append(mean);latents.append(latent)
                        receipts.append({"particle":particle["index"],"status":receipt["status"],"path_sha256":sha(folder/"PATH.json"),
                                         "observation_sha256":receipt["observation_sha256"]})
                        costs.append(receipt["service_account"]["spent_service_credits"]*UNIT)
                        actual_paths+=1;actual_core+=receipt["actual_core_transitions"]
                        actual_actor+=receipt["actual_actor_draws"];verify_calls+=receipt["actual_verification_decoder_calls"]
                    stage={"case":case["case_id"],"operation":"post_delivery_target_and_full_joint_loss"}
                    operations.record("target_readback","attempt",(budget,mask,case["replicate"]))
                    targets,weights,sampled,target_receipt=table.full_targets(arrays,mask,case["target_seeds"],receipts)
                    operations.record("target_readback","returned",(budget,mask,case["replicate"]))
                    write(here/"TARGETS.json",target_receipt)
                    forms,loss=build_forms(observations,parent_factors(factors),targets,weights,sampled)
                    with gzip.open(here/"ORIGINAL_LOSS.json.gz","xt") as handle:json.dump(loss,handle,sort_keys=True,allow_nan=False)
                    form=forms["joint","target_text_rb"]
                    raw,cv,cv_receipt=build_dynamic(form,factors,means,latents,targets,weights,costs,p["service_cost_weight"])
                    parameters=tuple(t for _,t in named);heads=tuple(h for row in factors for h in row["head_logits"])
                    stage={"case":case["case_id"],"operation":"complete_paired_derivatives"}
                    if budget==190 and mask==15 and case["replicate"]==0:
                        objective=sum(factors[i]["actor_score"]*form.coefficients[i] for i in range(4))
                        operations.record("autograd","attempt",("actor_only",))
                        values=torch.autograd.grad(objective,parameters,allow_unused=True,retain_graph=True)
                        operations.record("autograd","returned",("actor_only",))
                        squared={group:sum(float(v.detach().square().sum()) for (n,_),v in zip(named,values,strict=True)
                                           if v is not None and (n.startswith("actor.")== (group=="actor")))
                                 for group in ("actor","generator")}
                        require(all(v>0 and np.isfinite(v) for v in squared.values()),"The registered actual actor/generator credit path is zero or nonfinite")
                        with (here/"ACTION_ONLY_FULL_GRADIENT.npz").open("xb") as handle:
                            np.savez_compressed(handle,**{f"p{i:02d}":v.detach().numpy() for i,v in enumerate(values) if v is not None})
                        actor_diagnostic={"case_id":case["case_id"],"squared_norms":squared,"unused":[v is None for v in values],
                                          "raw_sha256":sha(here/"ACTION_ONLY_FULL_GRADIENT.npz"),"backward_calls":1}
                    derivatives=[]
                    for label,value in (("raw",raw),("cv",cv)):
                        operations.record("autograd","attempt",(budget,mask,case["replicate"],label))
                        derivative=torch.autograd.grad(value,(*parameters,*heads),allow_unused=True,retain_graph=label=="raw")
                        operations.record("autograd","returned",(budget,mask,case["replicate"],label))
                        require(all(g is None or (g.dtype==torch.float64 and bool(torch.isfinite(g).all())) for g in derivative),
                                "Nonfinite actual full dynamic gradient")
                        derivatives.append(derivative)
                    head_check=_logit_check(derivatives[0][len(named):],form.logit_reference)
                    head_error=max(float((a-b).abs().max()) for a,b in zip(derivatives[0][len(named):],derivatives[1][len(named):],strict=True))
                    require(head_error<2e-9,"Dynamic CV changed the direct terminal-text partials")
                    absence={label:[g is None for g in derivative[:len(named)]]
                             for label,derivative in zip(("raw","cv"),derivatives,strict=True)}
                    # None is an absent graph path. Embed its mathematical zero
                    # only for covariance; retain the original None bitmap.
                    embedded=[{n:torch.zeros_like(t) if g is None else g
                               for (n,t),g in zip(named,derivative[:len(named)],strict=True)} for derivative in derivatives]
                    statistics,vectors=moment.add(*embedded)
                    if case["replicate"]==0:
                        with (destination/"FIRST_COMPLETE_GRADIENTS.npz").open("xb") as handle:
                            np.savez_compressed(handle,**{f"{label}_{j:02d}":value[n]
                                for label,value in zip(("raw","cv"),vectors,strict=True) for j,(n,_) in enumerate(named)
                                if not absence[label][j]})
                    write(here/"GRADIENTS.json",{"statistics_zero_embedding":statistics,"raw_original_None":absence,
                          "dynamic_CV":cv_receipt,"parent_terminal_logit_check":head_check,"raw_CV_head_max_error":head_error})
                    require(validate_model(model)==execution and tensor_digest(model.state_dict())==before,
                            "A read-only dynamic qualification mutated the model or accumulated gradients")
                    completed.append({"case_id":case["case_id"],"mask":mask,"budget":budget,"replicate":case["replicate"],
                                      "risk":form.risk,"mean_service_cost":sum(costs)/4,"gradient_receipt_sha256":sha(here/"GRADIENTS.json")})
                    write(here/"COMPLETE.json",completed[-1])
                    del forms,factors,means,latents,derivatives,embedded,vectors,raw,cv
                summary=moment.save(destination/"FULL_PARAMETER_MOMENTS.npz")
                summary["whole_actor_and_generator"]=summary.pop("whole_generator")
                summary.update(mask=mask,budget=budget,None_embedded_as_zero_only_for_moments=True)
                write(destination/"SUMMARY.json",summary);summaries.append(summary)
        stage="final_population_and_source_invariants"
        require(len(completed)==72 and actual_paths==p["all_complete_paths"] and actual_core<=p["maximum_actual_core_transitions"]
                and actual_actor<=p["maximum_actual_actor_draws"] and actor_diagnostic is not None,
                "The registered complete dynamic population differs")
        require(operations.counts.get("autograd_attempt")==operations.counts.get("autograd_returned")==145,
                "The full 144 paired and one actor-only gradient population differs")
        for operation,expected in {"encode":actual_paths,"stop":actual_paths,"delivery":actual_paths,
                                   "decoder":actual_paths,"emission":actual_paths,"actor":actual_actor,
                                   "verify":verify_calls,"target_readback":72}.items():
            require(operations.counts.get(operation+"_attempt",0)==operations.counts.get(operation+"_returned",0)==expected,
                    "An actual full-path operation is missing: "+operation)
        require(sum(operations.counts.get(action+"_attempt",0) for action in ACTIONS[:5])
                ==sum(operations.counts.get(action+"_returned",0) for action in ACTIONS[:5])==actual_core,
                "Complete content-core action counts differ")
        require(global_random_identity()==before_rng and validate_model(model)==execution and tensor_digest(model.state_dict())==before,
                "Unowned RNG or actual model state changed")
        verify_source(args.source,p["parent_manifest_file"],p["parent_manifest_sha256"])
        verify_source(args.cv_source,"SOURCE_MANIFEST.json",p["cv_manifest_sha256"])
        verify_source(root,"SOURCE_MANIFEST.json",pins["candidate_manifest_sha256"])
        write(out/"RESULTS.json",{"status":"complete_dynamic_fixed_parameter_qualification","source_pins":pins,
              "completed":completed,"structural_controls":structural,"summaries":summaries,"actor_only_credit_diagnostic":actor_diagnostic,
              "complete_paths":actual_paths,"media_files":actual_paths*4,"core_transitions":actual_core,
              "stochastic_actor_draws":actual_actor,"verification_decoder_calls":verify_calls,
              "terminal_decoder_calls":actual_paths,"paired_full_gradient_vectors":144,"separate_actor_full_gradient_vectors":1,
              "all_actual_autograd_calls":145,"optimizer_updates":0,"clipping_calls":0,"actual_operations":operations.counts,
              "model_unchanged_sha256":before,"fixed_family_fit_or_quality_evaluation_executed":False,
              "training_or_recursive_NDU_gain_claimed":False,"wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu})
        inventory(out)
    except BaseException as error:
        write(out/"FAILED.json",{"stage":stage,"completed":completed,"complete_paths_before_failure":actual_paths,
              "core_transitions_before_failure":actual_core,"actor_draws_before_failure":actual_actor,
              "original_exception":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
              "automatic_retry":False,"registered_main_cases":72,"registered_all_paths":296})
        if not (out/"ALL_FILES.json").exists():inventory(out)
        raise


def main():
    parser=argparse.ArgumentParser()
    for name in ("source","cv-source","ancestors","data","qualification","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args();root=Path(__file__).resolve().parent;p=protocol()
    for name in ("source","cv_source","ancestors","data","qualification"):setattr(args,name,getattr(args,name).resolve())
    own=verify_source(root,"SOURCE_MANIFEST.json")
    verify_source(args.source,p["parent_manifest_file"],p["parent_manifest_sha256"])
    verify_source(args.cv_source,"SOURCE_MANIFEST.json",p["cv_manifest_sha256"])
    registration=read(root/"REGISTRATION.json")
    require(registration["protocol_sha256"]==sha(root/"PROTOCOL.json")
            and registration["population_sha256"]==identity({"cases":cases(),"controls":controls()}),"Frozen registration changed")
    sys.path.insert(0,str(args.cv_source));sys.path.insert(0,str(args.source))
    import numpy as np
    import torch
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
    environment={"python":platform.python_version(),"torch":torch.__version__,"numpy":np.__version__,
                 "device":"cpu","dtype":"float64","threads":torch.get_num_threads()}
    prior=prior_qualification(args.qualification,p,environment)
    out=args.output.resolve()
    for immutable in (root,args.source,args.cv_source,args.ancestors,args.data,args.qualification):
        require(not out.is_relative_to(immutable) and not immutable.is_relative_to(out),"New output overlaps sealed input or source")
    out.mkdir(parents=True,exist_ok=False)
    pins={"candidate_manifest_sha256":own,"parent_manifest_sha256":p["parent_manifest_sha256"],
          "cv_manifest_sha256":p["cv_manifest_sha256"],"protocol_sha256":sha(root/"PROTOCOL.json"),
          "population_sha256":registration["population_sha256"],"prior_qualification":prior,"environment":environment}
    write(out/"PLAN.json",{"source_pins":pins,"cases":cases(),"controls":controls()})
    execute(args,out,root,p,pins)


if __name__=="__main__":main()
