"""A finite qualification over the frozen grid kernel and its original checked arithmetic."""
import time
from saved_error_budget import Work, need, record
from grid_repair import intersect, CAPS
from grid_qualification_cases import CASES, DIRECT, ERRORS, PlannedStop, fixture
from grid_qualification_oracle import verify

ORACLE_CAPS={"fraction_operations":400000,"integer_operations":100000,"input_integer_checks":2000000}
DIRECT_CAPS={"fraction_operations":8,"integer_operations":32,"input_integer_checks":128}
RESERVED_CAPS={"fraction_operations":324,"integer_operations":1800084,"input_integer_checks":2880276}


def error_record(error):
    return None if error is None else {"type":type(error).__name__,"message":str(error)}


def expected_error(name,error):
    if name not in ERRORS or error is None:return False
    kind,message,unused=ERRORS[name]
    exact_type=PlannedStop if kind=="PlannedStop" else ValueError
    return type(error) is exact_type and (
        str(error).startswith(message) if message.endswith(":") else str(error)==message)


def direct_boundary(name,checkpoint,observation):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    observation.update(complete=False,primary_error=None,
                       scope="Shared Work primitive boundary, not an intersect call.")
    work=None
    try:
        work=Work(checkpoint,DIRECT_CAPS)
        left=work.ratio(work.iop("shl",1,8191 if name=="returned_16384_allowed" else 8192))
        right=work.ratio(work.iop("shl",1,8192))
        observation["multiplication_before"]=work.report()
        value=work.mul(left,right)
        observation["complete"]=True
        return record(value)
    except BaseException as error:
        observation["primary_error"]=error_record(error)
        raise
    finally:
        observation.update(arithmetic=None if work is None else work.report(),
            wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)


def account(progress,report,caps):
    need(type(report) is dict and report["caps"]==caps,"same_arithmetic_cap_profile")
    for key in RESERVED_CAPS:
        attempted,returned=report["attempted"][key],report["returned"][key]
        need(type(attempted) is type(returned) is int and 0<=returned<=attempted<=caps[key]+1,
             "honest_attempted_returned_with_one_rejection")
        progress["attempted"][key]+=attempted
        progress["returned"][key]+=returned
        need(progress["attempted"][key]<=progress["reserved"][key]<=RESERVED_CAPS[key],
             "whole_qualification_registered_budget")
    need(type(report["maximum_checked_fraction_bits"]) is int
         and type(report["maximum_checked_integer_bits"]) is int,"explicit_checked_not_returned_maxima")


def verify_rejection(name,error,observation):
    need(expected_error(name,error),"only_the_fixed_exception_is_expected")
    need(observation["complete"] is False and observation["primary_error"]==error_record(error),
         "first_exception_preserved_in_observation")
    report=observation["arithmetic"]
    if name in DIRECT:
        before=observation["multiplication_before"]
        need(report["attempted"]["fraction_operations"]==before["attempted"]["fraction_operations"]+1==3
             and report["returned"]["fraction_operations"]==before["returned"]["fraction_operations"]==2
             and report["maximum_checked_fraction_bits"]==16385
             and report["first_failure"]["code"]=="fraction_bit_cap",
             "rejected_multiplication_attempted_not_returned")
    else:
        need(observation["status"]=="unresolved_incomplete"
             and type(observation["rows_built"]) is int
             and observation["rows_built"]==ERRORS[name][2]
             and observation["selected_rows_verified"]==0,"fixed_partial_row_state")
        if name=="input_4097_rejected":
            need(report["first_failure"]["code"]=="checked_integer_bit_cap"
                 and report["maximum_checked_integer_bits"]==4097,"original_input_cap_not_increased")
        else:
            need(report["first_failure"] is None,"ordinary_contract_or_callback_is_not_budget_failure")


def execute(checkpoint,save,progress):
    need(callable(checkpoint) and callable(save) and type(progress) is dict and not progress,
         "fresh_grid_qualification_context")
    progress.update(complete=False,cases=[],completed_cases=0,attempted_apis=0,returned_apis=0,
        intersect_calls=0,direct_Work_calls=0,active=None,
        attempted=dict.fromkeys(RESERVED_CAPS,0),returned=dict.fromkeys(RESERVED_CAPS,0),
        reserved=dict.fromkeys(RESERVED_CAPS,0))
    oracle=Work(checkpoint,ORACLE_CAPS)
    try:
        for name in CASES:
            checkpoint()
            progress["active"]=name
            observation={};answer=independent=meta=None
            actual_error=fatal=None
            before=oracle.report()
            caps=DIRECT_CAPS if name in DIRECT else CAPS
            try:
                for key in RESERVED_CAPS:
                    progress["reserved"][key]+=caps[key]+1
                    need(progress["reserved"][key]<=RESERVED_CAPS[key],"finite_API_reservation")
                if name not in DIRECT:rows,objective,k,meta=fixture(name,oracle)
                else:meta={"scope":"two checked factors then one original Work.mul",
                           "factor_exponents":[8191 if name=="returned_16384_allowed" else 8192,8192]}
                def inner_checkpoint():
                    checkpoint()
                    if name=="planned_checkpoint" and observation.get("rows_built")==7:
                        raise PlannedStop("after_seven_complete_rows")
                    checkpoint()
                progress["attempted_apis"]+=1
                progress["direct_Work_calls" if name in DIRECT else "intersect_calls"]+=1
                try:
                    answer=(direct_boundary(name,inner_checkpoint,observation) if name in DIRECT else
                        intersect(rows,objective[0],objective[1],"exact_uniform_reference",k,
                                  inner_checkpoint,observation))
                except BaseException as error:actual_error=error
                if actual_error is None:progress["returned_apis"]+=1
                if observation.get("arithmetic") is not None:account(progress,observation["arithmetic"],caps)
                checkpoint()
                if name in ERRORS:
                    verify_rejection(name,actual_error,observation)
                    independent={"specified_rejection_verified":True}
                else:
                    if actual_error is not None:raise actual_error
                    if name in DIRECT:
                        value=oracle.saved(answer,16384)
                        need(value.denominator==1 and value.numerator==oracle.iop("shl",1,16383)
                             and observation["complete"] is True
                             and observation["arithmetic"]["attempted"]["fraction_operations"]==3
                             and observation["arithmetic"]["returned"]["fraction_operations"]==3
                             and observation["arithmetic"]["maximum_checked_fraction_bits"]==16384,
                             "original_returned_fraction_16384_allowed")
                        independent={"returned_fraction_bits":16384}
                    else:independent=verify(name,rows,objective,answer,observation,oracle,checkpoint)
                checkpoint()
            except BaseException as error:
                fatal=actual_error if actual_error is not None and not expected_error(name,actual_error) else error
                if fatal is not error:fatal.add_note("qualification_followup:"+type(error).__name__+":"+str(error))
            item={"case":name,"expected":"specified_rejection" if name in ERRORS else "returned",
                  "passed":fatal is None,"fixture":meta,"answer":answer,"observation":observation,
                  "independent_oracle":independent,"first_API_error":error_record(actual_error),
                  "qualification_error":error_record(fatal),"oracle_before":before,"oracle_after":oracle.report(),
                  "synthetic_only":True,"physical_feasibility_claimed":False}
            progress["cases"].append(item)
            progress["arithmetic"]={"API_attempted":dict(progress["attempted"]),
                "API_returned":dict(progress["returned"]),"oracle":oracle.report()}
            try:
                save("Q_"+name+".json",item)
                checkpoint()
            except BaseException as error:
                if fatal is not None:
                    fatal.add_note("qualification_preservation:"+type(error).__name__+":"+str(error))
                    raise fatal
                raise
            if fatal is not None:raise fatal
            progress["completed_cases"]+=1
        need(progress["completed_cases"]==20 and progress["attempted_apis"]==20
             and progress["returned_apis"]==13 and progress["intersect_calls"]==18
             and progress["direct_Work_calls"]==2,"all_fixed_20_cases_and_scopes")
        checkpoint();progress.update(complete=True,active=None)
        return {"complete":True,"cases":20,"returned":13,"specified_rejections":7,
                "intersect_calls":18,"shared_arithmetic_boundary_calls":2,
                "arithmetic":progress["arithmetic"],"physical_feasibility_claimed":False,
                "actual_science_results_read":False,"new_model_AD_LP_SMT_exp_log_calls":0}
    finally:
        progress["arithmetic"]={"API_attempted":dict(progress["attempted"]),
            "API_returned":dict(progress["returned"]),"oracle":oracle.report()}
