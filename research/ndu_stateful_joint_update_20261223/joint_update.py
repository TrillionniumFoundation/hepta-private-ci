"""Single fixed joint ascent; callers own source/input admission and transport."""
from dataclasses import dataclass
import hashlib,time
import torch
from stateful_phase_media import checked
from stateful_recursive import (FixedPathPrices,RecursivePreference,generate_two_step,score_recursive)
from joint_quality import CONTEXTS,TargetPanel,terminal_utility
from joint_recording import (need,raw_words,put_json,save_bundle,full_parameters,
    validate_initial,compare_gradients,propose_parameters)
from joint_graphs import (native_shadow,save_generated,save_scored,tracked_tensors,
    save_intermediate_gradients,objective_summary)

INPUT_ZIP_SHA="6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"
INPUT_MANIFEST_SHA="c9a1bdfe47e36d8add5b5e1afbde6572e41de4000b9b585c9f8892b2485e026e"
@dataclass(frozen=True)
class JointProposal:
    after_parameters:tuple
    summary:dict
    calibration:object
    prices:object

def identities(named):
    return {name:{"bytes":len(raw_words(p)),"sha256":hashlib.sha256(raw_words(p)).hexdigest()}
            for name,p in named}

def admit_inputs(embeddings,masks,payloads,prices,origins):
    checked(embeddings,(8,4,768),torch.float32,"Eight fixed training embeddings")
    checked(masks,(8,4),torch.float32,"Eight fixed masks")
    need(not embeddings.requires_grad and not masks.requires_grad and bool((masks==1).all()),
         "Fixed nondifferentiated embedding/mask inputs")
    need(type(payloads)is tuple and len(payloads)==8
         and all(type(r)is tuple and len(r)==4 and all(type(v)is bytes for v in r) for r in payloads),
         "Separate original train target bytes")
    need(type(origins)is dict and origins.get("context_order")==list(CONTEXTS)
         and origins.get("input_zip_sha256")==INPUT_ZIP_SHA
         and origins.get("input_manifest_sha256")==INPUT_MANIFEST_SHA,
         "Exact externally verified private-input provenance")
    need(type(prices)is FixedPathPrices,"Frozen external price object")
    prices.check()
    need((prices.initial,prices.transition,prices.emission,prices.stop)==
         (.125,.03125,(.015625,.03125,.03125,.0625),.00390625),"Fixed research prices")
    need(torch.get_num_threads()==1,"Frozen single-thread numerical profile")

def run_joint_update(model,body,projection,embeddings,masks,target_payloads,
                     original_parts,prices,store,origins,*,progress=None):
    """Generate all eight trees, score once, compare once, propose once.

    store.write(relative_name, raw_bytes) must be create-only, bounded and durable.
    Its owner preserves full exceptions, prefixes and final postchecks, including
    write/finalization failures. This function has no retry or exception suppression.
    It neither decodes evaluation inputs nor calls actual codec emission.
    """
    if progress is None:progress={}
    started=time.perf_counter();timings={}
    progress["stage"]="admission"
    admit_inputs(embeddings,masks,target_payloads,prices,origins)
    active=validate_initial(model,body,projection,original_parts)
    full=full_parameters(model,body,projection)
    before=identities(full)
    input_before=identities((("embeddings",embeddings),("masks",masks)))
    put_json(store,"train/INPUT_BINDINGS.json",{"schema":"stateful-joint-input-bindings-v1",
        "external":origins,"parameters":before,"arrays":input_before,
        "target_bytes_sha256":[[hashlib.sha256(v).hexdigest() for v in row] for row in target_payloads],
        "source_and_archive_admission":"Owned by the separately frozen complete wrapper",
        "context_order":list(CONTEXTS)})
    save_bundle(store,"train/parameters/before",full)
    save_bundle(store,"train/input_arrays",(("embeddings",embeddings),("masks",masks)))
    start=time.perf_counter();trees=[]
    for i,context in enumerate(CONTEXTS):
        progress.update(stage="generate-all-soft-trees",context=context,completed_trees=len(trees))
        tree=generate_two_step(model,embeddings[i],masks[i],body,projection)
        trees.append(tree)
        save_generated(store,f"train/contexts/context_{context:02d}",tree)
    need(len(trees)==8,"Every tree precedes any target loss calculation")
    timings["all_generation_and_retention_seconds"]=time.perf_counter()-start
    put_json(store,"train/GENERATION_COMPLETE.json",{"contexts":list(CONTEXTS),
       "trees":8,"states":72,"raw_heads":608,"terminals":584,"edges":648,
       "quality_calls_before_complete":0,"actual_codec_calls":0})
    progress["stage"]="fixed-target-calibration"
    panel=TargetPanel(target_payloads)
    put_json(store,"train/targets/METADATA.json",panel.metadata())
    target_arrays=tuple((f"normalized_mode_{m}",panel.normalized[m]) for m in (1,2,3))
    target_arrays+=(("scales",panel.scales_f64),)
    for m in range(4):
        target_arrays+=((f"zero_loss_{m}",panel.zero_loss[m]),
            (f"zero_normalized_loss_{m}",panel.normalized_zero_loss[m]),(f"zero_q_{m}",panel.zero_q[m]))
    save_bundle(store,"train/targets/normalized",target_arrays)
    progress["stage"]="score-complete-generated-trees"
    start=time.perf_counter();scored=[];shadows=[];proxies=[];tracking=[]
    preference=RecursivePreference((0.,0.),(1.,1.),(1.,1.),1.)
    for i,(context,tree) in enumerate(zip(CONTEXTS,trees)):
        progress["context"]=context
        records=[]
        def quality(mode,raw):
            row=panel.score(i,mode,raw);records.append(row);return row.corrected
        value=score_recursive(tree,preference,quality,terminal_utility,prices)
        need(len(records)==76,"Exactly one all-target scoring per generated head")
        shadow=native_shadow(tree,value)
        scored.append(value);shadows.append(shadow);proxies.append(tuple(records))
        tracking.append(tracked_tensors(tree,value,records))
        save_scored(store,f"train/contexts/context_{context:02d}",tree,value,records,shadow)
    values=[x.value for x in scored];native=[x["root"] for x in shadows]
    objective=objective_summary(values,native)
    put_json(store,"train/OBJECTIVES.json",objective)
    J=torch.stack(values).mean();native_J=torch.stack(native).mean()
    timings["all_scoring_and_retention_seconds"]=time.perf_counter()-start
    # The references are built from exactly these heads, feedbacks and policies;
    # no second forward, target permutation, rollout or risk choice is selected.
    tracked=tuple(v for groups in tracking for group in groups for _,v in group)
    params=tuple(p for _,p in active)
    need(len({id(x) for x in params+tracked})==len(params)+len(tracked),
         "No accidental duplicate VJP input object")
    progress["stage"]="recursive-complete-vjp"
    start=time.perf_counter()
    grads=torch.autograd.grad(J,params+tracked,retain_graph=True,create_graph=False,
                              allow_unused=False)
    recursive=grads[:18];intermediate=grads[18:]
    timings["recursive_vjp_seconds"]=time.perf_counter()-start
    save_bundle(store,"train/parameters/gradient_recursive",
                tuple((name,g) for (name,_),g in zip(active,recursive)))
    offset=0
    for context,groups in zip(CONTEXTS,tracking):
        length=sum(len(group) for group in groups)
        save_intermediate_gradients(store,f"train/contexts/context_{context:02d}",groups,
                                    intermediate[offset:offset+length])
        offset+=length
    need(offset==len(intermediate),"Every intermediate VJP word retained")
    intermediate_finite=all(bool(torch.isfinite(x).all()) for x in intermediate)
    progress["stage"]="native-terminal-complete-vjp"
    start=time.perf_counter()
    native_grads=torch.autograd.grad(native_J,params,retain_graph=False,create_graph=False,
                                     allow_unused=False)
    timings["native_vjp_seconds"]=time.perf_counter()-start
    save_bundle(store,"train/parameters/gradient_native",
                tuple((name,g) for (name,_),g in zip(active,native_grads)))
    comparison=compare_gradients(active,recursive,native_grads)
    comparison["all_intermediate_gradients_finite"]=intermediate_finite
    comparison["value_comparison_passed"]=objective["value_comparison_passed"]
    comparison["passed"]=(comparison["passed"] and intermediate_finite
                          and objective["value_comparison_passed"])
    put_json(store,"train/COMPARISON.json",comparison)
    need(comparison["passed"],"Frozen same-graph value/gradient consistency gate failed")
    progress["stage"]="one-fixed-projection"
    start=time.perf_counter()
    after,proposal=propose_parameters(full,active,recursive)
    save_bundle(store,"train/parameters/after",after)
    put_json(store,"train/PROPOSAL.json",proposal)
    timings["proposal_and_retention_seconds"]=time.perf_counter()-start
    progress["stage"]="complete-input-and-before-model-postcheck"
    current=identities(full);input_after=identities((("embeddings",embeddings),("masks",masks)))
    put_json(store,"train/IDENTITIES_AFTER.json",{"parameters":current,"arrays":input_after,
       "original_parameter_words_unchanged":current==before,"input_arrays_unchanged":input_after==input_before})
    need(current==before and input_after==input_before,"Original live model or inputs changed")
    timings["runner_before_summary_seconds"]=time.perf_counter()-started
    summary={"schema":"stateful-one-joint-update-result-v1","completed":True,
       "context_order":list(CONTEXTS),"objective":objective,"gradient_consistency":comparison,
       "proposal":proposal,"prices":{"initial":prices.initial,"transition":prices.transition,
            "emission":list(prices.emission),"stop":prices.stop,"units":prices.units,
            "description":prices.description,"measured_compute":False},
       "parameters":{"active_blocks":18,"active_coordinates":825228,"full_blocks":22,
                     "flow_coordinates_preserved_not_optimized":1968},
       "work":{"stem":8,"physical_carry":72,"physical_macro_steps":288,
               "public_projection":64,"heads":608,"policies":72,"terminal_caches":584,
               "all_target_losses":4864,"actual_codec_emissions":0,"updates":1},
       "timings":timings,"all_zeros_retained":True,
       "actual_serialized_quality_evaluated_here":False,"acceptance_or_selection":False,
       "global_neural_optimum_claimed":False,"BP_free_claimed":False,
       "original_model_unchanged":True,"after_parameters":identities(after),
       "input_array_identities":input_before,
       "after_objective_status":"Required separate one-time no-grad evaluation, not yet executed"}
    put_json(store,"train/SUMMARY.json",summary)
    progress["stage"]="joint-candidate-retained"
    return JointProposal(after,summary,panel,prices)
