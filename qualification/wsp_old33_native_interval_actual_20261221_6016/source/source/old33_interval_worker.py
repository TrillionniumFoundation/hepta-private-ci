"""One fixed319 sufficient interval, never a full-value optimizer or new DP."""
from collections import Counter
from pathlib import Path
import hashlib,time
from exact_words import need,exact_f32_lift
from value_io import Evidence,checked_file
from bind_old33_inputs import KEY,read_bound_inputs,bind_family_reference_model,bind_R3_hidden_fields
from catalog_safe_binding import bind_qualified_safe_sets
from rank_checkpoint_probes import prepare_base
from interval_query_runner import RankQueryRunner
from aggregate_rank_interval import AggregateSafeInterval

def error_record(phase,error):
    chain=[];seen=set();current=error
    while current is not None and id(current) not in seen and len(chain)<4:
        seen.add(id(current))
        chain.append({"type":type(current).__name__,"message":str(current)[:2000]})
        current=current.__cause__ if current.__cause__ is not None else current.__context__
    return {"phase":phase,"chain":chain}

def stable_profile(value):
    return {k:v for k,v in value.items() if k not in (
        "glibc_fenv_raw_hex","MXCSR","profile_observations",
        "profile_fegetround_calls","profile_fegetenv_calls")}

def run(protocol,protocol_sha,profile_fn,guard_record,denied):
    start_cpu=time.process_time();start_wall=time.monotonic()
    counts=Counter();errors=[];partial={};profile=None;after=None
    query=None;planner=None;plan=None;source_binding=None;catalog=None
    logical_completed=False;exit_code=1;phase="create_outputs"
    out=Evidence(protocol["scientific_output_root"],25*1024*1024,4*1024*1024)
    def budget():
        need(time.process_time()-start_cpu<=36.0,"fixed 36s cooperative worker CPU")
        need(time.monotonic()-start_wall<=50.0,"fixed 50s cooperative worker wall")
    try:
        need(protocol["scientific_key"]==KEY and protocol["native_generation"]==0,
             "one frozen research identity, no live owner generation")
        need(protocol["limits"]["cooperative_cpu_seconds"]==36 and
             protocol["limits"]["cooperative_wall_seconds"]==50 and
             protocol["limits"]["native_calls"]==28 and
             protocol["limits"]["native_rows"]==8932,"fixed scientific budgets")
        phase="initial_actual_runtime"
        profile=profile_fn()
        out.json("NUMERIC_PROFILE_BEFORE.json",profile)
        out.json("GUARD_RECORD.json",guard_record)
        budget()
        phase="complete_saved_input_binding"
        need(sum(p["bytes"] for p in protocol["inputs"].values())==
             protocol["input_total_bytes"]<=7*1024*1024,"complete logical input byte cap")
        blobs,case,source_binding=read_bound_inputs(protocol,counts)
        safe_sets,masks,catalog=bind_qualified_safe_sets(protocol,blobs,counts)
        out.json("INPUT_PROVENANCE.json",source_binding)
        out.json("CATALOG_QUALIFICATION_REUSED.json",catalog)
        phase="complete_fixed_model_readback"
        base=prepare_base(blobs["checkpoint"],blobs["q147_lift"],counts)
        family=bind_family_reference_model(base,blobs["family_base_checkpoint"],counts)
        reference=bind_R3_hidden_fields(base,blobs["reference_r3_checkpoint"],counts)
        # This checks existing stored words; it performs no new RN32.
        for j in range(147):
            word=int.from_bytes(blobs["q147_f32"][4*j:4*j+4],"little")
            need(exact_f32_lift(word).to_bytes(8,"little")==
                 blobs["q147_lift"][8*j:8*j+8],"all original Q147 lifts")
            counts["original_exact_F32_lift_word_checks"]+=1
        out.json("MODEL_AND_HIDDEN_REFERENCE_BINDING.json",
                 {"family":family,"R3_nonQ":reference,
                  "saved_H_is_e6_same_call":True,
                  "Q_edit_changes_body_or_analytic_channels":False,
                  "new_R3_or_e6_body_calls":0,
                  "saved_R3_value_floor_replaced":False,
                  "new_literal_native_profile_is_not_NumPy_parity":True})
        budget()
        phase="fixed_row_wire_and_native_handle"
        query=RankQueryRunner(protocol,protocol_sha,blobs,base,masks,out,counts,profile,budget)
        phase="two_aggregate_interval_search"
        planner=AggregateSafeInterval(safe_sets,query,out.event,budget)
        plan=planner.run()
        out.json("SAFE_INTERVAL_RESULT.json",plan)
        out.json("QUERY_STAGE_COSTS.json",query.stage_costs)
        need(query.completed==len(planner.cache)==counts["complete_rank_policy_queries"]<=28,
             "same complete unique-policy accounting")
        need(counts["native_head_call_intents"]==counts["native_head_calls_returned"]==
             counts["native_status0_calls_returned"]==
             counts["native_fully_qualified_probe_calls"]==
             counts["query_model_artifacts_written"]==query.completed,
             "every generated scientific probe completed one native call")
        need(counts["native_fully_qualified_probe_rows"]==319*query.completed<=8932 and
             counts["query_argmax_rows_completed"]==319*query.completed,
             "full319 native and host-policy counts")
        need(counts["host_argmax_rows"]==319*(query.completed+1) and
             counts["host_score_comparisons"]<=46255,"all host argmax accounting")
        need(counts["fegetenv_call_intents"]==counts["fegetenv_calls_returned"]==
             3*query.completed and
             counts["fesetenv_call_intents"]==counts["fesetenv_calls_returned"]==
             query.completed,"full native call fenv bookkeeping")
        phase="ending_runtime_and_input_identity"
        after=profile_fn()
        need(stable_profile(after)==stable_profile(profile),
             "stable numeric/runtime conditions; sticky flags recorded separately")
        out.json("NUMERIC_PROFILE_AFTER.json",after)
        for role,pin in protocol["inputs"].items():
            checked_file(pin)
            counts["ending_input_file_readbacks"]+=1
        need(not denied,"no process/network/import denial events")
        budget()
        logical_completed=True
        exit_code=0
    except BaseException as error:
        errors.append(error_record(phase,error))
    finally:
        # Each failure prefix remains visible. A finalization error invalidates
        # scientific_completed even if the mathematical loop had returned.
        try:
            out.event({"kind":"TERMINAL","logical_loop_completed":logical_completed,
                       "phase":phase,"error_count_before_terminal":len(errors),
                       "native_target_intents":counts["native_head_call_intents"],
                       "actual_checkpoint_files":counts["query_model_artifacts_written"]})
        except BaseException as error:
            errors.append(error_record("terminal_event",error))
        if "EVENTS.jsonl" in out.streams:
            try:out.finish("EVENTS.jsonl")
            except BaseException as error:errors.append(error_record("event_stream_close",error))
        try:partial=out.close_open()
        except BaseException as error:errors.append(error_record("remaining_stream_close",error))
    complete=bool(logical_completed and not errors and not denied and not partial)
    if not complete:exit_code=1
    result={
        "schema":"hepta.old33q56.sufficient-bellman-interval.v1",
        "scientific_key":KEY,"protocol_sha256":protocol_sha,
        "scientific_completed":complete,"finalization_complete":complete,
        "status":"SUFFICIENT_INTERVAL_COMPUTED" if complete else "FAILED_OR_PARTIAL",
        "exit_code":exit_code,"case_id":"old33_08_train_07","states":319,"root":0,
        "coordinate":56,"original_family_words":4339,
        "interval":None if plan is None else plan["interval"],
        "interval_reason":None if plan is None else plan["reason"],
        "empty_interval_implies_global_value_infeasibility":False,
        "complete_true_value_feasible_domain_claimed":False,
        "full_NumPy_Actor_family_parity_claimed":False,
        "registered_NDU_or_deployment_qualification":False,
        "new_Actor_H_tanh_sigmoid_DP_BFS_Fraction_or_training_calls":0,
        "necessary_outer_DP_calls":0,"native_argmax_calls":0,
        "new_RN32_calls":0,"fixed_Q56_queries_are_real_search":True,
        "full_checkpoint_probe_files_written":counts["query_model_artifacts_written"],
        "optimized_or_deployment_candidates_selected":0,
        "iid17_unknown_request_reused":False,"Fresh6_read":False,
        "counts":dict(counts),
        "planner_counts":None if planner is None else dict(planner.counts),
        "queried_rank_intents":[] if query is None else sorted(query.attempted),
        "qualified_query_reports":[] if query is None else query.query_reports,
        "errors":errors,"denied_events":list(denied),"partial_streams":partial,
        "worker_process_cpu_seconds":time.process_time()-start_cpu,
        "worker_elapsed_wall_seconds":time.monotonic()-start_wall,
        "cost_scope":"worker inclusive; query phase records include failures; parent wait4 separate",
        "completion_requires":"this result plus successful entry, complete packets/manifest and independent parent",
    }
    out.json("RESULT.json",result)
    out.json("OUTPUT_MANIFEST.json",{
        "scientific_key":KEY,"files":[out.records[k] for k in sorted(out.records)],
        "total_tracked_bytes":out.total,"partial_streams":partial,
        "errors_present":bool(errors),"all_complete_records_closed":not out.streams})
    return exit_code,result
