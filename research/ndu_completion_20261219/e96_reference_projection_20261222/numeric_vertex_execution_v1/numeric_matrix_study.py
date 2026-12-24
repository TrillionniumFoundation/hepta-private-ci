"""The same three fixed original-rational matrices, six proposals, three independent checks."""
import time
from vertex_lp_fields import ORDER
from vertex_lp_work import need
from vertex_matrix_study import origin,records
from vertex_saved_calls import failure
from numeric_saved_calls import NumericCalls
from numeric_vertex_work import NumericalUnresolved
from numeric_vertex_proposal import propose
from dyadic_vertex_check import verify


def execute(plan,reader,book,output,checkpoint,final_checkpoint,state):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    calls=NumericCalls(book,output,checkpoint,state,9)
    output.append("EVENTS.jsonl.gz",dict(event="fixed_numeric_actual_started",
        seeds=plan["seeds"],numeric_proposals_upper=6,independent_checks=3,
        exact_failed_dictionary_not_replayed=True))
    state.update(seed_outcomes={str(s):dict(status="not_run",uniform_root="not_run",strict_interior="not_run")
        for s in plan["seeds"]},input_admission_complete=False,call_accounting=None)
    primary_error=None
    def invoke(raw,label,role,callback):
        stream=reader.lines_from_bytes(raw,label)
        first=None
        try:
            return calls.invoke(label,role,lambda obs:callback(records(stream),obs))
        except BaseException as error:
            first=error
            raise
        finally:
            try:
                stream.close()
            except BaseException as cleanup:
                state["cleanup_failures"].append(failure(cleanup))
                if first is not None: first.add_note(str(cleanup))
                else: raise
    def numerical(raw,label,mode,identifiers,outcome):
        try:
            value=invoke(raw,label,"proposal",lambda rows,obs:propose(
                rows,identifiers,list(ORDER),mode,checkpoint,obs))
            outcome[mode]=dict(status="untrusted_proposal_complete",file=label+".json")
            return value
        except NumericalUnresolved as error:
            checkpoint()
            last=state["api_calls"][-1]
            need(last["label"]==label and last.get("failure_saved") is True
                 and not state["cleanup_failures"],"only_preserved_local_numeric_failure_may_continue")
            outcome[mode]=dict(status="unresolved_numeric_proposal",failure=failure(error),
                saved_failure=last["failure_file"],identity=last["failure_identity"],
                same_call_not_retried=True,no_infeasibility_inferred=True)
            state["active_observation"]=None
            return None
    try:
        identifiers=origin(reader,plan)
        state["input_admission_complete"]=True
        for seed in plan["seeds"]:
            key=str(seed)
            outcome=state["seed_outcomes"][key]
            outcome["status"]="started"
            raw=reader.read(key+"/vertices")
            p=numerical(raw,"S"+key+"_uniform_proposal","uniform_root",identifiers,outcome)
            q=numerical(raw,"S"+key+"_interior_proposal","strict_interior",identifiers,outcome)
            checked=invoke(raw,"S"+key+"_independent_check","independent_check",
                lambda rows,obs:verify(rows,identifiers,list(ORDER),p,q,checkpoint,obs))
            need(checked["seed"]==seed and checked["complete"] is True
                 and checked["new_LP_solves"]==0,"same_seed_complete_independent_bounds")
            outcome.update(status=checked["status"],complete=True,
                positive_direction_verified=checked["positive_direction_verified"],
                uniform_root_lower=checked["uniform_root_lower"],
                closed_root_upper=checked["closed_root_upper"],
                objective_gap_upper=checked["objective_gap_upper"],
                selection=checked["selection"],alpha=checked["alpha"],
                independent_result="S"+key+"_independent_check.json",
                witness_file="S"+key+"_independent_check.json" if checked["positive_direction_verified"] else None,
                all_original_rows_verified=checked["verified_witness_all_2048_original_rows"],
                full_candidate_scans_completed=checked["full_candidate_scans_completed"])
            del raw
        need(set(reader.before)==set(plan["pins"]) and not state["cleanup_failures"],
             "complete_original_input_inventory")
        checkpoint()
        outcomes=list(state["seed_outcomes"].values())
        return dict(schema="hepta.robust-vertex.numeric-actual-study.v1",passed=True,
            bounded_protocol_completed=True,seed_outcomes=state["seed_outcomes"],
            all_three_independently_classified=True,
            positive_seed_count=sum(v["positive_direction_verified"] for v in outcomes),
            all_numeric_proposals_completed=all(v["returned"] for v in state["api_calls"]
                if v["role"]=="proposal"),
            unresolved_numeric_API_count=sum(v.get("failure_saved",False) for v in state["api_calls"]),
            numeric_failure_does_not_mean_original_problem_infeasible=True,
            independent_bound_uncertainty_not_a_zero_bound=True,
            epsilon=[1,512],eta=5,direction_norm="infinity",direction_radius=[1,1],
            future_physical_radius=[1,16],future_t_k=list(range(8)),
            mean_equalities_added=False,original_uniform_objective_preserved=True,
            new_model_calls=0,new_AD_calls=0,actual_endpoints_evaluated=False,
            integer_qplus_derivatives_claimed=False,all_dynamic_states_checked=False,
            unexposed_data_used=False)
    except BaseException as error:
        primary_error=error
        state["failure"]=failure(error)
        raise
    finally:
        try:
            reader.recheck(final_checkpoint)
        except BaseException as cleanup:
            state["cleanup_failures"].append(failure(cleanup))
            if primary_error is not None: primary_error.add_note(str(cleanup))
            else: raise
        finally:
            state.update(call_accounting=calls.report(),wall_ns=time.perf_counter_ns()-wall,
                         cpu_ns=time.process_time_ns()-cpu)
