"""File-only regression for the observed provider mount, with explicit failures."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / "source"))
import paired_diagnostic_contract_v1 as c
import paired_diagnostic_admission_v1 as a

spec = importlib.util.spec_from_file_location("revised_cold", HERE / "operations/paired_diagnostic_cold_input_v2.py")
cold = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cold)


def main():
    output = HERE / "mount_revision_file_checks"
    output.mkdir(exist_ok=False)
    original = WORKSPACE / "cloud_evidence/paired_diagnostic_operations_draft_v1/task-00"
    selected_path = original / "retained_original_small/raw/SELECTED_MOUNT_INVENTORY.json"
    assert c.sha(selected_path) == "8dd852fc76880a49cc1f736d9a53305e7b495431f991bbb6b6f1f979b47595cb"
    selected = json.loads(selected_path.read_bytes())["all_selected_regular_files"]
    parent = json.loads((original / "CONFIG.json").read_bytes())["expected_parent"]
    wanted = parent["registered_working_artifacts"]
    api = {"require": c.require, "sha": c.sha, "fsync_directory": c.fsync_directory}
    registered, auxiliary = cold.selected_artifacts(selected, wanted, api)
    assert registered == wanted and len(registered) == 30 and len(auxiliary) == 5
    assert sum(row["bytes"] for row in auxiliary) == 411475
    assert a.auxiliary_index(auxiliary) == auxiliary
    assert cold.PROVIDER_AUXILIARY_POLICY == c.PROVIDER_AUXILIARY_POLICY
    c.write_json(output / "ORIGINAL_SELECTION_INPUT.json", {"selected": selected, "registered": wanted})
    checks = [{"name": "actual_original_30_plus_5_byte_identity", "passed": True}]
    for row in auxiliary:
        source = original / "retained_original_auxiliary" / row["path"]
        destination = output / "copied_original_auxiliary" / row["path"]
        assert source.stat().st_size == row["bytes"] and c.sha(source) == row["sha256"]
        cold.copy_original(source, destination, api)
        assert destination.read_bytes() == source.read_bytes()
    checks.append({"name": "all_five_real_auxiliary_originals_copied_exactly", "passed": True})
    variants = {}
    rows = copy.deepcopy(selected); next(r for r in rows if r["path"] == "PAIRED.part00")["sha256"] = "0" * 64
    variants["changed_registered_artifact"] = rows
    variants["missing_registered_artifact"] = [r for r in selected if r["path"] != "PAIRED.part00"]
    variants["unknown_auxiliary_file"] = sorted(selected + [{"path": "unexpected.txt", "bytes": 1,
        "sha256": "1" * 64}], key=lambda row: row["path"])
    variants["repeated_auxiliary_file"] = sorted(selected + [auxiliary[0]], key=lambda row: row["path"])
    rows = copy.deepcopy(selected); next(r for r in rows if r["path"] == "__results__.html")["bytes"] = 2**21 + 1
    variants["oversized_auxiliary_population"] = rows
    for name, rows in variants.items():
        try:
            cold.selected_artifacts(rows, wanted, api)
        except ValueError as error:
            checks.append({"name": name, "rejected": True, "message": str(error)})
        else:
            raise AssertionError(name)

    # This constructed receipt exercises only admission fields, not cold.prepare,
    # parent reconstruction or a provider/native/scientific qualification.
    protocol_pin, source_pin = "3" * 64, "4" * 64
    protocol = {"source_manifest_sha256": source_pin,
        "transport": {"provider_auxiliary_policy": c.PROVIDER_AUXILIARY_POLICY}}
    task = {"execution_key": "synthetic-file-only-v2", "logical_task_id": "5" * 64}
    mount_bytes = sum(row["bytes"] for row in selected)
    value = {"schema": c.PROFILE + ".cold-input-admission", "status": "complete_original_version_inputs_verified",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": source_pin, **task, "expected_parent": parent,
        "provider": "kaggle", "account": "qiqian", "source_account_matches_consumer": True,
        "kernel_source": parent["original_notebook_ref"] + "/1", "version_evidence": c.MOUNT_VERSION_EVIDENCE,
        "provider_reported_mount_version": None, "artifact_scope": c.MOUNT_ARTIFACT_SCOPE,
        "registered_working_artifacts_sha256": c.identity(wanted), "mounted_working_artifacts": wanted,
        "mounted_artifact_inventory_is_complete": True, "all_registered_working_artifacts_hashes_verified": True,
        "unexpected_mount_files": [], "mount_symlinks_or_special_files": [],
        "actual_mounted_artifact_bytes": sum(row["bytes"] for row in wanted),
        "provider_logs_and_router_metadata_required_in_mount": False,
        "provider_auxiliary_files": auxiliary, "provider_auxiliary_policy": c.PROVIDER_AUXILIARY_POLICY,
        "all_selected_regular_files": selected, "retained_provider_auxiliary_files": [
            {**row, "path": "ORIGINAL_INPUT_REFERENCE/PROVIDER_AUXILIARY/" + row["path"]} for row in auxiliary],
        "all_provider_auxiliary_files_retained_exact": True, "actual_provider_auxiliary_bytes": 411475,
        "actual_all_input_mount_bytes": mount_bytes, "all_26_original_archive_parts_verified": True,
        "complete_original_archive_tree_verified": True, "complete_archive_sha256": parent["complete_archive_sha256"],
        "complete_tree_sha256": parent["complete_tree_sha256"], "checkpoint_file_sha256": parent["checkpoint_file_sha256"],
        "checkpoint_bytes": parent["checkpoint_bytes"], "all_input_and_temporary_copy_storage_charged": True,
        "actual_input_storage_bytes": mount_bytes + 411475, "actual_total_owned_storage_bytes": mount_bytes + 411475,
        "neural_calls": 0, "model_constructions": 0, "optimizer_updates": 0, "Torch_imports": 0}
    packets = {"valid_synthetic_admission": value}
    for name in ("missing_auxiliary_copy", "undercharged_mount", "unretained_auxiliary"):
        row = copy.deepcopy(value)
        if name == "missing_auxiliary_copy": row["retained_provider_auxiliary_files"].pop()
        if name == "undercharged_mount": row["actual_all_input_mount_bytes"] -= 411475
        if name == "unretained_auxiliary": row["all_provider_auxiliary_files_retained_exact"] = False
        packets[name] = row
    for name, row in packets.items():
        path = output / (name + ".json")
        pin = c.write_json(path, row)
        try:
            a.admit_cold_transport(path, pin, protocol, protocol_pin, task, parent)
        except ValueError as error:
            assert name != "valid_synthetic_admission"
            checks.append({"name": name, "rejected": True, "message": str(error)})
        else:
            assert name == "valid_synthetic_admission"
            checks.append({"name": name, "passed": True})
    assert "torch" not in sys.modules
    c.write_json(output / "RESULT.json", {"schema": "hepta.mount-revision.file-only-checks.v2", "status": "passed",
        "checks": checks, "original_selected_inventory_sha256": c.sha(selected_path),
        "source_sha256": {p.name: c.sha(p) for p in [Path(__file__), Path(c.__file__), Path(a.__file__),
            HERE / "operations/paired_diagnostic_cold_input_v2.py"]},
        "full_cold_prepare_or_native_qualification_executed": False, "synthetic_receipts_not_scientific_results": True,
        "copied_actual_provider_auxiliary_bytes": 411475, "Torch_imports": 0, "random_draws": 0,
        "neural_calls": 0, "optimizer_updates": 0, "provider_calls": 0})
    print(json.dumps({"checks": len(checks), "status": "passed", "output": str(output / "RESULT.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
