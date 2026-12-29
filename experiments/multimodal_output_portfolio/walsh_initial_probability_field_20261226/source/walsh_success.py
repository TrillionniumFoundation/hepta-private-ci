"""Exact fixed-matrix/retention gate; does not repeat scientific operations."""
import math
EXPECTED_CALLS={"initial_forward":54,"initial_pullback":6,"physical_rollout16":10,
                "physical_pullback":2,"input_forward":5,"input_pullback":1}
EXPECTED_ROLES={"initial.make_owner":54,"initial.forward":54,"initial.pullback":6,
 "initial.project":54,"initial.project_pullback":6,"physical.initial_state":3,
 "physical.initial_pullback":2,"physical.rollout":10,"physical.step":160,
 "physical.pullback":2,"input.weights":5,"input.forward":5,"input.pullback":1,
 "exact_rank":5,"softmax_minor_eigenvalues":1}
CENTRAL=["local_"+k for k in
         ("body","encoded","adapter","embedding","missing","gain","bias","mix")]
CENTRAL+=["local_joint","physical16_joint","input_bridge_physical16_joint"]

def verify(result,counts,readback):
    if result.get("status")!="PASSED" or result.get("rows")!=2 or result.get("seed")!=20261226:
        raise ValueError("Fixed scientific result identity")
    if result["augmentation_parameters"]!=792 or result["calls"]!=EXPECTED_CALLS:
        raise ValueError("Fixed executed call matrix")
    if result["scope"]!={"mathematical_operator_qualification":True,"real_natural_data":False,
       "new_encoder_forwards":0,"new_bank_or_eval_reads":0,"training_updates":0,
       "native_C0_executed":False,"expanded21node_core_executed":False,
       "quality_advantage_claimed":False,"extra_tariff_calibrated":False}:
        raise ValueError("Exact declared scientific scope")
    checks=result["checks"]
    if len(checks)!=19:raise ValueError("Fixed check-group count")
    central=0
    for name in CENTRAL:
        rows=checks[name]
        if len(rows)!=2:raise ValueError("Two predeclared central steps")
        for row,h in zip(rows,(1e-4,5e-5)):
            if row["h"]!=h or not all(math.isfinite(row[k]) for k in
                  ("plus","minus","central","analytic","absolute_error","tolerance")):
                raise ValueError("Finite central raw returns")
            if row["absolute_error"]>row["tolerance"]:
                raise ValueError("Original central tolerance")
            central+=1
    one_sided=0
    for name in ("endpoint_0","endpoint_1"):
        rows=checks[name]
        if len(rows)!=2:raise ValueError("Two predeclared one-sided steps")
        for row,h in zip(rows,(2e-6,1e-6)):
            if row["h"]!=h or not all(math.isfinite(row[k]) for k in
                   ("base","changed","one_sided","analytic","error","tolerance")) or row["error"]>row["tolerance"]:
                raise ValueError("Original one-sided tolerance")
            one_sided+=1
    rank_rows=checks["fixed_missing_exact_rank"]
    names=["anchor_rank","anchor_margin_half","anchor_strict_margin_two_thirds",
           "actual_word_counterexample","synthetic_input_margin_quarter"]
    if [r["label"] for r in rank_rows]!=names:raise ValueError("Fixed exact-rank cases")
    for r,wanted in zip(rank_rows,(True,True,False,False,True)):
        if r["result"]["positive_definite"] is not wanted or r["expected_strict_positive"] is not wanted:
            raise ValueError("Fixed exact-rank expected outcome")
        if not 0<r["result"]["integer_operations"]<=120000 or not 0<r["result"]["peak_integer_bits"]<=16384:
            raise ValueError("Bounded exact arithmetic")
    if set(counts["by_role"])!=set(EXPECTED_ROLES) or counts["open_calls"] or counts["recording_failures"] or counts["unknown_or_incomplete_tail"]:
        raise ValueError("Closed original API ledger")
    for role,n in EXPECTED_ROLES.items():
        row=counts["by_role"][role]
        if any(row[k]!=n for k in ("attempted","request_retained","computed_returned","return_retained")):
            raise ValueError("Actual retained role count: "+role)
        if any(row[k] for k in ("raised","error_retained","admission_refused","capture_failures")):
            raise ValueError("No hidden original failure")
    if counts["wrapped_api_attempts"]!=368 or counts["call_id_upper_bound"]!=368:
        raise ValueError("Actual original API calls")
    if readback["requests"]!=368 or not readback["all_requests_closed"]:
        raise ValueError("Independent original-frame closure")
    if readback["frames"]!=counts["complete_durable_events"] or readback["bytes"]!=counts["actual_stream_bytes"]:
        raise ValueError("Independent stream agreement")
    if counts["storage"]["high_water_original_bytes"]>128<<20:
        raise ValueError("Original-output total cap")
    return {"passed":True,"central_fd":central,"one_sided_fd":one_sided,
      "rank_cases":5,"wrapped_api_calls":368,"original_calls_not_global_instruction_count":True,
      "rank_or_FD_is_not_task_quality":True}
