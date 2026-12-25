"""Ten fixed geometries and fifteen finite boundaries; no retained matrix is opened."""
import copy
from fractions import Fraction as F
from finite_case_inputs import NAMES, case, vector
from vertex_lp_fields import N, HARD, TOTAL, METRICS, ORDER
from vertex_lp_work import Work, Incomplete, record, need
from numeric_vertex_proposal import propose
from dyadic_vertex_check import verify
from numeric_saved_calls import NumericCalls


def records(matrix):
    for index in range(TOTAL+1):
        common=dict(seed=7103,row_number=index,epsilon=[1,512],eta=5,reference_only=True)
        if index==0:
            yield dict(common,kind="uniform_root_objective",coefficients=[record(a) for a in matrix["g"]])
        else:
            local=(index-1)%N
            common.update(input_index=local,identifier=matrix["identifiers"][local])
            if index<=HARD:
                yield dict(common,kind="hard_constraint",metric=METRICS[(index-1)//N],
                    relation="<=0",coefficients=[record(a) for a in matrix["H"][index-1]])
            else:
                yield dict(common,kind="root_improvement_constraint",relation=">0",
                    coefficients=[record(a) for a in matrix["R"][index-HARD-1]])


def fraction(value):
    need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"}
         and all(type(v) is str for v in value.values()),"fixed_fixture_fraction_record")
    return F(int(value["numerator_hex"],16),int(value["denominator_hex"],16))


class PlannedCallback(RuntimeError):
    pass


def execute(book,output,checkpoint,state):
    calls=NumericCalls(book,output,checkpoint,state,45)
    output.append("EVENTS.jsonl.gz",dict(event="fixed_numeric_qualification_started",
        actual_matrix_reads=0,expected_outcomes=25,expected_APIs=45))
    state.update(outcomes=[],call_accounting=None)
    baseline=matrix_one=None
    names=tuple(NAMES)+("weak_hard_equalities_allow_strict_root",)
    try:
        for number,name in enumerate(names):
            if name==names[-1]:
                matrix,expected=case("one_axis")
                matrix.update(H=(vector(1),vector(-1))+(vector(),)*(HARD-2),
                              g=vector(0,1),R=(vector(0,1),)*N)
                optimum,positive=F(1),True
            else:
                matrix,expected=case(name)
                optimum=expected["uniform_root"]
                positive=name in ("one_axis","infinity_not_l1","strict_open_supremum",
                                  "do_not_add_mean_zero","nondyadic_optimum")
            ids=list(matrix["identifiers"])
            proposals={}
            for mode in ("uniform_root","strict_interior"):
                label="C"+str(number).zfill(2)+"_"+mode
                proposals[mode]=calls.invoke(label,"proposal",lambda obs:propose(
                    records(matrix),ids,list(ORDER),mode,checkpoint,obs))
            checked=calls.invoke("C"+str(number).zfill(2)+"_check","independent_check",
                lambda obs:verify(records(matrix),ids,list(ORDER),
                    proposals["uniform_root"],proposals["strict_interior"],checkpoint,obs))
            if name==names[-1]:
                need(float.fromhex(proposals["strict_interior"]["numeric_kappa_hex"])==0.0
                     and checked["selection"]=="primary_certified",
                     "auxiliary_zero_does_not_exclude_weak_hard_primary")
            upper=fraction(checked["closed_root_upper"])
            lower=None if checked["uniform_root_lower"] is None else fraction(checked["uniform_root_lower"])
            need(upper>=optimum and (lower is None or lower<=optimum)
                 and checked["positive_direction_verified"] is positive
                 and checked["complete"] is True,"fixed_geometry_rigorous_bounds_and_classification")
            state["outcomes"].append(dict(case=name,passed=True,status=checked["status"],
                known_closed_optimum=record(optimum),lower=checked["uniform_root_lower"],
                upper=checked["closed_root_upper"],positive=positive))
            if number==0:
                baseline,matrix_one=proposals["uniform_root"],matrix
        need(baseline is not None,"saved_numeric_fixture")
        def saved(point,mode="uniform_root",dual=None):
            value=copy.deepcopy(baseline)
            value.update(mode=mode,point_hex=[float(x).hex() for x in point],
                dual=[] if dual is None else dual,
                auxiliary_strict_hard_rows_only_sufficient=mode=="strict_interior")
            return value
        def check_case(name,matrix,p,q,positive,extra):
            ids=list(matrix["identifiers"])
            checked=calls.invoke("M_"+name,"independent_check",
                lambda obs:verify(records(matrix),ids,list(ORDER),p,q,checkpoint,obs))
            need(checked["complete"] is True and checked["positive_direction_verified"] is positive,
                 "fixed_manual_classification:"+name)
            extra(checked)
            state["outcomes"].append(dict(case=name,passed=True,status=checked["status"],
                positive=positive,selection=checked["selection"],
                lower=checked["uniform_root_lower"],upper=checked["closed_root_upper"]))
        matrix,unused=case("one_axis")
        matrix["H"]=(vector(F(1,1<<100)),)+(vector(),)*(HARD-1)
        check_case("hard_violation_below_float_tolerance",matrix,saved(vector(1)),None,False,
            lambda v:need(v["observation"]["scans"][0]["hard_upper_positive_indices"]==[0],
                          "tiny_actual_hard_violation_rejected"))
        matrix,unused=case("one_axis")
        matrix["R"]=(vector(F(1,1<<200)),)*N
        check_case("positive_root_below_fixed_bound_resolution",matrix,saved(vector(1)),None,False,
            lambda v:need(v["status"]=="no_positive_witness_certified_not_infeasibility"
                and v["zero_root_indices"]==[],"uncertain_positive_not_called_infeasible"))
        matrix,unused=case("one_axis")
        matrix["H"]=(vector(F(1,3),F(-1,3)),)+(vector(),)*(HARD-1)
        check_case("rational_zero_cancellation_unresolved",matrix,saved(vector(1,1)),None,False,
            lambda v:need(fraction(v["observation"]["scans"][0]["maximum_hard_upper"])==F(1,1<<160),
                          "outward_cancellation_must_not_be_zeroed"))
        matrix,unused=case("one_axis")
        matrix["g"]=vector(-1)
        zero=saved(vector(),dual=[dict(row_index=HARD,weight_hex=1.0.hex())])
        check_case("zero_point_and_root_dual_sign",matrix,zero,None,False,
            lambda v:need(v["status"]=="zero_uniform_closed_optimum_certified"
                and fraction(v["closed_root_upper"])==0,"root_dual_sign_and_zero_not_improvement"))
        matrix,unused=case("strict_open_supremum")
        check_case("fixed_twenty_bit_strict_repair",matrix,saved(vector(1,0,1)),
            saved(vector(F(1,4),F(1,4),1),"strict_interior"),True,
            lambda v:need(fraction(v["alpha"])==1-F(1,1<<20)
                and v["full_candidate_scans_completed"]==3,"fixed_exact_dyadic_repair"))
        matrix,unused=case("one_axis")
        matrix["g"]=vector(1<<16383)
        check_case("large_legal_coefficient_no_dictionary_growth",matrix,saved(vector(1)),None,True,
            lambda v:need(fraction(v["uniform_root_lower"])==1<<16383
                and v["observation"]["arithmetic"]["maximum_checked_integer_bits"]==16544,
                "fixed_coefficient_and_shift_bit_boundary"))
        def negative(name,role,callback,error_type,message):
            checkpoint()
            caught=None
            try:
                calls.invoke("N_"+name,role,callback)
            except BaseException as error:
                caught=error
            checkpoint()
            need(type(caught) is error_type and (message is None or str(caught)==message)
                and calls.state["api_calls"][-1].get("failure_saved") is True,
                "expected_preserved_rejection:"+name)
            state["outcomes"].append(dict(case=name,passed=True,expected_rejection=True,
                type=type(caught).__name__,message=str(caught)))
            state["active_observation"]=None
        ids=list(matrix_one["identifiers"])
        bad=saved(vector(1),dual=[dict(row_index=0,weight_hex=(-1.0).hex())])
        negative("negative_dual","independent_check",
            lambda obs:verify(records(matrix_one),ids,list(ORDER),bad,None,checkpoint,obs),
            ValueError,"exact_nonnegative_dual_multiplier")
        bad=saved(vector(1));bad["point_hex"][0]=(1.0+2.0**-52).hex()
        negative("outside_infinity_box","independent_check",
            lambda obs:verify(records(matrix_one),ids,list(ORDER),bad,None,checkpoint,obs),
            ValueError,"exact_numeric_point_in_original_box")
        bad=saved(vector(1));bad["point_hex"][0]="nan"
        negative("nonfinite_point","independent_check",
            lambda obs:verify(records(matrix_one),ids,list(ORDER),bad,None,checkpoint,obs),
            ValueError,"canonical_finite_numeric_word")
        bad=saved(vector(1));bad["point_hex"][0]="inf"
        negative("infinite_point","independent_check",
            lambda obs:verify(records(matrix_one),ids,list(ORDER),bad,None,checkpoint,obs),
            ValueError,"canonical_finite_numeric_word")
        def malformed(kind):
            for item in records(matrix_one):
                if kind=="epsilon_bool" and item["row_number"]==0: item["epsilon"]=[True,512]
                if kind=="seed_bool" and item["row_number"]==0: item["seed"]=True
                if kind=="missing_last" and item["row_number"]==TOTAL: return
                yield item
        for name,kind,message in (("epsilon_bool",ValueError,"fixed_reference_domain"),
                                  ("seed_bool",ValueError,"fixed_seed"),
                                  ("missing_last",StopIteration,None)):
            negative(name,"independent_check",lambda obs:verify(
                malformed(name),ids,list(ORDER),baseline,None,checkpoint,obs),kind,message)
        def planned():
            checkpoint()
            raise PlannedCallback("fixed_injected_callback")
        negative("planned_callback","proposal",lambda obs:propose(
            records(matrix_one),ids,list(ORDER),"uniform_root",planned,obs),
            PlannedCallback,"fixed_injected_callback")
        def bit_failure(observation):
            work=Work(checkpoint,"numeric_boundary_original_scalar_cap")
            try:
                left=work.checked(F(1<<16384));right=work.checked(F(1<<16384))
                return work.mul(left,right)
            finally:
                observation.update(complete=False,arithmetic=work.report())
        negative("returned_bit_cap","bounded_value_check",bit_failure,Incomplete,
                 "returned_fraction_32768_bit_cap")
        last=state["api_calls"][-1]
        restored,pin=book.json(output.root/last["failure_file"],last["failure_identity"],8<<20)
        observed=restored["observation"]["arithmetic"]
        wanted=dict(registered_scalar_attempted=1,registered_scalar_returned=0,
                    maximum_fraction_bits=32769,checked_values=3)
        need(restored["incomplete"] is True and restored["observation"]["complete"] is False
            and all(type(observed[k]) is int and observed[k]==v for k,v in wanted.items()),
            "actual_attempted_failed_multiplication_saved_without_return")
        state["outcomes"][-1].update(saved_failure_identity=pin,original_work=wanted)
        need(len(state["outcomes"])==25 and len(state["api_calls"])==45
            and not state["cleanup_failures"],"complete_fixed_numeric_qualification")
        checkpoint()
        result=dict(schema="hepta.robust-vertex.numeric-finite-result.v1",passed=True,
            outcomes=state["outcomes"],expected_outcomes=25,expected_APIs=45,
            successful_proposals=20,successful_checks=16,expected_API_rejections=9,
            proposal_APIs=21,independent_checker_APIs=23,bounded_value_APIs=1,
            geometry_cases=10,manual_return_cases=6,negative_cases=9,
            numerical_status_never_used_as_exact_acceptance=True,
            actual_matrix_reads=0,new_model_calls=0,new_AD_calls=0,
            fixture_generation_scope="Fixed rational constants, serialization and comparisons of known "
                "small fixture values are outside Work scalar counters; whole wall/CPU remains measured.")
        unused,pin=calls.save("QUALIFICATION.json",result)
        result["saved_identity"]=pin
        return result
    finally:
        state["call_accounting"]=calls.report()
