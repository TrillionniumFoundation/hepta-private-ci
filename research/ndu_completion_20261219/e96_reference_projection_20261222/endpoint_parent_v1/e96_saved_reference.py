"""Independently read the full96 actual-word slope; the actual CE reduction stays in saved rows."""
from fractions import Fraction as F
import time
from e96_pair_slot import Work, read_record
from margin_certificate import identical


def slope(boot,proposed,child,observations):
    note=dict(seed=proposed["seed"],k=proposed["k"],complete=False)
    observations.append(note)
    work=Work("read_full_E96_Armijo_reference")
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    try:
        boot.need(len(observations)<=24,"bounded_saved_96_slope_checks")
        p=read_record(proposed["actual_signed_products"][0],work,32768)
        work.need(p>0 and p==read_record(proposed["actual_directional_products"][0],work,32768),
                  "full_96_positive_root_prediction")
        threshold=work.div(p,work.checked(F(4)))
        work.need(threshold==read_record(proposed["armijo_reference_threshold"],work,32768),
                  "same_full_96_quarter_Armijo")
        work.time_check()
        observed=work.report()
        boot.need(child["complete"] is True and child["status"]=="assessed"
             and child["original_actual_metric_arithmetic_changed"] is False
             and all(type(child[k]) is int and child[k]>=0 for k in ("wall_ns","cpu_ns")),
             "complete_actual_child_reference_observation")
        trim=lambda v:{k:x for k,x in v.items() if k!="elapsed_ns"}
        boot.need(type(child["reference_reads"]["elapsed_ns"]) is int
             and child["reference_reads"]["elapsed_ns"]>=0
             and identical(trim(observed),trim(child["reference_reads"])),
             "independent_same_reference_parse_and_checked_costs")
        note["complete"]=True
        return p,threshold
    except BaseException as error:
        note["failure"]=dict(type=type(error).__name__,message=str(error))
        raise
    finally:
        note.update(arithmetic=work.report(),wall_ns=time.perf_counter_ns()-wall,
                    cpu_ns=time.process_time_ns()-cpu,new_model_exp_log_calls=0)
