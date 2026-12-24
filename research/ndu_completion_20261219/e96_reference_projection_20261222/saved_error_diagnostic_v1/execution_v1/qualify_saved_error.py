"""Fifteen fixed hand-oracle cases; source only until Root dispatches this exact stage."""
from saved_error_budget import Work,GRID,need,record
from saved_error_math import decompose,hard_support,robust
from saved_error_mac import paired,FAMILIES,Q
from saved_error_words import exact_word
from saved_error_rows import align
from saved_error_admission import classify,H_ID,H_DIGEST


class PlannedStop(RuntimeError):
    pass


def zeros(w):
    value=w.ratio(0)
    return {name:[value]*512 for name in ("negative_quality_delta","pixel_delta","MAC_delta")}


def moment_rows(before,after):
    return [{"baseline":before,"candidate":after} for unused in range(512)]


def node_fixture(weights,counts,exponent):
    rows=[]
    for name,(length,width) in FAMILIES.items():
        for i in range(length):
            c=[Q]+[0]*(width-1)
            if name=="actor_0" and i==0:c=[0,0,Q]
            table={"counts":c,"grid_size":Q,"input_hex":["fixed_equal_integer_fixture"]*width}
            if name=="actor_2":
                chosen=(weights,counts,exponent) if i==0 else ([1,0,0],[Q,0,0],0)
                a,c,e=chosen
                table.update(weights=list(a),counts=list(c),total_weight=sum(a),common_denominator_exponent=e)
            rows.append({"family":name,"position":i,"returned":True,"compiled":table})
    return {"nodes":rows}


def joined():
    pins={key:{"bytes":width,"sha256":"0"*64} for key,width in (("reward",2560),("numerators",10240))}
    row={"complete":True,"seed":7103,"input_index":0,"identifier":1059,
         "root_mixture_row_moments":None,"CE_evaluation_status":"not_evaluated",
         "endpoints":{},"staged_CE_payload":{}}
    ce={"complete":True,"seed":7103,"input_index":0,"identifier":1059,
        "CE_evaluation_status":"evaluated","endpoints":{}}
    for role in ("baseline","candidate"):
        row["endpoints"][role]={"spec":{"seed":7103,"weight_role":role,"input_index":0,"identifier":1059},
            "baseline_restored":True,"metrics":{"qplus_CE":None,"CE_evaluation_status":"not_evaluated","readiness":"cheap_ready"}}
        row["staged_CE_payload"][role]={key:dict(value) for key,value in pins.items()}
        ce["endpoints"][role]={"qplus_CE":{},"root_mixture_row_moment":{},
                              "payload":{key:dict(value) for key,value in pins.items()}}
    return row,ce


def oracle(name,w,checkpoint):
    if name=="identity":
        p=w.ratio(1,16)
        out=decompose((GRID,GRID),(GRID,GRID),(0,0),(0,0),p,w)
        need(w.saved(out["log_transform_remainder"]["lo"])==w.saved(out["log_transform_remainder"]["hi"])==0
             and w.saved(out["moment_linear_minus_prediction"]["lo"])==w.ratio(-1,16),
             "oracle_identity")
        return out
    if name=="half_moment":
        out=decompose((GRID,GRID),(GRID//2,GRID//2),(GRID//10,(GRID+4)//5),(0,0),w.ratio(1,16),w)
        need(w.saved(out["log_transform_remainder"]["lo"])==0
             and w.saved(out["log_transform_remainder"]["hi"])==w.ratio(1,20)
             and w.saved(out["moment_linear_minus_prediction"]["lo"])==w.ratio(3,80),
             "oracle_integral_log2_bounds")
        return out
    if name=="hard_uniform_pass_vertex_fail":
        out=hard_support([w.ratio(1)]+[w.ratio(-1,256)]*511,w)
        need(w.saved(out["sum"])==w.ratio(-255,256)
             and w.saved(out["support"])==w.ratio(767,67108864) and out["nonincrease"] is False,
             "oracle_full_512_hard_vertex")
        return out
    if name=="zero_hard_missing_CE":
        out=robust(None,zeros(w),w)
        need(out["root"] is None and out["root_status"]=="not_evaluated"
             and out["all_four_conditions"] is None
             and all(v["nonincrease"] is True and w.saved(v["support"])==0 for v in out["hard"].values()),
             "oracle_exact_zero_hard_not_strict_or_fabricated_CE")
        return out
    if name=="uniform_root_pass_vertex_fail":
        rows=moment_rows((GRID,GRID),(255*GRID//256,255*GRID//256));rows[0]["candidate"]=(2*GRID,2*GRID)
        out=robust(rows,zeros(w),w);root=out["root"]
        need(w.saved(root["maximum_ratio_lower"])==w.saved(root["maximum_ratio_upper"])==w.ratio(67109631,67108864)
             and w.saved(root["gain_lower_without_new_log"])==w.ratio(-767,335544320)
             and w.saved(root["gain_upper_without_new_log"])==w.ratio(-767,335548155)
             and root["strict"] is False,"oracle_same_weight_worst_root")
        return out
    if name=="root_interval_unresolved":
        out=robust(moment_rows((GRID,GRID),(GRID-1,GRID+1)),zeros(w),w)
        need(out["root"]["strict"] is None and out["all_four_conditions"] is None,
             "oracle_no_tolerance_for_root_crossing")
        return out
    if name=="paired_quantization":
        before=node_fixture([3,1,0],[3*Q//4-1,Q//4+1,0],2)
        after=node_fixture([1,3,0],[Q//4,3*Q//4,0],2)
        expected=w.sub(w.ratio(1600),w.ratio(3200,Q))
        out=paired(before,after,expected,w)
        need(w.saved(out["normalized_saved_actor2_delta"]["lo"])==w.saved(out["normalized_saved_actor2_delta"]["hi"])==1600
             and w.saved(out["paired_quantization_residual"]["lo"])==w.saved(out["paired_quantization_residual"]["hi"])==w.ratio(-3200,Q)
             and w.saved(out["paired_quantization_absolute_bound"])==w.ratio(9600,Q),
             "oracle_quantization_without_same_cell_assumption")
        return out
    if name=="paired_nonunit_weight_mass":
        counts=[3*Q//4-1,Q//4+1,0]
        before=node_fixture([3*Q//4,Q//4,0],counts,52)
        after=node_fixture([3*Q//4,Q//4+1,0],counts,52)
        out=paired(before,after,w.ratio(0),w)
        expected=w.ratio(2400,Q+1)
        need(w.saved(out["normalized_saved_actor2_delta"]["lo"])<expected<
             w.saved(out["normalized_saved_actor2_delta"]["hi"])
             and w.saved(out["normalized_sum_rounding_width"])==w.ratio(1,GRID),
             "oracle_normalization_distinct_from_integer_cell")
        return out
    if name=="finite_word_boundaries":
        words=("-0x0.0p+0","0x0.0000000000001p-1022","0x1.fffffffffffffp+1023")
        values=[exact_word(text,w) for text in words]
        need(values[0]==0 and values[1]==w.ratio(1,1<<1074)
             and values[2]==w.ratio(((1<<53)-1)<<971),"oracle_exact_finite_word_integer_ratio")
        return {"words":list(words),"values":[record(v) for v in values],"new_float_conversions":0}
    if name in ("CE_join","CE_payload_mismatch","missing_CE"):
        row,ce=joined()
        if name=="CE_payload_mismatch":ce["endpoints"]["candidate"]["payload"]["reward"]["sha256"]="1"*64
        if name=="missing_CE":ce=None
        align(row,ce,7103,0,1059,True)
        return {"joined":True,"physical_CE_stays_null":True,"scope":"header_and_payload_only"}
    if name=="returned_fraction_bit_boundary":
        a,b=w.ratio(1<<8192),w.ratio(1<<8192)
        w.mul(a,b)
        raise ValueError("oracle_bit_overrun_was_not_rejected")
    if name=="closed_original_failure":
        public={"job_id":H_ID,"request_digest":H_DIGEST,"exit_code":1,"complete":True,"durable":True,
                "terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True}
        result=classify(public,{"passed":False,"first_error":"synthetic original failure","errors":["synthetic"]})
        need(result["analysis_admitted"] is False and result["status"]=="original_outer_failure_not_analyzed",
             "oracle_old_H_failure_never_upgraded")
        return {"synthetic_fixture":True,"classification":result}
    if name=="dedicated_callback":
        def stop():
            checkpoint()
            raise PlannedStop("dedicated_finite_callback")
        w.checkpoint=stop
        w.ratio(1)
    raise ValueError("fixed_qualification_case")


CASES=("identity","half_moment","hard_uniform_pass_vertex_fail","zero_hard_missing_CE",
       "uniform_root_pass_vertex_fail","root_interval_unresolved","paired_quantization",
       "paired_nonunit_weight_mass","finite_word_boundaries","CE_join","CE_payload_mismatch",
       "missing_CE","returned_fraction_bit_boundary","closed_original_failure","dedicated_callback")
ERRORS={"CE_payload_mismatch":(ValueError,"CE_consumed_same_physical_payload_pins"),
        "missing_CE":(ValueError,"same_complete_separate_CE_row"),
        "returned_fraction_bit_boundary":(ValueError,"fraction_bit_cap:"),
        "dedicated_callback":(PlannedStop,"dedicated_finite_callback")}
TOTAL={"fraction_operations":100000,"integer_operations":200000,"input_integer_checks":400000}
PER_CASE={"fraction_operations":20000,"integer_operations":30000,"input_integer_checks":60000}

def execute(checkpoint,save,progress):
    need(type(progress) is dict and not progress and callable(save),"fresh_qualification_progress")
    progress.update(cases=[],completed=False,attempted=dict.fromkeys(TOTAL,0),returned=dict.fromkeys(TOTAL,0))
    for name in CASES:
        checkpoint()
        caps={key:min(PER_CASE[key],TOTAL[key]-progress["attempted"][key]) for key in TOTAL}
        need(all(v>0 for v in caps.values()),"qualification_global_arithmetic_limit")
        w=Work(checkpoint,caps);error=None;answer=None
        try:answer=oracle(name,w,checkpoint)
        except BaseException as caught:error=caught
        finally:
            report=w.report()
            for key in TOTAL:
                progress["attempted"][key]+=report["attempted"][key]
                progress["returned"][key]+=report["returned"][key]
        expected=ERRORS.get(name)
        matched=(error is None if expected is None else
                 type(error) is expected[0] and str(error).startswith(expected[1]))
        if name=="returned_fraction_bit_boundary":
            matched=matched and report["attempted"]["fraction_operations"]==3
            matched=matched and report["returned"]["fraction_operations"]==2
            matched=matched and report["maximum_checked_fraction_bits"]==16385
        observation={"case":name,"expected":"returned" if expected is None else "specified_rejection",
            "passed":bool(matched),"answer":answer,"arithmetic":report,
            "first_error":None if error is None else {"type":type(error).__name__,"message":str(error)},
            "synthetic_qualification_only":True}
        progress["cases"].append(observation)
        try:
            save("Q_"+name+".json",observation)
            checkpoint()
        except BaseException as persistence_error:
            if error is not None and not matched:
                error.add_note("qualification_preservation_failure:"+type(persistence_error).__name__+":"+str(persistence_error))
                raise error
            raise
        if not matched:
            if error is not None:raise error
            raise ValueError("finite_oracle_not_satisfied:"+name)
    need(len(progress["cases"])==15 and all(v["passed"] for v in progress["cases"])
         and all(progress["attempted"][key]<=TOTAL[key] for key in TOTAL),"all_fixed_finite_cases")
    progress["completed"]=True
    return {"complete":True,"cases":15,"returned":11,"specified_rejections":4,
            "arithmetic_attempted":dict(progress["attempted"]),"arithmetic_returned":dict(progress["returned"]),
            "new_model_AD_LP_exp_log_calls":0,"actual_endpoint_results_read":False}
