"""Pinned stdlib helpers for the separate four-task dynamic actor study."""
import ast
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile

PROFILE = "hepta.dynamic-actor.root-success-independent-qualification.v1"
PROTOCOL = "90822b27cab956c28667e7e6f376f182769ab272e11543286b7a7f7802cfce07"
SOURCE = "90319d0a0ab6e9fe45d895832a2ec359cc4a6cd252bb234e7483d24338e92381"
STUDY = "d2fa85d009b6eb57c7997c35e28c5fdde5e9618f85f62968d4b92c662c3dcdb3"
PLAN = "8f66b4e56c60f5958665e708494a06572fff2c4f25a21bdd4fd016abb6365c2a"
RUNNER = "ff124091126d7d2445f9867e4de0c225552246715f26eb521ebbb0b299ce53b7"
CONTRACT = "e159ef00600d24bec76ce3690c12b8e3805b6aefef8b5f3327547aea22ec75cc"
TEMPLATE = "b8af6b86671fd689c4da545ebc73d145145aafada72b43d963a99259e6d26d58"
ENVIRONMENT = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
TRANSPORT = "712579923ddadb0e4bcb7ff08536943cf198f4ea2846437ba91b1989f4ca4a20"
LEDGER = "1fbd0773198a30741c617144ecbe08c3a9d2e2eebc7d077976212905595014a0"
EXPORT_BYTES, EXPORT_FILES, STORAGE_BYTES = 128 * 2**20, 32, 2 * 2**30
PART_NAMES = [f"PAIRED.part{i:02d}" for i in range(16)]
DECLARED = {"PROVIDER_INTENT.json", "ARCHIVE_MANIFEST.json", "PAIRED_RESULT.json", *PART_NAMES}
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_module(path, pin, name):
    require(sha(path) == pin, "Pinned pure-file dependency differs")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    require("torch" not in sys.modules, "Pure-file admission imported Torch")
    return module


def complete_inventory(root, transport):
    rows = []
    def fail(error):
        raise error
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        for name in sorted(dirs + files):
            path = Path(directory) / name; metadata = path.lstat()
            require(stat.S_ISDIR(metadata.st_mode) or stat.S_ISREG(metadata.st_mode), "Unrecorded link or special member")
            if stat.S_ISREG(metadata.st_mode):
                relative = path.relative_to(root).as_posix(); transport.regular(root, relative)
                rows.append({"path": relative, "bytes": metadata.st_size, "sha256": sha(path)})
    return sorted(rows, key=lambda row: row["path"])


def source_configuration(path):
    data = Path(path).read_bytes(); tree = ast.parse(data)
    values = [node.value for node in tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1
              and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "CONFIG"]
    require(len(values) == 1, "Original source needs one literal CONFIG")
    node = values[0]; config = ast.literal_eval(node); lines = data.splitlines(keepends=True)
    begin = sum(map(len, lines[:node.lineno-1])) + node.col_offset
    end = sum(map(len, lines[:node.end_lineno-1])) + node.end_col_offset
    require(hashlib.sha256(data[:begin] + b"__FINAL_SEALED_CONFIG__" + data[end:]).hexdigest() == TEMPLATE,
            "Original operational source changed outside CONFIG")
    require(config["status"] == "sealed_before_scientific_execution" and config["provider"] == "kaggle"
            and config["profile"] == "kaggle-qiqian" and config["account"] == "qiqian" and config["mode"] == "ancestor"
            and config["protocol_sha256"] == PROTOCOL and config["source_manifest_sha256"] == SOURCE
            and config["study_archive_sha256"] == STUDY and config["study_archive_bytes"] == 50995
            and config["study_archive_members"] == 20 and config["study_archive_root"] == "dynamic-actor-qualification-v1"
            and config["execution_plan_sha256"] == PLAN and config["runner_sha256"] == RUNNER
            and config["contract_sha256"] == CONTRACT and config["operational_template_sha256"] == TEMPLATE
            and config["archive_part_count"] == len(PART_NAMES)
            and config["task_storage_budget_bytes"] == STORAGE_BYTES and config["minimum_free_disk_bytes"] == 8 * 2**30,
            "Original CONFIG differs from the separately sealed actor qualification")
    require(config["ancestor"] in ANCESTORS, "Different original ancestor")
    index = ANCESTORS.index(config["ancestor"])
    require(config["logical_task_id"] == identity({"protocol_sha256": PROTOCOL, "ancestor": config["ancestor"]})
            and config["logical_label"] == f"task-{index:02d}"
            and config["execution_key"] == f"ndu-dynamic-actor-88bf-{PROTOCOL[:12]}-{index:02d}",
            "Substituted/repeated original logical task")
    return config


def official_binding(plan, ack, collected, config, source_sha, transport):
    receipt, binding = transport.official_binding(plan, ack, collected, config, source_sha)
    for packet in (plan, ack, collected):
        intent = packet["result"]["intent"]
        require(not intent.get("kaggle_kernel_sources") and not intent.get("kaggle_dataset_sources")
                and not intent.get("private_input_manifest"), "This qualification has no private predecessor mount")
    return receipt, binding


def verify_archived_tree(raw, archive_name, prefix, count, pin, transport):
    path = transport.regular(raw, "inputs/" + archive_name)
    require(sha(path) == pin, "Retained original source archive differs")
    target = raw / "inputs" / prefix; rows = complete_inventory(target, transport)
    with tarfile.open(path, "r:gz") as stream:
        members = stream.getmembers(); expected = []
        require(len(members) == count, "Original archive member population differs")
        for member in members:
            relative = PurePosixPath(member.name).relative_to(prefix).as_posix()
            transport.safe_name(relative); require(member.isfile(), "Nonregular original source member")
            original = stream.extractfile(member).read()
            require(transport.regular(target, relative).read_bytes() == original, "Extracted source differs from original")
            expected.append({"path": relative, "bytes": len(original), "sha256": hashlib.sha256(original).hexdigest()})
    require(rows == sorted(expected, key=lambda row: row["path"]), "Extracted source gained/lost a member")
    return target


def load_science(study):
    contract = load_module(study / "source/dynamic_actor_qualification_contract_v1.py", CONTRACT, "retained_actor_contract")
    require(sha(study / "source/run_dynamic_actor_qualification_v1.py") == RUNNER, "Original native runner differs")
    protocol = contract.read_protocol(study / "DYNAMIC_ACTOR_PROTOCOL_V1.json", PROTOCOL)
    contract.verify_source(study / "source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json", protocol)
    contract.verify_inputs(study / "inputs", protocol)
    plan = contract.read_pinned(study / "EXECUTION_PLAN.json", PLAN)
    require(plan == {"schema": PROFILE + ".execution-plan", "protocol_sha256": PROTOCOL,
        "source_manifest_sha256": SOURCE, "tasks": contract.task_rows(PROTOCOL)}, "Original four-task plan differs")
    return contract, protocol, plan


def scientific_admission(raw, config, result, transport):
    if not result["scientific_exit_succeeded"]:
        return {"scientific_files_qualified": False, "scientific_process_started": result["scientific_process_started"],
            "scientific_returncode": result["scientific_returncode"], "original_failure_prefix_fully_retained": True,
            "optimizer_updates_planned": 0, "no_scientific_success_inferred_from_provider_exit": True}
    require(result["scientific_process_started"] is True and result["scientific_returncode"] == 0
            and result["scientific_timeout"] is False and "envelope_exception" not in result, "Contradictory scientific exit")
    study = verify_archived_tree(raw, "SEALED_STUDY.tar.gz", "dynamic-actor-qualification-v1", 20, STUDY, transport)
    contract, protocol, plan = load_science(study)
    verify_archived_tree(raw, "SEALED_BASE.tar.gz", "temporal-logmass-v2", 79, contract.BASE_ARCHIVE, transport)
    task = contract.verify_task(raw / "scientific_result", result["original_task_sha256"], protocol, PROTOCOL)
    expected = next(row for row in plan["tasks"] if row["execution_key"] == config["execution_key"])
    require(all(task[key] == value for key, value in expected.items()), "Original task differs from plan")
    sources = transport.read_json(study / "inputs/PUBLIC_SOURCES.json")
    ancestor = next(row for row in sources["checkpoints"] if row["label"] == config["ancestor"])
    path = transport.regular(raw, "inputs/original_ancestors/" + ancestor["path"])
    require(path.stat().st_size == ancestor["bytes"] and sha(path) == ancestor["file_sha256"], "Original ancestor bytes differ")
    sidecar = transport.regular(path.parent, path.name + ".manifest.json.gz")
    require(sha(sidecar) == ancestor["compressed_sidecar_sha256"]
            and sidecar.stat().st_size <= sources["bounds"]["compressed_sidecar_bytes"], "Original sidecar differs")
    with gzip.open(sidecar, "rb") as stream:
        data = stream.read(sources["bounds"]["decompressed_sidecar_bytes"] + 1)
    require(len(data) <= sources["bounds"]["decompressed_sidecar_bytes"], "Original sidecar expansion exceeds bound")
    metadata = json.loads(data)
    require(metadata["file_sha256"] == ancestor["file_sha256"] and metadata["model_sha256"] == ancestor["model_sha256"],
            "Original ancestor/sidecar binding differs")
    return {"scientific_files_qualified": True, "task_sha256": result["original_task_sha256"],
        "logical_task_id": task["logical_task_id"], "counts": task["counts"],
        "completed_root_queries": task["completed_root_queries"], "optimizer_updates": 0,
        "sealed_verify_task_executed_generator": False}
