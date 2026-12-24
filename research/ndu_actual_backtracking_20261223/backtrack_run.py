"""Three independent saved-gradient proposals, all actual trees, then first-pass selection."""
from pathlib import Path
import struct,time
import torch
import backtrack_inputs as inputs
from backtrack_common import (CONTEXTS,LABELS,FACTORS,STEPS,need,identity,canonical,
                              put,word,summarize,select)
ACTUAL_SOURCE="6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3"
PRICE=(.125,.03125,(.015625,.03125,.03125,.0625),.00390625)
def identities(named):return {n:identity(inputs.words(t)) for n,t in named}
def propose(prepared,index):
    need(type(index)is int and index in range(3),"Only the three prospectively fixed steps")
    step=prepared.original_step*FACTORS[index]
    need(step==STEPS[index],"Original saved step word times fixed binary factor")
    gradients=dict(prepared.gradients);result=[];rows=[]
    with torch.no_grad():
        for name,p in prepared.before:
            before=inputs.words(p)
            if name not in gradients:
                need(name in inputs.UNUSED,"Only the four original inactive flow blocks are preserved")
                after=p.detach().clone()
                need(inputs.words(after)==before,"Every inactive word retained")
                rows.append({"name":name,"active":False,"clipped_coordinates":0,"word_changes":0})
            else:
                g=gradients[name]
                need(g.shape==p.shape and g.dtype==p.dtype and bool(torch.isfinite(g).all()),"Original fixed gradient layout")
                bound=1 if name in ("phase.U_0","phase.U_1","projection.weight") else 4
                old64=p.to(torch.float64)
                scaled=g.to(torch.float64)*step
                trial=old64+scaled
                need(bool(torch.isfinite(trial).all()),"Finite separate multiplication and addition")
                clipped=trial.clamp(-bound,bound)
                after=clipped.to(p.dtype).clone()
                need(bool(torch.isfinite(after).all()),"Finite original-dtype result")
                raw=inputs.words(after);width=4 if p.dtype==torch.float32 else 8
                rows.append({"name":name,"active":True,"box":bound,
                    "clipped_coordinates":int((trial!=clipped).sum()),
                    "word_changes":sum(before[j:j+width]!=raw[j:j+width] for j in range(0,len(raw),width)),
                    "actual_delta_l2":float(torch.linalg.vector_norm(after.to(torch.float64)-old64))})
            need(after.untyped_storage().data_ptr()!=p.untyped_storage().data_ptr(),"Candidate does not alias original storage")
            result.append((name,after))
    need(len(result)==22 and len({t.untyped_storage().data_ptr() for _,t in result})==22,"Full independent candidate storage")
    return tuple(result),{"schema":"actual-backtrack-independent-fixed-proposal-v1",
        "label":LABELS[index],"original_norm_metadata":prepared.original_proposal["global_gradient_l2"],
        "original_step_f64":word(prepared.original_step),"factor_f64":word(FACTORS[index]),
        "step_f64":word(step),"blocks":rows,"full_blocks":22,"active_blocks":18,
        "active_coordinates":825228,"unused_coordinates":1968,
        "before_identity":prepared.input_identities["before.words"],
        "gradient_identity":prepared.input_identities["gradient_recursive.words"],
        "arithmetic":"Separate eager F64 gradient multiplication, addition, box clamp, cast to original dtype",
        "interpolation_of_old_after":False,"new_gradient_or_norm":False,"previous_candidate_as_start":False}
def run(cfg,modules,input_paths,store,progress):
    start=time.perf_counter();times={}
    progress.update(schema="actual-backtrack-progress-v1",current="original-input-admission",
                    complete_candidates=[],generation_counts={},target_payload_read_calls=0)
    prepared=inputs.load(cfg,input_paths)
    before_ids=identities(prepared.before);gradient_ids=identities(prepared.gradients)
    array_ids=identities((("embeddings",prepared.embeddings),("masks",prepared.masks)))
    put(store,"integration/INPUT_ADMISSION.json",{
        "schema":"actual-backtrack-original-input-admission-v1","input_identities":prepared.input_identities,
        "before":before_ids,"gradients":gradient_ids,"arrays":array_ids,"contexts":list(CONTEXTS),
        "full_blocks":22,"active_gradient_blocks":18,"target_payloads_read_before_generation":0,
        "original_norm_metadata":prepared.original_proposal["global_gradient_l2"],
        "original_step_f64":word(prepared.original_step),"baseline_score_records":8,
        "encoder_calls":0,"gradient_calls":0,"baseline_forward_calls":0})
    baseline=summarize(prepared.before_scores)
    need(baseline["mean_conditional_CE"]["hex_le"]=="47083934202ad23f"
         and baseline["pooled_CE"]["hex_le"]=="a0f8be63ff1ed23f","Saved original baseline CE words under the admitted environment")
    put(store,"baseline/AGGREGATE.json",baseline)
    reference_root=Path(modules["source_loader"].__file__).resolve().parent.parent/"reference"
    reference=modules["source_loader"].load_reference(reference_root)
    need(Path(reference.__file__).resolve()==(reference_root/"fixed_upper_phase_network_20261222/network.py").resolve(),"Pinned physical reference origin")
    engine=modules["carry_reference"].CarryReference(reference)
    physical_signature=repr(engine.signature)
    need(len(physical_signature)<=32768,"Bounded immutable physical signature")
    p=cfg["prices"]
    prices=modules["stateful_recursive"].FixedPathPrices(p["initial"],p["transition"],tuple(p["emission"]),p["stop"],p["units"],p["description"])
    prices.check();need((prices.initial,prices.transition,prices.emission,prices.stop)==PRICE,"Unchanged research price schedule")
    recording=modules["joint_recording"];actual=modules["stateful_actual"];records=modules["stateful_actual_records"]
    completed=[]
    for index,label in enumerate(LABELS):
        phase_start=time.perf_counter();prefix="candidates/"+label
        progress.update(current="construct-independent-candidate",candidate=label)
        proposed,proposal=propose(prepared,index)
        recording.save_bundle(store,prefix+"/parameters",proposed)
        put(store,prefix+"/PROPOSAL.json",proposal)
        model,body,projection=modules["input_model"].after_model(proposed,engine)
        full=recording.full_parameters(model,body,projection)
        ids=identities(full)
        need(ids==identities(proposed),"Every restored candidate word matches the independent proposal")
        need(all(t.requires_grad and t.is_leaf for _,t in full),"Original model identity requires-gradient flags retained without differentiation")
        need(not ({t.untyped_storage().data_ptr() for _,t in full}
                  &{t.untyped_storage().data_ptr() for _,t in prepared.before}),"Restored candidate never aliases before")
        trees=[];public_registry={};generation_start=time.perf_counter()
        progress["generation_counts"][label]=0
        for position,context in enumerate(CONTEXTS):
            progress.update(current="generate-all-eight-actual-trees",context=context)
            tree=actual.generate_actual_two_step(model,prepared.embeddings[position],prepared.masks[position],body,projection,
                                                source_profile_sha256=ACTUAL_SOURCE,shared_public=public_registry)
            trees.append(tree)
            records.write_generation(tree,lambda name,raw,c=context:store.write(prefix+"/context_%02d/"%c+name,raw))
            progress["generation_counts"][label]+=1
        need(len(trees)==8 and all(t.identity==trees[0].identity for t in trees),"All eight complete same-candidate trees precede target access")
        generation_seconds=time.perf_counter()-generation_start
        progress["current"]="read-fixed-targets-after-eight-trees"
        target_payloads=inputs.read_targets_after_all_eight(prepared,len(trees))
        progress["target_payload_read_calls"]+=32
        scored=[];scoring_start=time.perf_counter()
        for context,tree,target,original in zip(CONTEXTS,trees,target_payloads,prepared.before_scores):
            progress.update(current="score-own-context-actual-output",context=context)
            value=records.score_actual_tree(tree,target,prices)
            record=records.evaluation_record(tree,value)
            need(record["targets"]==original["targets"] and record["prices"]==original["prices"],"Exact baseline target identities and research price semantics")
            records.write_evaluation(tree,value,lambda name,raw,c=context:store.write(prefix+"/context_%02d/"%c+name,raw))
            scored.append(record)
        aggregate=summarize(tuple(scored))
        put(store,prefix+"/AGGREGATE.json",aggregate)
        engine._guard()
        need(identities(full)==ids and identities(prepared.before)==before_ids
             and identities(prepared.gradients)==gradient_ids
             and identities((("embeddings",prepared.embeddings),("masks",prepared.masks)))==array_ids
             and repr(engine.signature)==physical_signature,"Candidate scoring leaves source model, gradients, inputs and physical engine unchanged")
        checkpoint=store.files[prefix+"/parameters.words"]
        completed.append({"label":label,"completed":True,"step_f64":proposal["step_f64"],
                          "checkpoint":dict(checkpoint,science_member=prefix+"/parameters.words"),"aggregate":aggregate})
        progress["complete_candidates"].append(label)
        times[label]={"generation_and_retention_seconds":generation_seconds,
                      "scoring_aggregation_and_postcheck_seconds":time.perf_counter()-scoring_start,
                      "whole_candidate_seconds":time.perf_counter()-phase_start}
        del trees,model,body,projection,full,proposed,scored,target_payloads
    need(tuple(progress["complete_candidates"])==LABELS and progress["target_payload_read_calls"]==96,"All fixed proposals and all deferred targets completed exactly once")
    selection=select(baseline,tuple(completed))
    selection["original_before_checkpoint"]=prepared.input_identities["before.words"]
    put(store,"SELECTION.json",selection)
    put(store,"integration/POSTCHECK.json",{"before_parameters":identities(prepared.before),
        "gradient_parameters":identities(prepared.gradients),"input_arrays":identities((("embeddings",prepared.embeddings),("masks",prepared.masks))),
        "original_before_unchanged":identities(prepared.before)==before_ids,
        "original_gradient_unchanged":identities(prepared.gradients)==gradient_ids,
        "original_inputs_unchanged":identities((("embeddings",prepared.embeddings),("masks",prepared.masks)))==array_ids,
        "physical_signature":physical_signature,"physical_signature_unchanged":repr(engine.signature)==physical_signature})
    times["before_summary_seconds"]=time.perf_counter()-start
    put(store,"integration/TIMINGS.json",{"seconds":times,"sequential_same_process":True,
        "includes_raw_original_retention":True,"not_a_training_throughput_benchmark":True})
    summary={"schema":"actual-backtrack-three-fixed-result-v1","completed":True,"fixed_candidates":3,
        "complete_actual_trees":24,"actual_payload_occurrences":1824,"actual_leaf_scores":1752,
        "policy_nodes":216,"physical_edges":1944,"complete_parameter_checkpoints":3,
        "scientific_files":1890,"contexts":list(CONTEXTS),"baseline_forward_calls":0,
        "new_encoder_calls":0,"new_gradient_calls":0,"new_gradient_norm_calls":0,
        "soft_proxy_calls":0,"cross_target_pairings":0,"selected_label":selection["selected_label"],
        "selection_pending_external_native_and_retention":True,"paired_contrast_measured":False,
        "source_reused_training_inputs":True,"semantic_or_generalization_claim":False,
        "all_negative_candidates_retained":True,"original_failure_result_unchanged":True}
    put(store,"integration/SUMMARY.json",summary)
    need(len(store.files)==1890,"Complete prospective scientific namespace")
    progress["current"]="all-three-complete-pending-external-retention"
    return summary
