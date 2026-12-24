"""Twenty-five fixed synthetic outcomes; actual data, models and F64 candidates are absent."""
import copy
from fractions import Fraction as F
from finite_case_inputs import NAMES, case
from vertex_lp_fields import N, HARD, TOTAL, METRICS, ORDER
from vertex_lp_work import Work, Incomplete, record, need
from vertex_lp_proposal import propose
from vertex_lp_check import verify
from vertex_saved_calls import Calls


def records(matrix):
    for index in range(TOTAL+1):
        common = dict(seed=7103,row_number=index,epsilon=[1,512],eta=5,reference_only=True)
        if index == 0:
            yield dict(common,kind="uniform_root_objective",
                       coefficients=[record(a) for a in matrix["g"]])
        else:
            local = (index-1)%N
            common.update(input_index=local,identifier=matrix["identifiers"][local])
            if index <= HARD:
                yield dict(common,kind="hard_constraint",metric=METRICS[(index-1)//N],
                           relation="<=0",coefficients=[record(a) for a in matrix["H"][index-1]])
            else:
                yield dict(common,kind="root_improvement_constraint",relation=">0",
                           coefficients=[record(a) for a in matrix["R"][index-HARD-1]])


class PlannedCallback(RuntimeError):
    pass


def execute(book, output, checkpoint, state):
    calls = Calls(book, output, checkpoint, state, 43)
    state.update(outcomes=[], call_accounting=None)
    baseline, matrix_one = None, None
    try:
        for number,name in enumerate(NAMES):
            matrix, expected = case(name)
            ids = list(matrix["identifiers"])
            for mode in ("uniform_root","strict_root_feasibility"):
                label = "C"+str(number).zfill(2)+"_"+mode
                saved = calls.invoke(label+"_proposal", "proposal",
                    lambda observation: propose(records(matrix),ids,list(ORDER),mode,checkpoint,
                                                calls.reserve,calls.emit,observation))
                checked = calls.invoke(label+"_check", "independent_check",
                    lambda observation: verify(records(matrix),ids,list(ORDER),saved,checkpoint,observation))
                need(checked["problem_value"] == record(expected[mode])
                     and checked["complete"] is checked["passed"] is True, "fixed_exact_optimum")
                if mode == "uniform_root":
                    need(checked["positive_direction_verified"] is expected["primary_strict"],
                         "fixed_primary_strict_classification")
                else:
                    need(checked["positive_direction_verified"] is expected["positive_margin"],
                         "fixed_auxiliary_strict_classification")
                state["outcomes"].append(dict(case=name,mode=mode,passed=True,
                    status=checked["status"],value=checked["problem_value"],
                    positive=checked["positive_direction_verified"]))
                if number == 0 and mode == "uniform_root":
                    baseline, matrix_one = saved, matrix
        need(baseline is not None and matrix_one is not None, "saved_baseline_fixture")
        def negative(name, callback, error_type, message):
            checkpoint()
            error = None
            try:
                calls.invoke("N_"+name, "proposal" if name=="planned_callback" else
                             "bounded_value_check" if name=="returned_bit_cap" else "independent_check",
                             callback)
            except BaseException as caught:
                error = caught
            checkpoint()
            need(type(error) is error_type and (message is None or str(error)==message)
                 and calls.state["api_calls"][-1].get("failure_saved") is True,
                 "expected_rejection_with_preserved_actual_work:"+name)
            state["outcomes"].append(dict(case=name,passed=True,expected_rejection=True,
                                           error_type=type(error).__name__,message=str(error)))
            state["active_observation"] = None
        ids = list(matrix_one["identifiers"])
        bad = copy.deepcopy(baseline)
        bad["dual"] = [dict(row_index=0,weight=record(F(-1)))]
        negative("negative_dual", lambda obs:verify(records(matrix_one),ids,list(ORDER),bad,checkpoint,obs),
                 ValueError,"canonical_positive_sparse_dual")
        bad = copy.deepcopy(baseline)
        bad["claimed_value"] = record(F(2))
        negative("changed_claim", lambda obs:verify(records(matrix_one),ids,list(ORDER),bad,checkpoint,obs),
                 ValueError,"independent_exact_primal_dual_equality")
        def malformed(kind):
            for item in records(matrix_one):
                if item["row_number"] == 0:
                    if kind == "epsilon_bool": item["epsilon"] = [True,512]
                    elif kind == "row_number_bool": item["row_number"] = False
                if kind == "missing_last" and item["row_number"] == TOTAL:
                    return
                yield item
        for name, message, kind in (("epsilon_bool","fixed_reference_domain",ValueError),
                ("row_number_bool","complete_canonical_row_order",ValueError),
                ("missing_last",None,StopIteration)):
            negative(name, lambda obs:verify(malformed(name),ids,list(ORDER),baseline,checkpoint,obs),
                     kind,message)
        def planned():
            checkpoint()
            raise PlannedCallback("finite_injected_callback")
        negative("planned_callback",lambda obs:propose(records(matrix_one),ids,list(ORDER),
                    "uniform_root",planned,calls.reserve,calls.emit,obs),
                 PlannedCallback,"finite_injected_callback")
        def bit_failure(observation):
            work = Work(checkpoint,"bounded_value_fixture")
            try:
                left = work.checked(F(1 << 16384))
                right = work.checked(F(1 << 16384))
                return work.mul(left,right)
            finally:
                observation.update(complete=False,arithmetic=work.report())
        negative("returned_bit_cap",bit_failure,Incomplete,"returned_fraction_32768_bit_cap")
        last = state["api_calls"][-1]
        restored, identity = book.json(output.root/last["failure_file"],last["failure_identity"],8 << 20)
        observed = restored["observation"]
        arithmetic = observed["arithmetic"]
        expected_work = dict(registered_scalar_attempted=1,registered_scalar_returned=0,
                             maximum_fraction_bits=32769,checked_values=3)
        need(restored["incomplete"] is True and observed["complete"] is False
             and all(type(arithmetic[k]) is int and arithmetic[k]==v for k,v in expected_work.items()),
             "saved_multiplication_overflow_attempt_preserved_without_return")
        state["outcomes"][-1].update(saved_failure_identity=identity,operation_report=expected_work,
                                    two_generated_checked_operand_bits=16385)
        need(len(state["outcomes"]) == 25
             and len(state["api_calls"]) == 43 and not state["cleanup_failures"],
             "all_fixed_finite_outcomes")
        checkpoint()
        result = dict(schema="hepta.robust-vertex-LP.finite-result.v1",passed=True,
            outcomes=state["outcomes"],expected_outcomes=25,
            constructor_APIs=19,independent_checker_APIs=23,bounded_value_APIs=1,
            successful_proposals=18,successful_checks=18,expected_API_rejections=7,
            old_mean_zero_example_scope="Only the first two effective coordinates and root gain vanish; "
                                        "the other 94 zero-coefficient coordinates remain free.",
            new_actual_matrix_LP_calls=0,new_model_calls=0,new_AD_calls=0,
            fixture_generation_scope="Fixed small rational fixtures and serialization, outside Work scalar counters.")
        unused, pin = calls.save("QUALIFICATION.json",result)
        result["saved_identity"] = pin
        return result
    finally:
        state["call_accounting"] = calls.report()
