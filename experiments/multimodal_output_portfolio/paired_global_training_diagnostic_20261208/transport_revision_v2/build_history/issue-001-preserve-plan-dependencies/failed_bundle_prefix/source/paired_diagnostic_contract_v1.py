"""Predeclared, small proper-pair optimization diagnostic; stdlib contract.

This candidate is not an execution authorization. A sealed protocol must bind
both the complete five-part scientific qualification and its original-provider
attempt ledger. One logical task performs exactly one optimizer update.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath


PROFILE = "hepta.proper-pair.three-arm-finite-update-diagnostic.v2"
ARMS = ("fresh_harmonic", "proper_k8_r2", "predictable_coefficient")
ANCESTORS = ("hepta-17-32", "ordinary-17-32")
STUDY_SEEDS = {"hepta-17-32": 2026120807, "ordinary-17-32": 2026120808}
SCHEDULE = ["shared"] * 3
TRAIN_CASES = [[source, subset] for source in range(8) for subset in range(1, 16)]
VALIDATION_CASES = [[0, 1], [1, 2], [2, 8], [3, 15]]
UPDATES_PER_RUN = 3
QUALIFICATION_SOURCE = "37b14af291de8816823fe27fb06e12cd99a66f5b5b13356ab40cdc5ffbabc8c2"
QUALIFICATION_PROTOCOL = "1fa9d06455587561b56438c8e780792360e8a449c26ed6c38f7d0117227cc309"
QUALIFICATION_ARCHIVE = "f1d0025a8e3d4c14b24de925b9089efa2779bc6c11041b09a3d59e2935afd44b"
BASE_SOURCE = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
ENVIRONMENT = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
MOUNT_ARTIFACT_SCOPE = "original_kaggle_working_artifacts_excluding_provider_logs_and_router_metadata"
MOUNT_VERSION_EVIDENCE = "explicit_kernel_source_intent_and_byte_identity_to_original_v1"
PROVIDER_AUXILIARY_POLICY = {
    "allowed_names": ["__output__.json", "__results__.html", "__script__.ipynb", "__script__.py", "custom.css"],
    "maximum_total_bytes": 2 * 2**20,
    "all_observed_bytes_retained_and_charged": True,
    "used_as_checkpoint_or_submitted_source_identity": False,
    "unknown_files_block_admission": True,
}
UNCHANGED_NUMERICAL_MODULES = {
    "paired_diagnostic_checkpoint_v1.py": "53cc70b98f817999c2777ee2cda7a6d3b4af21b2e6175eea91e06240b8e7135c",
    "paired_diagnostic_step_v1.py": "d37f8c1961b1a12e8dd089e384e721c0502711202ce70edf21704b6488bd2578",
    "paired_diagnostic_readout_v1.py": "c6302c5a5648589d88761abf37fdb41dfccde721c5260d330e3e470353584062",
    "run_paired_diagnostic_v1.py": "4363514e91d746b335c3cdb11ccf930ba1a6a9577f0d0371013b690f8215b6bd",
}
LOCKED_QUALIFICATION_MODULES = {
    "paired_global_objective_v1.py": "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9",
    "paired_global_multiplier_v1.py": "e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700",
    "qualify_paired_global_v1.py": "ffb2b8b88b73e80f6e847d5cd538c9d9b8254fc17d94dab7a52af70f3c6b4c36",
    "run_paired_global_qualification_v1.py": "9c139116e436b58d0a15ac14beb89c646ab2968444b0f4b73b59d4492ebea590",
}
STEP_COUNTS = {"generator_particles": 32, "gradient_graphs": 8, "core_transitions": 96,
               "media_files": 128, "optimizer_updates": 1}
TRAIN_TOTALS = {name: 18 * n for name, n in STEP_COUNTS.items()}
READOUT_COUNTS = {"generator_particles": 16, "gradient_graphs": 0, "core_transitions": 48,
                  "media_files": 64, "optimizer_updates": 0}
READOUT_TOTALS = {name: 8 * n for name, n in READOUT_COUNTS.items()}
OPTIMIZER = {"name": "Adam", "lr": .001, "betas": [.9, .999], "eps": 1e-8,
             "weight_decay": 0., "global_L2_clip": 5., "unused_gradients": "None"}
RESOURCES = {"provider_job_seconds": 600, "science_seconds": 480, "retention_reserve_seconds": 120,
             "complete_export_max_bytes": 128 * 2**20, "complete_export_max_files": 32,
             "archive_part_max_bytes": 8 * 2**20, "local_raw_archives_copies_max_bytes": 2 * 2**30,
             "dispatch_free_disk_min_bytes": 8 * 2**30, "optimizer_updates_per_training_logical_task": 1}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def fsync_directory(path):
    descriptor = os.open(Path(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)
    return sha(path)


def regular(root, name):
    relative, root = PurePosixPath(name), Path(root).resolve()
    require(type(name) is str and name and "\\" not in name and not relative.is_absolute()
            and ".." not in relative.parts and str(relative) == name and name != ".", "Unsafe relative input path")
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
            and not any(p.is_symlink() for p in path.parents if p.is_relative_to(root)), "Missing or escaping original input")
    return path


def read_pinned(path, pin):
    require(type(pin) is str and len(pin) == 64 and sha(path) == pin, "Pinned input bytes changed")
    return json.loads(Path(path).read_bytes())


def population():
    return {"ancestors": list(ANCESTORS), "arms": list(ARMS), "runs": 6, "updates_per_run": 3,
        "logical_update_tasks": 18, "logical_readout_tasks": 8, "study_seeds": STUDY_SEEDS,
        "train_cases": TRAIN_CASES, "validation_cases": VALIDATION_CASES, "schedule": SCHEDULE,
        "per_update": STEP_COUNTS, "all_updates": TRAIN_TOTALS,
        "per_readout": READOUT_COUNTS, "all_readouts": READOUT_TOTALS}


def task_rows(protocol_sha256):
    rows = []
    for ancestor in ANCESTORS:
        for arm in ARMS:
            for step in range(1, 4):
                rows.append({"mode": "step", "ancestor": ancestor, "arm": arm, "step": step})
        rows.append({"mode": "readout", "ancestor": ancestor, "arm": None, "step": 0})
        for arm in ARMS:
            rows.append({"mode": "readout", "ancestor": ancestor, "arm": arm, "step": 3})
    for index, row in enumerate(rows):
        row["logical_task_id"] = identity({"protocol_sha256": protocol_sha256, **row})
        row["execution_key"] = f"ndu-proper-diag-88bf-{protocol_sha256[:12]}-{index:02d}"
    return rows


def read_protocol(path, pin):
    value = read_pinned(path, pin)
    require(value["schema"] == PROFILE and value["status"] == "sealed_before_scientific_execution",
            "The diagnostic draft cannot execute or collect science")
    require(value["population"] == population() and value["optimizer"] == OPTIMIZER
            and value["resources"] == RESOURCES and value["runtime"]["environment_sha256"] == ENVIRONMENT
            and identity(value["runtime"]["environment"]) == ENVIRONMENT
            and len(value["runtime"]["environment"]) == 18, "Declared population, optimizer or exact runtime changed")
    require(value["parents"] == {"qualification_source_sha256": QUALIFICATION_SOURCE,
        "qualification_protocol_sha256": QUALIFICATION_PROTOCOL, "qualification_archive_sha256": QUALIFICATION_ARCHIVE,
        "base_source_sha256": BASE_SOURCE, "base_archive_sha256": BASE_ARCHIVE,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST}, "The immutable mathematical/model ancestry changed")
    require(value["qualification_admission"] is not None
            and value["qualification_admission"]["scientific_five_part_sha256"]
            and value["qualification_admission"]["official_all_attempts_sha256"],
            "Complete scientific and official-provider qualification gates are both required")
    require(value["cold_transport_admission"] is None
            and value["cold_transport_mode"] == "within_each_original_task_before_any_neural_or_optimizer_call"
            and set(value["initial_transport_anchors"]) == set(ANCESTORS)
            and value["private_checkpoint_transport"] == "same_account_original_owner_slug_explicit_version_no_bare_latest"
            and value["transport"]["mounted_artifact_scope"] == MOUNT_ARTIFACT_SCOPE
            and value["transport"]["mount_version_evidence"] == MOUNT_VERSION_EVIDENCE
            and value["transport"]["provider_auxiliary_policy"] == PROVIDER_AUXILIARY_POLICY
            and value["transport"]["provider_reported_mounted_version_claimed"] is False
            and value["transport"]["unknown_files_in_selected_source_mount_block_admission"] is True,
            "Cold transport is an actual phase of the original task, not a separate probe or assumed prior success")
    revision = value["transport_revision"]
    require(revision["previous_protocol_sha256"] == "858cd3ef9a903cb9be227c6352f245ffe238066ded0350ac5355309805b68443"
            and revision["previous_study_complete"] is False
            and revision["previous_attempts_preserved"] is True
            and revision["previous_scientific_processes_started"] == 0
            and revision["previous_submitted_task_indices"] == [0, 13]
            and revision["four_numerical_module_bytes_unchanged"] is True
            and revision["original_objective_data_seeds_optimizer_and_population_unchanged"] is True
            and revision["old_results_or_checkpoints_admitted_as_new_tasks"] is False,
            "Transport correction cannot erase or relabel the prior failed cohort")
    original = read_pinned(regular(Path(path).parent, "inputs/transport_revision/ORIGINAL_STUDY_PROTOCOL.json"),
                           revision["previous_protocol_sha256"])
    changed_fields = {"schema", "source_files", "source_manifest_sha256", "transport"}
    require(set(value) == set(original) | {"transport_revision"}
            and all(value[key] == old for key, old in original.items() if key not in changed_fields)
            and value["transport"] == {**original["transport"], "provider_auxiliary_policy": PROVIDER_AUXILIARY_POLICY}
            and all(value["source_files"][name] == pin for name, pin in UNCHANGED_NUMERICAL_MODULES.items()),
            "The transport-only revision changed numerical science or its original population")
    require(set(revision["original_failure_summary_sha256"]) == {"task-00", "task-13"},
            "Both prior submitted tasks need their complete original failure evidence")
    for label, summary_pin in revision["original_failure_summary_sha256"].items():
        previous_root = Path(path).parent / "inputs/transport_revision" / label
        summary = read_pinned(regular(previous_root, "ORIGINAL_FAILURE_COMPLETE_SUMMARY.json"), summary_pin)
        require(summary["execution_key"] == "ndu-proper-diag-88bf-858cd3ef9a90-" + label[-2:]
                and summary["full_retention_verified"] is True
                and summary["sealed_science_attempt_started"] is False
                and summary["old_protocol_population_completed"] is False,
                "A failed or unresolved prior scientific attempt cannot be silently restarted")
        for item in summary["small_original_files"]:
            member = regular(previous_root / "retained_original_small", item["path"])
            require(sha(member) == item["sha256"] and member.stat().st_size == item["bytes"],
                    "Original failure evidence changed or is missing")
        envelope = json.loads(regular(previous_root, "retained_original_small/raw/ENVELOPE.json").read_bytes())
        require(envelope["execution_key"] == summary["execution_key"]
                and envelope["scientific_process_started"] is False
                and envelope["scientific_returncode"] is None, "Prior science had actually started")
    require(value["predecessor_rule"] == "one_complete_admitted_immediate_predecessor_no_retry_no_failed_prefix"
            and value["readout_gate"] == "all_18_original_updates_complete_and_admitted_before_any_readout"
            and value["TEST_opened"] is False and value["automatic_retries"] is False
            and value["training_superiority_or_generalization_claimed"] is False,
            "Changed continuation, TEST, retry or scientific-claim boundary")
    return value


def run_binding(protocol, protocol_sha256, ancestor, arm):
    require(ancestor in ANCESTORS and arm in ARMS, "Unknown diagnostic run")
    return {"profile": PROFILE, "protocol_sha256": protocol_sha256,
        "source_manifest_sha256": protocol["source_manifest_sha256"], "environment_sha256": ENVIRONMENT,
        "qualification_admission": protocol["qualification_admission"], "ancestor": ancestor, "arm": arm,
        "study_seed": STUDY_SEEDS[ancestor], "schedule": SCHEDULE, "train_cases": TRAIN_CASES,
        "data_namespace": "hepta-proper-pair-global-20261208-candidate-v1/diagnostic_train",
        "frozen_objective_sha256": LOCKED_QUALIFICATION_MODULES["paired_global_objective_v1.py"],
        "frozen_multiplier_sha256": LOCKED_QUALIFICATION_MODULES["paired_global_multiplier_v1.py"]}
