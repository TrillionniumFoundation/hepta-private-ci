"""Bounded final measurement publication, separate from scientific unit work.

The final <=8192-byte receipt is explicit instrumentation overhead. Its external
h terminal remains mandatory; no recursively exact self-measurement is claimed.
"""
import time
from bindings import require,put_json,json_bytes,MAX_ACTIVE_NS
import runtime_measure as measure
TAIL_LIMIT_NS=60_000_000_000
TAIL_RECEIPT_LIMIT=8192

def retain(root,*,book,records,chain,modules,error,config_pin,go_pin,source_manifest):
    cost=records.final_compare_with_reference()
    structural=None if chain is None else chain.summary()
    rows=put_json(root/"COST_RECORDS.json",records.snapshot(),64*1048576)
    events=put_json(root/"CHAIN_EVENTS.json",[] if chain is None else chain.events,64*1048576)
    complete=(error is None and structural is not None
              and structural["closed_generations"]==112 and structural["complete_E_units"]==56
              and structural["unresolved_units"]==0 and len(book.used)==56
              and all(0<=v<=MAX_ACTIVE_NS for v in book.used.values())
              and all(not u["unresolved_phases"] and all(v!="VIOLATION"
                  for v in u["budget_status"].values()) for u in cost["units"].values()))
    scientific=put_json(root/"SCIENTIFIC_RESULT.json",{
        "schema":"hepta.learn.har.a4-scientific-result.v3",
        "status":"RECORDED_PENDING_GROSS_BUDGET_AND_OUTER_TERMINAL" if complete else "INCOMPLETE",
        "error":error,"execution_inputs":config_pin,"original_go":go_pin,
        "source_manifest":source_manifest,"cost_records":rows,"chain_events":events,
        "cost_report":cost,"structural_report":structural,
        "fixed_denominator_units":56,"fixed_denominator_seeds_per_arm":8,
        "rsi_or_production_adoption_claim":False,
        "original_physical_write_bytes_unknown":True},16*1048576)
    gross=book.finish_shared("final_scoring_checks_and_scientific_retention")
    allocated=bool(gross["all_unit_budgets"]) and len(gross["all_unit_budgets"])==56 and all(
        row["within"] for row in gross["all_unit_budgets"].values())
    complete=complete and allocated
    marker=book.last
    gross_pin=put_json(root/"GROSS_AND_SHARED_COST.json",gross,16*1048576)
    after_gross=measure.snapshot(root,exclusive=True)
    observed=measure.difference(marker,after_gross)
    measured_pin=put_json(root/"MEASUREMENT_OVERHEAD.json",{
        "schema":"hepta.learn.har.a4-measurement-overhead.v3",
        "category":"measurement_instrumentation","before":marker,"after":after_gross,
        "wall_ns":after_gross["clock"]["monotonic_ns"]-marker["clock"]["monotonic_ns"],
        "measured":observed,"gross_ledger":gross_pin,
        "counts":{"Reader":0,"native":0,"model":0,"selection":0},
        "not_allocated_as_zero_cost":True,"physical_write_bytes":None},65536)
    after_metadata=measure.snapshot(root,exclusive=True)
    end_ns=after_metadata["clock"]["monotonic_ns"]
    elapsed=end_ns-marker["clock"]["monotonic_ns"]
    require(0<=elapsed<TAIL_LIMIT_NS,"bounded measured final instrumentation")
    terminal={
        "schema":"hepta.learn.har.a4-controller-terminal.v3",
        "status":"RETURNED_COMPLETE_PENDING_H_TERMINAL" if complete else "RETURNED_INCOMPLETE",
        "scientific_result":scientific,"gross_cost":gross_pin,
        "gross_plus_shared_science_budget_within":allocated,
        "allocated_budget_rule":"56*unit_gross_ns+all_shared_science_ns<=56*1200000000000",
        "observed_measurement":measured_pin,"measured_metadata_elapsed_ns":elapsed,
        "clock_id":after_metadata["clock_id"],"observed_through_monotonic_ns":end_ns,
        "original_runtime_job_id":after_metadata["owner_binding"]["job_id"],
        "original_runtime_request_digest":after_metadata["owner_binding"]["request_digest"],
        "final_receipt_bytes_limit":TAIL_RECEIPT_LIMIT,
        "final_receipt_write_is_unobserved_measurement_overhead":True,
        "physical_write_bytes":None,"outer_authoritative_exit_zero_required":True,
        "scientific_calls_after_final_sample":0,"automatic_retry":0}
    require(len(json_bytes(terminal))<=TAIL_RECEIPT_LIMIT,"bounded final measurement receipt")
    put_json(root/"CONTROLLER_TERMINAL.json",terminal,TAIL_RECEIPT_LIMIT)
    # This return gate observes the last write. Its exact duration is retained
    # only by the original external h supervisor, not a further self-report.
    require(time.monotonic_ns()-marker["clock"]["monotonic_ns"]<TAIL_LIMIT_NS,
            "original instrumentation deadline after the last write")
    return 0 if complete else 1
