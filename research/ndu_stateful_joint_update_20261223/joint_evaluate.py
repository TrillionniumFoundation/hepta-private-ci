"""One fixed after-candidate soft evaluation, without another VJP or update."""
import time
import torch
from joint_quality import CONTEXTS,TargetPanel,terminal_utility
from joint_recording import need,put_json,full_parameters
from joint_graphs import native_shadow,save_generated,save_scored,objective_summary
from joint_update import JointProposal,identities
from stateful_phase_media import checked
from stateful_recursive import RecursivePreference,generate_two_step,score_recursive

def calibration_identities(panel):
    arrays=(("scales",panel.scales_f64),)
    arrays+=tuple((f"normalized_{m}",v) for m,v in panel.normalized.items())
    arrays+=tuple((f"zero_loss_{m}",v) for m,v in panel.zero_loss.items())
    arrays+=tuple((f"zero_normalized_loss_{m}",v) for m,v in panel.normalized_zero_loss.items())
    arrays+=tuple((f"zero_q_{m}",v) for m,v in panel.zero_q.items())
    return identities(arrays)

def evaluate_after(model,body,projection,embeddings,masks,proposal,store,*,progress=None):
    """Same panel object and prices returned by run_joint_update, exactly once.

    The complete wrapper must require this phase and both actual evaluations.
    Failure does not select the before model or silently skip the proposal.
    """
    if progress is None:progress={}
    need(type(proposal)is JointProposal and type(proposal.calibration)is TargetPanel,
         "The actual joint proposal and its original calibration")
    checked(embeddings,(8,4,768),torch.float32,"Fixed training embeddings")
    checked(masks,(8,4),torch.float32,"Fixed training masks")
    need(not embeddings.requires_grad and not masks.requires_grad and bool((masks==1).all()),
         "Nondifferentiated original input arrays")
    need(torch.get_num_threads()==1,"Frozen single-thread numerical profile")
    model._base();model._body(body);projection.check()
    panel=proposal.calibration;prices=proposal.prices
    full=full_parameters(model,body,projection);before=identities(full)
    need(before==proposal.summary["after_parameters"]==identities(proposal.after_parameters),
         "Every after parameter is the sole previously retained proposal")
    input_before=identities((("embeddings",embeddings),("masks",masks)))
    need(input_before==proposal.summary["input_array_identities"],"Same eight numerical inputs")
    calibration_before=calibration_identities(panel)
    prefix="train_after";started=time.perf_counter()
    put_json(store,prefix+"/INPUT_BINDINGS.json",{"schema":"stateful-after-input-bindings-v1",
       "parameters":before,"arrays":input_before,"same_original_panel_object":True,
       "calibration":calibration_before,"target_identities":panel.target_identities})
    with torch.no_grad():
        trees=[]
        for i,context in enumerate(CONTEXTS):
            progress.update(stage="after-generate-all-soft-trees",context=context,
                            after_completed_trees=len(trees))
            tree=generate_two_step(model,embeddings[i],masks[i],body,projection)
            trees.append(tree)
            save_generated(store,f"{prefix}/contexts/context_{context:02d}",tree)
        put_json(store,prefix+"/GENERATION_COMPLETE.json",{"contexts":list(CONTEXTS),
            "trees":8,"states":72,"raw_heads":608,"terminals":584,"edges":648,
            "after_quality_calls_before_complete":0,"additional_updates":0})
        generation_done=time.perf_counter();scored=[];shadows=[]
        preference=RecursivePreference((0.,0.),(1.,1.),(1.,1.),1.)
        for i,(context,tree) in enumerate(zip(CONTEXTS,trees)):
            progress.update(stage="after-score-fixed-candidate",context=context)
            records=[]
            def quality(mode,raw):
                row=panel.score(i,mode,raw);records.append(row);return row.corrected
            value=score_recursive(tree,preference,quality,terminal_utility,prices)
            shadow=native_shadow(tree,value)
            scored.append(value);shadows.append(shadow)
            save_scored(store,f"{prefix}/contexts/context_{context:02d}",tree,value,records,shadow)
        objective=objective_summary([v.value for v in scored],[v["root"] for v in shadows])
    put_json(store,prefix+"/OBJECTIVES.json",objective)
    current=identities(full);input_after=identities((("embeddings",embeddings),("masks",masks)))
    calibration_after=calibration_identities(panel)
    post={"parameters":current,"arrays":input_after,"calibration":calibration_after,
       "model_unchanged":current==before,"inputs_unchanged":input_after==input_before,
       "calibration_unchanged":calibration_after==calibration_before}
    put_json(store,prefix+"/IDENTITIES_AFTER.json",post)
    need(all(post[k] for k in ("model_unchanged","inputs_unchanged","calibration_unchanged")),
         "After evaluation changed its parameters, inputs or fixed calibration")
    need(objective["value_comparison_passed"],"After same-graph value consistency gate")
    old=proposal.summary["objective"]
    summary={"schema":"stateful-after-fixed-soft-evaluation-v1","completed":True,
       "context_order":list(CONTEXTS),"objective":objective,
       "before_training_J":old["training_J_mean_conditional"],
       "after_minus_before_J":objective["training_J_mean_conditional"]-old["training_J_mean_conditional"],
       "conditional_differences":[b-a for a,b in zip(old["conditional_recursive"],objective["conditional_recursive"])],
       "before_pooled_diagnostic":old["pooled_diagnostic_CE"],
       "after_minus_before_pooled_diagnostic":objective["pooled_diagnostic_CE"]-old["pooled_diagnostic_CE"],
       "same_calibration_object_and_words":True,"new_gradients":0,"new_updates":0,
       "selection":False,"negative_differences_preserved":True,"no_grad":True,
       "generation_and_retention_seconds":generation_done-started,
       "evaluation_before_summary_seconds":time.perf_counter()-started,
       "work":{"stem":8,"physical_carry":72,"physical_macro_steps":288,"heads":608,
               "policies":72,"terminal_caches":584,"all_target_losses":4864}}
    put_json(store,prefix+"/SUMMARY.json",summary)
    progress["stage"]="fixed-after-soft-evaluation-retained"
    return summary
