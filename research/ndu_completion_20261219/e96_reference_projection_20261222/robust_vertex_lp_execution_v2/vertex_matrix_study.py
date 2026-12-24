"""Fixed saved matrices: exact primary proposal, saved checker, optional strict feasibility."""
import json
import time
from vertex_lp_fields import ORDER
from vertex_lp_work import need
from vertex_lp_proposal import propose
from vertex_lp_check import verify, same
from vertex_saved_calls import Calls, failure


def pin(plan, role):
    return {k:plan["pins"][role][k] for k in ("bytes","sha256")}


def origin(reader, plan):
    need(plan["schema"]=="hepta.robust-vertex-LP.actual-inputs.v1"
         and plan["seeds"]==[7103,8207,9301] and plan["epsilon"]==[1,512]
         and plan["eta"]==5 and plan["coordinate_order"]==list(ORDER),
         "same_actual_matrix_plan")
    manifest, actual, order, h = (reader.json(k) for k in
        ("actual_manifest","actual_result","actual_order","prior_H_public"))
    need(manifest["schema"]=="hepta.e96.saved-MAC-vertices.files.v1",
         "same_completed_saved_MAC_stage")
    for role, relative in plan["actual_member_map"].items():
        need(same(manifest["files"][relative],pin(plan,role)), "same_actual_member")
    need(h["job_id"]=="1a2a8704931-d253-1d370"
         and h["request_digest"]=="12c8f7ca7f27617c4c60789f5e966fa25378a0fee6a4a9c1d6e7f6a1824892cb"
         and type(h["exit_code"]) is int and h["exit_code"]==0
         and h["state"]=="succeeded" and h["timed_out"] is h["cancelled"] is False
         and all(h[k] is True for k in ("output_complete","output_durable",
               "terminal_publication_confirmed","stdout_eof","stderr_eof"))
         and h["stdout_bytes"]==1222 and h["stderr_bytes"]==0 and h["stderr"]=="",
         "same_real_successful_MAC_H_projection")
    terminal = json.loads(h["stdout"])
    need(terminal["passed"] is True and terminal["original_sources_unchanged"] is True
         and all(terminal["manifest"][k]==pin(plan,"actual_manifest")[k] for k in ("bytes","sha256"))
         and all(terminal["result"][k]==pin(plan,"actual_result")[k] for k in ("bytes","sha256")),
         "same_actual_stdout_result_binding")
    science = actual["science"]
    need(actual["passed"] is True and actual["failure"] is None
         and actual["source_before_after_equal"] is actual["runtime_before_after_equal"] is True
         and same(actual["inputs"]["before"],actual["inputs"]["after"])
         and same(science["inputs"]["before"],science["inputs"]["after"])
         and actual["inputs"]["before"]["actual_order"]==pin(plan,"actual_order")
         and science["passed"] is True and science["new_forward_calls"]==0
         and science["new_AD_calls"]==science["new_LP_solves"]==0
         and science["actual_qplus_gradient_claimed"] is False
         and science["current_only_training_inputs"] is True
         and science["unexposed_holdout_evaluated"] is False, "complete_prior_lineage")
    identifiers = order["ids"]
    need(type(identifiers) is list and len(identifiers)==len(set(identifiers))==512
         and all(type(i) is int for i in identifiers) and order["indices"]==list(range(512))
         and order["unexposed_holdout"] is False, "same_512_retained_IDs")
    need([v["seed"] for v in science["trials"]]==plan["seeds"], "same_complete_three_seeds")
    for seed, trial in zip(plan["seeds"],science["trials"],strict=True):
        saved = reader.json(str(seed)+"/summary")
        need(same(saved,trial) and saved["complete"] is True
             and saved["coordinate_order"]==list(ORDER)
             and saved["complete_rows"]==512 and saved["complete_vertex_records"]==2049
             and saved["constraints"]==2048 and saved["uniform_root_objectives"]==1
             and saved["original_projection_exact"] is saved["original_cost_extension_exact"] is True
             and saved["old_words"]["exact"] is True
             and saved["old_words"]["old_64_gradient_words"]==98304
             and saved["old_words"]["old_moment_words"]==1536
             and saved["old_words"]["old_leaf_words"]==655360,
             "old64_gradient_leaf_moment_and_MAC_lineage_preserved")
    return identifiers


def records(stream):
    for unused in range(2049):
        yield stream.next()
    stream.finish()


def execute(plan, reader, book, output, checkpoint, final_checkpoint, state):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    calls = Calls(book,output,checkpoint,state,12)
    state.update(seed_outcomes={str(s):dict(status="not_run",primary="not_run",
        strict_feasibility="not_run_conditional") for s in plan["seeds"]},
        input_admission_complete=False, call_accounting=None)
    primary = None
    def invoke(raw, label, role, callback):
        stream = reader.lines_from_bytes(raw,label)
        error = None
        try:
            return calls.invoke(label,role,lambda obs:callback(records(stream),obs))
        except BaseException as caught:
            error = caught
            raise
        finally:
            try:
                stream.close()
            except BaseException as cleanup:
                state["cleanup_failures"].append(failure(cleanup))
                if error is not None: error.add_note(str(cleanup))
                else: raise
    try:
        identifiers = origin(reader,plan)
        state["input_admission_complete"] = True
        for seed in plan["seeds"]:
            key, mode = str(seed), "uniform_root"
            outcome = state["seed_outcomes"][key]
            outcome.update(status="incomplete",primary="started")
            raw = reader.read(key+"/vertices")
            saved = invoke(raw,"S"+key+"_primary_proposal","proposal",
                lambda rows,obs:propose(rows,identifiers,list(ORDER),mode,checkpoint,
                                       calls.reserve,calls.emit,obs))
            checked = invoke(raw,"S"+key+"_primary_check","independent_check",
                lambda rows,obs:verify(rows,identifiers,list(ORDER),saved,checkpoint,obs))
            need(checked["seed"]==seed, "actual_seed_cannot_be_substituted")
            outcome.update(primary=checked["status"], uniform_root_upper=checked["problem_value"],
                           positive_direction_verified=checked["positive_direction_verified"])
            if checked["status"]=="root_optimum_with_strict_root_rows":
                outcome.update(status="strict_reference_root_optimum",
                    witness="S"+key+"_primary_proposal.json",
                    strict_feasibility="not_run_primary_already_strict")
            elif checked["status"]=="zero_uniform_root_optimum":
                outcome.update(status="zero_uniform_reference_optimum_no_positive_witness",
                    witness=None,strict_feasibility="not_run_zero_primary_bound")
            else:
                need(checked["status"]=="closed_root_optimum_strict_rows_unresolved",
                     "explicit_strictness_unresolved_class")
                mode = "strict_root_feasibility"
                outcome["strict_feasibility"] = "started"
                margin = invoke(raw,"S"+key+"_margin_proposal","proposal",
                    lambda rows,obs:propose(rows,identifiers,list(ORDER),mode,checkpoint,
                                           calls.reserve,calls.emit,obs))
                proof = invoke(raw,"S"+key+"_margin_check","independent_check",
                    lambda rows,obs:verify(rows,identifiers,list(ORDER),margin,checkpoint,obs))
                need(proof["seed"]==seed, "same_auxiliary_seed")
                outcome.update(status=proof["status"],strict_feasibility=proof["status"],
                    positive_direction_verified=proof["positive_direction_verified"],
                    witness="S"+key+"_margin_proposal.json" if proof["positive_direction_verified"] else None,
                    witness_uniform_root_value=proof["uniform_root_value"],
                    auxiliary_witness_claimed_uniform_root_optimal=False)
            del raw
            outcome["complete"] = True
        need(set(reader.before)==set(plan["pins"]) and not state["cleanup_failures"],
             "complete_fixed_input_inventory")
        checkpoint()
        return dict(schema="hepta.robust-vertex-LP.actual-study.v1",passed=True,
            seed_outcomes=state["seed_outcomes"],all_three_classified=True,
            epsilon=[1,512],eta=5,direction_norm="infinity",direction_radius=[1,1],
            future_physical_radius=[1,16],future_t_k=list(range(8)),
            mean_equalities_added=False,new_model_calls=0,new_AD_calls=0,
            integer_qplus_derivatives_claimed=False,actual_endpoints_evaluated=False,
            positive_reference_feasibility_only=True,all_dynamic_states_checked=False,
            unexposed_data_used=False)
    except BaseException as caught:
        primary = caught
        state["failure"] = failure(caught)
        raise
    finally:
        try:
            reader.recheck(final_checkpoint)
        except BaseException as cleanup:
            state["cleanup_failures"].append(failure(cleanup))
            if primary is not None: primary.add_note(str(cleanup))
            else: raise
        finally:
            state.update(call_accounting=calls.report(),wall_ns=time.perf_counter_ns()-wall,
                         cpu_ns=time.process_time_ns()-cpu)
