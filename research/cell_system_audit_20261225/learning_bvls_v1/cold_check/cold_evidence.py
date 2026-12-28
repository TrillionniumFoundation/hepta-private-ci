"""Cold verification of original parent, native, candidate and measured-cost chains."""
import pathlib
from cold_support import require, pin, pinned, document, file_document, read

UNIT = "box_lsq:20261223101"
FIT = "a4.a3.s0.bounded_bvls.g1.fit"
NATIVE_FILES = {"INPUT.bin", "INPUT_PROVENANCE.json", "DISPATCH.json", "COMMAND.json",
                "PROCESS_BEGIN.json", "ACTUAL_PID.json", "STDOUT.log", "STDERR.log",
                "PROCESS_RESULT.json", "F0_BEGIN.json", "F0_RETURN.json", "OUTPUT.bin"}


def outer_terminal(start, result):
    owner = start["runtime_owner"]
    root = pathlib.Path(owner["job_directory"])
    pins = [
        {"path": str(root / "exit.json"), "bytes": 495,
         "sha256": "ca85e3e48f609194707057ec936d8e2b6a6c427a0cf702e37be68b100928e14d"},
        {"path": str(root / "exit.witness.json"), "bytes": 208,
         "sha256": "43f68c22da118948ebf69994050e32bd87425ceb3404288a753024c3e1e265e4"},
    ]
    terminal, witness = map(document, pins)
    require(terminal["job_id"] == witness["job_id"] == owner["job_id"]
            and terminal["launch_nonce"] == witness["launch_nonce"] == owner["launch_nonce"]
            and witness["exit_sha256"] == pins[0]["sha256"]
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1
            and terminal["exit_code"] == 0 and terminal["cancelled"] is False
            and terminal["timed_out"] is False and terminal["output_complete"] is True
            and terminal["output_durable"] is True, "matching original durable exit/witness")
    require(terminal["log_errors"] == {"stdout": None, "stderr": None}
            and terminal["log_synced"] == {"stdout": True, "stderr": True}
            and terminal["log_truncated"] == {"stdout": False, "stderr": False},
            "complete original outer log publication")
    require(terminal["at_unix_ms"] >=
            result["actual_after_science_and_cost_writes"]["clock"]["unix_ns"] // 1_000_000,
            "outer exit follows last original scientific observation")
    for value in owner["original_files"].values():
        pinned(value)
    return {"exit": pins[0], "witness": pins[1], "durable_exit_zero": True}


def prepare(config, start, result, modules):
    import feature_native
    from curator_inputs import CuratorInputs
    from training_binding import from_curator, role_binding
    from immutable_heads import same_payload
    root = pathlib.Path(config["output_directory"]) / "units/a3.s0"
    retained = document(result["candidate_result"])
    require(retained["schema"] == "hepta.learn.bvls-integration-candidate.v1"
            and retained["status"] == "CANDIDATE_ARTIFACT_CREATED"
            and retained["scope"] == config["scope"]
            and retained["selection_has_run"] is retained["adoption_authority"] is False
            and retained["full_formal_study_complete"] is retained["historical_failure_reclassified"] is False,
            "original narrow candidate artifact")
    fitted = retained["actual_fit"]
    parent = feature_native.parent_from_original(
        fitted["actual_parent_input"], config["a2_qualification"], modules, capacity_config=config)
    invocation = parent.facts["invocation"]
    curator = CuratorInputs(config["curator_result"], fitted["profile"])
    training = from_curator(curator, 1)
    validation = tuple(curator.rows("V1"))
    require(len(validation) == curator.result["role_counts"]["V1"] == 135
            and invocation["windows"] == [w.a2() for w in validation[:16]]
            and invocation["unit_id"] == UNIT and invocation["seed"] == 20261223101
            and invocation["learning_generation"] == 1 and invocation["phase"] == "validation_parent"
            and invocation["mode"] == "owned_chunk" and invocation["profile"] == fitted["profile"]
            and parent.facts["raw_result"] == fitted["actual_parent_result"]
            and parent.facts["original_reader_count"] == 16 and curator._released is None,
            "original exact 16-row parent and complete T1 role; no E or V1 labels")
    same_payload(pin(root / "phase.a4.a3.s0.bounded_bvls.g1.setup/INITIAL.head.json"), parent.head_pin)
    binding = role_binding(training)
    original = {
        "schema": "hepta.learn.har.a4-bvls-feature-batch.v2", "unit": UNIT, "learning_generation": 1,
        "training_role": binding, "actual_parent_input": parent.input_pin,
        "actual_parent_result": parent.facts["raw_result"], "actual_head_payload": parent.head_pin,
        "head_identity": parent.facts["head_identity"],
        "feature_order": "all256 original JSONL rows without permutation", "training_Reader_calls": 0}
    require(document(fitted["feature_batch"]) == original, "literal original whole-file feature binding")
    batch = feature_native.FeatureBatch(parent, training, original, fitted["feature_batch"])
    method = document(fitted["method"])
    inputs, solver = document(method["inputs"]), document(method["original_result"])
    require(inputs["schema"] == "hepta.learn.har.a4-bvls-inputs.v2"
            and inputs["generation_parent"] == parent.head_pin
            and inputs["original_R1_head_readback"] == parent.facts["raw_result"]
            and inputs["original_training_role"] == batch.binding_pin
            and inputs["training_Reader_calls"] == 0
            and inputs["dependency_observation"] == config["baseline_dependencies"]
            and len(inputs["actual_native_sources"]) == len(inputs["exact_phi"]) == len(inputs["targets"]) == 256,
            "original BVLS input population and actual source closure")
    return {"root": root, "fitted": fitted, "parent": parent, "curator": curator, "batch": batch,
            "method": method, "inputs": inputs, "solver": solver, "start": start, "result": result}


def process_contract(directory, dispatch_pin, config, start, phase_end):
    from process_once import ENV
    dispatch = document(dispatch_pin)
    clock = dispatch["original_clock"]
    proc = file_document(directory / "PROCESS_RESULT.json")
    command = document(proc["command"])
    begun = document(proc["begin"])
    pid = file_document(directory / "ACTUAL_PID.json")
    before = file_document(directory / "F0_BEGIN.json")
    expected_args = ["-B", config["source_root"] + "/source/native_science_child.py",
                     "--dispatch", dispatch_pin["path"], "--dispatch-sha256", dispatch_pin["sha256"],
                     "--source-root", config["source_root"]]
    require(command == {
        "schema": "hepta.learn.har.a4-process-command.v2", "executable": config["python"],
        "args": expected_args, "cwd": str(directory), "environment": ENV,
        "original_context": dispatch_pin, "absolute_monotonic_deadline_ns": clock["deadline_ns"],
        "automatic_retries": 0}, "actual sole-child argv/environment/deadline")
    require(proc["schema"] == "hepta.learn.har.a4-process-result.v2"
            and proc["spawned"] is True and proc["actual_child_exit_observed"] is True
            and proc["status"] == "COMPLETE" and proc["returncode"] == 0
            and proc["timed_out"] is proc["late"] is False and proc["error"] == proc["signals"] == []
            and proc["automatic_retries"] == 0 and proc["original_deadline_ns"] == clock["deadline_ns"],
            "actual original successful untimed-out child")
    require(begun["schema"] == "hepta.learn.har.a4-process-begin.v2"
            and begun["command"] == pid["command"] == proc["command"]
            and begun["status"] == "DISPATCH_RESERVED_NOT_STARTED" and begun["child_pid"] is None
            and begun["supervisor_pid"] == start["runtime_owner"]["controller"]["pid"]
            and pid["pid"] == before["pid"] == proc["child_pid"]
            and clock["started_ns"] <= begun["observed_monotonic_ns"] <= pid["observed_monotonic_ns"]
            <= proc["observed_through_monotonic_ns"] <= phase_end < clock["deadline_ns"],
            "original child identity and ordered retained process observations")
    require(proc["command"] == pin(directory / "COMMAND.json")
            and proc["begin"] == pin(directory / "PROCESS_BEGIN.json")
            and proc["stdout"] == pin(directory / "STDOUT.log")
            and proc["stderr"] == pin(directory / "STDERR.log"),
            "literal fixed call-directory process artifacts")
    return proc


def native_sources(state, config, modules):
    import feature_native
    from native_retained_readonly import completed_existing
    root = state["root"] / ("phase." + FIT)
    phase = file_document(root / "ORIGINAL_PHASE_RESULT.json")
    clock = phase["original_before"]["clock"]
    expected_clock = {"kind": "CLOCK_MONOTONIC", "boot_id": clock["boot_id"],
                      "time_namespace": clock["time_namespace"], "started_ns": clock["monotonic_ns"],
                      "deadline_ns": state["result"]["deadline_ns"]}
    phi, targets, calls = [], [], []
    require({p.name for p in root.glob("eligibility.*")} ==
            {f"eligibility.{i:03d}" for i in range(256)}, "all 256 original call directories only")
    for ordinal, native in enumerate(state["inputs"]["actual_native_sources"]):
        directory = root / f"eligibility.{ordinal:03d}"
        require({p.name for p in directory.iterdir()} == NATIVE_FILES, "complete original native file set")
        files = {name: pin(directory / name, 65536) for name in sorted(NATIVE_FILES)}
        expected_pins = {"input": "INPUT.bin", "provenance": "INPUT_PROVENANCE.json",
                         "dispatch": "DISPATCH.json", "process": "PROCESS_RESULT.json",
                         "begin": "F0_BEGIN.json", "return": "F0_RETURN.json", "output": "OUTPUT.bin"}
        require(all(native[k] == files[v] for k, v in expected_pins.items()),
                "original BVLS source pins equal all real native originals")
        dispatch = document(native["dispatch"])
        require(dispatch == {
            "schema": "hepta.learn.har.a4-native-dispatch.v2", "unit": UNIT,
            "learning_generation": 1, "stage": "train", "role": "eligibility", "phase_id": FIT,
            "ordinal": ordinal, "attempt": 1, "automatic_retries": 0,
            "execution_inputs": state["start"]["execution_inputs"],
            "execution_go": state["start"]["execution_go"], "source_manifest": config["source_manifest"],
            "library": config["libraries"]["eligibility"], "input": native["input"],
            "provenance": native["provenance"], "original_clock": expected_clock},
            "same reviewed dispatch/scope/absolute deadline for every original row")
        process_contract(directory, native["dispatch"], config, state["start"],
                         phase["actual_after"]["clock"]["monotonic_ns"])
        prepared = {"role": "eligibility", "input": native["input"], "provenance": native["provenance"],
                    "expected_return_u32": 1736, "output_bytes": 1736, "workspace_bytes": 0, "native_reserved": 1}
        checked = completed_existing(directory, prepared, config["libraries"]["eligibility"],
                                     config["source_manifest"], native["dispatch"])
        require(checked == native, "full retained native source record; no output reconstruction")
        features = feature_native.returned_features(state["batch"], ordinal, native, modules["wire"])
        values = features["x_q24"]
        row = modules["exact_learning"].exact_phi_from_retained_weights(
            [values[j * 12:(j + 1) * 12] for j in range(16)], features["weights"])
        require([[v.numerator, v.denominator] for v in row] == state["inputs"]["exact_phi"][ordinal]
                and features["target"] == state["inputs"]["targets"][ordinal], "original exact phi and target")
        phi.append(row)
        targets.append(features["target"])
        calls.append({"ordinal": ordinal, "window_id": features["window_id"], "original_files": files,
                      "f0_cpu_ns_nested": native["f0_cpu_ns"], "f0_wall_ns_nested": native["f0_wall_ns"]})
    return phi, targets, calls


def candidate_chain(state, modules):
    import immutable_heads
    from head_artifacts import checked_profile, validate_document
    from bindings import json_bytes
    root, parent = state["root"], state["parent"]
    produced = state["fitted"]["candidate"]
    chain = document(produced["method_chain"])
    slot_pin = chain["candidate_slot"]
    slot = document(slot_pin)
    require(slot == {
        "schema": "hepta.learn.har.a4-candidate-slot.v2", "unit": UNIT, "arm": "box_lsq",
        "seed": 20261223101, "learning_generation": 1, "status": "RESERVED_NOT_COMPLETE",
        "generation_parent": parent.head_pin, "full_parent_sha256": parent.head_pin["sha256"],
        "training_binding": pin(root / "phase.a4.a3.s0.bounded_bvls.g1.setup/TRAINING_ROLE.json"),
        "schedule": state["config"]["frozen_schedule"], "fixed_method_steps": 1,
        "candidate_path": str(root / "candidate.g1.head.json"), "automatic_retry": False,
        "adoption_authority": False}, "unaltered pre-fit one-step candidate slot")
    require(document(slot["training_binding"]) == state["batch"].original_binding["training_role"],
            "same whole-role slot reservation")
    origin_pin = pin(root / "head.g1.step.000.json.ORIGIN.json")
    head_pin = pin(root / "head.g1.step.000.json")
    candidate_pin = pin(slot["candidate_path"])
    require(chain == {
        "schema": "hepta.learn.har.a4-method-chain.v2", "candidate_slot": slot_pin,
        "original_step_origins": [origin_pin], "final_step_head": head_pin, "candidate": candidate_pin,
        "parent": parent.head_pin, "all_fixed_steps_returned": True,
        "selection_has_not_run": True, "adoption_authority": False}, "complete exact method chain")
    require(document(origin_pin) == {
        "schema": "hepta.learn.har.a4-step-head.v2", "candidate_slot": slot_pin,
        "unit": UNIT, "learning_generation": 1, "step_index": 0, "previous_head": parent.head_pin,
        "actual_consumed_head": parent.head_pin, "fixed_generation_parent": parent.head_pin,
        "original_method_step": state["fitted"]["method"], "head": head_pin,
        "only_value_local_bias_may_change": True, "adoption_authority": False}, "exact original head origin")
    step, theta, binding = immutable_heads.original_theta(
        state["fitted"]["method"], parent.head_pin, parent.head_pin, modules)
    immutable_heads.require_source_binding(slot, binding)
    require(step["method"] == "box_lsq" and binding["step"] == 0 and binding["unit"] == UNIT,
            "same actual one-step returned parameter values")
    profile = checked_profile(state["fitted"]["profile"])
    expected = dict(validate_document(parent.head, profile))
    expected.update(value_q24=theta[:12], local_q24=theta[12:24], bias_q24=theta[24])
    actual = validate_document(document(candidate_pin), profile)
    require(actual == expected, "all nonplastic fields unchanged; theta equals original solver return")
    raw = immutable_heads.same_payload(head_pin, candidate_pin)
    require(raw == (pinned(parent.head_pin) if expected == parent.head else json_bytes(expected)),
            "original canonical head byte semantics")
    require(produced["candidate"] == candidate_pin and produced["original_parent"] == parent.head_pin
            and produced["unit"] == UNIT and produced["learning_generation"] == 1
            and produced["adoption_authority"] is False, "integration result names this exact candidate")
    return {"candidate": candidate_pin, "method_chain": produced["method_chain"],
            "original_parent": parent.head_pin, "theta_q24": theta, "same_bytes": True}


def costs(state, modules):
    from phase_finalize import check_original_phases
    import cost_projection
    result, root = state["result"], state["root"]
    records = result["cost_records"]
    require(len(records) == 4, "four actual phases only")
    check_original_phases(root, records, UNIT)
    previous = None
    for record in records:
        directory = root / ("phase." + record["phase_id"])
        begin = file_document(directory / "PHASE_BEGIN.json")
        original_pin = pin(directory / "ORIGINAL_PHASE_RESULT.json")
        original = document(original_pin)
        require(original["status"] == record["status"] == "COMPLETE" and original["error"] is None
                and original["original_before"] == begin["actual_before"]
                and original["original_resume_deadline_ns"] == result["deadline_ns"]
                and original["automatic_retries"] == begin["automatic_retries"] == 0
                and original["actual_remaining_pids"] == original["original_before"]["pids"]
                == original["actual_after"]["pids"], "actual original settled phase")
        require(record["started_ns"] == original["original_before"]["clock"]["monotonic_ns"]
                and record["finished_ns"] == original["actual_after"]["clock"]["monotonic_ns"]
                and record["finished_ns"] < result["deadline_ns"]
                and (previous is None or record["started_ns"] == previous), "one ordered original envelope")
        previous = record["finished_ns"]
        for receipt in original["original_receipts"]:
            pinned(receipt)
        projection = file_document(directory / "COST_PROJECTION.json")
        if record["stage"] == "validation_parent":
            require(cost_projection.phase(state["parent"].input_pin, projection["original_outer_pin"],
                                          modules, state["parent"].facts) == projection,
                    "same original independently derived A2 cost")
        else:
            require(projection["original_phase_pin"] == original_pin
                    and record["receipt_sha256"] == original_pin["sha256"]
                    and record["counts"] == original["counts"], "actual host phase receipts and counts")
    report = modules["cost_ledger"].audit(records)["units"][UNIT]
    require(report == result["unit_report"] and not report["unresolved_phases"]
            and report["counts"]["reader_calls"]["exact"] == 16
            and report["counts"]["native_calls"]["exact"] == 256
            and all(v != "VIOLATION" for v in report["budget_status"].values()), "same complete actual ledger")
    return report
