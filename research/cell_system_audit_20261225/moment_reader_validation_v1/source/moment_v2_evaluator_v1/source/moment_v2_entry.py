"""One fresh independent V2 evaluation of the actual new moment-scaled candidate."""
import sys


def _fsync_parent(path):
    import os
    import pathlib
    descriptor = os.open(pathlib.Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _setup(session, config, access, phase):
    from bindings import require, put_json
    from curator_inputs import CuratorInputs
    from schedule_bridge import evaluation_chunks
    curator = CuratorInputs(config["curator_result"], config["profile"])
    windows = curator.rows("V2")
    chunks = evaluation_chunks(windows)
    require(len(windows) == curator.result["role_counts"]["V2"] == 151
            and [len(c) for c in chunks] == [64, 64, 23]
            and all(w.target is None for w in windows) and curator._released is None,
            "all original V2 inputs, no labels, training or E")
    access.bind_windows(windows)
    receipt = put_json(phase.root / "PAIRED_INPUTS.json", {
        "schema": "hepta.learn.moment-v2-inputs-ready.v1",
        "moment_result": config["moment_result"], "post_result_verification": config["post_result_verification"],
        "original_integration_result": config["original_integration_result"],
        "cold_check_result": config["cold_check_result"], "profile": config["profile"],
        "parent": config["parent"], "candidate": config["candidate"],
        "V2_inputs": curator.result["outputs"]["validation/V2.inputs.jsonl"],
        "ordered_ids": [w.original["id"] for w in windows],
        "subjects": sorted({w.original["subject"] for w in windows}),
        "chunk_sizes": [64, 64, 23], "label_file_opened": False, "E_released": False}, 65536)
    phase.receipts.append(receipt)
    return {"curator": curator, "windows": windows, "chunks": chunks, "inputs": receipt}


def _complete_predictions(session, config, prepared, observations, modules, access, phase):
    from bindings import require, put_json
    from raw_projection import original_invocation
    from immutable_heads import same_payload
    from selection_facts import payload_of, selection_of
    groups = {}
    for side, stage in (("parent", "validation_parent"), ("candidate", "validation_candidate")):
        originals, predictions, head = [], [], None
        for ordinal, actual in enumerate(observations[side]):
            facts = original_invocation(actual["input"], config["a2_qualification"],
                                        modules["a2_retained_checker"], capacity_config=config)
            require(facts == actual["facts"], "unchanged complete original raw A2 facts")
            inv = facts["invocation"]
            require(inv["phase"] == stage and inv["ordinal"] == ordinal
                    and inv["checkpoint_slot"] == side and inv["mode"] == "owned_chunk"
                    and inv["profile"] == config["profile"]
                    and inv["head"] == {"kind": "file", "artifact": config[side]}
                    and inv["windows"] == [w.a2() for w in prepared["chunks"][ordinal]]
                    and facts["original_reader_count"] == len(prepared["chunks"][ordinal]),
                    "all original paired chunk facts in fixed order")
            same_payload(payload_of(actual), config[side])
            if head is None:
                head = facts["head"]
            require(head == facts["head"], "one exact actual complete head per evaluation")
            predictions.extend(facts["chain_batch"]["predictions"])
            originals.append({"input": actual["input"], "result": facts["raw_result"],
                              "chain_batch": facts["chain_batch"]})
        ids = [w.original["id"] for w in prepared["windows"]]
        require([p["id"] for p in predictions] == ids, "all 151 actual committed predictions")
        groups[side] = {"head": head, "predictions": predictions, "original_chunks": originals,
                        "retained_owner": selection_of(observations[side][-1])}
    require(access.label_reads == 0 and len(access.operations) == 6
            and access.reader_reserved == 302 and prepared["curator"]._released is None,
            "both complete before the first evaluator label file open")
    value = {"schema": "hepta.learn.moment-v2-predictions.v1",
             "method": config["method"], "moment_result": config["moment_result"], "post_result_verification": config["post_result_verification"],
             "original_candidate": config["candidate"], "original_parent": config["parent"],
             "groups": groups, "Reader_completed_records": 302,
             "label_file_opened": False, "native_calls": 0, "solver_calls": 0, "E_reads": 0}
    receipt = put_json(phase.root / "PREDICTIONS_COMPLETE.json", value, 1048576)
    _fsync_parent(receipt["path"])
    phase.receipts.append(receipt)
    return {"pin": receipt, "value": value}


def _score_pair(config, prepared, completed, modules, access, phase):
    from bindings import require, pinned, decode, put_json
    require(decode(pinned(completed["pin"], 1048576)) == completed["value"],
            "durable original paired predictions before label access")
    intent = put_json(phase.root / "LABEL_OPEN_INTENT.json", {
        "schema": "hepta.learn.moment-v2-label-open.v1",
        "complete_predictions": completed["pin"], "original_label_file": access.labels,
        "prior_label_open_events": access.label_reads, "role": "V2"}, 65536)
    phase.receipts.append(intent)
    _fsync_parent(intent["path"])
    access.open_labels(completed["pin"])
    try:
        labels = prepared["curator"].labels_after_predictions(
            "V2", [w.original["id"] for w in prepared["windows"]])
    finally:
        access.close_labels()
    expected_ids = [w.original["id"] for w in prepared["windows"]]
    subjects = sorted({w.original["subject"] for w in prepared["windows"]})
    metrics = {}
    for side in ("parent", "candidate"):
        metrics[side] = modules["exact_metrics"].measure(
            "V2", expected_ids, subjects, labels, completed["value"]["groups"][side]["predictions"])
    gate = modules["exact_metrics"].numeric_selection(metrics["parent"], metrics["candidate"])
    receipt = put_json(phase.root / "ORIGINAL_PAIR_METRICS.json", {
        "schema": "hepta.learn.moment-v2-metrics.v1", "complete_predictions": completed["pin"],
        "method": config["method"], "moment_result": config["moment_result"], "post_result_verification": config["post_result_verification"],
        "original_parent": config["parent"], "original_candidate": config["candidate"],
        "original_label_file": access.labels, "actual_label_open_events": access.label_reads,
        "parent_metric": metrics["parent"].to_json(), "candidate_metric": metrics["candidate"].to_json(),
        "numeric_gate": gate, "new_model_calls": 0, "adoption_authority": False,
        "thresholds_changed_after_observing_results": False}, 1048576)
    phase.receipts.append(receipt)
    return {"pin": receipt, "gate": gate}


def _retain(session, config, config_pin, go_pin, prepared, completed, metrics,
            observations, access, phase):
    from bindings import require, put_json
    from moment_v2_gate import admit, METHOD
    from selection_facts import payload_of, selection_of
    from immutable_heads import same_payload
    require(admit(config_pin, go_pin, session.source_root) == config
            and prepared["curator"]._released is None and access.label_reads == 1,
            "unchanged source/candidate closure and one completed V2 label read")
    accepted = metrics["gate"]["status"] == "NUMERIC_ADMISSIBLE"
    side = "candidate" if accepted else "parent"
    actual = observations[side][-1]
    same_payload(payload_of(actual), config[side])
    value = {"schema": "hepta.learn.moment-v2-scientific-selection.v1", "method": METHOD,
             "status": "CANDIDATE_SELECTED_FOR_SCIENCE_ONLY" if accepted else "CANDIDATE_REJECTED_ORIGINAL_PARENT_RETAINED",
             "moment_result": config["moment_result"], "post_result_verification": config["post_result_verification"], "original_parent": config["parent"],
             "complete_predictions": completed["pin"], "original_metrics": metrics["pin"],
             "selected_side": side, "selected_source_head": config[side], "selected_head": payload_of(actual),
             "selected_scientific_owner": selection_of(actual),
             "selected_actual_result": actual["facts"]["raw_result"],
             "new_Reader_calls": 302, "new_native_calls": 0, "new_solver_calls": 0,
             "selected_next_use_Reader_calls": 0, "E_reads": 0,
             "original_source_parent_preserved": True, "old_product_owner_modified": False,
             "production_adoption_authority": False, "StudyChain_generation_closed": False,
             "full_formal_study_complete": False}
    receipt = put_json(phase.root / "SCIENTIFIC_SELECTION_RESULT.json", value, 1048576)
    phase.receipts.append(receipt)
    return {"pin": receipt, "value": value}


def execute(config, config_pin, go_pin, source_root, output, origin, binding, access):
    from bindings import require, put_json, MAX_ACTIVE_NS
    from reference_loader import load_references
    from moment_v2_runtime import MomentV2Session as UnitSession
    from moment_v2_gate import SEED, UNIT, METHOD
    import runtime_measure as measure
    modules = load_references(source_root / "references")
    unit_root = output / "units/a3.s0"
    unit_root.mkdir(parents=True)
    before = measure.snapshot(unit_root, exclusive=True)
    require(origin["clock_id"] == before["clock_id"] and origin["cgroup"] == before["cgroup"]
            and origin["controller"]["identity"] == binding["controller"]["identity"]
            and origin["supervisor"]["identity"] == binding["supervisor"]["identity"]
            and origin["pids"] == before["pids"] and before["cpu_usage_ns"] >= origin["cpu_usage_ns"],
            "new prospective origin is this actual whole runtime")
    elapsed = before["clock"]["monotonic_ns"] - origin["monotonic_ns"]
    deadline = origin["monotonic_ns"] + MAX_ACTIVE_NS
    require(0 <= elapsed < MAX_ACTIVE_NS and deadline == access.deadline
            and config["owner_valid_from_ms"] <= origin["unix_ns"] // 1_000_000
            and config["owner_expires_ms"] * 1_000_000 >= origin["unix_ns"] + MAX_ACTIVE_NS,
            "all new admission work consumes this budget and the original lease covers it")
    envelope = {"unit": UNIT, "original_used_ns": elapsed, "before": before, "deadline_ns": deadline}
    records = []
    session = UnitSession(arm="box_lsq", seed=SEED, unit_root=unit_root,
                          transport_root=config["transport_root"], source_root=source_root,
                          config_pin=config_pin, go_pin=go_pin, config=config, references=modules,
                          records=records, envelope=envelope)
    try:
        prepared, _ = session.host("moment_v2.setup", 2, "retention",
                                    lambda phase: _setup(session, config, access, phase))
        observations = {"parent": [], "candidate": []}
        for side, stage in (("parent", "validation_parent"), ("candidate", "validation_candidate")):
            for ordinal, windows in enumerate(prepared["chunks"]):
                observations[side].append(session.a2(
                    generation=2, stage=stage, ordinal=ordinal, checkpoint_slot=side, windows=windows,
                    head={"kind": "file", "artifact": config[side]},
                    expected_head_sha=config[side]["sha256"], profile_pin=config["profile"], chain=None))
        completed, _ = session.host("moment_v2.predictions_complete", 2, "retention",
            lambda phase: _complete_predictions(session, config, prepared, observations, modules, access, phase))
        metrics, _ = session.host("moment_v2.score_pair", 2, "publication",
            lambda phase: _score_pair(config, prepared, completed, modules, access, phase))
        retained, _ = session.host("moment_v2.retain", 2, "retention",
            lambda phase: _retain(session, config, config_pin, go_pin, prepared, completed, metrics,
                                  observations, access, phase))
        report = modules["cost_ledger"].audit(records)["units"][UNIT]
        expected = retained["value"]["new_Reader_calls"]
        require(expected == 302 and report["counts"]["reader_calls"]["exact"] == expected
                and report["counts"]["native_calls"]["exact"] == 0 and not report["unresolved_phases"]
                and access.reader_reserved == expected and access.label_reads == 1
                and all(v != "VIOLATION" for v in report["budget_status"].values()),
                "all 302 actual Reader calls and new fixed budget; no next-use")
        after = measure.snapshot(unit_root, exclusive=True)
        require(after["clock"]["monotonic_ns"] < deadline and measure.retained(output) <= measure.LIMIT_OUTPUT,
                "all paired evaluation and retention work inside the new budget")
        result = put_json(output / "V2_EVALUATION_RESULT.json", {
            "schema": "hepta.learn.moment-v2-validation-result.v1",
            "status": "PAIRED_RESULT_RETAINED_AWAITING_OUTER_DURABLE_EXIT", "scope": config["scope"], "method": METHOD,
            "moment_result": config["moment_result"], "post_result_verification": config["post_result_verification"],
            "moment_terminal": config["moment_terminal"], "post_result_terminal": config["post_result_terminal"],
            "original_integration_result": config["original_integration_result"],
            "retained_selection": retained["pin"], "original_metrics": metrics["pin"],
            "original_start": origin, "actual_after_science_and_cost_writes": after,
            "deadline_ns": deadline, "admission_before_session_ns": elapsed,
            "new_run_observed_wall_ns": after["clock"]["monotonic_ns"] - origin["monotonic_ns"],
            "new_run_observed_tree_cpu_ns": after["cpu_usage_ns"] - origin["cpu_usage_ns"],
            "cost_records": records, "unit_report": report, "actual_label_open_events": access.label_reads,
            "selection_has_run": True, "conditional_next_use_has_run": False,
            "E_reads": 0, "new_solver_calls": 0, "new_native_calls": 0,
            "original_profile_and_lease_unchanged": True, "separate_prospective_budget": True,
            "historical_costs_not_reconstructed_or_zeroed": True, "historical_failure_reclassified": False,
            "production_adoption_authority": False, "StudyChain_generation_closed": False,
            "full_formal_study_complete": False, "final_write_and_exit_outside_this_last_sample": True}, 4 * 1048576)
        final = measure.snapshot(unit_root, exclusive=True)
        require(final["clock"]["monotonic_ns"] < deadline and measure.retained(output) <= measure.LIMIT_OUTPUT,
                "same fixed bounds through the original terminal write")
        session.stopped = True
        return result
    except BaseException:
        import traceback
        session.stopped = True
        put_json(output / "V2_EVALUATION_FAILURE.json", {
            "schema": "hepta.learn.moment-v2-validation-failure.v1", "status": "FAILED_OR_UNRESOLVED",
            "original_start": origin, "deadline_ns": deadline, "last_actual_observation": session.last,
            "inflight_phase": session.inflight, "retained_cost_records": records,
            "submitted_operations": access.operations, "submitted_Reader_capacity": access.reader_reserved,
            "validation_label_open_events": access.label_reads, "error": traceback.format_exc(),
            "unsettled_work_is_not_zero": True, "automatic_retry_or_resume": False,
            "historical_failure_reclassified": False}, 4 * 1048576)
        raise


def main():
    source_path = __file__.rsplit("/", 1)[0]
    sys.path.insert(0, source_path)
    from prospective_start import capture
    origin = capture()
    import argparse
    import pathlib
    from bindings import require, pin, pinned, decode, checked_path, put_json, MAX_ACTIVE_NS
    from moment_v2_gate import admit
    from moment_v2_access import Access
    import runtime_owner
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.flags.optimize == 0,
            "fresh isolated unoptimized no-bytecode paired controller")
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "go", "go-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source_root = pathlib.Path(source_path).resolve().parent
    cp, gp = pin(args.inputs, 1048576), pin(args.go, 65536)
    require(cp["sha256"] == args.inputs_sha256 and gp["sha256"] == args.go_sha256, "literal narrow input/GO")
    config = admit(cp, gp, source_root)
    output, transport = (checked_path(config[name]) for name in ("output_directory", "transport_root"))
    require(not output.exists() and output.parent.is_dir()
            and not transport.exists() and transport.parent.is_dir(), "new independent roots; no cold resume")
    binding = runtime_owner.configure(config["runtime_owner_contract"])
    require(binding["controller"]["executable"] == config["python"]["path"], "actual admitted controller executable")
    request = decode(pinned(binding["original_files"]["request.json"], 65536))
    require(request["timeout_seconds"] == config["scope"]["outer_timeout_seconds"] == 1300
            and request["cpu_quota_percent"] == 100
            and request["memory_max_bytes"] == config["scope"]["memory_limit_bytes"],
            "actual independent outer limits including the declared 100-second terminal tail")
    access = Access(config, origin["monotonic_ns"] + MAX_ACTIVE_NS)
    access.install()
    output.mkdir(mode=0o700)
    transport.mkdir(mode=0o700)
    put_json(output / "V2_EVALUATION_START.json", {
        "schema": "hepta.learn.moment-v2-validation-start.v1", "original_start": origin,
        "execution_inputs": cp, "execution_go": gp, "runtime_owner": binding,
        "scope": config["scope"], "method": config["method"], "moment_result": config["moment_result"], "post_result_verification": config["post_result_verification"],
        "moment_terminal": config["moment_terminal"], "post_result_terminal": config["post_result_terminal"],
        "final_outer_logs_and_tail_are_separate_observed_costs": True,
        "outer_logs_hard_capped": False, "historical_results_mutable": False}, 65536)
    execute(config, cp, gp, source_root, output, origin, binding, access)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
