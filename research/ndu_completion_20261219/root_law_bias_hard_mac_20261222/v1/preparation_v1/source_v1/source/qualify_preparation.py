"""Finite synthetic qualification source. No original data/model/holdout is read."""
from fractions import Fraction as F
import hashlib
import struct
import time
import traceback
from bounded_npz import npy,selected
from candidate_gate import candidate,inner_actual_gates
from direction_certificate import certificate,infeasibility
from exact_box_lp import solve
from exact_cost import Q,need,number,record,word,counts,anchored_gradient,row_cost_delta
from preparation_io import Work,COUNTERS,ordinary_relative,Output
from qualification_fixtures import vec,archive,inputs,rows,summary
from qualification_fixtures import npy as fixture_npy

CASES=(
 "finite_f64","negative_zero","subnormal_preserved","nan_rejected","positive_inf_rejected",
 "negative_inf_rejected","wrong_dtype","wrong_shape","fortran_order","duplicate_header",
 "trailing_NPY","truncated_NPY","bad_magic","bad_version","non_ascii_header",
 "selected_zip_valid","duplicate_zip_member","zip_unknown_member","zip_missing_member",
 "zip_path_name","zip_payload_trailing","zip_nonfinite","canonical_fraction",
 "unreduced_fraction","negative_denominator","noncanonical_fraction","bool_count_rejected",
 "same_actual_count_tables","changed_root_count_rejected","nonzero_I_mask_rejected",
 "zero_actual_MAC_accepted","positive_actual_MAC_rejected","negative_actual_MAC_accepted",
 "strict_root_zero_rejected","quality_loss_rejected","pixel_increase_rejected",
 "Armijo_failure_rejected","actual_five_gates","one_round_candidate","single_inward_adjustment",
 "zero_prediction_ineligible","unknown_work_field","work_cap_rejected","negative_work_rejected",
 "relative_path_rejected","output_prewrite_cap","all_5120_anchors_and_cost_gradient",
 "exact_positive_weak_LP","exact_zero_weak_LP","wrong_dual_rejected","strict_margin_separator",
 "nonstrict_separator_rejected","radius_zero_rejected")
REJECT=set(CASES[3:15])|set(CASES[16:22])|set(CASES[23:27])|{
 "changed_root_count_rejected","nonzero_I_mask_rejected","unknown_work_field",
 "work_cap_rejected","negative_work_rejected","relative_path_rejected","output_prewrite_cap",
 "wrong_dual_rejected","nonstrict_separator_rejected","radius_zero_rejected"}


def execute(config,extra,output,checkpoint):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    need(config==dict(schema="hepta.hard-mac.synthetic-qualification.v1",cases=list(CASES),
         original_input_reads=0) and extra is None,"fixed_finite_qualification")
    work=Work(lambda event:output.append("WORK_EVENTS.jsonl.gz",event))
    reservation=work.reserve(dict(stage="finite_synthetic_qualification",cases=len(CASES),
        synthetic_gradients=1,synthetic_LPs=2,original_inputs=0))
    outcomes=[];first=None;artifacts={}
    finite=fixture_npy(struct.pack("<d",0.5))
    def selected_case(items):
        return selected(archive(items),{"a.npy"},{"a.npy":("<f8",(1,))},work,checkpoint)
    p0=[Q]+[0]*9
    actor0=[[0,0,Q] for _ in range(10)]
    actor2=[[Q//2,Q//2,0] for _ in range(10)]
    def integer_delta(changed=None,changed0=None):
        other=[list(v) for v in actor2]
        other[0][0]-=1;other[0][1]+=1
        return row_cost_delta(p0,p0,actor0,actor0 if changed0 is None else changed0,
                              actor2,other if changed is None else changed)
    def gradient():
        work.bump("gradient_calls_attempted",1)
        alpha,scale=inputs()
        def anchor(event):
            need(event["anchor_hex"]=="0x1.0000000000000p-1"
                 and number(event["signed_anchor_error"])==0,"synthetic_anchor_exact")
            output.append("SYNTHETIC_ANCHORS.jsonl.gz",event)
        value,report=anchored_gradient(rows(),alpha,scale,anchor,work.bump)
        work.bump("gradient_calls_returned",1)
        need(value==vec(200),"analytical_512_row_cost_gradient")
        artifacts["gradient"]=dict(value=[record(v) for v in value],work=report)
        return True
    def lp(zero):
        active=[]
        work.bump("LP_calls_attempted",1)
        def reserve(item):
            row=work.reserve(dict(synthetic=bool(zero),**item));active.append(row)
            if item["phase"]=="LP_pivot":
                work.bump("LP_pivots_reserved",1)
        def emit(event):
            output.append(("ZERO" if zero else "POSITIVE")+"_PIVOTS.jsonl.gz",event)
            work.bump("LP_pivots_completed",1);work.complete(active.pop())
        state={}
        value=solve(vec(1),vec(),vec(),vec(1 if zero else 0),F(1,16),
                    checkpoint,reserve,emit,state)
        work.bump("LP_calls_returned",1)
        for row in active:
            work.complete(row)
        need(number(value["certificate"]["optimal_value"])==(F(0) if zero else F(1,16)),
             "analytical_weak_LP_value")
        artifacts["zero_LP" if zero else "positive_LP"]=value
        return True
    def bad_cap():
        local=Work(lambda value:None)
        local.bump("LP_calls_attempted",COUNTERS["LP_calls_attempted"]+1)
    actions={
 "finite_f64":lambda:npy(finite,"<f8",(1,))==struct.pack("<d",0.5),
 "negative_zero":lambda:npy(fixture_npy(struct.pack("<Q",1<<63)),"<f8",(1,))==struct.pack("<Q",1<<63),
 "subnormal_preserved":lambda:npy(fixture_npy(struct.pack("<Q",1)),"<f8",(1,))==struct.pack("<Q",1),
 "nan_rejected":lambda:npy(fixture_npy(struct.pack("<Q",0x7ff0000000000001)),"<f8",(1,)),
 "positive_inf_rejected":lambda:npy(fixture_npy(struct.pack("<d",float("inf"))),"<f8",(1,)),
 "negative_inf_rejected":lambda:npy(fixture_npy(struct.pack("<d",-float("inf"))),"<f8",(1,)),
 "wrong_dtype":lambda:npy(fixture_npy(struct.pack("<d",1),descr=">f8"),"<f8",(1,)),
 "wrong_shape":lambda:npy(finite,"<f8",(2,)),
 "fortran_order":lambda:npy(fixture_npy(struct.pack("<d",1),header="{'descr':'<f8','fortran_order':True,'shape':(1,)}"),"<f8",(1,)),
 "duplicate_header":lambda:npy(fixture_npy(struct.pack("<d",1),header="{'descr':'<f8','descr':'<f8','shape':(1,)}"),"<f8",(1,)),
 "trailing_NPY":lambda:npy(finite+b"x","<f8",(1,)),
 "truncated_NPY":lambda:npy(finite[:-1],"<f8",(1,)),
 "bad_magic":lambda:npy(b"x"+finite[1:],"<f8",(1,)),
 "bad_version":lambda:npy(finite[:6]+b"\x03\x00"+finite[8:],"<f8",(1,)),
 "non_ascii_header":lambda:npy(finite[:10]+b"\xff"+finite[11:],"<f8",(1,)),
 "selected_zip_valid":lambda:selected_case([("a.npy",finite)])[0]["a.npy"]==struct.pack("<d",0.5),
 "duplicate_zip_member":lambda:selected_case([("a.npy",finite),("a.npy",finite)]),
 "zip_unknown_member":lambda:selected_case([("a.npy",finite),("b.npy",finite)]),
 "zip_missing_member":lambda:selected_case([]),
 "zip_path_name":lambda:selected_case([("../a.npy",finite)]),
 "zip_payload_trailing":lambda:selected_case([("a.npy",finite+b"x")]),
 "zip_nonfinite":lambda:selected_case([("a.npy",fixture_npy(struct.pack("<d",float("nan"))))]),
 "canonical_fraction":lambda:number(record(F(-1,7)))==F(-1,7),
 "unreduced_fraction":lambda:number(dict(numerator_hex="0x2",denominator_hex="0x4")),
 "negative_denominator":lambda:number(dict(numerator_hex="0x1",denominator_hex="-0x2")),
 "noncanonical_fraction":lambda:number(dict(numerator_hex="0X1",denominator_hex="0x2")),
 "bool_count_rejected":lambda:counts([True,Q-1],2),
 "same_actual_count_tables":lambda:integer_delta()[0]==F(3200,Q),
 "changed_root_count_rejected":lambda:integer_delta(changed0=[[1,0,Q-1]]+actor0[1:]),
 "nonzero_I_mask_rejected":lambda:integer_delta(changed=[[Q//2-1,Q//2,1]]+actor2[1:]),
 "zero_actual_MAC_accepted":lambda:inner_actual_gates(summary(),F(1))["all_five_inner_gates"],
 "positive_actual_MAC_rejected":lambda:not inner_actual_gates(summary(F(1,Q)),F(1))["all_five_inner_gates"],
 "negative_actual_MAC_accepted":lambda:inner_actual_gates(summary(F(-1,Q)),F(1))["all_five_inner_gates"],
 "strict_root_zero_rejected":lambda:not inner_actual_gates(summary(root_lower=0),F(1))["all_five_inner_gates"],
 "quality_loss_rejected":lambda:not inner_actual_gates(summary(quality=F(-1,Q)),F(1))["all_five_inner_gates"],
 "pixel_increase_rejected":lambda:not inner_actual_gates(summary(pixel=F(1,Q)),F(1))["all_five_inner_gates"],
 "Armijo_failure_rejected":lambda:not inner_actual_gates(summary(root_lower=1),F(1))["all_five_inner_gates"],
 "actual_five_gates":lambda:inner_actual_gates(summary(),F(1))["complete_success"] is False,
 "one_round_candidate":lambda:candidate(["0x0.0p+0"]*64,vec(F(1,16)),[vec(1),vec(),vec(),vec(-1)],0)["algebraically_eligible"],
 "single_inward_adjustment":lambda:candidate(["-0x0.0000000000001p-1022"]+["0x0.0p+0"]*63,
     vec(F(1,16)),[vec(1),vec(),vec(),vec(-1)],0)["inward_adjustments"]==[0],
 "zero_prediction_ineligible":lambda:not candidate(["0x0.0p+0"]*64,vec(),[vec(),vec(),vec(),vec()],0)["algebraically_eligible"],
 "unknown_work_field":lambda:work.bump("unregistered",1),
 "work_cap_rejected":bad_cap,
 "negative_work_rejected":lambda:work.bump("LP_calls_attempted",-1),
 "relative_path_rejected":lambda:ordinary_relative("../escape"),
 "output_prewrite_cap":lambda:Output(output.root,checkpoint,0).reserve_bytes("never_written",1,"fixture"),
 "all_5120_anchors_and_cost_gradient":gradient,
 "exact_positive_weak_LP":lambda:lp(False),
 "exact_zero_weak_LP":lambda:lp(True),
 "wrong_dual_rejected":lambda:certificate(vec(1),vec(),vec(),vec(1),F(1,16),(F(0),)*3,vec(),(F(0),)*3),
 "strict_margin_separator":lambda:infeasibility(vec(),vec(),vec(),vec(),F(1,16),(F(1),F(0),F(0)),(F(1),F(0),F(0)))["classification"]=="infeasible_reference_margin_profile",
 "nonstrict_separator_rejected":lambda:infeasibility(vec(),vec(),vec(),vec(),F(1,16),(F(0),)*3,(F(1),F(0),F(0))),
 "radius_zero_rejected":lambda:certificate(vec(),vec(),vec(),vec(),F(0),(F(0),)*3,vec(),(F(0),)*3)}
    try:
        need(set(actions)==set(CASES),"all_fixed_qualification_cases")
        for index,name in enumerate(CASES):
            checkpoint()
            caught=None;value=None
            try:
                value=actions[name]()
            except (ValueError,UnicodeError) as error:
                caught=dict(type=type(error).__name__,message=str(error))
            passed=caught is not None if name in REJECT else caught is None and value is True
            row=dict(index=index,name=name,expected="raises_ValueError_or_UnicodeError" if name in REJECT else "predicate_true",
                     passed=passed,rejection=caught)
            outcomes.append(row);output.append("CASE_RESULTS.jsonl.gz",row)
            need(passed,"qualification_case:"+name)
        output.json("SUBJECT_SUMMARY.json",artifacts)
        work.complete(reservation)
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:
            output.close()
        except BaseException as error:
            if first is None:
                first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    return dict(schema="hepta.hard-mac.synthetic-qualification-result.v1",
        passed=first is None and len(outcomes)==len(CASES),failure=first,cases=outcomes,
        work=work.report(),io_before_result=output.report(),original_inputs_read=0,
        new_original_cost_vectors=0,new_original_LPs=0,new_models=0,new_endpoints=0,
        synthetic_gradient_calls=1,synthetic_LP_calls=2,
        wall_before_result_ns=time.perf_counter_ns()-wall,cpu_before_result_ns=time.process_time_ns()-cpu,
        scope="Finite algebra/parser/registry cases. Owner cleanup is checked by the actual enclosing phase; no fault-injection coverage claimed.")
