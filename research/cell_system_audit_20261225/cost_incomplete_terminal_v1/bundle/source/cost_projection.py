"""Actual outer observation plus bound A2 originals -> original qualified cost schema."""
from bindings import require, pinned, decode, sha, unit
from partial_projection import observe, clock_id

OUTER_FIELDS = {
    "schema","input_sha256","invocation_id","unit","clock_id","clock_kind","boot_id","time_namespace",
    "started_ns","finished_ns","observed_through_ns","status","cpu_ns","cpu_coverage","rss_bytes","rss_basis",
    "cgroup_memory_peak_bytes","bytes_written","retained_unit_output_bytes","original_runtime_receipts",
}

def phase(input_pin, outer_observation_pin, references, verified=None):
    invocation = decode(pinned(input_pin, 1048576))
    outer_raw = pinned(outer_observation_pin, 1048576)
    outer = decode(outer_raw)
    require(set(outer) == OUTER_FIELDS and outer["schema"] == "hepta.learn.har.a4-outer-observation.v2",
            "complete source-reviewed actual process observation")
    require(outer["input_sha256"] == input_pin["sha256"]
            and outer["invocation_id"] == invocation["invocation_id"]
            and outer["unit"] == unit(invocation["arm"],invocation["seed"]), "original invocation identity")
    require(outer["clock_kind"] == "CLOCK_MONOTONIC"
            and outer["boot_id"] == invocation["clock"]["boot_id"]
            and outer["time_namespace"] == invocation["clock"]["time_namespace"]
            and outer["clock_id"] == clock_id(invocation["clock"]),
            "same actual monotonic clock/boot/namespace, not unrelated comparable integers")
    require(type(outer["original_runtime_receipts"]) is list and outer["original_runtime_receipts"],
            "retain original actual supervisor start/exit/read receipts")
    for record in outer["original_runtime_receipts"]:
        pinned(record)
    require(outer["started_ns"] <= invocation["clock"]["caller_monotonic_ns"]
            <= outer["observed_through_ns"], "outer interval covers assembly and original invocation")
    partial = observe(input_pin)
    if partial["timing"] is not None:
        timing = partial["timing"]
        require(outer["started_ns"] <= timing["start"]["monotonic_ns"]
                <= timing["end"]["monotonic_ns"] <= outer["observed_through_ns"],
                "outer interval contains the original A2 terminal, including late/failed work")
    result = partial["result"]
    cap, complete = len(invocation["windows"]), verified is not None
    require(not complete or (partial["verified_result"] and verified["invocation"] == invocation
            and outer["status"] == "COMPLETE" and result["status"] == "SUCCEEDED"),
            "complete means full raw verification and independently bound result")
    lower, upper, exact = partial["lower"],partial["upper"],partial["exact"]
    if complete:
        require(lower == upper == exact == cap, "all original complete numerical calls")
    require(outer["status"] != "COMPLETE" or complete,
            "missing/mixed partial evidence never becomes a complete cost claim")
    frames = verified.get("frames",{}).get("cell_frames",0) if complete else 0
    publications = 3 if complete and invocation["mode"] == "owned_chunk" else 0
    counts = {
        "reader_calls":{"reserved":cap,"lower":lower,"upper":upper,"exact":exact},
        "native_calls":{"reserved":0,"lower":0,"upper":0,"exact":0},
        "reader_completed_records":lower,"native_returned":0,"host_refusals":0,
        "head_decodes":partial["head_decodes_lower"],"source_rows":16*lower,
        "attention_pairs":136*lower,"publications":publications,"journal_frames":frames,
    }
    normalized = {
        "phase_id":invocation["invocation_id"],"unit":outer["unit"],"category":"unit_science",
        "learning_generation":invocation["learning_generation"],"stage":invocation["phase"],
        "clock_id":outer["clock_id"],"started_ns":outer["started_ns"],"finished_ns":outer["finished_ns"],
        "observed_through_ns":outer["observed_through_ns"],"status":outer["status"],
        "cpu_ns":outer["cpu_ns"],"cpu_coverage":outer["cpu_coverage"],
        "rss_bytes":outer["rss_bytes"],"rss_basis":outer["rss_basis"],
        "cgroup_memory_peak_bytes":outer["cgroup_memory_peak_bytes"],
        "bytes_written":outer["bytes_written"],"retained_unit_output_bytes":outer["retained_unit_output_bytes"],
        "counts":counts,"receipt_sha256":sha(outer_raw),
    }
    references["ledger_schema"].validate_phase(normalized)
    return {
        "cost_record":normalized,"original_outer_pin":outer_observation_pin,"original_input_pin":input_pin,
        "actual_A2_result_available":result is not None,"bound_partial_originals":partial,
        "source_rows_basis":"sixteen model feature rows per confirmed window, not raw128 sensor samples",
        "attention_pairs_basis":"fixed136 per confirmed original Reader, not CPU time",
        "scalar_counts_are_lower_bounds_if_not_complete":not complete,
        "A2_worker_timing_not_added_to_outer_CPU":partial["timing"],
        "view_internal_IO_bytes_unknown":True,
        "outer_receipts_are_not_authenticated_merely_by_this_JSON_projection":True,
        "scientific_completion_or_adoption_authority":False,
    }
