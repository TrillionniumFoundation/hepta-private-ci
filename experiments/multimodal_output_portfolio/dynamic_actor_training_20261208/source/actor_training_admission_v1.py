"""Pure-file scientific admission; official provider evidence is a separate gate."""
import json
import math
import os
from pathlib import Path, PurePosixPath
import stat

import actor_training_contract_v1 as c

SOURCE_NAMES = {"actor_training_contract_v1.py", "actor_training_estimator_v1.py",
    "actor_training_checkpoint_v1.py", "actor_training_step_v1.py", "actor_training_readout_v1.py",
    "actor_training_admission_v1.py", "collect_actor_training_v1.py", "run_actor_training_v1.py", *c.DEPENDENCIES}
PARENT_QUALIFICATION = {
    "QUALIFIED.json": "a01f89f1732507fc891bb76c9a0ec36bf38ceb95b3d4684bd05a641dc9444ac1",
    "OFFICIAL_ATTEMPTED_LEDGER.json": "67a21a2ca91da4bc5fd08320ca79b285e1d2320c5554c7eecafd93981d7e9a59",
    "SCIENTIFIC_FILES_QUALIFIED.json": "f54533ed5175a2389afc70693d4a32c57ef9d06821032e24b7f0919eaf8dc7f0",
}
FIXED_INPUTS = {"BASE_SOURCE_MANIFEST.json": c.BASE_SOURCE_SHA,
    "CHECKPOINTS.json": "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0",
    "PUBLIC_SOURCES.json": "216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147",
    "KAGGLE_ENVIRONMENT_PROBE.json": "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"}
RESOURCES = {"provider_job_seconds": 600, "input_and_science_seconds": 480, "retention_reserved_seconds": 120,
    "complete_export_max_bytes": 128*2**20, "complete_export_max_files": 32, "archive_part_max_bytes": 8*2**20,
    "owned_raw_archive_copies_and_all_inputs_max_bytes": 2*2**30, "dispatch_minimum_free_bytes": 8*2**30,
    "maximum_compute_jobs_across_studies": 2, "same_account_collect_artifacts_fetch_serial": True,
    "one_logical_update_or_readout_per_provider_job": True, "automatic_retry_or_replacement": False}


def regular(root, relative):
    path = PurePosixPath(relative)
    c.require(type(relative) is str and not path.is_absolute() and path.as_posix() == relative
              and all(part not in ("", ".", "..") for part in path.parts), "Unsafe relative scientific path")
    current = Path(root)
    for part in path.parts:
        current = current / part
        c.require(not current.is_symlink(), "Scientific input/output contains a link")
    c.require(stat.S_ISREG(current.stat().st_mode), "Scientific member is not a regular file")
    return current


def inventory(root, excluded=()):
    rows = []
    def fail(error):
        raise error
    for directory, folders, files in os.walk(root, followlinks=False, onerror=fail):
        for name in folders + files:
            path = Path(directory) / name
            c.require(not path.is_symlink() and (path.is_dir() or path.is_file()), "Unrecorded link or special file")
        for name in files:
            path = Path(directory) / name; relative = path.relative_to(root).as_posix()
            if relative not in excluded:
                rows.append({"path": relative, "bytes": path.stat().st_size, "sha256": c.sha(path)})
    return sorted(rows, key=lambda row: row["path"])


def read_pinned(path, pin):
    c.require(c.sha(path) == pin, "Original JSON bytes differ from their declared identity")
    return json.loads(Path(path).read_bytes())


def verify_packet(path, packet):
    c.require(Path(path).is_file() and not Path(path).is_symlink()
              and Path(path).stat().st_size == packet["bytes"] and c.sha(path) == packet["file_sha256"],
              "Original complete binary packet differs")


def scientific_spec():
    return {"ancestors": list(c.ANCESTORS), "arms": list(c.ARMS), "horizon": c.HORIZON, "max_roots": c.MAX_ROOTS,
        "estimates_per_step": c.ESTIMATES_PER_STEP, "updates_per_chain": c.STEPS, "optimizer_updates": 16,
        "readout_states": ["initial", *c.ARMS], "readout_tasks": 6, "pairs_per_readout": c.READOUT_PAIRS,
        "train_law": c.data_law("TRAIN"), "validation_law": c.data_law("DIAGNOSTIC_VALIDATION"),
        "train_seeds": c.STUDY_SEEDS, "readout_seeds": c.READOUT_SEEDS, "readout_data_seed": c.READOUT_DATA_SEED,
        "optimizer": c.OPTIMIZER, "initial_parameter_payloads": c.QUALIFIED_INITIAL_PARAMETER_SHA,
        "trainable_parameters": list(c.PARAMETERS), "target": "gradient Phi_8(q) with the fixed complete proper pair score",
        "all_16_original_updates_admitted_before_any_validation": True, "TEST_opened": False,
        "common_owned_seeds_across_arms_and_readout_states_are_intentional": True}


def read_protocol(path, pin):
    protocol = read_pinned(path, pin)
    c.require(protocol["schema"] == c.PROFILE + ".protocol"
              and protocol["status"] == "sealed_before_scientific_execution", "Draft protocols cannot execute")
    c.require(protocol["scientific"] == scientific_spec() and protocol["resources"] == RESOURCES
              and protocol["base_source_sha256"] == c.BASE_SOURCE_SHA
              and protocol["runtime_profile"] == "kaggle-qiqian"
              and protocol["environment_sha256"] == c.ENVIRONMENT_SHA
              and len(protocol["environment"]) == 18 and c.identity(protocol["environment"]) == c.ENVIRONMENT_SHA
              and protocol["parent_qualification"] == PARENT_QUALIFICATION,
              "Scientific population, resource limit, parent qualification or numerical profile changed")
    c.require(len(protocol["source_files"]) == len(SOURCE_NAMES)
              and {row["path"] for row in protocol["source_files"]} == SOURCE_NAMES,
              "Missing or added scientific source")
    for row in protocol["source_files"]:
        if row["path"] in c.DEPENDENCIES:
            c.require(row["sha256"] == c.DEPENDENCIES[row["path"]], "A frozen primitive changed")
    return protocol


def verify_source(path, protocol):
    manifest = read_pinned(path, protocol["source_manifest_sha256"])
    c.require(manifest["schema"] == c.PROFILE + ".source-manifest"
              and manifest["files"] == protocol["source_files"]
              and inventory(Path(path).parent, (Path(path).name,)) == manifest["files"],
              "Full scientific source exact set/size/hash admission failed")


def verify_inputs(root, protocol):
    c.require(inventory(root) == protocol["input_files"], "Complete sealed input member set/bytes changed")
    for name, pin in FIXED_INPUTS.items():
        c.require(c.sha(regular(root, name)) == pin, "Fixed base/ancestor/public-source/environment input changed")
    checkpoints = json.loads(regular(root, "CHECKPOINTS.json").read_bytes())["checkpoints"]
    c.require(protocol["ancestor_inputs"] == [row for row in checkpoints if row["label"] in c.ANCESTORS],
              "New TRAIN ancestors differ from the exact two original public inputs")
    probe = json.loads(regular(root, "KAGGLE_ENVIRONMENT_PROBE.json").read_bytes())
    c.require(probe["environment"] == protocol["environment"], "The actual parent environment probe differs")
    qualification = {}
    for name, pin in PARENT_QUALIFICATION.items():
        qualification[name] = read_pinned(regular(root, "qualification/" + name), pin)
    main = qualification["QUALIFIED.json"]
    c.require(main["overall_execution_qualification"] is True and main["original_scientific_attempts"] == 4
              and main["official_attempted_ledger_sha256"] == PARENT_QUALIFICATION["OFFICIAL_ATTEMPTED_LEDGER.json"]
              and main["scientific_files_sha256"] == PARENT_QUALIFICATION["SCIENTIFIC_FILES_QUALIFIED.json"]
              and main["environment_sha256"] == c.ENVIRONMENT_SHA, "The old primitive qualification has not actually passed")
    for index, ancestor in enumerate(c.ANCESTORS):
        task_path = regular(root, f"qualification/task-{index:02d}/TASK.json")
        old_task = read_pinned(task_path, qualification["SCIENTIFIC_FILES_QUALIFIED.json"]["tasks"][index]["task_sha256"])
        old = read_pinned(regular(root, f"qualification/task-{index:02d}/QUALIFICATION.json"), old_task["qualification_sha256"])
        c.require(old["ancestor"] == ancestor and old["model_before"] == old["model_after"]
                  and old["model_before"]["parameters_sha256"] == c.QUALIFIED_INITIAL_PARAMETER_SHA[ancestor],
                  "Initial new TRAIN model is not bound to the observed qualified initialization")


def verify_pair(root, result_sha256, expected_plan, model_identity, *, with_score):
    root = Path(root); result = read_pinned(root / "RESULT.json", result_sha256)
    role = "TRAIN" if with_score else "DIAGNOSTIC_VALIDATION"
    c.require(result["schema"] == c.PROFILE + ".pair" and result["status"] == "complete_original_pair"
              and result["role"] == role and result["law"] == c.data_law(role) and result["plan"] == expected_plan
              and result["model"] == model_identity and result["counts"] == c.pair_counts(1, with_score=with_score)
              and result["optimizer_updates"] == 0 and result["environment_sha256"] == c.ENVIRONMENT_SHA
              and result["global_torch_rng_before_sha256"] == result["global_torch_rng_after_sha256"], "Complete pair identity differs")
    value = result["canonical_X"]
    c.require(type(value) is float and math.isfinite(value) and .5 <= value <= 1.
              and math.isfinite(result["proper_score"]) and abs(value-(5-result["proper_score"])/6) <= 32*2**-52
              and result["law"]["cases"][result["case_index"]] == [result["source_id"], result["subset"]]
              and len(result["paths"]) == 2 and result["target_passed_to_path_function_or_generation_seed"] is False,
              "Pair data/score/information boundary differs")
    errors = result["per_path_autograd_analytic_max_errors"]
    c.require(len(errors) == (2 if with_score else 0)
              and all(type(error) is float and math.isfinite(error) and 0 <= error <= 128*c.HORIZON*2**-52 for error in errors),
              "Actual per-path score qualification was omitted or exceeded its fixed tolerance")
    verify_packet(root / "ROOT_SCORE.pt", result["score_packet"])
    for index, path in enumerate(result["paths"]):
        directory = root / f"PARTICLE-{index:02d}"
        c.require(json.loads((directory / "PATH.json").read_bytes()) == path
                  and path["stream"] == expected_plan["paths"][index] and len(path["transitions"]) == c.HORIZON
                  and path["actual_core_transitions"] == path["actual_actor_scored_decisions"] == c.HORIZON
                  and path["actual_media_files"] == 4 and path["private_target_used_in_path"] is False,
                  "Incomplete original physical path")
        verify_packet(directory / "GENERATION.pt", path["generation"])
        for step, transition in enumerate(path["transitions"]):
            c.require(transition["step"] == step and transition["action"] in ("shared", "text", "audio", "image", "video"),
                      "Unregistered actual action")
            verify_packet(directory / f"STEP-{step:02d}-TRACE.pt", transition["trace"])
            regular(directory, f"STEP-{step:02d}-START.pt"); regular(directory, f"STEP-{step:02d}-POLICY.pt")
        for name, filename in {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}.items():
            c.require(c.sha(regular(directory, "MEDIA/" + filename)) == path["media"][name], "Canonical media bytes changed")
    return result


def verify_estimate(root, pin, ancestor, step, estimate_index, model_identity):
    root = Path(root); result = read_pinned(root / "RESULT.json", pin)
    plan = c.estimate_plan(ancestor, step, estimate_index)
    c.require(result["schema"] == c.PROFILE + ".estimate" and result["status"] == "complete_original_estimate"
              and result["ancestor"] == ancestor and result["step"] == step and result["estimate_index"] == estimate_index
              and result["model"] == model_identity and 1 <= len(result["roots"]) <= c.MAX_ROOTS,
              "Original stopped-root estimate identity differs")
    records = result["roots"]
    c.require(sorted(path.name for path in root.glob("ROOT-*")) == [f"ROOT-{i:02d}" for i in range(len(records))],
              "Incomplete or added root prefix")
    for index, record in enumerate(records):
        directory = root / f"ROOT-{index:02d}"
        c.require(record["attempt"] == index and type(record["accepted"]) is bool
                  and (not record["accepted"] or index == len(records)-1)
                  and json.loads((directory / "ROOT.json").read_bytes()) == record
                  and json.loads((directory / "STARTED.json").read_bytes()) == plan[index], "Root order/claim/stop changed")
        pair = verify_pair(directory / "PAIR", record["pair_result_sha256"], plan[index]["pair"], model_identity, with_score=True)
        c.require(record["canonical_X"] == pair["canonical_X"] and record["counts"] == pair["counts"], "Root payoff/cost binding differs")
        verify_packet(directory / "ACCEPTANCE_COIN.pt", record["coin_packet"])
    accepted = records[-1]["accepted"]
    c.require((accepted or len(records) == c.MAX_ROOTS) and result["completed_root_queries"] == len(records)
              and result["accepted_attempt"] == (len(records)-1 if accepted else None)
              and result["registered_no_success_cap"] is (not accepted)
              and result["counts"] == {**c.pair_counts(len(records), with_score=True), "acceptance_coin_calls": len(records)}
              and result["optimizer_updates"] == 0, "Failed prefix was relabeled as a complete cap or rejected cost was lost")
    verify_packet(root / "ALL_SAME_ROOT_GRADIENTS.pt", result["gradient_packet"])
    return result


def verify_checkpoint(path, reference, binding, completed):
    reference_path = Path(str(path) + ".json")
    c.require(json.loads(reference_path.read_bytes()) == reference and reference["schema"] == c.PROFILE + ".checkpoint-receipt"
              and reference["binding"] == binding and reference["completed_updates"] == completed
              and reference["SGD_momentum_state_is_empty_not_missing"] is True
              and reference["all_accumulated_gradients_None"] is True, "Complete checkpoint sidecar differs")
    verify_packet(path, reference)


def verify_step(root, pin, task):
    root = Path(root); step = read_pinned(root / "STEP.json", pin)
    binding = c.binding(task["ancestor"], task["arm"], protocol_sha256=task["protocol_sha256"],
                        source_manifest_sha256=task["source_manifest_sha256"])
    c.require(step["schema"] == c.PROFILE + ".step" and step["status"] == "complete_original_update"
              and step["binding"] == binding and step["execution_key"] == task["execution_key"] and step["step"] == task["step"]
              and step["completed_estimates"] == c.ESTIMATES_PER_STEP and len(step["estimator_result_sha256"]) == c.ESTIMATES_PER_STEP,
              "Original SGD update identity differs")
    before, after = step["before_checkpoint"], step["after_checkpoint"]
    c.require(before["binding"] == after["binding"] == binding and before["completed_updates"] == task["step"]-1
              and after["completed_updates"] == task["step"] and before["model_identity"] == step["model_before"]
              and after["model_identity"] == step["model_after"]
              and before["initial_numerical_sha256"] == after["initial_numerical_sha256"] == step["initial_numerical_sha256"]
              and before["frozen_parameters_and_buffers_sha256"] == after["frozen_parameters_and_buffers_sha256"]
                    == step["frozen_parameters_and_buffers_sha256"], "Update broke model/initial/frozen-state checkpoint chronology")
    c.require(json.loads((root / "BEFORE_CHECKPOINT.json").read_bytes()) == before
              and after["parent"]["checkpoint_file_sha256"] == before["file_sha256"]
              and after["parent"]["checkpoint_payload_sha256"] == before["payload_sha256"], "Checkpoint predecessor identity changed")
    attempt = json.loads((root / "OPTIMIZER_ATTEMPT.json").read_bytes())
    optimizer = json.loads((root / "BEFORE_OPTIMIZER.json").read_bytes())
    c.require(attempt["step"] == task["step"] and attempt["execution_key"] == task["execution_key"]
              and attempt["before_checkpoint_payload_sha256"] == before["payload_sha256"]
              and attempt["optimizer_step_attempted"] is True and optimizer["optimizer"] == c.OPTIMIZER
              and optimizer["raw_gradient_packet"] == step["raw_gradient_packet"]
              and optimizer["used_parameters"] == list(c.PARAMETERS)
              and optimizer["raw_ascent_vector_not_clipped_or_normalized"] is True
              and optimizer["mean_gradient_summaries"][task["arm"]] == step["raw_gradient_summary"],
              "The exact unnormalized SGD input/attempt was not retained")
    c.validate_gradient_summary(step["raw_gradient_summary"])
    verify_checkpoint(root / "COMPLETE_CHECKPOINT.pt", after, binding, task["step"])
    if task["step"] == 1:
        verify_checkpoint(root / "INITIAL_CHECKPOINT.pt", before, binding, 0)
        c.require(before["model_identity"]["parameters_sha256"] == c.QUALIFIED_INITIAL_PARAMETER_SHA[task["ancestor"]],
                  "Initial parameters differ from actual old qualification")
    estimates = [verify_estimate(root / f"ESTIMATE-{i:02d}", value, task["ancestor"], task["step"], i, step["model_before"])
                 for i, value in enumerate(step["estimator_result_sha256"])]
    counts = {name: sum(row["counts"][name] for row in estimates) for name in estimates[0]["counts"]}
    c.require(step["counts"] == {**counts, "optimizer_updates": 1} and step["validation_opened"] is False
              and step["TEST_opened"] is False and step["global_torch_rng_before_sha256"] == step["global_torch_rng_after_sha256"],
              "Update omitted work, opened validation prematurely or polluted RNG")
    verify_packet(root / "RAW_ASCENT_GRADIENTS.pt", step["raw_gradient_packet"])
    return step


def verify_readout(root, pin, task):
    root = Path(root); result = read_pinned(root / "READOUT.json", pin)
    c.require(result["schema"] == c.PROFILE + ".readout" and result["status"] == "complete_original_readout"
              and result["ancestor"] == task["ancestor"] and result["state"] == task["state"]
              and result["execution_key"] == task["execution_key"] and result["law"] == c.data_law("DIAGNOSTIC_VALIDATION")
              and len(result["complete_pair_result_sha256"]) == c.READOUT_PAIRS
              and result["model_before"] == result["model_after"], "Wrong original diagnostic readout")
    pairs = [verify_pair(root / f"PAIR-{i:02d}", value, c.pair_plan("DIAGNOSTIC_VALIDATION", task["ancestor"], 0, i),
                         result["model_before"], with_score=False) for i, value in enumerate(result["complete_pair_result_sha256"])]
    values, scores = [row["canonical_X"] for row in pairs], [row["proper_score"] for row in pairs]
    c.require(result["raw_X"] == values and result["raw_proper_scores"] == scores
              and result["q_sample_mean"] == math.fsum(values)/c.READOUT_PAIRS
              and result["proper_score_sample_mean"] == math.fsum(scores)/c.READOUT_PAIRS
              and result["counts"] == {**c.pair_counts(c.READOUT_PAIRS, with_score=False), "acceptance_coin_calls": 0, "optimizer_updates": 0}
              and result["TEST_opened"] is False and result["global_torch_rng_before_sha256"] == result["global_torch_rng_after_sha256"],
              "Readout filtered pairs, changed its mean/cost, or performed updates")
    return result


def verify_task(root, task_sha256, protocol, protocol_sha256):
    root = Path(root); task = read_pinned(root / "TASK.json", task_sha256)
    c.require(task["schema"] == c.PROFILE + ".task" and task["status"] == "scientific_files_complete_pending_official_ledger"
              and task["protocol_sha256"] == protocol_sha256 and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
              and task["environment"] == protocol["environment"] and task["environment_sha256"] == c.ENVIRONMENT_SHA,
              "Scientific task/protocol/source/runtime differs")
    planned = next(row for row in c.task_rows(protocol_sha256) if row["execution_key"] == task["execution_key"])
    c.require(all(task[key] == value for key, value in planned.items()), "Changed original logical task")
    files = read_pinned(root / "ALL_FILES.json", task["all_files_sha256"])
    c.require(files["schema"] == c.PROFILE + ".all-files"
              and files["files"] == inventory(root, ("TASK.json", "ALL_FILES.json"))
              and not any(Path(row["path"]).name.startswith("FAILED") for row in files["files"]),
              "Scientific output is incomplete, mutated, or contains a failed prefix")
    if task["mode"] == "update":
        result = verify_step(root / "UPDATE", task["scientific_result_sha256"], task)
    else:
        result = verify_readout(root / "READOUT", task["scientific_result_sha256"], task)
        gate = read_pinned(root / "COHORT_READY.json", result["cohort_gate_sha256"])
        c.validate_cohort_gate(gate, protocol_sha256, protocol["source_manifest_sha256"])
        original = next(row for row in gate["readout_inputs"] if row["ancestor"] == task["ancestor"] and row["state"] == task["state"])
        c.require(all(original[key] == result["checkpoint_receipt"][key] for key in
                      ("file_sha256", "payload_sha256", "numerical_state_sha256", "initial_numerical_sha256"))
                  and result["model_before"] == result["checkpoint_receipt"]["model_identity"],
                  "Readout selected a different initial or endpoint checkpoint")
    c.require(task["counts"] == result["counts"] and task["TEST_opened"] is False
              and task["overall_execution_qualification"] is False, "Scientific files were mislabeled as official execution admission")
    return task, result
