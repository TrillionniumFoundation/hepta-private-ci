"""Finite predeclared synthetic qualification; actual seed inputs are not read."""
import time
import traceback
from margin_certificate import need
from margin_qualification import qualify

def execute(config,pins,output,checkpoint):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    counts=dict(reserve_calls=0,emit_calls=0,registered_scalar_upper=0,proof_fraction_checks_upper=0)
    first=None;result=None
    def event(kind,item):
        checkpoint()
        need(counts["reserve_calls"]+counts["emit_calls"]<100000,"qualification_callback_cap")
        if kind=="reserve":
            phase=item.get("phase")
            expected={"case","phase","registered_scalar_upper"}
            if phase=="strict_margin_initialization_and_certificate":
                expected.add("proof_fraction_checks_upper")
                need(item["registered_scalar_upper"]==20000 and item["proof_fraction_checks_upper"]==20000,
                     "qualification_initial_units")
            else:
                expected.update(("index","entering"))
                need(phase=="strict_margin_pivot" and item["registered_scalar_upper"]==34842
                     and type(item["index"]) is int and 0<=item["index"]<20000
                     and type(item["entering"]) is int and 0<=item["entering"]<261,"qualification_pivot_units")
            need(set(item)==expected and type(item["case"]) is str,"qualification_reservation_shape")
            output.append("QUALIFICATION_EVENTS.jsonl.gz",dict(kind=kind,record=item))
            counts["reserve_calls"]+=1;counts["registered_scalar_upper"]+=item["registered_scalar_upper"]
            counts["proof_fraction_checks_upper"]+=item.get("proof_fraction_checks_upper",0)
        else:
            need(kind=="emit" and item.get("event") in
                 ("qualification_case","qualification_pivot","qualification_verifier"),"qualification_event_kind")
            output.append("QUALIFICATION_EVENTS.jsonl.gz",dict(kind=kind,record=item))
            counts["emit_calls"]+=1
    try:
        need(config==dict(schema="hepta.strict-margin.qualification-plan.v1",cases=34,real_seed_inputs=False),
             "exact_finite_qualification_config")
        result=qualify(checkpoint,lambda item:event("reserve",item),lambda item:event("emit",item))
        need(result["complete"] is True and result["all_expected_outcomes"] is True
             and len(result["cases"])==34,"all_finite_boundaries_completed")
        output.json("QUALIFICATION.json",result)
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:output.close()
        except BaseException as error:
            if first is None:first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    return dict(schema="hepta.strict-margin.qualification-result.v1",passed=first is None,failure=first,
        qualification=result,callback_work=counts,io_before_result=output.report(),
        wall_before_result_ns=time.perf_counter_ns()-wall,cpu_before_result_ns=time.process_time_ns()-cpu,
        new_real_seed_LPs=0,new_models=0,new_gradients=0,new_endpoints=0,holdout_read=False)
