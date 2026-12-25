"""Fixed-domain directional audit of saved endpoints; never chooses a new step."""
from fractions import Fraction as F
import json
import math
import time
import traceback
import interval_math as im
import joint_interval_primitives as jp
import uniform_algebra as ua
import uniform_fold as uf
import qualify_local as qualification


def exact_record(value):
    ua.need(type(value) is F and max(abs(value.numerator).bit_length(),
                                    value.denominator.bit_length()) <= 4096,
            "bounded_hex_fraction")
    return dict(numerator_hex=hex(value.numerator),denominator_hex=hex(value.denominator))


def read_exact(row):
    ua.need(type(row) is dict and set(row)=={"numerator_hex","denominator_hex"},
            "saved_hex_fraction_shape")
    numbers=[]
    for name in ("numerator_hex","denominator_hex"):
        text=row[name]
        ua.need(type(text) is str and len(text)<=1027, "bounded_saved_hex")
        number=int(text,16)
        ua.need(hex(number)==text, "canonical_saved_hex")
        numbers.append(number)
    ua.need(numbers[1]>0,"positive_saved_denominator")
    return F(*numbers)


def same_floats(a,b):
    return len(a)==len(b) and all(type(x) is float and type(y) is float
        and math.isfinite(x) and math.isfinite(y) and x.hex()==y.hex() for x,y in zip(a,b))


def saved_steps(batch):
    ua.need(batch["schema"]=="hepta.shared-external-input-joint-step.result.v1"
        and batch["passed"] is True and batch["attempted_iterations"]==3
        and batch["accepted_iterations"]==3, "original_completed_three_steps")
    ua.need(all(batch[k]==0 for k in ("FD_calls","RNG_calls","model_calls","backtracking_attempts")),
            "no_additional_original_work")
    initial=[.35,.1,-.15,.4,.2,.5,-.1]
    ua.need(same_floats(batch["theta_initial"],initial),"fixed_original_shared_initial")
    ua.need(len(batch["steps"])==3 and len(batch["inputs"])==3,"original_three_by_three")
    ua.need([read_exact(r["feature"]) for r in batch["inputs"]]==[F(-1),F(1,2),F(1)]
        and all(r["budget"]==3 for r in batch["inputs"]), "saved_input_contract")
    out=[]; previous=initial
    for index,row in enumerate(batch["steps"]):
        old,new=row["theta_before"],row["theta_after"]
        ua.need(row["iteration"]==index and row["accepted"] is True
            and len(old)==len(new)==7 and same_floats(old,previous),"saved_endpoint_chain")
        ua.need(all(type(v) is float and math.isfinite(v) for v in new),"finite_saved_endpoint")
        ua.need(same_floats(old[4:],new[4:]) and same_floats(new[4:],initial[4:]),
                "unchanged_saved_preferences")
        step=tuple(F.from_float(b)-F.from_float(a) for a,b in zip(old,new))
        ua.need(tuple(map(read_exact,row["proposal"]["actual_displacement"]))==step,
                "use_actual_stored_step")
        out.append((tuple(map(F.from_float,old)),tuple(map(F.from_float,new))))
        previous=new
    ua.need(same_floats(previous,batch["theta_final"]),"saved_final_endpoint")
    return out


def counters():
    return {name:dict(module.COUNTS) for name,module in
            (("wide",ua),("primitive",jp),("interval",im))}


def difference(after,before):
    return {group:{key:value-before[group].get(key,0) for key,value in rows.items()}
            for group,rows in after.items()}


def run(batch,plan,qualification_emit,cell_emit,check):
    steps=saved_steps(batch)
    check(); q=qualification.run(qualification_emit,check)
    ua.need(q["kernel_work"]=={"events":1,"root_box_calls":2,"root_residual_evaluations":96},
            "declared_qualification_kernel_work")
    before=counters(); start=time.monotonic(); cpu=time.process_time()
    summaries=[]; first_error=None; resolved=0; work=dict(graph_nodes=0,graph_events=0,
        stop_alternatives=0,total_alternatives=0,rectangles=0,resolved=0,unresolved=0)
    for t,(old,new) in enumerate(steps):
        for k in range(32):
            integrals=[]
            for r in range(4):
                check()
                feature=(F(-1)+F(k,16),F(-1)+F(k+1,16)); span=(F(r,4),F(r+1,4))
                row=dict(kind="rectangle",step=t,feature_cell=k,path_cell=r,
                    feature=[exact_record(v) for v in feature],
                    parameter_path=[exact_record(v) for v in span])
                wall0=time.monotonic(); cpu0=time.process_time(); c0=counters()
                try:
                    result=uf.evaluate_cell(old,new,feature,span,check)
                except (ValueError,ArithmeticError) as error:
                    detail=dict(type=type(error).__name__,message=str(error),
                                traceback=traceback.format_exc())
                    if first_error is None: first_error=dict(step=t,feature_cell=k,path_cell=r,**detail)
                    row.update(status="unresolved",error=detail)
                    integrals.append(None); work["unresolved"]+=1
                else:
                    record=result["direction"]
                    ua.need(record["denominator_power"]==160,"direction_scale")
                    integrals.append((F(int(record["lo"]),1<<160),F(int(record["hi"]),1<<160)))
                    row.update(status="resolved",**result); resolved+=1; work["resolved"]+=1
                    work["graph_nodes"]+=25; work["graph_events"]+=12
                    work["stop_alternatives"]+=95; work["total_alternatives"]+=107
                row["cost"]=dict(wall_seconds=time.monotonic()-wall0,
                    cpu_seconds=time.process_time()-cpu0,kernel=difference(counters(),c0))
                cell_emit(row); work["rectangles"]+=1
            complete=all(v is not None for v in integrals)
            lower=sum((v[0] for v in integrals),F(0))/4 if complete else None
            upper=sum((v[1] for v in integrals),F(0))/4 if complete else None
            summaries.append(dict(step=t,feature_cell=k,resolved=complete,
                lower=exact_record(lower) if complete else None,
                upper=exact_record(upper) if complete else None,
                strictly_positive=lower>0 if complete else None))
    main=difference(counters(),before); complete=resolved==384
    ua.need(work["rectangles"]==384 and len(summaries)==96,"all_fixed_rectangles_attempted")
    if complete:
        expected=plan["full_main"]
        ua.need(all(work[key]==expected[key] for key in
                    ("rectangles","graph_nodes","graph_events","stop_alternatives","total_alternatives")),
                "complete_main_layout_work")
        ua.need(main["wide"]=={"events":4608,"root_box_calls":4608,
                             "root_residual_evaluations":442368},"complete_main_root_work")
    per_step=[]
    for t in range(3):
        rows=[row for row in summaries if row["step"]==t]
        good=all(row["resolved"] for row in rows)
        low=min(read_exact(row["lower"]) for row in rows) if good else None
        per_step.append(dict(step=t,resolved=good,uniform_lower=exact_record(low) if good else None,
                             strictly_positive=low>0 if good else None))
    cumulative=[]
    for k in range(32):
        rows=[row for row in summaries if row["feature_cell"]==k]
        good=all(row["resolved"] for row in rows)
        low=sum((read_exact(row["lower"]) for row in rows),F(0)) if good else None
        high=sum((read_exact(row["upper"]) for row in rows),F(0)) if good else None
        cumulative.append(dict(feature_cell=k,resolved=good,
            lower=exact_record(low) if good else None,upper=exact_record(high) if good else None,
            strictly_positive=low>0 if good else None))
    minimum=min(read_exact(row["lower"]) for row in cumulative) if complete else None
    sum_min=sum((read_exact(row["uniform_lower"]) for row in per_step),F(0)) if complete else None
    if complete: ua.need(minimum>=sum_min,"same_input_telescoping_dominates_sum_of_minima")
    check()
    return dict(schema="hepta.uniform-input.direction-result.v1",protocol_complete=True,
        qualification=q,all_cells_resolved=complete,mathematical_first_error=first_error,
        continuous_uniform_improvement=minimum>0 if complete else None,
        uniform_cumulative_lower=exact_record(minimum) if complete else None,
        sum_step_uniform_lower=exact_record(sum_min) if complete else None,
        step_input_bounds=summaries,per_step=per_step,cumulative_input_bounds=cumulative,
        saved_endpoints=[[exact_record(v) for v in steps[0][0]]]+
            [[exact_record(v) for v in pair[1]] for pair in steps],
        work=work,kernel_work=main,main_wall_seconds=time.monotonic()-start,
        main_cpu_seconds=time.process_time()-cpu,machine_uniform_bound=None,
        machine_scope="not_established",new_model_calls=0,new_RNG_calls=0,new_FD_calls=0,
        new_float_solves=0,new_reverse_calls=0,new_training_updates=0)
