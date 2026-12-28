"""One new actual parent -> 256 T1 native returns -> one BVLS -> one candidate.

This is an isolated integration experiment. It does not select/adopt a head,
resume a historical study, open E, or produce a seven-method ranking.
"""
import sys


def _setup(session, config, modules, phase):
    from bindings import pinned, put_json, pin, require
    from profile_artifacts import create
    from head_artifacts import initial_from_frozen_schedule
    from curator_inputs import CuratorInputs
    from training_binding import from_curator, role_binding
    from bounded_bvls_gate import SEED

    dependencies = modules["dependency_guard"].activate(
        config["baseline_dependencies"]["path"], config["baseline_dependencies"]["sha256"])
    phase.receipts.append(put_json(
        phase.root / "ACTUAL_DEPENDENCIES.json", dependencies.provenance, 4*1048576))
    profile = create(
        phase.root / "PROFILE.json", study_id=config["study_id"],
        logical_cell_id=config["logical_cell_id"], curator_result_pin=config["curator_result"],
        encoding_files=config["encoding_files"],
        parameter_producer_pin=pin(session.source_root / "source/head_artifacts.py", 65536),
        a2_source_manifest_pin=config["a2_source_manifest"],
        valid_from_ms=config["owner_valid_from_ms"], expires_ms=config["owner_expires_ms"])
    curator = CuratorInputs(config["curator_result"], profile)
    training = from_curator(curator, 1)
    binding = put_json(phase.root / "TRAINING_ROLE.json", role_binding(training), 65536)
    validation = tuple(curator.rows("V1"))
    require(len(validation) == curator.result["role_counts"]["V1"]
            and len(validation) >= 16 and curator._released is None,
            "whole original V1 input role; no evaluator labels or E")
    pinned(config["frozen_schedule"], 65536)
    initial = initial_from_frozen_schedule(
        phase.root / "INITIAL.head.json", profile, config["frozen_schedule"], SEED)
    phase.receipts.extend((profile, binding, initial))
    return {"dependencies": dependencies, "profile": profile, "curator": curator,
            "training": training, "training_binding": binding,
            "parent_windows": validation[:16], "initial": initial}


def _fit(session, config, modules, prepared, parent_a2, phase):
    from bindings import require
    import feature_native
    import baseline_bridge
    import immutable_heads
    from bounded_bvls_gate import SEED, UNIT

    parent = feature_native.parent_from_original(
        parent_a2["input"], config["a2_qualification"], modules, capacity_config=config)
    inv = parent.facts["invocation"]
    require(inv["unit_id"] == UNIT and inv["seed"] == SEED
            and inv["learning_generation"] == 1 and inv["phase"] == "validation_parent"
            and inv["profile"] == prepared["profile"]
            and parent.facts["raw_result"] == parent_a2["facts"]["raw_result"],
            "the actual new ordinary parent returned by this experiment")
    immutable_heads.same_payload(prepared["initial"], parent.head_pin)
    slot = immutable_heads.reserve_generation(
        session.root, "box_lsq", SEED, 1, parent.head_pin,
        prepared["training_binding"], config["frozen_schedule"])
    batch = feature_native.begin_features(phase.root, parent, prepared["training"])
    phase.receipts.extend((slot, batch.binding_pin))
    rows = []
    for ordinal in range(256):
        directory = phase.root / f"eligibility.{ordinal:03d}"
        directory.mkdir()
        original = feature_native.feature_input(directory, batch, ordinal, modules["wire"])
        returned = phase.native(original)
        rows.append(feature_native.returned_features(batch, ordinal, returned, modules["wire"]))
        phase.counts["source_rows"] += 16
        phase.counts["attention_pairs"] += 136
    method = baseline_bridge.box_fit(
        phase.root, batch, rows, modules, prepared["dependencies"], config["baseline_dependencies"])
    step = immutable_heads.write_step_head(
        session.root / "head.g1.step.000.json", prepared["profile"], slot,
        parent.head_pin, method, 0, modules)
    candidate = immutable_heads.finish_candidate(
        slot, [step["origin"]], prepared["profile"], modules)
    phase.receipts.extend((method, step["origin"], candidate["method_chain"]))
    require(prepared["curator"]._released is None, "E remains unopened")
    return {"candidate": candidate, "method": method, "feature_batch": batch.binding_pin,
            "actual_parent_input": parent_a2["input"],
            "actual_parent_result": parent.facts["raw_result"], "profile": prepared["profile"]}


def _retain(session, config, config_pin, go_pin, modules, prepared, fitted, phase):
    from bindings import require, put_json
    from bounded_bvls_gate import admit

    after = prepared["dependencies"].verify_unchanged()
    phase.receipts.append(put_json(phase.root / "ACTUAL_DEPENDENCIES_AFTER.json", after, 4*1048576))
    require(admit(config_pin, go_pin, session.source_root) == config,
            "same full source, input and narrow scope after actual work")
    require(prepared["curator"]._released is None, "no E release in this entry")
    result = put_json(session.root / "INTEGRATION_CANDIDATE.json", {
        "schema": "hepta.learn.bvls-integration-candidate.v1",
        "status": "CANDIDATE_ARTIFACT_CREATED", "scope": config["scope"],
        "actual_fit": fitted, "selection_has_run": False, "adoption_authority": False,
        "full_formal_study_complete": False, "historical_failure_reclassified": False,
        "prior_dataset_preparation_cost_reconstructed": False,
    }, 1048576)
    phase.receipts.append(result)
    return result


def execute(*, output, source_root, config, config_pin, go_pin, origin, binding):
    from bindings import MAX_ACTIVE_NS, require, put_json
    from reference_loader import load_references
    from session_runtime import UnitSession
    from bounded_bvls_gate import SEED, UNIT
    import runtime_measure as measure

    modules = load_references(source_root / "references")
    unit_root = output / "units/a3.s0"
    unit_root.mkdir(parents=True)
    before = measure.snapshot(unit_root, exclusive=True)
    require(origin["clock_id"] == before["clock_id"] and origin["cgroup"] == before["cgroup"]
            and origin["controller"]["identity"] == binding["controller"]["identity"]
            and origin["supervisor"]["identity"] == binding["supervisor"]["identity"]
            and origin["pids"] == before["pids"]
            and before["cpu_usage_ns"] >= origin["cpu_usage_ns"],
            "the prospective origin belongs to this actual admitted runtime")
    elapsed = before["clock"]["monotonic_ns"] - origin["monotonic_ns"]
    require(0 <= elapsed < MAX_ACTIVE_NS, "input/source/runtime admission consumes this budget")
    deadline = origin["monotonic_ns"] + MAX_ACTIVE_NS
    require(config["owner_valid_from_ms"] <= origin["unix_ns"] // 1000000
            and config["owner_expires_ms"] * 1000000
                >= origin["unix_ns"] + MAX_ACTIVE_NS,
            "fresh owner lease covers this entire fixed experiment")
    envelope = {"unit": UNIT, "original_used_ns": elapsed, "before": before,
                "deadline_ns": deadline}
    records = []
    session = UnitSession(
        arm="box_lsq", seed=SEED, unit_root=unit_root,
        transport_root=config["transport_root"], source_root=source_root,
        config_pin=config_pin, go_pin=go_pin, config=config, references=modules,
        records=records, envelope=envelope)
    try:
        prepared, _ = session.host(
            "bounded_bvls.g1.setup", 1, "train",
            lambda phase: _setup(session, config, modules, phase))
        parent = session.a2(
            generation=1, stage="validation_parent", ordinal=0, checkpoint_slot="parent",
            windows=prepared["parent_windows"],
            head={"kind": "file", "artifact": prepared["initial"]},
            expected_head_sha=prepared["initial"]["sha256"], profile_pin=prepared["profile"])
        fitted, _ = session.host(
            "bounded_bvls.g1.fit", 1, "train",
            lambda phase: _fit(session, config, modules, prepared, parent, phase),
            native_cap=256)
        result, _ = session.host(
            "bounded_bvls.g1.retain", 1, "retention",
            lambda phase: _retain(session, config, config_pin, go_pin, modules,
                                  prepared, fitted, phase))
        report = modules["cost_ledger"].audit(records)["units"][UNIT]
        require(not report["unresolved_phases"]
                and report["counts"]["reader_calls"]["exact"] == 16
                and report["counts"]["native_calls"]["exact"] == 256
                and all(value != "VIOLATION" for value in report["budget_status"].values()),
                "complete actual fixed-call ledger")
        after = measure.snapshot(unit_root, exclusive=True)
        require(after["clock"]["monotonic_ns"] < deadline
                and measure.retained(output) <= measure.LIMIT_OUTPUT,
                "all science, retention and final audit remain inside fixed bounds")
        terminal = put_json(output / "INTEGRATION_RESULT.json", {
            "schema": "hepta.learn.bvls-integration-result.v1",
            "status": "CANDIDATE_ARTIFACT_CREATED_AWAITING_OUTER_DURABLE_EXIT",
            "scope": config["scope"], "candidate_result": result,
            "original_start": origin, "actual_after_science_and_cost_writes": after,
            "deadline_ns": deadline, "admission_before_session_ns": elapsed,
            "new_run_observed_wall_ns": after["clock"]["monotonic_ns"] - origin["monotonic_ns"],
            "new_run_observed_tree_cpu_ns": after["cpu_usage_ns"] - origin["cpu_usage_ns"],
            "cost_records": records, "unit_report": report,
            "phase_and_process_intervals_are_nested_not_additive": True,
            "final_result_write_and_exit_outside_this_last_sample": True,
            "historical_costs_not_reconstructed_or_zeroed": True,
            "selection_has_run": False, "adoption_authority": False, "E_reads": 0,
            "full_formal_study_complete": False, "historical_failure_reclassified": False,
        }, 4*1048576)
        final = measure.snapshot(unit_root, exclusive=True)
        require(final["clock"]["monotonic_ns"] < deadline
                and measure.retained(output) <= measure.LIMIT_OUTPUT,
                "actual terminal write remains inside the same deadline and output cap")
        session.stopped = True
        return terminal
    except BaseException:
        import traceback
        session.stopped = True
        put_json(output / "INTEGRATION_FAILURE.json", {
            "schema": "hepta.learn.bvls-integration-failure.v1", "status": "FAILED_OR_UNRESOLVED",
            "original_start": origin, "deadline_ns": deadline,
            "last_actual_session_observation": session.last,
            "inflight_phase": session.inflight, "retained_cost_records": records,
            "error": traceback.format_exc(), "unsettled_work_is_not_zero": True,
            "retry_or_resume_permitted": False, "historical_failure_reclassified": False,
        }, 4*1048576)
        raise


def main():
    source_path = __file__.rsplit("/", 1)[0]
    sys.path.insert(0, source_path)
    from prospective_start import capture
    origin = capture()
    import argparse
    import pathlib
    from bindings import require, pin, checked_path, put_json
    from bounded_bvls_gate import admit
    import runtime_owner

    require(sys.flags.optimize == 0 and sys.dont_write_bytecode and sys.flags.isolated == 1,
            "fresh isolated, unoptimized, no-bytecode controller")
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "go", "go-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source_root = pathlib.Path(source_path).resolve().parent
    cp, gp = pin(args.inputs, 1048576), pin(args.go, 65536)
    require(cp["sha256"] == args.inputs_sha256 and gp["sha256"] == args.go_sha256,
            "exact explicit narrow input and GO bytes")
    config = admit(cp, gp, source_root)
    output, transport = (checked_path(config[name]) for name in
                         ("output_directory", "transport_root"))
    require(not output.exists() and output.parent.is_dir()
            and not transport.exists() and transport.parent.is_dir(),
            "new evidence and socket roots; never cold resume or overwrite")
    binding = runtime_owner.configure(config["runtime_owner_contract"])
    require(binding["controller"]["executable"] == config["python"]["path"],
            "actual admitted controller executable")
    output.mkdir(mode=0o700)
    transport.mkdir(mode=0o700)
    put_json(output / "INTEGRATION_START.json", {
        "schema": "hepta.learn.bvls-integration-start.v1", "original_start": origin,
        "execution_inputs": cp, "execution_go": gp, "runtime_owner": binding,
        "scope": config["scope"], "historical_results_mutable": False,
    }, 65536)
    execute(output=output, source_root=source_root, config=config, config_pin=cp, go_pin=gp,
            origin=origin, binding=binding)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
