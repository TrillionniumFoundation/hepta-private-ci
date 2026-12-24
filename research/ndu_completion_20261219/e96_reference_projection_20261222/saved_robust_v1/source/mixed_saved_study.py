"""One fixed robust diagnostic over original mixed96 scalars; all three accepted points retained."""
from pathlib import Path
from baseline_io import close_preserving
from exact_cost import need
from mixed_saved_rows import parse,interval,interval_record,SavedArithmetic,GzipRows,extract
from npz_cheap_math import Fold
from npz_ce_robust import analyze

TRIALS=((7103,4),(8207,5),(9301,4))


def json_file(root,name,inputs,reads):
    raw,pin=reads.read(root/name,inputs["files"][name],16<<20)
    return parse(raw)


def admit(inputs,reads,checkpoint):
    need(inputs["schema"]=="hepta.mixed96.saved-robust.inputs.v1"
         and inputs["trials"]==[list(v) for v in TRIALS] and inputs["epsilon"]==[1,512]
         and inputs["gamma"]==5 and inputs["rows"]==512,"fixed_mixed96_diagnostic_contract")
    root=Path(inputs["science_root"])
    manifest=json_file(root,"MANIFEST.json",inputs,reads)
    for name,pin in inputs["files"].items():
        if name!="MANIFEST.json":need(manifest[name]==pin,"original_manifest_complete_source_binding")
    parent=json_file(root,"RESULT.json",inputs,reads)
    need(parent["passed"] is True and parent["output_complete"] is True and parent["actual_child_exit"]==0
         and type(parent["actual_child_exit"]) is int and parent["timed_out"] is False
         and parent["errors"]==parent["io_errors"]==[] and parent["first_error"] is None
         and parent["identity_before"]==parent["identity_after"],"original_mixed96_saved_parent_closed")
    owner=parent["descendant_cleanup"]
    need(owner["complete"] is True and owner["final_waitid"]=="ECHILD" and owner["observed"]==[],
         "original_owner_saved_final_observation")
    order=json_file(root,"science/INPUT_ORDER.json",inputs,reads)
    ids=order["ids"]
    need(type(ids) is list and len(ids)==len(set(ids))==512 and all(type(v) is int for v in ids)
         and order["indices"]==list(range(512)) and order["unexposed_holdout"] is False,
         "complete_original_training_context_order")
    search=json_file(root,"science/SEARCH_RESULT.json",inputs,reads)
    need(search["complete"] is True and search["failed"] is None and search["active"] is None
         and search["completed_trials"]==16,"original_complete_24_slot_search")
    originals={}
    for seed,k in TRIALS:
        checkpoint();key=str(seed);prefix="science/"+key+"/k"+str(k)+"/"
        selected=search["seeds"][key]
        need(selected["selected_k"]==k and selected["status"]=="accepted"
             and selected["selection_provisional"] is False and len(selected["slots"])==8
             and parent["science"]["acceptance"][key] is True,"three_fixed_original_selections")
        decision=json_file(root,prefix+"DECISION.json",inputs,reads)
        expected={"root_net_CE_strict_increase","mean_quality_nondecrease","mean_pixel_error_nonincrease",
                  "mean_path_MAC_nonincrease","actual_reference_Armijo_quarter"}
        need(decision["accepted"] is True and decision["disposition"]=="accepted"
             and decision["reference_parameter_dimension"]==96 and set(decision["checks"])==expected
             and all(value is True for value in decision["checks"].values())
             and decision["check_evaluation"]==dict.fromkeys(expected,"evaluated"),
             "original_five_gates_and_mixed96_role_dimension")
        summary=json_file(root,prefix+"SUMMARY.json",inputs,reads)
        need(summary["seed"]==seed and summary["rows"]==512 and summary["input_ids"]==ids
             and summary["CE_evaluation_status"]=="evaluated" and summary["CE_rows_completed"]==512
             and summary["accepted_for_retained_training_domain"] is True
             and summary["production_adopted"] is False and summary["real_holdout_qualified"] is False,
             "same_complete_original_staged_summary")
        originals[seed]=summary
        for name,pin in inputs["files"].items():
            if name.startswith(prefix):
                need(parent["science"]["files"][name[len("science/"):]]==pin,
                     "parent_science_manifest_selected_scalar_identity")
    return root,ids,originals


def execute(inputs,reads,outputs,checkpoint):
    a=SavedArithmetic(checkpoint);gz=GzipRows(checkpoint)
    progress=dict(completed_trials=0,completed_rows=0,active=None)
    outputs.state_getters.update(arithmetic=a.report,gzip=gz.report,progress=lambda:dict(progress))
    root,ids,originals=admit(inputs,reads,checkpoint)
    results=[];primary=None
    try:
        for seed,k in TRIALS:
            prefix="science/"+str(seed)+"/k"+str(k)+"/"
            name=str(seed)+"_k"+str(k)+"_EXTRACTED_ROWS.jsonl"
            outputs.open_rows(name)
            fold=Fold(seed,k,ids,a);cheap=[];moments=[]
            sums={role:[0,0] for role in ("baseline","candidate")};conditional=[0,0]
            ce_negatives={name:[] for name in ("CE_upper_negative","CE_lower_nonpositive")}
            for start in range(0,512,32):
                checkpoint();progress["active"]=dict(seed=seed,k=k,start=start,rows=fold.rows)
                cn=prefix+"CE_TRACE_"+str(start).zfill(3)+".jsonl.gz"
                tn=prefix+"TRACE_"+str(start).zfill(3)+".jsonl.gz"
                raw,_=reads.read(root/cn,inputs["files"][cn],1<<20)
                ce_rows=list(gz.rows(raw,cn,"CE_TRACE"))
                raw,_=reads.read(root/tn,inputs["files"][tn],16<<20)
                iterator=gz.rows(raw,tn,"TRACE");count=0;row_error=None
                try:
                    for offset,(trace,trace_pin) in enumerate(iterator):
                        need(offset<32,"bounded_complete_original_volume")
                        ce_row,ce_pin=ce_rows[offset];index=start+offset
                        row,moment,gain=extract(seed,k,index,ids[index],trace,ce_row,fold)
                        for role in sums:
                            pair=interval(moment[role],True)
                            sums[role]=[sums[role][j]+pair[j] for j in (0,1)]
                        conditional=[conditional[j]+gain[j] for j in (0,1)]
                        for flag,value in ce_row["negative_or_unresolved"].items():
                            if value:ce_negatives[flag].append(dict(input_index=index,identifier=ids[index]))
                        row["source_rows"]=dict(TRACE=dict(relative=tn,uncompressed_row=trace_pin),
                            CE_TRACE=dict(relative=cn,uncompressed_row=ce_pin))
                        outputs.append_row(name,row);cheap.append(row);moments.append(moment)
                        count+=1;progress["completed_rows"]+=1
                    need(count==32,"all_original_32_rows")
                except BaseException as error:row_error=error;raise
                finally:
                    cleanup=close_preserving(iterator,gz.cleanup_failures,"TRACE_generator")
                    if cleanup is not None:
                        if row_error is not None:row_error.add_note(str(gz.cleanup_failures[-1]))
                        else:raise cleanup
                outputs.finish_volume(name);outputs.checkpoint_progress()
            outputs.close_rows(name)
            original=originals[seed];summary=fold.finish(original)
            need(summary["all_requested_saved_value_comparisons_equal"],"all_five_cheap_metrics_and_negatives_equal")
            for role,pair in sums.items():
                wanted=(pair[0]//512,-((-pair[1])//512))
                need(interval(original["root_moment"][role],True)==wanted,
                     "original_same_order_root_moment_sum_and_outward_division")
            need(interval(original["mean_conditional_net_CE_gain"])==
                 (conditional[0]//512,-((-conditional[1])//512)),"original_conditional_CE_interval_aggregation")
            need(all(original["negative_rows"][key]==rows and original["negative_counts"][key]==len(rows)
                     for key,rows in ce_negatives.items()),"all_original_CE_negative_rows_retained")
            summary.update(schema="hepta.mixed96.saved-scalar-crosscheck.v1",
                saved_row_moment_aggregation_equal=True,saved_conditional_CE_aggregation_equal=True,
                saved_CE_negative_rows=ce_negatives,new_exp_log_calls=0,
                input_scope="Original mixed96 scalar traces only; no reconstruction of any earlier missing trace.")
            robust=analyze(seed,k,ids,moments,cheap,a,checkpoint)
            robust["reused_kernel_schema"]=robust["schema"]
            robust.update(schema="hepta.mixed96.saved-moment.fixed-contamination.v1",
                input_origin="original mixed96 CE_TRACE moments and TRACE exact cheap means",
                original_mixed96_selection_unchanged=True,earlier_64_dimensional_results_used=False)
            stem=str(seed)+"_k"+str(k)
            outputs.save(stem+"_SAVED_SUMMARY.json",summary)
            outputs.save(stem+"_MOMENTS.json",dict(seed=seed,k=k,input_ids=ids,rows=moments,
                source_kind="original CE_TRACE; no new exp/log",original_selection_changed=False))
            outputs.save(stem+"_ROBUST.json",robust)
            results.append(dict(seed=seed,k=k,complete=True,root_strict_gate=robust["root_strict_gate"],
                hard_gates={key:value["nonincrease_certified"] for key,value in robust["hard_supports"].items()},
                all_four_robust_conditions_certified=robust["all_four_robust_conditions_certified"]))
            progress["completed_trials"]+=1;progress["active"]=None
        need(progress["completed_rows"]==1536 and progress["completed_trials"]==3
             and gz.kind_counts=={"TRACE":48,"CE_TRACE":48} and all(e["complete"] for e in gz.events)
             and not gz.cleanup_failures,"complete_fixed_3_by_512_saved_scalar_diagnostic")
    except BaseException as error:primary=error;raise
    finally:
        for relative,pin in inputs["files"].items():
            try:reads.read(root/relative,pin,16<<20)
            except BaseException as error:
                if primary is not None:primary.add_note("original_final_read:"+str(error))
                else:raise
    return dict(schema="hepta.mixed96.saved-robust-study.v1",complete=True,
        all_requested_saved_value_comparisons_equal=True,trials=results,input_ids=ids,
        arithmetic=a.report(),gzip=gz.report(),original_files_before_after_equal=True,
        new_model_calls=0,new_reverse_API_calls=0,new_LP_solves=0,new_exp_log_calls=0,
        fixed_epsilon=[1,512],fixed_gamma=5,original_selection_changed=False,
        earlier_64_dimensional_result_transfer=False,production_adopted=False,real_holdout_qualified=False)
