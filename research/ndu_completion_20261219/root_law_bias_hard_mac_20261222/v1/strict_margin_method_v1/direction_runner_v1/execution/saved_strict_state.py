"""Validate saved solver state and caps without pivoting or solving a new LP."""
from fractions import Fraction as F
from margin_certificate import ProofArithmetic,need,parse_record,identical
from saved_streams import records,finish

def proof_counts(report):
    need(set(report)=={"checked_attempted","checked_returned","maximum_fraction_bits",
         "fraction_bit_cap","checked_value_cap","scope"},"proof_counter_fields")
    need(all(type(report[k]) is int for k in
         ("checked_attempted","checked_returned","maximum_fraction_bits","fraction_bit_cap","checked_value_cap"))
         and 0<=report["checked_attempted"]==report["checked_returned"]<=20000
         and 0<=report["maximum_fraction_bits"]<=16384
         and report["fraction_bit_cap"]==16384 and report["checked_value_cap"]==20000,
         "complete_proof_counter_caps")

def fees(record):
    need(all(type(record[k]) is int and record[k]>=0 for k in ("wall_ns","cpu_ns")),
         "nonnegative_actual_role_fees")

def observed(record,status):
    need(record["complete"] is True and record["status"]==status,"complete_role_observation")
    proof_counts(record["fraction_checks"]);fees(record)

def arithmetic(report,previous=0):
    need(set(report)=={"registered_scalar_attempted","registered_scalar_returned",
         "maximum_fraction_bits","checked_values","scope"},"scalar_counter_fields")
    need(all(type(report[k]) is int for k in
         ("registered_scalar_attempted","registered_scalar_returned","maximum_fraction_bits","checked_values"))
         and previous<=report["registered_scalar_attempted"]==report["registered_scalar_returned"]<=700000000
         and 0<=report["maximum_fraction_bits"]<=16384
         and report["checked_values"]>=report["registered_scalar_returned"],"complete_scalar_caps")
    return report["registered_scalar_returned"]

def verify_state(lp,worker,label,checkpoint):
    state=lp["state"];proof=lp["certificate"];pivots=lp["pivots"]
    need(lp["schema"]=="hepta.hard-mac.strict-reference-margin.v1"
         and lp["complete"] is True and state["status"]=="complete" and state["complete"] is True
         and type(pivots) is int and 0<=pivots<=20000
         and type(state["completed_pivots"]) is int and state["completed_pivots"]==pivots
         and "active_reservation" not in state and identical(state["certificate"],proof)
         and identical(state["arithmetic"],lp["arithmetic"])
         and all(type(lp[k]) is int and lp[k]==0 for k in ("model_calls","reverse_api_calls")),
         "complete_saved_solver_state")
    fees(lp);fees(state);need(all(state[k]==lp[k] for k in ("wall_ns","cpu_ns")),"solver_state_fees")
    proof_counts(state["certificate_fraction_checks"])
    total=arithmetic(lp["arithmetic"]);values=ProofArithmetic()
    events=[];last=None;previous=values.checked(F(0));operations=0
    pivot_checks=dict(checked_attempted=0,checked_returned=0,maximum_fraction_bits=0,instances=0)
    stream=records(worker/label/"LP_PIVOTS.jsonl.gz",pivots,checkpoint) if pivots else None
    for index in range(pivots):
        event=next(stream);ew=ProofArithmetic()
        need(set(event)=={"index","entering","leaving","step","objective","arithmetic"}
             and type(event["index"]) is int and event["index"]==index
             and all(type(event[k]) is int and 0<=event[k]<261 for k in ("entering","leaving"))
             and event["entering"]!=event["leaving"],"complete_pivot_record")
        step=parse_record(event["step"],ew);objective=parse_record(event["objective"],ew)
        need(step>=0 and objective>=previous,"saved_pivot_nonnegative_and_monotone")
        operations=arithmetic(event["arithmetic"],operations)
        report=ew.report();proof_counts(report)
        need(report["checked_returned"]==2,"two_saved_pivot_fraction_parses")
        for key in ("checked_attempted","checked_returned"):pivot_checks[key]+=report[key]
        pivot_checks["maximum_fraction_bits"]=max(pivot_checks["maximum_fraction_bits"],report["maximum_fraction_bits"])
        pivot_checks["instances"]+=1;previous=objective;last=event;events.append(event)
    if stream is not None:finish(stream)
    need(operations<=total,"terminal_arithmetic_after_last_pivot")
    if proof["kind"]=="zero_reference_row":
        need(lp["maxmin_LP_solved"] is False and pivots==0
             and set(state)=={"status","complete","certificate","completed_pivots","arithmetic",
                 "certificate_fraction_checks","wall_ns","cpu_ns"},"separate_zero_row_state")
    else:
        need(lp["maxmin_LP_solved"] is True and identical(state["last_pivot"],last)
             and state["current_objective"]==proof["kappa"],"certified_terminal_objective")
        kappa=parse_record(proof["kappa"],values)
        need(previous==kappa,"last_pivot_matches_exact_optimum")
        basic=state["basic_variables"]
        need(type(basic) is list and len(basic)==len(set(basic))==132
             and all(type(x) is int and 0<=x<261 for x in basic),"complete_terminal_basis_inventory")
        need(type(lp["raw_dual_weights"]) is list and len(lp["raw_dual_weights"])==4,"four_raw_dual_weights")
        raw=tuple(parse_record(x,values) for x in lp["raw_dual_weights"])
        raw_sum=parse_record(lp["raw_dual_sum"],values)
        need(all(x>=0 for x in raw) and values.total(raw)==raw_sum and raw_sum>=1
             and (kappa==0 or raw_sum==1),"exact_raw_dual_sum")
        normalized=tuple(parse_record(x,values) for x in proof["dual_weights"])
        need(all(values.div(x,raw_sum)==y for x,y in zip(raw,normalized,strict=True)),
             "exact_raw_to_normalized_dual")
    proof_counts(values.report())
    need(total<=20000+34842*pivots,"registered_initial_and_pivot_upper")
    return events,dict(terminal_fraction_checks=values.report(),pivot_record_checks=pivot_checks,
        pivot_record_fraction_limit_per_instance=20000,pivot_record_fraction_bits=16384,
        new_pivots=0,new_LP_solves=0,scope="Saved state and declared counts; not a replay of dictionary arithmetic.")
