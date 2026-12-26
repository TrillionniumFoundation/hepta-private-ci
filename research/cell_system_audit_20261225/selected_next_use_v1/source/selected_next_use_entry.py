"""Fresh one-call consumption qualification; no training, labels, E, or adoption."""
import sys


def _sync_parent(path):
    import os
    import pathlib
    fd = os.open(pathlib.Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _retention(config, config_pin, go_pin, source_root, context, actual, deadline, phase):
    from bindings import require, pinned, decode, put_json
    from selected_next_use_gate import _sources, within
    from selected_next_use_contract import ORIGINALS, FIRST_SCORE
    within(deadline)
    require(decode(pinned(config_pin, 1048576)) == config
            and decode(pinned(go_pin, 65536))["execution_inputs_sha256"] == config_pin["sha256"],
            "same original new controls after consumption")
    for original in ORIGINALS.values():
        within(deadline)
        pinned(original, 1048576)
    old = decode(pinned(ORIGINALS["v2_inputs"], 1048576))
    _sources(config, source_root, old, deadline)
    value = {"schema": "hepta.learn.selected-next-use-consistency.v1",
             "status": "ONE_ORIGINAL_OWNER_CONSUMPTION_MATCHED",
             "original_selected_owner": ORIGINALS["owner_selection"],
             "original_scientific_selection": ORIGINALS["scientific_selection"],
             "original_window_source": ORIGINALS["original_input"],
             "original_call": ORIGINALS["original_call"], "new_input": actual["input"],
             "new_original_result": actual["facts"]["raw_result"],
             "old_owner_readback": actual["old_owner_readback"],
             "window_id": context["window"]["window_id"], "score_q24": FIRST_SCORE,
             "new_consumer_owner_root": actual["facts"]["selection"]["owner_root"],
             "actual_Reader_calls": 1, "actual_native_calls": 0, "solver_calls": 0,
             "labels_or_E_reads": 0, "new_generalization_result": False,
             "historical_CellParameterOwner_recovered": False,
             "original_ArtifactOwner_read_only": True, "new_consumer_parameter_owner": True,
             "original_profile_and_expiry_unchanged": True,
             "old_owner_observations_are_atomic_snapshot": False,
             "production_adoption_authority": False, "formal_generation_closed": False}
    receipt = put_json(phase.root / "CONSUMPTION_CONSISTENCY.json", value, 65536)
    _sync_parent(receipt["path"])
    phase.receipts.append(receipt)
    return receipt


def execute(config, config_pin, go_pin, source_root, output, origin, binding, context, access, deadline):
    import traceback
    from bindings import require, put_json, json_bytes, MAX_ACTIVE_NS
    from reference_loader import load_references
    from selected_next_use_gate import within
    from selected_next_use_contract import UNIT, SEED, SCOPE, ORIGINALS
    from selected_next_use_runtime import NextUseSession
    import runtime_measure as measure
    records, session = [], None
    try:
        within(deadline)
        modules = load_references(source_root / "references")
        unit_root = output / "units/a3.s0"
        unit_root.mkdir(parents=True, mode=0o700)
        before = measure.snapshot(unit_root, exclusive=True)
        require(origin["clock_id"] == before["clock_id"] and origin["cgroup"] == before["cgroup"]
                and origin["controller"]["identity"] == binding["controller"]["identity"]
                and origin["supervisor"]["identity"] == binding["supervisor"]["identity"]
                and origin["pids"] == before["pids"]
                and before["cpu_usage_ns"] >= origin["cpu_usage_ns"],
                "the new complete runtime, unrelated to the terminated V2 runtime")
        elapsed = before["clock"]["monotonic_ns"] - origin["monotonic_ns"]
        require(0 <= elapsed < SCOPE["unit_active_limit_ns"]
                and deadline == origin["monotonic_ns"] + SCOPE["unit_active_limit_ns"],
                "all admission time consumes the new interval fixed at first_start")
        compatibility_deadline = origin["monotonic_ns"] + MAX_ACTIVE_NS
        envelope = {"unit": UNIT, "original_used_ns": elapsed, "before": before,
                    "deadline_ns": compatibility_deadline}
        session = NextUseSession(hard_deadline=deadline, compatibility_deadline=compatibility_deadline,
            arm="box_lsq", seed=SEED, unit_root=unit_root, transport_root=config["transport_root"],
            source_root=source_root, config_pin=config_pin, go_pin=go_pin, config=config,
            references=modules, records=records, envelope=envelope)
        within(deadline)
        actual = session.consume_once(context)
        retained, _ = session.host("selected_next_use.retain", 2, "retention",
            lambda phase: _retention(config, config_pin, go_pin, source_root,
                                     context, actual, deadline, phase))
        report = modules["cost_ledger"].audit(records)["units"][UNIT]
        require(report["counts"]["reader_calls"]["exact"] == access.reader_reserved == 1
                and report["counts"]["native_calls"]["exact"] == 0
                and len(access.operations) == 1 and not report["unresolved_phases"]
                and not report["noncomplete_phases"]
                and all(v != "VIOLATION" for v in report["budget_status"].values()),
                "one complete original Reader reservation with all original phase costs")
        after = measure.snapshot(unit_root, exclusive=True)
        retained_bytes = measure.retained(output)
        within(deadline)
        require(retained_bytes <= SCOPE["unit_output_limit_bytes"], "complete new output byte ceiling")
        result = put_json(output / "NEXT_USE_RESULT.json", {
            "schema": "hepta.learn.selected-next-use-result.v1",
            "status": "CONSISTENCY_RETAINED_AWAITING_OUTER_DURABLE_EXIT", "scope": SCOPE,
            "execution_inputs": config_pin, "execution_go": go_pin, "originals": ORIGINALS,
            "original_start": origin, "hard_deadline_ns": deadline,
            "compatibility_initializer_only_deadline_ns": compatibility_deadline,
            "compatibility_initializer_is_not_an_execution_deadline": True,
            "admission_before_session_ns": elapsed, "fictional_elapsed_offset_ns": 0,
            "actual_after_science_and_phase_tails": after, "retained_output_bytes_before_this_result": retained_bytes,
            "new_observed_wall_ns": after["clock"]["monotonic_ns"] - origin["monotonic_ns"],
            "new_observed_tree_cpu_ns": after["cpu_usage_ns"] - origin["cpu_usage_ns"],
            "consistency": retained, "actual_input": actual["input"],
            "actual_result": actual["facts"]["raw_result"], "old_owner_readback": actual["old_owner_readback"],
            "cost_records": records, "unit_report": report, "submitted_operations": access.operations,
            "all_old_failures_and_costs_preserved": True,
            "old_study_or_budget_resumed": False, "old_profile_or_expiry_renewed": False,
            "historical_CellParameterOwner_recovered": False, "new_generalization_claim": False,
            "production_adoption_authority": False, "formal_generation_closed": False,
            "last_result_write_fsync_and_exit_need_outer_originals": True,
            "physical_IO_bytes_unknown": True}, 4 * 1048576)
        _sync_parent(result["path"])
        final = measure.snapshot(unit_root, exclusive=True)
        final_bytes = measure.retained(output)
        within(deadline)
        require(final_bytes <= SCOPE["unit_output_limit_bytes"], "bound includes the result and its directory fsync")
        session.stopped = True
        # The outer runtime's durable exit/streams must retain this final observation.
        print(json_bytes({"result": result, "after_result_monotonic_ns": final["clock"]["monotonic_ns"],
                          "after_result_retained_bytes": final_bytes,
                          "hard_deadline_ns": deadline}).decode(), end="", flush=True)
        return result
    except BaseException:
        if session is not None:
            session.stopped = True
        put_json(output / "NEXT_USE_FAILURE.json", {
            "schema": "hepta.learn.selected-next-use-failure.v1", "status": "FAILED_OR_UNRESOLVED",
            "original_start": origin, "hard_deadline_ns": deadline, "scope": SCOPE,
            "retained_cost_records": records, "submitted_operations": access.operations,
            "submitted_Reader_capacity": access.reader_reserved,
            "inflight_phase": None if session is None else session.inflight,
            "last_original_observation": None if session is None else session.last,
            "error": traceback.format_exc(), "missing_or_unsettled_work_is_not_zero": True,
            "automatic_retry_or_resume": False, "old_failure_reclassified": False,
            "outer_terminal_and_process_tail_still_required": True}, 4 * 1048576)
        _sync_parent(output / "NEXT_USE_FAILURE.json")
        raise


def main():
    source_path = __file__.rsplit("/", 1)[0]
    sys.path.insert(0, source_path)
    from prospective_start import capture
    origin = capture()
    deadline = origin["monotonic_ns"] + 120_000_000_000
    import argparse
    import pathlib
    from bindings import require, pin, pinned, decode, checked_path, put_json
    from selected_next_use_contract import SCOPE
    from selected_next_use_gate import admit, within
    from selected_next_use_access import Access
    import runtime_owner
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.flags.optimize == 0,
            "one fresh isolated unoptimized no-bytecode controller")
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "go", "go-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    cp, gp = pin(args.inputs, 1048576), pin(args.go, 65536)
    require(cp["sha256"] == args.inputs_sha256 and gp["sha256"] == args.go_sha256,
            "literal new input and GO bytes")
    initial = decode(pinned(cp, 1048576))
    access = Access(initial, deadline)
    access.install()
    source_root = pathlib.Path(source_path).resolve().parent
    config, context = admit(cp, gp, source_root, deadline)
    access.bind(context["window"])
    binding = runtime_owner.configure(config["runtime_owner_contract"])
    request = decode(pinned(binding["original_files"]["request.json"], 65536))
    require(binding["controller"]["executable"] == config["python"]["path"]
            and request["timeout_seconds"] == SCOPE["outer_timeout_seconds"] == 180
            and request["cpu_quota_percent"] == 100
            and request["memory_max_bytes"] == SCOPE["memory_limit_bytes"]
            and config["owner_valid_from_ms"] <= origin["unix_ns"] // 1_000_000
            and config["owner_expires_ms"] * 1_000_000
                >= origin["unix_ns"] + SCOPE["unit_active_limit_ns"],
            "actual new runtime limits and original lease cover the fixed new interval")
    within(deadline)
    output, transport = (checked_path(config[k]) for k in ("output_directory", "transport_root"))
    output.mkdir(mode=0o700)
    transport.mkdir(mode=0o700)
    start = put_json(output / "NEXT_USE_START.json", {
        "schema": "hepta.learn.selected-next-use-start.v1", "original_start": origin,
        "hard_deadline_ns": deadline, "execution_inputs": cp, "execution_go": gp,
        "runtime_owner": binding, "scope": SCOPE, "budget_fixed_before_admission": True,
        "outer_tail_seconds": 60, "outer_logs_hard_capped": False,
        "old_runtime_or_budget_reused": False}, 65536)
    _sync_parent(start["path"])
    execute(config, cp, gp, source_root, output, origin, binding, context, access, deadline)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
