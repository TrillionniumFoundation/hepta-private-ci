"""Verify a private original-version input inside its one registered task.

Only stdlib is used. Version evidence is a fixed source intent plus equality
of every original working artifact, never a fictional provider mount report.
Full predecessor evidence remains independently retained at its original task.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile

SCOPE = "original_kaggle_working_artifacts_excluding_provider_logs_and_router_metadata"
VERSION_EVIDENCE = "explicit_kernel_source_intent_and_byte_identity_to_original_v1"
PROVIDER_AUXILIARY_POLICY = {
    "allowed_names": ["__output__.json", "__results__.html", "__script__.ipynb", "__script__.py", "custom.css"],
    "maximum_total_bytes": 2 * 2**20,
    "all_observed_bytes_retained_and_charged": True,
    "used_as_checkpoint_or_submitted_source_identity": False,
    "unknown_files_block_admission": True,
}


def selected_artifacts(selected_rows, wanted, api):
    """Split exact registered bytes from bounded, retained provider observations."""
    names = [row["path"] for row in selected_rows]
    expected = {row["path"] for row in wanted}
    api["require"](names == sorted(set(names)) and len(expected) == len(wanted),
                   "Repeated or unordered selected or registered artifact")
    registered = [row for row in selected_rows if row["path"] in expected]
    auxiliary = [row for row in selected_rows if row["path"] not in expected]
    api["require"](registered == wanted, "Registered original working artifacts are missing or changed")
    api["require"](all(row["path"] in PROVIDER_AUXILIARY_POLICY["allowed_names"] for row in auxiliary)
                   and sum(row["bytes"] for row in auxiliary) <= PROVIDER_AUXILIARY_POLICY["maximum_total_bytes"],
                   "Unknown or oversized provider auxiliary mounted output")
    return registered, auxiliary


def mounted_inventory(root, api):
    rows, problems = [], []
    def walk_error(error):
        problems.append({"path": str(error.filename), "kind": "directory_scan_error",
                         "error": type(error).__name__ + ": " + str(error)})
    for directory, directories, files in os.walk(root, followlinks=False, onerror=walk_error):
        for name in sorted(directories + files):
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            try:
                metadata = path.lstat()
            except OSError as error:
                problems.append({"path": relative, "kind": "lstat_error", "error": str(error)})
                continue
            if stat.S_ISLNK(metadata.st_mode):
                problems.append({"path": relative, "kind": "symlink", "bytes": metadata.st_size})
            elif stat.S_ISREG(metadata.st_mode):
                row = {"path": relative, "bytes": metadata.st_size}
                try:
                    row["sha256"] = api["sha"](path)
                except (OSError, ValueError) as error:
                    row["read_error"] = type(error).__name__ + ": " + str(error)
                    problems.append(row)
                rows.append(row)
            elif not stat.S_ISDIR(metadata.st_mode):
                problems.append({"path": relative, "kind": "special", "bytes": metadata.st_size})
    return sorted(rows, key=lambda r: r["path"]), problems


def copy_original(source, destination, api):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Path(source).open("rb") as incoming, destination.open("xb") as outgoing:
        shutil.copyfileobj(incoming, outgoing, 1048576)
        outgoing.flush(); os.fsync(outgoing.fileno())
    api["fsync_directory"](destination.parent)
    api["require"](source.stat().st_size == destination.stat().st_size
        and api["sha"](source) == api["sha"](destination), "Consumed original bytes changed during copy")


def controller_receipt(value, destination, api):
    body = base64.b64decode(value["data_base64"], validate=True)
    api["require"](len(body) == value["bytes"] and len(body) <= 262144
        and hashlib.sha256(body).hexdigest() == value["sha256"], "Controller original receipt bytes changed")
    destination.parent.mkdir(parents=True, exist_ok=True)
    api["write_bytes"](destination, body)
    return destination


def complete_raw(archive, target, manifest, workspace, working, mount_bytes, api):
    """Extract all regular members and verify the entire original raw index."""
    api["mkdir_new"](target)
    with tarfile.open(archive, "r:gz") as stream:
        members = stream.getmembers()
        api["require"](len(members) == manifest["raw_regular_files"] <= 100000,
                       "Original raw archive member count differs")
        names = []
        for member in members:
            name = api["safe_relative"](member.name)
            api["require"](member.isfile() and member.size >= 0, "Nonregular original raw archive member")
            names.append(str(name))
        api["require"](len(names) == len(set(names)), "Repeated original raw archive member")
        existing = sum(r["bytes"] for r in api["inventory"](workspace))
        existing += sum(r["bytes"] for r in api["inventory"](working)) + mount_bytes
        api["require"](existing + sum(m.size for m in members) <= 2 * 1024**3,
                       "Complete input extraction exceeds registered task storage")
        for member in members:
            path = target / member.name
            path.parent.mkdir(parents=True, exist_ok=True)
            incoming = stream.extractfile(member)
            api["require"](incoming is not None, "Original raw member cannot be opened")
            with incoming, path.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing, 1048576)
                outgoing.flush(); os.fsync(outgoing.fileno())
            api["fsync_directory"](path.parent)
            api["require"](path.stat().st_size == member.size, "Truncated original raw member")
    index_path = target / "COMPLETE_TREE.json"
    api["require"](api["sha"](index_path) == manifest["complete_tree_sha256"], "Original complete raw index differs")
    index = json.loads(index_path.read_bytes())
    api["require"](index["index_excludes_only_itself"] is True and index["failure_prefix_files_filtered"] is False,
                   "Filtered or incomplete original raw index")
    expected = index["files"]
    api["require"](len({r["path"] for r in expected}) == len(expected), "Repeated original indexed raw file")
    actual = api["inventory"](target)
    api["require"]([r for r in actual if r["path"] != "COMPLETE_TREE.json"] == sorted(expected, key=lambda r: r["path"])
        and len(actual) == manifest["raw_regular_files"], "Whole original raw file population or bytes differ")
    return actual


def preserve_failed_inputs(cold, raw, mounted, api):
    """Retain the failed input prefix; never disguise it as an admitted reference."""
    if cold.exists():
        destination = raw / "FAILED_COLD_INPUTS"
        api["require"](not destination.exists(), "Failure input destination already exists")
        cold.rename(destination); api["fsync_directory"](raw)
    records, destination = [], raw / "FAILED_MOUNTED_INPUTS"
    destination.mkdir(exist_ok=False)
    def walk_error(error):
        records.append({"path": str(error.filename), "complete_copy": False,
                        "reason": "directory_scan_error", "error": str(error)})
    for directory, directories, files in os.walk(mounted, followlinks=False, onerror=walk_error):
        for name in sorted(directories + files):
            source = Path(directory) / name
            relative = source.relative_to(mounted).as_posix()
            try:
                metadata = source.lstat()
            except OSError as error:
                records.append({"path": relative, "complete_copy": False, "reason": "lstat_error", "error": str(error)})
                continue
            if stat.S_ISDIR(metadata.st_mode):
                continue
            if not stat.S_ISREG(metadata.st_mode):
                records.append({"path": relative, "complete_copy": False, "reason": "nonregular_or_link"})
                continue
            try:
                copy_original(source, destination / relative, api)
                records.append({"path": relative, "complete_copy": True,
                                "bytes": source.stat().st_size, "sha256": api["sha"](source)})
            except (OSError, ValueError) as error:
                records.append({"path": relative, "complete_copy": False, "error": type(error).__name__ + ": " + str(error)})
    api["write_json"](raw / "FAILED_INPUT_RETENTION.json", {"files": records,
        "all_readable_regular_mount_files_copied": all(r["complete_copy"] for r in records),
        "unknown_or_nonregular_bytes_not_claimed_complete": True, "population_trimming_used": False})


def prepare(config, protocol, task, workspace, raw, working, api):
    """Actual pre-neural gate inside the sole original registered provider task."""
    require, sha = api["require"], api["sha"]
    require("torch" not in sys.modules, "Cold transport imported Torch before byte admission")
    parent = config["expected_parent"]
    require(config["kernel_source"] == parent["original_notebook_ref"] + "/1"
        and parent["original_notebook_version"] == 1
        and parent["original_notebook_ref"].startswith("alexqipku/"), "Private original source identity changed")
    mount = Path("/kaggle/input")
    require(mount.is_dir() and not mount.is_symlink(), "Original provider input mount is unavailable")
    cold = workspace / "cold_original_input"
    api["mkdir_new"](cold)
    try:
        mounted_rows, problems = mounted_inventory(mount, api)
        all_mount_bytes = sum(r["bytes"] for r in mounted_rows)
        api["write_json"](raw / "MOUNT_OBSERVATION.json", {"all_input_regular_files": mounted_rows,
            "symlinks_special_files_or_read_errors": problems, "all_input_regular_bytes": all_mount_bytes,
            "inventory_complete": not problems, "byte_sum_is_only_lower_bound_if_incomplete": bool(problems),
            "kernel_source_intent": config["kernel_source"], "provider_reported_mount_version": None})
        require(not problems, "Provider input contains a link, special file or unreadable entry")
        wanted = parent["registered_working_artifacts"]
        require(hashlib.sha256(json.dumps(wanted, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
                == parent["registered_working_artifacts_sha256"], "Original registered artifact identity differs")
        original_manifest = next(r for r in wanted if r["path"] == "ARCHIVE_MANIFEST.json")
        matches = [r for r in mounted_rows if Path(r["path"]).name == "ARCHIVE_MANIFEST.json"
            and r["bytes"] == original_manifest["bytes"] and r["sha256"] == original_manifest["sha256"]]
        require(len(matches) == 1, "Original source mount is absent or ambiguous")
        selected = (mount / matches[0]["path"]).parent
        selected_rows = api["inventory"](selected)
        auxiliary = [r for r in selected_rows if r["path"] not in {w["path"] for w in wanted}]
        unexpected = [r for r in auxiliary if r["path"] not in PROVIDER_AUXILIARY_POLICY["allowed_names"]]
        api["write_json"](raw / "SELECTED_MOUNT_INVENTORY.json", {"selected_mount": str(selected),
            "all_selected_regular_files": selected_rows, "unexpected_files": unexpected,
            "provider_auxiliary_files": auxiliary, "provider_auxiliary_policy": PROVIDER_AUXILIARY_POLICY,
            "artifact_scope": SCOPE, "provider_logs_and_router_metadata_required_in_mount": False})
        registered, auxiliary = selected_artifacts(selected_rows, wanted, api)
        prefix = selected.relative_to(mount)
        require(mounted_rows == [{**row, "path": (prefix / row["path"]).as_posix()} for row in selected_rows],
                "The complete input mount contains files outside the selected original source")
        require(protocol["transport"]["provider_auxiliary_policy"] == PROVIDER_AUXILIARY_POLICY,
                "Provider auxiliary policy differs from the sealed transport revision")
        execution = json.loads((selected / "hepta-execution-manifest.json").read_bytes())
        require(execution["schema"] == "hepta-artifact-manifest-v1"
            and execution["request_id"] == config["parent_provider_request_id"]
            and sorted(execution["files"], key=lambda r: r["path"])
                == [r for r in wanted if r["path"] != "hepta-execution-manifest.json"],
            "Original official execution manifest differs from its complete working population")
        manifest = json.loads((selected / "ARCHIVE_MANIFEST.json").read_bytes())
        require(manifest["execution_key"] == parent["original_task_key"]
            and manifest["original_task_sha256"] == parent["original_task_sha256"]
            and manifest["archive_sha256"] == parent["complete_archive_sha256"]
            and manifest["complete_tree_sha256"] == parent["complete_tree_sha256"]
            and manifest["scientific_exit_succeeded"] is True
            and manifest["all_original_success_or_failure_prefix_bytes_archived"] is True
            and manifest["archive_bytes"] <= 127 * 1024**2 and len(manifest["parts"]) == 26,
            "Original parent archive identity is failed, partial or substituted")
        archive, offset = cold / "COMPLETE_ORIGINAL.tar.gz", 0
        with archive.open("xb") as destination:
            for index, part in enumerate(manifest["parts"]):
                require(part["name"] == f"PAIRED.part{index:02d}" and part["offset"] == offset
                    and 0 < part["bytes"] <= 8 * 1024**2, "Original archive partition or offset differs")
                source = selected / part["name"]
                require(source.stat().st_size == part["bytes"] and sha(source) == part["sha256"], "Original archive piece changed")
                with source.open("rb") as incoming:
                    shutil.copyfileobj(incoming, destination, 1048576)
                offset += part["bytes"]
            destination.flush(); os.fsync(destination.fileno())
        api["fsync_directory"](cold)
        require(offset == manifest["archive_bytes"] and sha(archive) == parent["complete_archive_sha256"],
                "Whole original archive bytes differ")
        previous = cold / "raw"
        raw_rows = complete_raw(archive, previous, manifest, workspace, working, all_mount_bytes, api)
        checkpoint = previous / api["safe_relative"](parent["checkpoint_member"])
        require(checkpoint.stat().st_size == parent["checkpoint_bytes"] and sha(checkpoint) == parent["checkpoint_file_sha256"]
            and sha(previous / "scientific_result/TASK.json") == parent["original_task_sha256"],
            "The complete consumed checkpoint or original task differs")
        reference = raw / "ORIGINAL_INPUT_REFERENCE"
        api["mkdir_new"](reference)
        for name in ("ARCHIVE_MANIFEST.json", "hepta-execution-manifest.json", "PROVIDER_INTENT.json", "PAIRED_RESULT.json"):
            copy_original(selected / name, reference / name, api)
        copy_original(previous / "COMPLETE_TREE.json", reference / "COMPLETE_TREE.json", api)
        api["write_json"](reference / "WORKING_ARTIFACTS.json", wanted)
        retained_auxiliary = []
        for row in auxiliary:
            target = reference / "PROVIDER_AUXILIARY" / row["path"]
            copy_original(selected / row["path"], target, api)
            require(target.stat().st_size == row["bytes"] and sha(target) == row["sha256"],
                    "Provider auxiliary file changed after complete mount inventory")
            retained_auxiliary.append({**row, "path": target.relative_to(raw).as_posix()})
        predecessor = None
        if config["controller_predecessor_admission"] is not None:
            predecessor = raw / "inputs/consumed_predecessor"
            api["mkdir_new"](predecessor)
            controller_receipt(config["controller_predecessor_admission"], predecessor / "ADMITTED_TASK.json", api)
            for source, target in (("scientific_result/TASK.json", "TASK.json"), ("scientific_result/UPDATE/STEP.json", "STEP.json"),
                    (parent["checkpoint_member"], "COMPLETE_CHECKPOINT.pt"), (parent["checkpoint_member"] + ".json", "COMPLETE_CHECKPOINT.pt.json")):
                copy_original(previous / source, predecessor / target, api)
        input_bytes = all_mount_bytes + sum(r["bytes"] for r in api["inventory"](cold))
        input_bytes += sum(r["bytes"] for r in api["inventory"](raw / "inputs"))
        input_bytes += sum(r["bytes"] for r in api["inventory"](reference))
        total = all_mount_bytes + sum(r["bytes"] for r in api["inventory"](workspace))
        total += sum(r["bytes"] for r in api["inventory"](working))
        require(input_bytes <= total <= 2 * 1024**3, "Actual input and task storage exceed the registered bound")
        admission = {"schema": protocol["schema"] + ".cold-input-admission",
            "status": "complete_original_version_inputs_verified", "protocol_sha256": config["protocol_sha256"],
            "source_manifest_sha256": protocol["source_manifest_sha256"], "execution_key": task["execution_key"],
            "logical_task_id": task["logical_task_id"], "expected_parent": parent, "provider": "kaggle", "account": "qiqian",
            "source_account_matches_consumer": True, "kernel_source": config["kernel_source"],
            "version_evidence": VERSION_EVIDENCE, "provider_reported_mount_version": None,
            "artifact_scope": SCOPE, "registered_working_artifacts_sha256": parent["registered_working_artifacts_sha256"],
            "mounted_working_artifacts": registered, "mounted_artifact_inventory_is_complete": True,
            "all_selected_regular_files": selected_rows, "provider_auxiliary_files": auxiliary,
            "provider_auxiliary_policy": PROVIDER_AUXILIARY_POLICY,
            "retained_provider_auxiliary_files": retained_auxiliary,
            "all_provider_auxiliary_files_retained_exact": True,
            "actual_provider_auxiliary_bytes": sum(row["bytes"] for row in auxiliary),
            "all_registered_working_artifacts_hashes_verified": True, "unexpected_mount_files": [],
            "mount_symlinks_or_special_files": [], "actual_mounted_artifact_bytes": sum(r["bytes"] for r in wanted),
            "actual_all_input_mount_bytes": all_mount_bytes, "provider_logs_and_router_metadata_required_in_mount": False,
            "all_26_original_archive_parts_verified": True, "complete_original_archive_tree_verified": True,
            "complete_archive_sha256": parent["complete_archive_sha256"], "complete_tree_sha256": parent["complete_tree_sha256"],
            "checkpoint_file_sha256": parent["checkpoint_file_sha256"], "checkpoint_bytes": parent["checkpoint_bytes"],
            "all_input_and_temporary_copy_storage_charged": True, "actual_input_storage_bytes": input_bytes,
            "actual_total_owned_storage_bytes": total, "original_parent_raw_files_verified": len(raw_rows),
            "verified_parent_reconstructions_kept_task_owned_not_recursively_exported": True,
            "controller_original_receipt_channel": "next_original_source_CONFIG_exact_bytes_and_SHA256",
            "neural_calls": 0, "model_constructions": 0, "optimizer_updates": 0, "Torch_imports": 0}
        require("torch" not in sys.modules, "Pre-neural transport imported Torch")
        pin = api["write_json"](raw / "COLD_INPUT_ADMISSION.json", admission)
        return {"admission_sha256": pin, "predecessor_root": predecessor, "mounted_bytes": all_mount_bytes,
                "reference": admission, "original_input_reconstruction_root": str(cold)}
    except BaseException:
        preserve_failed_inputs(cold, raw, mount, api)
        raise
