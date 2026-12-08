"""Build four immutable original requests locally; never submit or run science."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import dynamic_actor_retention_common_v1 as common


ROOT = Path("/workspace/scratch/88bf4ebef313")
STUDY = ROOT / "dynamic_actor_qualification_candidate/dynamic_actor_qualification_v1_bundle"
DESTINATION = ROOT / "cloud_evidence/dynamic_actor_operations_v1"
CONTROLLER_ROOT = "/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-actor-qualification-88bf-90822b27cab9"
URL = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
       "16ea9188de32a8635ebddc55a20b84e549ca9b16/experiments/multimodal_output_portfolio/"
       "dynamic_actor_qualification_20261208/dynamic_actor_qualification_v1.tar.gz")


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")


def request(args, key):
    return {"host": "rog", "executable": "/home/qian-qi/.local/bin/hepta-compute", "args": args,
        "idempotency_key": key, "timeout_seconds": 600, "nice": 10,
        "cpu_quota_percent": 100, "memory_max_bytes": 2 * 2**30}


def main():
    template_path = ROOT / "cloud_evidence/dynamic_actor_kaggle_envelope_v1.py.in"
    common.require(common.sha(template_path) == common.TEMPLATE, "Prepared producer template differs")
    contract = common.load_module(STUDY / "source/dynamic_actor_qualification_contract_v1.py", common.CONTRACT,
                                  "actor_operations_contract")
    protocol = contract.read_protocol(STUDY / "DYNAMIC_ACTOR_PROTOCOL_V1.json", common.PROTOCOL)
    contract.verify_source(STUDY / "source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json", protocol)
    contract.verify_inputs(STUDY / "inputs", protocol)
    plan = contract.read_pinned(STUDY / "EXECUTION_PLAN.json", common.PLAN)
    DESTINATION.mkdir(parents=True, exist_ok=False)
    template = template_path.read_text(); rows = []
    for index, row in enumerate(plan["tasks"]):
        label = f"task-{index:02d}"
        part = DESTINATION / label; part.mkdir()
        config = {"status": "sealed_before_scientific_execution", "provider": "kaggle", "account": "qiqian",
            "profile": "kaggle-qiqian", "mode": "ancestor", "ancestor": row["ancestor"],
            "logical_label": label, "logical_task_id": row["logical_task_id"], "execution_key": row["execution_key"],
            "protocol_path": "DYNAMIC_ACTOR_PROTOCOL_V1.json", "protocol_sha256": common.PROTOCOL,
            "source_manifest_path": "source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json", "source_manifest_sha256": common.SOURCE,
            "runner_path": "source/run_dynamic_actor_qualification_v1.py", "runner_sha256": common.RUNNER,
            "contract_sha256": common.CONTRACT, "operational_template_sha256": common.TEMPLATE,
            "archive_part_count": len(common.PART_NAMES),
            "execution_plan_path": "EXECUTION_PLAN.json", "execution_plan_sha256": common.PLAN,
            "study_archive_url": URL, "study_archive_sha256": common.STUDY,
            "study_archive_bytes": 50995, "study_archive_members": 20, "study_archive_root": "dynamic-actor-qualification-v1",
            "base_archive_url": protocol["base"]["archive_url"], "ancestor_manifest_path": "inputs/CHECKPOINTS.json",
            "runtime_probe_path": "inputs/KAGGLE_ENVIRONMENT_PROBE.json", "public_sources_path": "inputs/PUBLIC_SOURCES.json",
            "public_sources_sha256": "216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147",
            "minimum_free_disk_bytes": 8 * 2**30, "task_storage_budget_bytes": 2 * 2**30}
        source = template.replace("__FINAL_SEALED_CONFIG__", repr(config))
        ast.parse(source)
        with (part / "source.py").open("x") as stream:
            stream.write(source)
        common.require(common.source_configuration(part / "source.py") == config, "Instantiated source differs from its literal CONFIG")
        write(part / "CONFIG.json", config)
        source_remote = CONTROLLER_ROOT + "/" + label + ".py"
        argv = ["plan", "--provider", "kaggle", "--account", "qiqian", "--accelerator", "cpu",
                "--timeout", "600", "--internet", "--request-id", row["execution_key"], "--source", source_remote]
        for name in ["PROVIDER_INTENT.json", "ARCHIVE_MANIFEST.json", "PAIRED_RESULT.json", *common.PART_NAMES]:
            argv += ["--artifact", name]
        write(part / "ORIGINAL_PLAN_REQUEST.json", request(argv, row["execution_key"] + "-plan"))
        write(part / "ORIGINAL_EXECUTE_REQUEST.json", request(["execute", "--request-id", row["execution_key"]],
                                                             row["execution_key"] + "-execute"))
        write(part / "FIRST_READONLY_COLLECT_REQUEST.json", request(["collect", "--request-id", row["execution_key"]],
                                                                   row["execution_key"] + "-collect-000"))
        rows.append({**row, "relative_directory": label, "source_sha256": common.sha(part / "source.py"),
            "source_bytes": (part / "source.py").stat().st_size, "controller_source_path": source_remote,
            "original_requests": {name: common.sha(part / name) for name in
                ("ORIGINAL_PLAN_REQUEST.json", "ORIGINAL_EXECUTE_REQUEST.json", "FIRST_READONLY_COLLECT_REQUEST.json")}})
    assert "torch" not in sys.modules
    operations = {"schema": common.PROFILE + ".operations", "status": "prepared_not_dispatched_root_GO_required",
        "protocol_sha256": common.PROTOCOL, "source_manifest_sha256": common.SOURCE, "execution_plan_sha256": common.PLAN,
        "template_sha256": common.TEMPLATE, "study_archive_sha256": common.STUDY, "study_archive_url": URL,
        "controller_root": CONTROLLER_ROOT, "tasks": rows, "maximum_compute_jobs_across_studies": 2,
        "submit_operations_serial": True, "all_same_account_collect_artifacts_fetch_operations_serial": True,
        "provider_task_seconds": 600, "scientific_child_seconds": 480, "retention_reserve_seconds": 120,
        "input_preparation_absolute_deadline_seconds": 480, "input_phase_owned_SIGALRM": True,
        "complete_archive_part_count": len(common.PART_NAMES), "archive_part_max_bytes": 8 * 2**20,
        "complete_export_max_bytes": common.EXPORT_BYTES, "complete_export_max_files": common.EXPORT_FILES,
        "task_storage_max_bytes": common.STORAGE_BYTES, "private_kernel_source_or_dataset_mount_used": False,
        "unknown_failed_task_replacement_allowed": False, "scientific_calls": 0, "provider_calls": 0,
        "ops_sources": {name: common.sha(ROOT / "cloud_evidence" / name) for name in
            ("dynamic_actor_kaggle_envelope_v1.py.in", "dynamic_actor_retention_common_v1.py",
             "retain_dynamic_actor_kaggle_v1.py", "collect_dynamic_actor_original_profile_v1.py",
             "dynamic_actor_transport_primitives_v1.py")},
        "fixed_generic_dependencies": {"dynamic_actor_transport_primitives_v1.py": common.TRANSPORT,
                                       "collect_paired_global_original_profile_v1.py": common.LEDGER}}
    write(DESTINATION / "OPERATIONS.json", operations)
    print(json.dumps({"directory": str(DESTINATION), "operations_sha256": common.sha(DESTINATION / "OPERATIONS.json"),
        "original_tasks": len(rows), "source_bytes": [row["source_bytes"] for row in rows],
        "Torch_imports": 0, "provider_calls": 0, "scientific_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
