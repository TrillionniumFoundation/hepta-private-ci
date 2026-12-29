"""One bounded proposal round; actual hard gates precede every committed choice."""
import gc
import hashlib
import json
import numpy as np
import qvi_batch as q
import natural400_bank as bank_module
import hcsn_weighted_adapter
import ndu_weighted_driver
from nobj_support import Patch
from natural400_frozen_c import Recovery
import ntrain_generation as generation
import ntrain_batch_gate as batch_gate
import ntrain_parameters as parameters
import ntrain_proposals as proposals
import ntrain_menu as menu
from ntrain_receipts import checkpoint, scalar_pool_view, json_words
from n4_return_reader import read_captures

def report(m,pooled,forest):
    return m.call("hard_report",menu.make_report,pooled,forest)

def persist_checkpoint(m,words,kernel,label):
    m.case=label
    row=m.call("complete_checkpoint",checkpoint,words,kernel)
    from checked_io import write_bytes
    write_bytes(m.checkpoint_root/(label+".npz"),row["raw"])
    return row

def checkpoint_view(row):
    return {k:v for k,v in row.items() if k!="raw"}

def phase_counts(m,phases):
    result={}
    for key,row in m.calls.items():
        phase,label=key.split(":",1)
        if phase in phases:
            dest=result.setdefault(label,{k:0 for k in row})
            for k,v in row.items():dest[k]+=v
    return result

def run(m,binding,bank_root,output,qualification):
    recovery=None;result=None
    m.checkpoint_root=output/"checkpoints";m.checkpoint_root.mkdir(exist_ok=False)
    m.phase="recovery";m.case="initial"
    adapter=m.call("c0_adapter_construct",hcsn_weighted_adapter.HcsnWeightedAdapter,q,ndu_weighted_driver)
    with Patch(m,adapter) as patch:
        def retain(row):m.snapshot("frozen_C_original",row)
        try:
            recovery=Recovery(binding,retain=retain)
            initial=m.call("frozen_C_train_recovery",lambda:recovery.load("train"))
            original=initial.parameter_words;kernel=initial.kernel
            initial_checkpoint=persist_checkpoint(m,original,kernel,"initial_checkpoint")
            baseline=m.call("historical_static_report",menu.baseline_report,initial)
            bank=bank_module.Bank(bank_root,retain=m.bank_retainer());patch.bind_bank(bank)
            m.phase="train_initial";m.case="original_observations"
            observations=bank.observations("train")
            generation.check_observations(observations,initial.observations)
            m.keep("original_train_observation_binding",initial.provenance)
            # All three entire generations return before the first target read.
            full=generation.full_static(m,initial.owner,kernel,observations,"initial_N8")
            static=generation.forest(m,initial.owner,kernel,observations,static=True,label="initial_static")
            dynamic=generation.forest(m,initial.owner,kernel,observations,static=False,label="initial_dynamic")
            m.case="initial_target_admission";m.target_read_enabled=True
            targets=bank.reward_targets(observations,generation_tree=full.tree,emissions=full.emissions)
            m.target_read_enabled=False
            full_scored=generation.score_full_static(m,full,targets,adapter,"initial_N8_score")
            static_scored,static_pool=generation.score_forest(m,static,observations,targets,adapter,"initial_static_score")
            dynamic_scored,dynamic_pool=generation.score_forest(m,dynamic,observations,targets,adapter,"initial_dynamic_score")
            compatibility=batch_gate.run(m,initial,full_scored,static_scored,static_pool,
                                         label="train_initial_batch_gate",require_micro=True)
            incumbent={"static":report(m,static_pool,static),"dynamic":report(m,dynamic_pool,dynamic)}
            incumbent_views={"static":scalar_pool_view(static_pool),"dynamic":scalar_pool_view(dynamic_pool)}
            phase=menu.phase(incumbent["dynamic"],baseline)
            which="external_ce" if phase=="restore" else "recursive_ndu"
            m.keep("before_proposal_fixed_phase",{"phase":phase,"which":which,"baseline":baseline,
                "incumbent":incumbent,"feasibility_margin":menu.FEASIBILITY})
            del full,full_scored,static,static_scored,dynamic_scored
            gc.collect()
            proposal=proposals.run(m,dynamic,observations,targets,adapter,which)
            direction=proposal["proposal"]["direction"]
            proposal_view={k:proposal[k] for k in ("which","outer_tilt","local_objective_identities",
                "K","actual_pairs","actual_antithetic_emissions","score_bar_is_hard_pathwise_derivative",
                "unbiased_full_objective_gradient_claimed","exact_gradient_of_saved_fixed_epsilon_scalar_claimed","scope")}
            proposal_view["outer_tilt"]=proposal_view["outer_tilt"].tolist()
            proposal_view["pooled_proposal"]=scalar_pool_view(proposal["pooled_proposal"])
            proposal_view["block_norms"]=proposal["proposal"]["block_norms"]
            del dynamic,proposal
            gc.collect()
            trial_words=[];trial_owners=[];trial_reports=[];trial_checkpoints=[];trial_summaries=[]
            for index,alpha in enumerate(parameters.ALPHAS):
                m.phase="train_trial"+str(index);m.case="trial_parameters"
                candidate=m.call("proposed_parameters",parameters.trial,original,direction,alpha)
                owner=parameters.make_owner(candidate["parameters"])
                ck=persist_checkpoint(m,candidate["parameters"],kernel,"trial_checkpoint"+str(index))
                # Both candidate modes use exactly this complete owner.
                dg=generation.forest(m,owner,kernel,observations,static=False,label="trial_dynamic"+str(index))
                sg=generation.forest(m,owner,kernel,observations,static=True,label="trial_static"+str(index))
                ds,dp=generation.score_forest(m,dg,observations,targets,adapter,"trial_dynamic_score"+str(index))
                ss,sp=generation.score_forest(m,sg,observations,targets,adapter,"trial_static_score"+str(index))
                reports={"dynamic":report(m,dp,dg),"static":report(m,sp,sg)}
                gates={role:m.call("hard_trial_gate",menu.decide,incumbent[role],reports[role],baseline)
                       for role in ("static","dynamic")}
                summary={k:v for k,v in candidate.items() if k!="parameters"}
                summary.update(owner_identity=owner.identity,reports=reports,gates=gates,
                    dynamic=scalar_pool_view(dp),static=scalar_pool_view(sp),checkpoint=checkpoint_view(ck))
                m.keep("complete_trial"+str(index),summary)
                trial_words.append(candidate["parameters"]);trial_owners.append(owner)
                trial_reports.append(reports);trial_checkpoints.append(checkpoint_view(ck));trial_summaries.append(summary)
                del dg,sg,ds,ss,dp,sp,candidate,ck
                gc.collect()
            m.phase="selection";m.case="training_and_deployment"
            choice=m.call("complete_hard_menu",menu.menu,baseline,incumbent,tuple(trial_reports))
            training_index=choice["training_trial"];deployment_index=choice["selected_trial"]
            training_words=original if training_index is None else trial_words[training_index]
            deployment_words=original if deployment_index is None else trial_words[deployment_index]
            deployment_owner=initial.owner if deployment_index is None else trial_owners[deployment_index]
            changed={name:int(np.count_nonzero(training_words[name].view(np.uint64)!=original[name].view(np.uint64)))
                     for name in parameters.NAMES}
            training_checkpoint=persist_checkpoint(m,training_words,kernel,"accepted_training_checkpoint")
            deployment_checkpoint=persist_checkpoint(m,deployment_words,kernel,"deployment_checkpoint")
            choice.update(parameter_updates=int(sum(changed.values())>0),
                training_changed_words=changed,training_total_changed_words=sum(changed.values()),
                training_parameter_identity=parameters.identity(training_words),
                deployment_parameter_identity=parameters.identity(deployment_words),
                training_checkpoint=checkpoint_view(training_checkpoint),
                deployment_checkpoint=checkpoint_view(deployment_checkpoint))
            # This complete frame is acknowledged before recovery or reads of eval.
            choice_capture=m.keep("immutable_train_choice_before_eval",choice)
            choice_bytes=json.dumps(json_words(choice),sort_keys=True,separators=(",",":"),allow_nan=False).encode()
            from checked_io import write_bytes
            write_bytes(output/"CHOICE_BEFORE_EVAL.json",choice_bytes)
            choice_sha=hashlib.sha256(choice_bytes).hexdigest()
            del training_checkpoint,deployment_checkpoint,trial_words,trial_owners,direction
            gc.collect()
            m.phase="eval";m.case="original_eval_recovery"
            eval_initial=m.call("frozen_C_eval_recovery",lambda:recovery.load("eval"))
            if eval_initial.owner.identity!=initial.owner.identity or eval_initial.kernel.source_id!=kernel.source_id:
                raise ValueError("Both original splits must bind the same frozen theta_B/kernel")
            eval_observations=bank.observations("eval")
            generation.check_observations(eval_observations,eval_initial.observations)
            ef=generation.full_static(m,initial.owner,kernel,eval_observations,"eval_historical_N8")
            es=generation.forest(m,deployment_owner,kernel,eval_observations,static=True,label="eval_selected_static")
            ed=generation.forest(m,deployment_owner,kernel,eval_observations,static=False,label="eval_selected_dynamic")
            m.case="eval_target_admission";m.target_read_enabled=True
            eval_targets=bank.reward_targets(eval_observations,generation_tree=ef.tree,emissions=ef.emissions)
            m.target_read_enabled=False
            ef_scored=generation.score_full_static(m,ef,eval_targets,adapter,"eval_historical_score")
            es_scored,es_pool=generation.score_forest(m,es,eval_observations,eval_targets,adapter,"eval_static_score")
            ed_scored,ed_pool=generation.score_forest(m,ed,eval_observations,eval_targets,adapter,"eval_dynamic_score")
            eval_compatibility=batch_gate.run(m,eval_initial,ef_scored,None,None,
                                             label="eval_original_N8_gate",require_micro=False)
            eval_reports={"static":report(m,es_pool,es),"dynamic":report(m,ed_pool,ed)}
            if (output/"CHOICE_BEFORE_EVAL.json").read_bytes()!=choice_bytes:
                raise ValueError("Train choice changed during development evaluation")
            m.keep("development_eval_complete",{"reports":eval_reports,
                "historical_original_CE":eval_initial.historical_ce,
                "historical_original_NDU":eval_initial.historical_ndu,
                "same_chosen_generator":deployment_owner.identity,"choice_sha256":choice_sha,
                "no_candidate_reselection":True,"already_exposed_eval":True})
            m.phase="final";m.case="bank_postcheck"
            bank_check=bank.postcheck()
            result={"schema":"natural400.bounded-training.result.v1","passed":True,
                "phase":phase,"proposal_role":which,"initial_provenance":initial.provenance,
                "baseline":baseline,"incumbent":incumbent,"incumbent_values":incumbent_views,
                "trial_summaries":tuple(trial_summaries),"proposal":proposal_view,
                "choice":choice,"choice_capture":choice_capture,"choice_sha256":choice_sha,
                "train_compatibility":compatibility,"eval_original_compatibility":eval_compatibility,
                "eval_reports":eval_reports,"bank":bank_check,
                "checkpoints":{"initial":checkpoint_view(initial_checkpoint),"trials":trial_checkpoints,
                               "training":choice["training_checkpoint"],"deployment":choice["deployment_checkpoint"]},
                "pure_qualification":qualification,"parameter_updates":choice["parameter_updates"],
                "foundation_encoder_calls":0,"old_qualification_replays":0,"HIA_calls":0,"Rust_executions":0,
                "eval_used_for_choice":False,"independent_unseen_eval_claim":False,
                "natural_population_quality_guarantee":False,"unbiased_gradient_claim":False,
                "matched_static_training_control_run":False,"lazy_native_inference_claim":False,
                "training_only_checkpoint_eval_not_run":choice["training_owner_identity"]!=choice["selected_owner_identity"]}
        finally:
            m.target_read_enabled=False
            if recovery is not None:recovery.close()
    from ntrain_counts import check
    result["matrix"]=check(m,phase)
    # One strict scan; never rescan the entire log for each retained value.
    readback=[]
    for name,row in read_captures(m.store.root,tuple(m.major)):
        item={"capture":name,"manifest":row["manifest"],
              "arrays":len(row["array_bytes"]),"bytes":len(row["byte_values"])}
        readback.append(item);m.store.event("training_major_readback",item)
    result["major_readbacks"]=readback
    result["actual_counts"]=m.record()
    return json_words(result)
