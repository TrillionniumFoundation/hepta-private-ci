"""Pure-file source, qualification, predecessor and full-cohort gates.

A successor consumes the complete checkpoint and binding receipts. Its
predecessor's full raw tree/archive remain under the admitted original task;
they are referenced exactly, not recursively repackaged into each successor.
"""

import json
from pathlib import Path, PurePosixPath

from paired_diagnostic_contract_v1 import (
    ANCESTORS, ARMS, BASE_ARCHIVE, BASE_SOURCE, ENVIRONMENT, LOCKED_QUALIFICATION_MODULES,
    MOUNT_ARTIFACT_SCOPE, MOUNT_VERSION_EVIDENCE, PROFILE, PROVIDER_AUXILIARY_POLICY,
    QUALIFICATION_PROTOCOL, QUALIFICATION_SOURCE,
    READOUT_COUNTS, READOUT_TOTALS, STEP_COUNTS,
    TRAIN_TOTALS, identity, read_pinned, regular, require, run_binding, sha, task_rows, write_json,
)


def verify_source(manifest_path, protocol):
    path = Path(manifest_path).resolve()
    manifest = read_pinned(path, protocol["source_manifest_sha256"])
    require(manifest["schema"] == PROFILE + ".source" and manifest["files"] == protocol["source_files"]
            and Path(__file__).resolve().parent == path.parent, "Diagnostic code is outside its sealed source")
    require({p.relative_to(path.parent).as_posix() for p in path.parent.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and p != path} == set(manifest["files"]),
            "Undeclared or missing diagnostic source member")
    for name, pin in manifest["files"].items():
        require(sha(regular(path.parent, name)) == pin, "Diagnostic source bytes changed")


def admit_qualification(root, protocol):
    root = Path(root).resolve(); pins = protocol["qualification_admission"]
    final = read_pinned(regular(root, "QUALIFIED.json"), pins["qualified_sha256"])
    official = read_pinned(regular(root, "OFFICIAL_ATTEMPTED_LEDGER.json"), pins["official_all_attempts_sha256"])
    science = read_pinned(regular(root, "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json"), pins["scientific_five_part_sha256"])
    require(final["status"] == "qualified_five_part_original_profile" and final["overall_execution_qualification"] is True
            and final["all_original_bytes_and_resource_gates_verified"] is True
            and final["original_scientific_attempts"] == 5 and final["optimizer_updates"] == 0
            and final["official_attempted_ledger_sha256"] == pins["official_all_attempts_sha256"]
            and final["scientific_five_part_sha256"] == pins["scientific_five_part_sha256"],
            "Both complete scientific and original-provider qualification gates are required")
    for row in (final, official, science):
        require(row["source_manifest_sha256"] == QUALIFICATION_SOURCE and row["protocol_sha256"] == QUALIFICATION_PROTOCOL
                and row["environment_sha256"] == ENVIRONMENT, "Qualification ancestry or numerical profile differs")
    expected = {f"ndu-proper-pair-88bf-{QUALIFICATION_PROTOCOL[:12]}-part-{i}" for i in range(5)}
    require(official["status"] == "five_original_provider_tasks_admitted" and official["original_scientific_attempts"] == 5
            and official["unresolved_or_failed_scientific_tasks"] == official["substituted_or_retried_scientific_tasks"] == []
            and {row["execution_key"] for row in official["tasks"]} == expected
            and len(official["tasks"]) == len(science["tasks"]) == 5 and science["counts"] == final["counts"]
            and science["optimizer_updates"] == 0, "Qualification population is incomplete, repeated, failed or unresolved")
    counts = {"actual_generator_particles": 272, "actual_core_transitions": 816, "actual_media_files": 1088,
              "active_graph_particles": 72, "owned_data_case_index_draws": 104, "source_constructor_calls": 80}
    require(all(science["counts"][k] == v for k, v in counts.items()), "Incomplete native qualification population")
    return {**pins, "all_five_original_parts_admitted": True}


def verify_frozen_estimator(root):
    root = Path(root).resolve()
    manifest = read_pinned(regular(root, "PAIRED_GLOBAL_SOURCE_MANIFEST_V1.json"), QUALIFICATION_SOURCE)
    require(manifest["files"] == LOCKED_QUALIFICATION_MODULES, "Frozen paired/global mathematical source changed")
    require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
            == set(LOCKED_QUALIFICATION_MODULES) | {"PAIRED_GLOBAL_SOURCE_MANIFEST_V1.json"},
            "Frozen estimator source is incomplete or gained a file")
    for name, pin in LOCKED_QUALIFICATION_MODULES.items():
        require(sha(regular(root, name)) == pin, "Frozen estimator bytes changed")


def artifact_index(rows):
    """Canonical original working artifacts; provider logs/router metadata are separate."""
    require(type(rows) is list and 1 <= len(rows) <= 32, "Missing or oversized original artifact set")
    names = []
    for row in rows:
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "Unknown artifact descriptor fields")
        name = row["path"]; relative = PurePosixPath(name)
        require(type(name) is str and name and "\\" not in name and not relative.is_absolute()
                and ".." not in relative.parts and str(relative) == name and name != "."
                and type(row["bytes"]) is int and row["bytes"] >= 0
                and type(row["sha256"]) is str and len(row["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in row["sha256"]), "Unsafe original artifact descriptor")
        names.append(name)
    require(names == sorted(names) and len(set(names)) == len(names)
            and "hepta-execution-manifest.json" in names, "Repeated, unordered or incomplete artifact index")
    return identity(rows)


def auxiliary_index(rows):
    """Provider-added files are retained observations, never checkpoint evidence."""
    require(type(rows) is list and len(rows) <= 5, "Invalid provider auxiliary inventory")
    for row in rows:
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}
                and row["path"] in PROVIDER_AUXILIARY_POLICY["allowed_names"]
                and type(row["bytes"]) is int and row["bytes"] >= 0
                and type(row["sha256"]) is str and len(row["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in row["sha256"]), "Unknown or invalid auxiliary file")
    names = [row["path"] for row in rows]
    require(names == sorted(set(names)) and sum(row["bytes"] for row in rows)
            <= PROVIDER_AUXILIARY_POLICY["maximum_total_bytes"], "Repeated or oversized provider auxiliary files")
    return rows


def admit_cold_transport(path, pin, protocol, protocol_pin, task, parent):
    value = read_pinned(path, pin)
    artifacts = parent["registered_working_artifacts"]
    artifact_pin = artifact_index(artifacts)
    auxiliary = auxiliary_index(value["provider_auxiliary_files"])
    retained = [{**row, "path": "ORIGINAL_INPUT_REFERENCE/PROVIDER_AUXILIARY/" + row["path"]}
                for row in auxiliary]
    require(value["provider_auxiliary_policy"] == protocol["transport"]["provider_auxiliary_policy"]
                == PROVIDER_AUXILIARY_POLICY
            and value["all_selected_regular_files"] == sorted(artifacts + auxiliary, key=lambda row: row["path"])
            and value["retained_provider_auxiliary_files"] == retained
            and value["all_provider_auxiliary_files_retained_exact"] is True
            and value["actual_provider_auxiliary_bytes"] == sum(row["bytes"] for row in auxiliary)
            and value["actual_all_input_mount_bytes"] == sum(row["bytes"] for row in artifacts + auxiliary),
            "Provider auxiliary bytes were omitted, substituted or not fully charged")
    require(artifact_pin == parent["registered_working_artifacts_sha256"]
            and value["artifact_scope"] == MOUNT_ARTIFACT_SCOPE
            and value["registered_working_artifacts_sha256"] == artifact_pin
            and value["mounted_working_artifacts"] == artifacts
            and value["mounted_artifact_inventory_is_complete"] is True
            and value["all_registered_working_artifacts_hashes_verified"] is True
            and value["unexpected_mount_files"] == [] and value["mount_symlinks_or_special_files"] == []
            and value["actual_mounted_artifact_bytes"] == sum(row["bytes"] for row in artifacts)
            and value["provider_logs_and_router_metadata_required_in_mount"] is False,
            "Selected source must preserve every registered original working artifact, without unknown files")
    require(value["schema"] == PROFILE + ".cold-input-admission"
            and value["status"] == "complete_original_version_inputs_verified"
            and value["protocol_sha256"] == protocol_pin
            and value["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and value["execution_key"] == task["execution_key"] and value["logical_task_id"] == task["logical_task_id"]
            and value["expected_parent"] == parent
            and value["provider"] == "kaggle" and value["account"] == "qiqian"
            and value["source_account_matches_consumer"] is True
            and parent["original_notebook_version"] == 1
            and value["kernel_source"] == parent["original_notebook_ref"] + "/1"
            and value["version_evidence"] == MOUNT_VERSION_EVIDENCE
            and value["provider_reported_mount_version"] is None
            and value["all_26_original_archive_parts_verified"] is True
            and value["complete_original_archive_tree_verified"] is True
            and value["complete_archive_sha256"] == parent["complete_archive_sha256"]
            and value["complete_tree_sha256"] == parent["complete_tree_sha256"]
            and value["checkpoint_file_sha256"] == parent["checkpoint_file_sha256"]
            and value["checkpoint_bytes"] == parent["checkpoint_bytes"]
            and value["all_input_and_temporary_copy_storage_charged"] is True
            and type(value["actual_input_storage_bytes"]) is int and value["actual_input_storage_bytes"] > 0
            and value["actual_mounted_artifact_bytes"] <= value["actual_input_storage_bytes"]
                <= value["actual_total_owned_storage_bytes"] <= 2 * 2**30
            and value["neural_calls"] == value["model_constructions"] == value["optimizer_updates"] == value["Torch_imports"] == 0,
            "Original-task mount/version/manifest/archive/raw/checkpoint admission failed before science")
    return {"input_admission_sha256": pin, "expected_parent": parent,
        "private_input_bytes_bound_to_explicit_original_version_in_this_task": True,
        "version_evidence": MOUNT_VERSION_EVIDENCE, "provider_reported_mount_version": None,
        "separate_probe_or_substitute_scientific_attempt": False}


def official_task_admission(path, pin, protocol, protocol_pin, expected):
    row = read_pinned(path, pin)
    require(row["schema"] == PROFILE + ".original-task-admitted" and row["status"] == "complete_original_task_admitted"
            and row["protocol_sha256"] == protocol_pin and row["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and row["environment_sha256"] == ENVIRONMENT and row["complete_retention_verified"] is True
            and row["scientific_files_qualified"] is True and row["official_original_task_admitted"] is True
            and row["original_scientific_attempts"] == 1 and row["unresolved_or_failed_original_attempts"] == []
            and row["logical_task_id"] == expected["logical_task_id"] and row["execution_key"] == expected["execution_key"],
            "Immediate predecessor lacks complete original scientific/provider/retention admission")
    provider = row["provider_binding"]
    require(provider["provider"] == "kaggle" and provider["account"] == "qiqian"
            and provider["identity_verified"] is True and provider["remote_state"] == "COMPLETE"
            and provider["remote_effect_unknown"] is False and provider["notebook_version"] == 1
            and type(provider["kernel_id"]) is int and provider["kernel_id"] > 0
            and type(provider["notebook_ref"]) is str and provider["notebook_ref"].startswith("alexqipku/"),
            "Original task does not have a fixed, private same-account provider identity")
    require(type(row["complete_archive_sha256"]) is str and len(row["complete_archive_sha256"]) == 64
            and type(row["complete_tree_sha256"]) is str and len(row["complete_tree_sha256"]) == 64,
            "Original predecessor full raw/archive provenance is absent")
    require(artifact_index(row["registered_working_artifacts"]) == row["registered_working_artifacts_sha256"]
            and type(row["original_router_collect_sha256"]) is str and len(row["original_router_collect_sha256"]) == 64,
            "Original admitted working artifact set or its provider collection binding is absent")
    return row


def admit_predecessor(root, admission_pin, protocol, protocol_pin, ancestor, arm, completed):
    require(ancestor in ANCESTORS and arm in ARMS and completed in (1, 2, 3), "Unknown immediate predecessor")
    root = Path(root).resolve()
    expected = next(row for row in task_rows(protocol_pin)
                    if (row["mode"], row["ancestor"], row["arm"], row["step"]) == ("step", ancestor, arm, completed))
    admitted = official_task_admission(regular(root, "ADMITTED_TASK.json"), admission_pin, protocol, protocol_pin, expected)
    task = read_pinned(regular(root, "TASK.json"), admitted["scientific_task_sha256"])
    step = read_pinned(regular(root, "STEP.json"), task["scientific_result_sha256"])
    binding = run_binding(protocol, protocol_pin, ancestor, arm)
    require(task["status"] == step["status"] == "complete" and task["protocol_sha256"] == protocol_pin
            and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["environment_sha256"] == ENVIRONMENT and task["logical_task_id"] == expected["logical_task_id"]
            and task["execution_key"] == step["execution_key"] == expected["execution_key"]
            and task["step"] == step["step"] == completed and task["counts"] == step["counts"] == STEP_COUNTS
            and step["bindings"] == binding, "Substituted, failed or incomplete predecessor step")
    checkpoint = step["after_checkpoint"]; sidecar = regular(root, "COMPLETE_CHECKPOINT.pt.json")
    require(read_pinned(sidecar, admitted["checkpoint_receipt_sha256"]) == checkpoint
            and checkpoint["bindings"] == binding and checkpoint["completed_updates"] == completed
            and checkpoint["all_accumulated_gradients_None"] is True
            and checkpoint["file_sha256"] == admitted["checkpoint_file_sha256"], "Predecessor checkpoint receipt differs")
    path = regular(root, "COMPLETE_CHECKPOINT.pt")
    require(sha(path) == checkpoint["file_sha256"] and path.stat().st_size == checkpoint["bytes"], "Checkpoint tensor bytes changed")
    parent = {"kind": "complete_diagnostic_training_checkpoint", "original_task_key": expected["execution_key"],
        "original_task_sha256": admitted["scientific_task_sha256"],
        "original_notebook_ref": admitted["provider_binding"]["notebook_ref"], "original_notebook_version": 1,
        "original_router_collect_sha256": admitted["original_router_collect_sha256"],
        "registered_working_artifacts": admitted["registered_working_artifacts"],
        "registered_working_artifacts_sha256": admitted["registered_working_artifacts_sha256"],
        "complete_archive_sha256": admitted["complete_archive_sha256"], "complete_tree_sha256": admitted["complete_tree_sha256"],
        "checkpoint_member": "scientific_result/UPDATE/COMPLETE_CHECKPOINT.pt",
        "checkpoint_file_sha256": checkpoint["file_sha256"], "checkpoint_bytes": checkpoint["bytes"]}
    return {"admission_sha256": admission_pin, "execution_key": expected["execution_key"],
        "logical_task_id": expected["logical_task_id"], "scientific_task_sha256": admitted["scientific_task_sha256"],
        "step_receipt_sha256": task["scientific_result_sha256"], "checkpoint_receipt_sha256": sha(sidecar),
        "checkpoint_file_sha256": checkpoint["file_sha256"], "complete_archive_sha256": admitted["complete_archive_sha256"],
        "complete_tree_sha256": admitted["complete_tree_sha256"], "original_full_prefix_retained_at_predecessor_task": True,
        "only_consumed_complete_checkpoint_and_receipts_copied_to_successor": True,
        "transport_parent": parent}, path, checkpoint


def seal_task(root, receipt):
    root = Path(root); files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Scientific output contains a symlink")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"sha256": sha(path), "bytes": path.stat().st_size}
    receipt["all_files_sha256"] = write_json(root / "ALL_FILES.json", {"schema": PROFILE + ".inventory", "files": files})
    return write_json(root / "TASK.json", receipt)


def verify_task(root, pin, protocol, protocol_pin):
    root = Path(root).resolve(); task = read_pinned(regular(root, "TASK.json"), pin)
    inventory = read_pinned(regular(root, "ALL_FILES.json"), task["all_files_sha256"])
    expected = next(row for row in task_rows(protocol_pin) if row["execution_key"] == task["execution_key"])
    require(task["schema"] == PROFILE + ".task" and task["status"] == "complete"
            and task["protocol_sha256"] == protocol_pin and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["base_source_manifest_sha256"] == BASE_SOURCE and task["base_archive_sha256"] == BASE_ARCHIVE
            and task["environment"] == protocol["runtime"]["environment"] and task["environment_sha256"] == ENVIRONMENT
            and all(task[key] == expected[key] for key in ("mode", "ancestor", "arm", "step", "logical_task_id"))
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"]
            and task["TEST_opened"] is False, "Incomplete, substituted or wrong-runtime diagnostic task")
    files = inventory["files"]
    require(inventory["schema"] == PROFILE + ".inventory"
            and {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} == set(files) | {"ALL_FILES.json", "TASK.json"}
            and not any(PurePosixPath(name).name == "FAILED.json" for name in files), "Task omits bytes or contains a failed prefix")
    for name, row in files.items():
        path = regular(root, name)
        require(sha(path) == row["sha256"] and path.stat().st_size == row["bytes"], "Original diagnostic bytes changed")
    counts = STEP_COUNTS if task["mode"] == "step" else READOUT_COUNTS
    require(task["counts"] == counts, "Actual diagnostic population changed")
    for name in ("image.png", "audio.wav", "video.apng", "text.txt"):
        require(sum(PurePosixPath(path).name == name for path in files) == counts["generator_particles"], "Missing actual canonical media")
    require(sum(PurePosixPath(path).match("STEP-*-TRACE.pt") for path in files) == counts["core_transitions"], "Missing native transitions")
    result_name = "UPDATE/STEP.json" if task["mode"] == "step" else "READOUT/READOUT.json"
    result = read_pinned(regular(root, result_name), task["scientific_result_sha256"])
    require(result["status"] == "complete" and result["counts"] == counts and result["execution_key"] == task["execution_key"],
            "Incomplete internal step/readout result")
    if task["mode"] == "step":
        require(result["bindings"] == run_binding(protocol, protocol_pin, task["ancestor"], task["arm"])
                and result["step"] == task["step"] and result["counter"] == task["step"]-1
                and result["unused_parameter_and_Adam_bytes_unchanged"] and result["frozen_actor_critic_bytes_unchanged"],
                "Optimizer None semantics or fixed run identity changed")
        checkpoint = result["after_checkpoint"]; path = regular(root, "UPDATE/COMPLETE_CHECKPOINT.pt")
        require(json.loads(regular(root, "UPDATE/COMPLETE_CHECKPOINT.pt.json").read_bytes()) == checkpoint
                and sha(path) == checkpoint["file_sha256"] and path.stat().st_size == checkpoint["bytes"]
                and checkpoint["completed_updates"] == task["step"], "Complete output checkpoint changed")
    return task, result


def collect_updates(tasks, protocol, protocol_pin, output):
    """All 18 scientific tasks plus externally admitted original-task gates."""
    require(len(tasks) == 18, "All 18 original updates are required before any readout")
    rows = {}
    for entry in tasks:
        task, result = verify_task(entry["directory"], entry["task_sha256"], protocol, protocol_pin)
        require(task["mode"] == "step", "A readout cannot substitute for an update")
        key = (task["ancestor"], task["arm"], task["step"])
        require(key not in rows, "Repeated update in complete cohort")
        expected = next(row for row in task_rows(protocol_pin) if row["execution_key"] == task["execution_key"])
        admitted = official_task_admission(entry["admission_path"], entry["admission_sha256"], protocol, protocol_pin, expected)
        require(admitted["scientific_task_sha256"] == entry["task_sha256"]
                and admitted["checkpoint_file_sha256"] == result["after_checkpoint"]["file_sha256"], "Official/scientific checkpoint gates differ")
        rows[key] = (task, result, entry)
    require(set(rows) == {(ancestor, arm, step) for ancestor in ANCESTORS for arm in ARMS for step in range(1, 4)},
            "Incomplete declared six-run population")
    initial, endpoints = {}, []
    for ancestor in ANCESTORS:
        first = [rows[ancestor, arm, 1][1] for arm in ARMS]
        hashes = {row["initial_numerical_sha256"] for row in first}
        require(len(hashes) == 1 and all(row["before_checkpoint"]["completed_updates"] == 0
                and row["before_checkpoint"]["numerical_state_sha256"] == row["initial_numerical_sha256"] for row in first),
                "Three arms did not actually start with identical model/buffers/flags/empty Adam tensors")
        initial[ancestor] = next(iter(hashes))
        for step in range(1, 4):
            sampling = {}
            for arm in ARMS:
                directory = Path(rows[ancestor, arm, step][2]["directory"]) / "UPDATE"
                role = "BASELINE" if arm == "proper_k8_r2" else "D"
                packet = json.loads(regular(directory, role + "/RESULT.json").read_bytes())
                require(sha(directory / role / "RESULT.json") == rows[ancestor, arm, step][1]["batch_result_sha256"][role],
                        "Committed gradient batch identity differs")
                sampling[arm] = packet["sampling"]
            projection = lambda plan: {"seed": plan["data_seed"], "before": plan["data_rng_before_sha256"],
                "after": plan["data_rng_after_sha256"], "cases": [[r["case_index"], r["source_id"], r["subset"]] for r in plan["groups"]]}
            require(projection(sampling[ARMS[0]]) == projection(sampling[ARMS[1]]) == projection(sampling[ARMS[2]])
                    and sampling["fresh_harmonic"] == sampling["predictable_coefficient"],
                    "Actual D/baseline data draws or intentional fresh/predictable coupling differ")
            generation = lambda plan: {s[k] for g in plan["groups"] for s in g["streams"] for k in ("core_seed", "emission_seed")}
            require(generation(sampling["proper_k8_r2"]).isdisjoint(generation(sampling["fresh_harmonic"])),
                    "Strong baseline reused D generation innovations")
        for arm in ARMS:
            for step in (2, 3):
                previous, current = rows[ancestor, arm, step-1][1], rows[ancestor, arm, step][1]
                require(current["before_checkpoint"] == previous["after_checkpoint"]
                        and current["predecessor"]["scientific_task_sha256"] == rows[ancestor, arm, step-1][2]["task_sha256"]
                        and current["predecessor"]["admission_sha256"] == rows[ancestor, arm, step-1][2]["admission_sha256"]
                        and current["initial_numerical_sha256"] == initial[ancestor],
                        "The complete immediate checkpoint chain changed across cold jobs")
            task, result, entry = rows[ancestor, arm, 3]
            endpoints.append({"ancestor": ancestor, "arm": arm, "completed_updates": 3,
                "task_sha256": entry["task_sha256"], "checkpoint_file_sha256": result["after_checkpoint"]["file_sha256"],
                "checkpoint_payload_sha256": result["after_checkpoint"]["payload_sha256"],
                "initial_numerical_sha256": initial[ancestor]})
    counts = {key: sum(row[0]["counts"][key] for row in rows.values()) for key in STEP_COUNTS}
    require(counts == TRAIN_TOTALS, "Actual full 18-update population differs")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(entry["directory"]).resolve()) for entry in tasks), "Collection would alter original task")
    root.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": PROFILE + ".all-updates-admitted", "status": "complete_original_update_cohort",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": ENVIRONMENT, "tasks": tasks, "counts": counts,
        "initial_numerical_by_ancestor": initial, "endpoints": endpoints,
        "actual_three_arm_initial_tensor_and_Adam_equality_checked": True,
        "actual_D_baseline_complete_data_draw_matching_checked": True,
        "actual_baseline_generation_stream_separation_checked": True,
        "intentional_fresh_predictable_D_stream_coupling_checked": True,
        "all_18_original_updates_complete_and_admitted": True, "all_immediate_cold_checkpoint_chains_verified": True,
        "model_changing_steps_are_not_variance_replicates": True, "TEST_opened": False,
        "new_neural_calls": 0, "new_optimizer_updates": 0, "training_superiority_claimed": False}
    write_json(root / "COHORT_READY.json", receipt)
    return receipt


def collect_readouts(tasks, cohort_path, cohort_pin, protocol, protocol_pin, output):
    require(len(tasks) == 8, "Both initial models and all six final endpoints must be read out")
    cohort = read_pinned(cohort_path, cohort_pin)
    require(cohort["schema"] == PROFILE + ".all-updates-admitted"
            and cohort["all_18_original_updates_complete_and_admitted"] is True and cohort["counts"] == TRAIN_TOTALS
            and cohort["protocol_sha256"] == protocol_pin and cohort["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and cohort["environment_sha256"] == ENVIRONMENT, "Readout collection has a different or partial training cohort")
    rows = {}; endpoints = {(r["ancestor"], r["arm"]): r for r in cohort["endpoints"]}
    for entry in tasks:
        task, result = verify_task(entry["directory"], entry["task_sha256"], protocol, protocol_pin)
        key = (task["ancestor"], task["arm"])
        require(task["mode"] == "readout" and key not in rows, "Repeated or substituted registered readout")
        expected = next(row for row in task_rows(protocol_pin) if row["execution_key"] == task["execution_key"])
        admitted = official_task_admission(entry["admission_path"], entry["admission_sha256"], protocol, protocol_pin, expected)
        require(admitted["scientific_task_sha256"] == entry["task_sha256"]
                and result["completion_gate"]["cohort_ready_sha256"] == cohort_pin
                and result["completion_gate"]["all_18_original_updates_complete_and_admitted"] is True
                and result["model_identity"]["ancestor"] == task["ancestor"]
                and result["model_identity"]["arm"] == task["arm"]
                and result["model_identity"]["initial_numerical_sha256"] == cohort["initial_numerical_by_ancestor"][task["ancestor"]],
                "Readout changed its completed cohort, original task or ancestor")
        model = result["model_identity"]
        if task["arm"] is None:
            require(model["completed_updates"] == 0 and model["current_numerical_sha256"] == model["initial_numerical_sha256"]
                    and model["checkpoint"] is None, "An alleged initial readout used a trained model")
        else:
            require(model["completed_updates"] == 3 and model["checkpoint"]["file_sha256"] == endpoints[key]["checkpoint_file_sha256"]
                    and model["admitted_predecessor"]["scientific_task_sha256"] == endpoints[key]["task_sha256"],
                    "Readout selected an unregistered intermediate/best endpoint")
        rows[key] = {"task": task, "result": result, "input": entry}
    require(set(rows) == {(a, arm) for a in ANCESTORS for arm in (None, *ARMS)}, "Missing fixed initial/final model readout")
    counts = {key: sum(row["task"]["counts"][key] for row in rows.values()) for key in READOUT_COUNTS}
    require(counts == READOUT_TOTALS, "Incomplete fixed four-case K4 readout population")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(entry["directory"]).resolve()) for entry in tasks), "Collection would modify a readout")
    root.mkdir(parents=True, exist_ok=False)
    ordered = [rows[ancestor, arm] for ancestor in ANCESTORS for arm in (None, *ARMS)]
    receipt = {"schema": PROFILE + ".diagnostic-complete", "status": "complete_finite_update_interface_diagnostic",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": ENVIRONMENT, "cohort_ready_sha256": cohort_pin,
        "training_counts": TRAIN_TOTALS, "readout_counts": counts, "readout_inputs": tasks,
        "all_eight_readouts": [{"ancestor": r["task"]["ancestor"], "arm": r["task"]["arm"],
            "mean_proper_score": r["result"]["mean_proper_score_over_four_fixed_cases"],
            "mean_X": r["result"]["mean_X_over_four_fixed_cases"],
            "per_case": [{"case": c["case"], "proper_score": c["proper_score"], "X": c["X"],
                          "target_kernel_mean": c["target_kernel_mean"], "pair_kernel_mean": c["pair_kernel_mean"]}
                         for c in r["result"]["cases"]]} for r in ordered],
        "endpoint_selection_performed": False, "TEST_opened": False,
        "changing_parameter_steps_used_as_gradient_variance_estimate": False,
        "training_superiority_generalization_or_dynamic_control_benefit_claimed": False,
        "new_neural_calls": 0, "new_optimizer_updates": 0}
    write_json(root / "DIAGNOSTIC_COMPLETE.json", receipt)
    return receipt
