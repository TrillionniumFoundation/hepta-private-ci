"""Retain one original paired-global Kaggle task; pure stdlib, no submission.

All original returned artifacts, including extras, complete provider logs and
the two verified router cache sidecars are copied. A fixed original
PLAN/ACK/COLLECT binding is required. Archive
retention, scientific-file qualification and whole attempted-ledger admission
remain separate. No failed or UNKNOWN scientific execution is retried here.
"""

import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import traceback


SCHEMA = "hepta.paired-global.original-kaggle-retention.v2"
PROTOCOL_SHA = "1fa9d06455587561b56438c8e780792360e8a449c26ed6c38f7d0117227cc309"
SOURCE_SHA = "37b14af291de8816823fe27fb06e12cd99a66f5b5b13356ab40cdc5ffbabc8c2"
STUDY_SHA = "f1d0025a8e3d4c14b24de925b9089efa2779bc6c11041b09a3d59e2935afd44b"
PLAN_SHA = "2f6ae4bbdcab40bfb848c84148737337c2dbf69929da05c04439259b2989cc33"
RUNNER_SHA = "9c139116e436b58d0a15ac14beb89c646ab2968444b0f4b73b59d4492ebea590"
ENVELOPE_TEMPLATE_SHA = "8f71f3bf4256f3c8282a1aa4ebd07b879b85c7c2a186ef7842deb26175d22a2c"
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
EXPORT_BYTES, EXPORT_FILES, PART_BYTES, STORAGE_BYTES = 128 * 2**20, 32, 8 * 2**20, 2 * 2**30
PART_NAMES = [f"PAIRED.part{i:02d}" for i in range(26)]
DECLARED = {"PROVIDER_INTENT.json", "ARCHIVE_MANIFEST.json", "PAIRED_RESULT.json", *PART_NAMES}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_name(name):
    require(type(name) is str and name and "\\" not in name and "\x00" not in name, "Invalid relative file name")
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and str(path) == name and name != ".",
            "Unsafe or noncanonical relative file name")
    return path


def regular(root, name):
    root = Path(root).resolve(); path = root / safe_name(name)
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
            and path.resolve().is_relative_to(root)
            and not any(p.is_symlink() for p in path.parents if p.is_relative_to(root)), "Unsafe original regular file")
    return path


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    sync_dir(Path(path).parent)


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as input_stream, destination.open("xb") as output:
        shutil.copyfileobj(input_stream, output, 1048576); output.flush(); os.fsync(output.fileno())
    sync_dir(destination.parent)
    require(destination.stat().st_size == source.stat().st_size and sha(destination) == sha(source), "Copied bytes changed")


def read_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "Duplicate JSON key")
            value[key] = item
        return value
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique)


def source_configuration(source):
    data = Path(source).read_bytes(); tree = ast.parse(data)
    declarations = [node.value for node in tree.body if isinstance(node, ast.Assign)
                    and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "CONFIG"]
    require(len(declarations) == 1, "Submitted source must contain exactly one literal CONFIG")
    declaration = declarations[0]; config = ast.literal_eval(declaration)
    lines = data.splitlines(keepends=True)
    start = sum(map(len, lines[:declaration.lineno - 1])) + declaration.col_offset
    end = sum(map(len, lines[:declaration.end_lineno - 1])) + declaration.end_col_offset
    template = data[:start] + b"__FINAL_SEALED_CONFIG__" + data[end:]
    require(hashlib.sha256(template).hexdigest() == ENVELOPE_TEMPLATE_SHA, "Submitted envelope changed beyond its literal CONFIG")
    require(type(config) is dict and config["status"] == "sealed_before_scientific_execution"
            and config["profile"] == "kaggle-qiqian" and config["provider"] == "kaggle" and config["account"] == "qiqian"
            and config["protocol_sha256"] == PROTOCOL_SHA and config["source_manifest_sha256"] == SOURCE_SHA
            and config["study_archive_sha256"] == STUDY_SHA and config["study_archive_bytes"] == 35551
            and config["study_archive_members"] == 12 and config["execution_plan_sha256"] == PLAN_SHA
            and config["runner_sha256"] == RUNNER_SHA and config["operational_template_sha256"] == ENVELOPE_TEMPLATE_SHA
            and config["task_storage_budget_bytes"] == STORAGE_BYTES and config["minimum_free_disk_bytes"] == 8 * 2**30,
            "Wrong independently sealed study in submitted source")
    ancestors = (None, "hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
    matches = [i for i in range(5) if config["execution_key"] == f"ndu-proper-pair-88bf-{PROTOCOL_SHA[:12]}-part-{i}"]
    require(len(matches) == 1, "Source is not one of the five original planned tasks")
    index = matches[0]; mode = "components" if index == 0 else "ancestor"
    logical = hashlib.sha256(json.dumps({"protocol_sha256": PROTOCOL_SHA, "profile": "kaggle-qiqian",
        "mode": mode, "ancestor": ancestors[index]}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(config["mode"] == mode and config.get("ancestor") == ancestors[index]
            and config["logical_label"] == f"part-{index}" and config["logical_task_id"] == logical,
            "Original logical part identity changed before any possible science")
    return config


def official_binding(plan, ack, collected, config, submitted_source_sha):
    require(all(packet["ok"] is True for packet in (plan, ack, collected)), "Official original receipt is not successful")
    a, b, c = [packet["result"] for packet in (plan, ack, collected)]
    require(a["state"] == "PLANNED" and c["state"] == "COLLECTED", "Original plan or complete collection missing")
    for row in (a, b, c):
        require(row["schema"] == "hepta-compute-job-v1" and row["provider"] == "kaggle" and row["account"] == "qiqian"
                and row["request_id"] == config["execution_key"] and row["provider_request_id"] == a["provider_request_id"]
                and row["account_identity_sha256"] == a["account_identity_sha256"] and row["digest"] == a["digest"],
                "Original router/provider/account/request binding changed")
        intent = row["intent"]
        require(intent == a["intent"] and intent["source_sha256"] == submitted_source_sha
                and intent["accelerator"] == "cpu" and intent["timeout"] == 600
                and intent["requested_provider"] == "kaggle" and intent["requested_account"] == "qiqian"
                and intent["kaggle_private"] is True and intent["kaggle_internet"] is True
                and len(intent["artifacts"]) == len(DECLARED) and set(intent["artifacts"]) == DECLARED,
                "Original frozen source, resource or Internet transport intent differs")
        require(row["execution_source"] == a["execution_source"]
                and row["execution_source"]["original_sha256"] == submitted_source_sha,
                "Provider execution-source binding changed")
    first, final = b["receipts"]["observation"], c["receipts"]["observation"]
    for observation in (first, final):
        require(observation["schema"] == "hepta-kaggle-job-v1" and observation["identity_verified"] is True
                and observation["request_id"] == a["provider_request_id"] and observation["submission_state"] == "ACCEPTED"
                and observation["remote_submission_state"] == "ACKNOWLEDGED" and observation["remote_effect_unknown"] is False
                and type(observation["kernel_id"]) is int and observation["kernel_id"] > 0
                and observation["notebook_version"] == 1, "Original acknowledged fixed notebook version is missing")
    keys = ("request_id", "kernel_id", "notebook_ref", "notebook_version", "input_digest")
    require(all(first[key] == final[key] for key in keys), "Collection came from a substituted kernel/version/input")
    require(c["outcome"]["provider_terminal_state"] == final["remote_state"]
            and final["remote_state"] not in (None, "UNKNOWN", "RUNNING", "QUEUED"), "Original provider outcome remains unresolved")
    return c, {**{key: final[key] for key in keys}, "router_request_id": a["request_id"],
               "source_sha256": submitted_source_sha, "execution_source_sha256": a["execution_source"]["sha256"]}


def copy_outputs(receipt, destination, download_root=None):
    outputs = receipt["outputs"]
    original_root = Path(outputs["directory"])
    require(original_root.is_absolute(), "Original output root must be absolute")
    source_root = Path(download_root).resolve() if download_root is not None else original_root.resolve()
    require(not destination.resolve().is_relative_to(source_root), "Retention destination is inside original outputs")
    descriptors, names, logs = [], set(), set()
    for row in outputs["files"]:
        relative = safe_name(row["name"])
        require(row["name"] not in names and Path(row["path"]) == original_root / "artifacts" / relative,
                "Duplicate or escaping provider artifact descriptor")
        names.add(row["name"]); descriptors.append(("artifacts/" + row["name"], row))
    for name, row in outputs["logs"].items():
        require(safe_name(name).name == name and row["complete"] is True and row["redacted"] is False
                and row["sha256"] == row["provider_snapshot_sha256"]
                and Path(row["path"]) == original_root / "logs" / (name + ".log"), "Original log is incomplete or altered")
        logs.add(name + ".log"); descriptors.append(("logs/" + name + ".log", row))
    require(logs, "Complete original provider logs are missing")
    metadata, metadata_binding = cache_metadata(source_root, receipt)
    expected = {name for name, _ in descriptors} | {row["path"] for row in metadata}
    actual = {p.relative_to(source_root).as_posix() for p in source_root.rglob("*") if p.is_file()}
    require(actual == expected, "Complete official cache file set differs from provider outputs plus verified router metadata")
    require(not any(p.is_symlink() for p in source_root.rglob("*")), "Official cache contains a symlink")
    require(len(descriptors) <= EXPORT_FILES and all(type(row["bytes"]) is int and row["bytes"] >= 0 for _, row in descriptors)
            and sum(row["bytes"] for _, row in descriptors) <= EXPORT_BYTES, "Complete export exceeds original resource gate")
    copied = []
    for name, row in descriptors:
        original = regular(source_root, name); target = destination / name
        require(original.stat().st_size == row["bytes"] and sha(original) == row["sha256"], "Original delivered bytes differ")
        copy_file(original, target)
        copied.append({"path": name, "sha256": row["sha256"], "bytes": row["bytes"]})
    for row in metadata:
        copy_file(regular(source_root, row["path"]), destination / row["path"])
        require(sha(destination / row["path"]) == row["sha256"]
                and (destination / row["path"]).stat().st_size == row["bytes"], "Original cache sidecar changed while copying")
    require(DECLARED | {"hepta-execution-manifest.json"} <= names and outputs["missing_expected_artifacts"] == [],
            "Normal complete archive parts or provider execution manifest missing; original outputs preserved")
    execution = read_json(destination / "artifacts/hepta-execution-manifest.json")
    require(execution["schema"] == "hepta-artifact-manifest-v1"
            and execution["request_id"] == receipt["provider_request_id"], "Different provider artifact manifest")
    indexed = {row["path"]: row for row in execution["files"]}
    require(len(indexed) == len(execution["files"]) and set(indexed) == names - {"hepta-execution-manifest.json"},
            "Execution manifest omitted extra provider outputs")
    for row in outputs["files"]:
        if row["name"] != "hepta-execution-manifest.json":
            require(indexed[row["name"]] == {"path": row["name"], "bytes": row["bytes"], "sha256": row["sha256"]},
                    "Provider execution and collection manifests disagree")
    return copied, metadata, metadata_binding


def cache_metadata(source_root, receipt):
    """Validate the observed router-produced cache files; not provider exports."""
    paths = ("logs/provider-log-pages.json", "router-receipt.json")
    metadata = [{"path": name, "bytes": regular(source_root, name).stat().st_size,
                 "sha256": sha(regular(source_root, name)), "origin": "controller_generated_cache_metadata"} for name in paths]
    require(read_json(regular(source_root, paths[1])) == receipt, "Cached router receipt differs from original COLLECT.result")
    pages = read_json(regular(source_root, paths[0])); observation = receipt["receipts"]["observation"]
    require(type(pages) is list and 0 < len(pages) <= 1024, "Original provider log page population is invalid")
    log = receipt["outputs"]["logs"]["stdout"]; chunks, generation, offset = [], None, 0
    for i, page in enumerate(pages):
        require(type(page) is dict and type(page.get("text")) is str
                and page["request_id"] == observation["request_id"] == receipt["provider_request_id"]
                and page["notebook_ref"] == observation["notebook_ref"]
                and page["notebook_version"] == observation["notebook_version"]
                and page["redacted"] is False and page["eof"] is (i == len(pages) - 1)
                and page["snapshot_bytes"] == log["bytes"]
                and page["snapshot_sha256"] == log["provider_snapshot_sha256"] == log["sha256"],
                "Original provider log page identity, snapshot or terminal marker differs")
        cursors = [page["cursor"], page["next_cursor"]]
        require(all(type(cursor) is str and len(cursor.split(":")) == 2
                    and all(x.isascii() and x.isdecimal() and str(int(x)) == x for x in cursor.split(":"))
                    for cursor in cursors), "Provider log cursor is not a canonical byte cursor")
        current, following = [tuple(map(int, cursor.split(":"))) for cursor in cursors]
        if generation is None:
            generation = current[0]
        chunk = page["text"].encode("utf-8")
        require(current == (generation, offset) and following == (generation, offset + len(chunk)),
                "Original provider log pages are not a complete contiguous snapshot")
        offset += len(chunk); require(offset <= EXPORT_BYTES, "Original log exceeds export budget")
        chunks.append(chunk)
    payload = b"".join(chunks)
    require(len(payload) == log["bytes"] and hashlib.sha256(payload).hexdigest() == log["sha256"]
            and regular(source_root, "logs/stdout.log").read_bytes() == payload,
            "Provider page payload differs from the complete original stdout snapshot")
    return metadata, {"router_receipt_equals_original_collect_result": True,
        "provider_log_pages": len(pages), "first_cursor": pages[0]["cursor"], "last_cursor": pages[-1]["next_cursor"],
        "complete_provider_pages_match_original_stdout_bytes": True, "stdout_sha256": log["sha256"],
        "controller_metadata_counted_in_local_storage_not_provider_export": True}


def reconstruct_and_extract(artifacts, destination, manifest, already_stored_bytes=0):
    require(manifest["schema"] == "hepta.paired-global.complete-archive-parts.v1"
            and manifest["local_archive_within_reserved_envelope"] is True
            and [p["name"] for p in manifest["parts"]] == PART_NAMES,
            "Complete normal 26-part archive required; over-budget export is not admitted")
    archive_path = destination / "COMPLETE_ORIGINAL.tar.gz"
    offset = 0
    with archive_path.open("xb") as target:
        for i, row in enumerate(manifest["parts"]):
            path = regular(artifacts, row["name"])
            expected_end = manifest["archive_bytes"] * (i + 1) // 26
            require(row["offset"] == offset == manifest["archive_bytes"] * i // 26
                    and path.stat().st_size == row["bytes"] == expected_end - offset
                    and 0 < row["bytes"] <= PART_BYTES and sha(path) == row["sha256"], "Archive part offset/bytes/hash differs")
            with path.open("rb") as source:
                shutil.copyfileobj(source, target, 1048576)
            offset = expected_end
        target.flush(); os.fsync(target.fileno())
    sync_dir(destination)
    require(offset == manifest["archive_bytes"] <= 127 * 2**20 and sha(archive_path) == manifest["archive_sha256"],
            "Full original archive size or hash differs")
    raw = destination / "raw"; raw.mkdir(exist_ok=False); sync_dir(destination)
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers(); names = set()
        for member in members:
            safe_name(member.name)
            require(member.isfile() and member.name not in names and member.size >= 0, "Unsafe/duplicate nonregular raw member")
            names.add(member.name)
        require(sum(m.size for m in members) + offset + already_stored_bytes <= STORAGE_BYTES, "Whole raw/archive/copy retention exceeds gate")
        for member in members:
            target = raw / member.name; target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member); require(source is not None, "Raw member unreadable")
            with source, target.open("xb") as output:
                shutil.copyfileobj(source, output, 1048576); output.flush(); os.fsync(output.fileno())
            sync_dir(target.parent)
            require(target.stat().st_size == member.size, "Raw member truncated")
    index_path = regular(raw, "COMPLETE_TREE.json")
    require(sha(index_path) == manifest["complete_tree_sha256"], "Complete raw index changed")
    index = read_json(index_path)
    require(index["schema"] == "hepta.complete-tree-index.v1" and index["index_excludes_only_itself"] is True
            and index["failure_prefix_files_filtered"] is False, "Index filtered original failure prefix")
    rows = {row["path"]: row for row in index["files"]}
    require(len(rows) == len(index["files"]) and names == set(rows) | {"COMPLETE_TREE.json"}
            and len(names) == manifest["raw_regular_files"]
            and sum(row["bytes"] for row in rows.values()) == manifest["raw_bytes_excluding_index"], "Raw exact set or count differs")
    for name, row in rows.items():
        path = regular(raw, name)
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "Original raw member hash/size differs")
    return raw, {"archive_bytes": offset, "archive_sha256": sha(archive_path), "raw_regular_files": len(names),
                 "raw_bytes_including_index": sum(row["bytes"] for row in rows.values()) + index_path.stat().st_size,
                 "complete_tree_sha256": sha(index_path), "all_raw_bytes_and_exact_set_verified": True}


def scientific_admission(raw, config, result):
    if not result["scientific_exit_succeeded"]:
        return {"scientific_files_qualified": False, "scientific_process_started": result["scientific_process_started"],
                "scientific_returncode": result["scientific_returncode"], "original_failure_prefix_fully_retained": True}
    require(result["scientific_process_started"] is True and result["scientific_returncode"] == 0
            and result["scientific_timeout"] is False and "envelope_exception" not in result, "Contradictory scientific exit")
    study = raw / "inputs" / safe_name(config["study_archive_root"])
    require(sha(regular(raw, "inputs/SEALED_STUDY.tar.gz")) == STUDY_SHA
            and sha(regular(study, config["runner_path"])) == RUNNER_SHA, "Retained sealed study/runner differs")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("sealed_paired_outer_retention_only", study / config["runner_path"])
    runner = importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)
    protocol = runner.read_protocol(study / config["protocol_path"], PROTOCOL_SHA)
    runner.verify_source(study / config["source_manifest_path"], protocol)
    require(sha(regular(raw, "inputs/SEALED_BASE.tar.gz")) == runner.BASE_ARCHIVE_SHA, "Original base archive differs")
    base = raw / "inputs/temporal-logmass-v2/source"
    base_manifest = runner.read_pinned(regular(base, "TEMPORAL_SOURCE_MANIFEST_V2.json"), runner.BASE_SOURCE_SHA)
    require({p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
            == set(base_manifest["files"]) | {"TEMPORAL_SOURCE_MANIFEST_V2.json"}, "Archived base source is incomplete or changed")
    for name, pin in base_manifest["files"].items():
        require(sha(regular(base, name)) == pin, "An archived base source byte differs")
    plan = runner.read_pinned(study / config["execution_plan_path"], PLAN_SHA)
    row = [x for x in plan["tasks"] if x["execution_key"] == config["execution_key"]]
    require(len(row) == 1 and row[0]["logical_task_id"] == config["logical_task_id"]
            and row[0]["mode"] == config["mode"] and row[0]["ancestor"] == config.get("ancestor"), "Different original logical science part")
    task = runner.verify_task(raw / "scientific_result", result["original_task_sha256"], protocol, PROTOCOL_SHA, config["profile"])
    require(task["execution_key"] == config["execution_key"] and task["logical_task_id"] == config["logical_task_id"], "Task identity differs")
    require("torch" not in sys.modules, "Pure-file retention imported a scientific runtime")
    return {"scientific_files_qualified": True, "task_sha256": result["original_task_sha256"],
            "logical_task_id": task["logical_task_id"], "counts": task["counts"], "sealed_verify_task_executed_generator": False}


def retain(args):
    destination = Path(args.destination).resolve(); destination.mkdir(parents=True, exist_ok=False)
    sync_dir(destination.parent); sync_dir(destination)
    stage = "original_receipts"; copied = []; metadata = []; complete_retained = False
    try:
        inputs = (("ORIGINAL_PLAN.json", args.original_plan), ("ORIGINAL_ACK.json", args.original_ack),
                  ("ORIGINAL_COLLECT.json", args.original_collect), ("ORIGINAL_SUBMITTED_SOURCE.py", args.submitted_source))
        for name, original in inputs:
            copy_file(Path(original).resolve(), destination / name)
        config = source_configuration(destination / "ORIGINAL_SUBMITTED_SOURCE.py")
        receipt, binding = official_binding(*(read_json(destination / name) for name, _ in inputs[:3]),
                                            config, sha(destination / "ORIGINAL_SUBMITTED_SOURCE.py"))
        stage = "all_provider_outputs"
        copied, metadata, metadata_binding = copy_outputs(receipt, destination, args.download_root)
        artifacts = destination / "artifacts"
        intent, result, manifest = [read_json(artifacts / name) for name in ("PROVIDER_INTENT.json", "PAIRED_RESULT.json", "ARCHIVE_MANIFEST.json")]
        require(intent["schema"] == "hepta.paired-global.kaggle-original-intent.v1"
                and all(intent[key] == value for key, value in config.items()), "Provider intent differs from original submitted CONFIG")
        require(result["schema"] == "hepta.paired-global.kaggle-original-envelope.v1"
                and result["protocol_sha256"] == manifest["protocol_sha256"] == PROTOCOL_SHA
                and result["source_manifest_sha256"] == manifest["source_manifest_sha256"] == SOURCE_SHA
                and result["execution_key"] == manifest["execution_key"] == config["execution_key"]
                and result["environment_sha256"] == ENVIRONMENT_SHA and result["study_archive_sha256"] == STUDY_SHA
                and result["archive_manifest_sha256"] == sha(artifacts / "ARCHIVE_MANIFEST.json")
                and result["archive_sha256"] == manifest["archive_sha256"] and result["archive_bytes"] == manifest["archive_bytes"]
                and result["original_task_sha256"] == manifest["original_task_sha256"], "Different original archive/study bindings")
        stage = "complete_archive_raw_tree"
        retained_bytes = sum(path.stat().st_size for path in destination.rglob("*") if path.is_file())
        raw, archive_info = reconstruct_and_extract(artifacts, destination, manifest, retained_bytes)
        require(sha(regular(raw, "TRANSPORT_CLAIM.json")) == sha(artifacts / "PROVIDER_INTENT.json"), "Archived intent differs")
        envelope = read_json(regular(raw, "ENVELOPE.json"))
        require(all(result[key] == value for key, value in envelope.items())
                and manifest["scientific_exit_succeeded"] == result["scientific_exit_succeeded"], "Archived envelope differs")
        complete_retained = True
        stage = "resource_admission"
        resources = read_json(regular(raw, "RESOURCE_ADMISSION.json"))
        require(resources["minimum_free_disk_bytes"] == config["minimum_free_disk_bytes"] == 8 * 2**30
                and resources["task_storage_budget_bytes"] == config["task_storage_budget_bytes"] == STORAGE_BYTES
                and set(resources["free_disk_bytes"]) == {"raw_filesystem", "working_filesystem"}
                and all(type(n) is int and n >= 8 * 2**30 for n in resources["free_disk_bytes"].values()),
                "Recorded dispatch disk admission differs or was below its declared gate")
        outer_seconds = result["outer_wall_seconds_before_result"]
        require(type(outer_seconds) in (int, float) and 0 <= outer_seconds <= 600
                and result["provider_wall_limit_seconds"] == 600 and result["scientific_process_limit_seconds"] == 480,
                "Reported outer elapsed time or original runtime budget exceeds its gate")
        if result["scientific_process_started"]:
            seconds = result["scientific_wall_seconds"]
            require(type(seconds) in (int, float) and 0 <= seconds <= 480, "Scientific child exceeded its original time gate")
        actual_export = sum(row["bytes"] for row in copied)
        producer_working_before_result = sum(row["bytes"] for row in receipt["outputs"]["files"]
            if row["name"] not in ("PAIRED_RESULT.json", "hepta-execution-manifest.json"))
        independently_counted_producer_storage = (archive_info["raw_bytes_including_index"]
            + archive_info["archive_bytes"] + producer_working_before_result)
        require(result["storage_within_budget_before_final_metadata"] is True
                and result["raw_plus_archive_plus_export_storage_bytes_before_result"] == independently_counted_producer_storage
                and result["raw_plus_archive_plus_export_storage_bytes_before_result"]
                    + (artifacts / "PAIRED_RESULT.json").stat().st_size <= STORAGE_BYTES, "Recorded producer storage exceeds gate")
        stage = "scientific_file_admission"
        science = scientific_admission(raw, config, result)
        if science["scientific_files_qualified"]:
            require(receipt["outcome"]["compute_succeeded"] is True
                    and receipt["receipts"]["observation"]["remote_state"] == "COMPLETE", "Scientific success lacks provider completion")
        report = {"schema": SCHEMA, "status": "original_complete_retained", "binding": binding, **archive_info, **science,
            "original_receipts": {name: {"sha256": sha(destination / name), "bytes": (destination / name).stat().st_size} for name, _ in inputs},
            "all_original_provider_outputs_and_logs_verified": True, "provider_files": copied,
            "controller_cache_metadata": metadata, "controller_cache_binding": metadata_binding,
            "actual_controller_metadata_bytes": sum(row["bytes"] for row in metadata),
            "actual_controller_metadata_files": len(metadata), "complete_cache_exact_set_verified": True,
            "actual_provider_export_bytes": actual_export, "actual_provider_export_files": len(copied),
            "extra_provider_artifacts_preserved": sorted(set(x["name"] for x in receipt["outputs"]["files"]) - DECLARED - {"hepta-execution-manifest.json"}),
            "complete_retention_verified": True, "provider_original_single_task_binding_verified": True,
            "recorded_resource_gates_verified": True, "outer_elapsed_measurement_excludes_final_result_write": True,
            "all_five_attempted_task_ledger_admitted": False, "overall_execution_qualification": False,
            "qualification_or_training_benefit_claimed": False, "new_provider_calls": 0,
            "new_neural_calls": 0, "new_optimizer_updates": 0, "retainer_source_sha256": sha(__file__)}
        report_bytes = len((json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
        require(sum(p.stat().st_size for p in destination.rglob("*") if p.is_file()) + report_bytes <= STORAGE_BYTES,
                "Final local retention exceeds storage gate")
        save_json(destination / "VERIFIED.json", report)
        print(json.dumps({k: report[k] for k in ("status", "binding", "complete_retention_verified", "scientific_files_qualified", "overall_execution_qualification")}))
        return report
    except BaseException as error:
        save_json(destination / "RETENTION_FAILED.json", {"schema": SCHEMA, "status": "not_admitted", "stage": stage,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "copied_original_outputs": copied, "copied_controller_cache_metadata": metadata,
            "complete_retention_verified": complete_retained, "scientific_files_qualified": False,
            "all_original_inputs_and_copied_prefix_preserved": True, "overall_execution_qualification": False,
            "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original-plan", "original-ack", "original-collect", "submitted-source", "destination"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--download-root", help="Optional complete original cache mirror including both router sidecars; no partial export")
    retain(parser.parse_args())
