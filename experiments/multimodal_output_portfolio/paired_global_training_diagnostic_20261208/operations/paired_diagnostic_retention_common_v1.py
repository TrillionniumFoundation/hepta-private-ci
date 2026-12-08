"""Pinned pure-file helpers for the new 18-update/eight-readout diagnostic.

Reuses only the old v2 transport primitives, never its old scientific gate.
No Torch, provider operation, original execution or replacement is performed.
"""
import ast
import base64
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile

PROFILE = "hepta.proper-pair.three-arm-finite-update-diagnostic.v1"
PROTOCOL = "858cd3ef9a903cb9be227c6352f245ffe238066ded0350ac5355309805b68443"
SOURCE = "38fcd59c668c58d621a9d42460949e6c6f687f8ddb29cd42a4d743b4c9e4a9f2"
STUDY = "45a6dc7f64e7d99eed5d53d8ecb4c8e332fedc7d7f94d154e68e40827b1070e5"
PLAN = "0331525329bedaf21f038a6b2be8cc0e6490f52e2b5355066cd4f34d528807e9"
RUNNER = "4363514e91d746b335c3cdb11ccf930ba1a6a9577f0d0371013b690f8215b6bd"
ENVIRONMENT = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
TEMPLATE = "e0ce78fd684c01b44261750ada5f930dbced1728954c09150980b54262ff3175"
COLD_HELPER = "b0d863bf07dcdef07a34dc36b3f2117bd70e32dd8d0dcbf382d4d39c6d6e588a"
TRANSPORT = "8a64e05f98ba9338271f31edff5caf336465a41672286c2a33af2315fe377ad5"
OLD_LEDGER = "1fbd0773198a30741c617144ecbe08c3a9d2e2eebc7d077976212905595014a0"
EXPORT_BYTES, EXPORT_FILES, STORAGE_BYTES = 128 * 2**20, 32, 2 * 2**30
PART_NAMES = [f"PAIRED.part{i:02d}" for i in range(26)]
DECLARED = {"PROVIDER_INTENT.json", "ARCHIVE_MANIFEST.json", "PAIRED_RESULT.json", *PART_NAMES}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_module(path, pin, name):
    require(sha(path) == pin, "Pinned pure-file dependency source differs")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    require("torch" not in sys.modules, "Pure-file collection imported Torch")
    return module


def complete_inventory(root, transport):
    rows = []
    def onerror(error):
        raise error
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
        for name in sorted(dirs + files):
            path = Path(directory) / name; metadata = path.lstat()
            require(stat.S_ISDIR(metadata.st_mode) or stat.S_ISREG(metadata.st_mode), "Unrecorded link or special output")
            if stat.S_ISREG(metadata.st_mode):
                relative = path.relative_to(root).as_posix(); transport.regular(root, relative)
                rows.append({"path": relative, "bytes": metadata.st_size, "sha256": sha(path)})
    return sorted(rows, key=lambda r: r["path"])


def controller_bytes(value):
    require(type(value) is dict and set(value) >= {"bytes", "sha256", "data_base64"}, "Missing original controller bytes")
    body = base64.b64decode(value["data_base64"], validate=True)
    require(len(body) == value["bytes"] <= 262144 and hashlib.sha256(body).hexdigest() == value["sha256"],
            "Controller receipt bytes or hash differs")
    return body


def source_configuration(path):
    data = Path(path).read_bytes(); tree = ast.parse(data)
    values = [node.value for node in tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1
              and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "CONFIG"]
    require(len(values) == 1, "Original source must have one literal CONFIG")
    node = values[0]; config = ast.literal_eval(node); lines = data.splitlines(keepends=True)
    begin = sum(map(len, lines[:node.lineno - 1])) + node.col_offset
    end = sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset
    require(hashlib.sha256(data[:begin] + b"__FINAL_SEALED_CONFIG__" + data[end:]).hexdigest() == TEMPLATE,
            "Submitted original operational source changed outside its literal CONFIG")
    require(config["protocol_sha256"] == PROTOCOL and config["source_manifest_sha256"] == SOURCE
            and config["study_archive_sha256"] == STUDY and config["study_archive_bytes"] == 56056
            and config["execution_plan_sha256"] == PLAN and config["runner_sha256"] == RUNNER,
            "Original CONFIG differs from the independently sealed diagnostic")
    model = {k: config[k] for k in ("mode", "ancestor", "arm", "step")}
    require(config["logical_task_id"] == identity({"protocol_sha256": PROTOCOL, **model}), "Logical task identity changed")
    rows = []
    for ancestor in ("hepta-17-32", "ordinary-17-32"):
        for arm in ("fresh_harmonic", "proper_k8_r2", "predictable_coefficient"):
            rows.extend({"mode": "step", "ancestor": ancestor, "arm": arm, "step": step} for step in (1, 2, 3))
        rows.append({"mode": "readout", "ancestor": ancestor, "arm": None, "step": 0})
        rows.extend({"mode": "readout", "ancestor": ancestor, "arm": arm, "step": 3}
                    for arm in ("fresh_harmonic", "proper_k8_r2", "predictable_coefficient"))
    require(model in rows and config["execution_key"] == f"ndu-proper-diag-88bf-{PROTOCOL[:12]}-{rows.index(model):02d}",
            "Unregistered, changed or substituted logical task")
    completed = config["step"] - 1 if config["mode"] == "step" else config["step"]
    require(bool(config["controller_predecessor_admission"]) == bool(completed)
            and bool(config["controller_cohort_gate"]) == (config["mode"] == "readout")
            and config["kernel_source"] == config["expected_parent"]["original_notebook_ref"] + "/1"
            and config["expected_parent"]["original_notebook_version"] == 1,
            "Wrong private source version or controller-receipt phase")
    require(hashlib.sha256(controller_bytes(config["cold_helper"])).hexdigest() == COLD_HELPER,
            "Cold-input helper is not the reviewed exact operational source")
    for key in ("controller_predecessor_admission", "controller_cohort_gate"):
        if config[key] is not None:
            controller_bytes(config[key])
    return config


def verify_archived_tree(raw, archive_name, prefix, count, pin, transport):
    path = transport.regular(raw, "inputs/" + archive_name)
    require(sha(path) == pin, "Retained source archive differs")
    target = raw / "inputs" / prefix
    rows = complete_inventory(target, transport)
    with tarfile.open(path, "r:gz") as stream:
        members = stream.getmembers(); expected = []
        require(len(members) == count, "Source archive member population differs")
        for member in members:
            relative = PurePosixPath(member.name).relative_to(prefix).as_posix()
            transport.safe_name(relative); require(member.isfile(), "Nonregular sealed source member")
            original = stream.extractfile(member).read(); actual = transport.regular(target, relative)
            require(actual.read_bytes() == original, "Extracted sealed source differs from its original archive")
            expected.append({"path": relative, "bytes": len(original), "sha256": hashlib.sha256(original).hexdigest()})
    require(rows == sorted(expected, key=lambda r: r["path"]), "Extracted source gained or lost a member")
    return target


def load_science(study):
    source = study / "source"; sys.dont_write_bytecode = True; sys.path.insert(0, str(source))
    c = importlib.import_module("paired_diagnostic_contract_v1")
    a = importlib.import_module("paired_diagnostic_admission_v1")
    for module in (c, a):
        require(Path(module.__file__).resolve().parent == source.resolve(), "A different diagnostic source was already imported")
    protocol = c.read_protocol(study / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json", PROTOCOL)
    a.verify_source(source / "PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json", protocol)
    a.admit_qualification(study / "inputs/qualification", protocol)
    require(protocol["source_manifest_sha256"] == SOURCE and sha(study / "EXECUTION_PLAN.json") == PLAN
            and sha(source / "run_paired_diagnostic_v1.py") == RUNNER and "torch" not in sys.modules,
            "Different science source/plan or neural work in pure collection")
    return c, a, protocol


def verify_cold_reference(raw, config, c, a, protocol, task, transport):
    read = lambda name: transport.read_json(transport.regular(raw, name))
    parent = config["expected_parent"]; reference = raw / "ORIGINAL_INPUT_REFERENCE"
    wanted = parent["registered_working_artifacts"]
    require(a.artifact_index(wanted) == parent["registered_working_artifacts_sha256"], "Original working-artifact identity changed")
    for name in ("ARCHIVE_MANIFEST.json", "hepta-execution-manifest.json", "PROVIDER_INTENT.json", "PAIRED_RESULT.json"):
        expected = next(row for row in wanted if row["path"] == name); path = transport.regular(reference, name)
        require(path.stat().st_size == expected["bytes"] and sha(path) == expected["sha256"], "Original input reference bytes differ")
    require(transport.read_json(reference / "WORKING_ARTIFACTS.json") == wanted
            and sha(transport.regular(reference, "COMPLETE_TREE.json")) == parent["complete_tree_sha256"],
            "Original complete input raw index or artifact population differs")
    index = transport.read_json(reference / "COMPLETE_TREE.json")
    indexed = {r["path"]: r for r in index["files"]}
    require(len(indexed) == len(index["files"]) and index["index_excludes_only_itself"] is True
            and index["failure_prefix_files_filtered"] is False
            and indexed[parent["checkpoint_member"]]["sha256"] == parent["checkpoint_file_sha256"]
            and indexed[parent["checkpoint_member"]]["bytes"] == parent["checkpoint_bytes"]
            and indexed["scientific_result/TASK.json"]["sha256"] == parent["original_task_sha256"],
            "Original checkpoint/TASK provenance differs")
    mount = read("MOUNT_OBSERVATION.json"); selected = read("SELECTED_MOUNT_INVENTORY.json")
    require(mount["inventory_complete"] is True and mount["symlinks_special_files_or_read_errors"] == []
            and selected["all_selected_regular_files"] == wanted and selected["unexpected_files"] == [],
            "Mount enumeration was incomplete, unreadable or contained unexpected selected files")
    prefix = PurePosixPath(selected["selected_mount"]).relative_to("/kaggle/input")
    projected = [{**row, "path": (prefix / row["path"]).as_posix()} for row in wanted]
    actual = mount["all_input_regular_files"]
    require(len({r["path"] for r in actual}) == len(actual)
            and all(row in actual for row in projected)
            and mount["all_input_regular_bytes"] == sum(r["bytes"] for r in actual), "Full input mount accounting differs")
    cold_path = transport.regular(raw, "COLD_INPUT_ADMISSION.json"); cold = read("COLD_INPUT_ADMISSION.json")
    accepted = a.admit_cold_transport(cold_path, sha(cold_path), protocol, PROTOCOL, task, parent)
    require(accepted == task["cold_transport_admission"] and cold["actual_all_input_mount_bytes"] == mount["all_input_regular_bytes"]
            and (raw / "scientific_result/ADMISSION_INPUTS/COLD_INPUT_ADMISSION.json").read_bytes() == cold_path.read_bytes(),
            "Scientific cold admission differs from its actual original input phase")
    storage = read("REFERENCE_INPUT_STORAGE.json")
    archive = transport.read_json(reference / "ARCHIVE_MANIFEST.json")
    reconstructed = [{"path": "COMPLETE_ORIGINAL.tar.gz", "bytes": archive["archive_bytes"], "sha256": archive["archive_sha256"]}]
    reconstructed += [{**r, "path": "raw/" + r["path"]} for r in index["files"]]
    index_path = reference / "COMPLETE_TREE.json"
    reconstructed.append({"path": "raw/COMPLETE_TREE.json", "bytes": index_path.stat().st_size, "sha256": sha(index_path)})
    require(storage["verified_parent_reconstruction_files"] == sorted(reconstructed, key=lambda r: r["path"])
            and storage["verified_parent_reconstruction_bytes"] == sum(r["bytes"] for r in reconstructed)
            and storage["input_mount_inventory_complete"] is True
            and storage["mounted_input_regular_bytes"] == storage["known_input_regular_bytes_lower_bound"]
                == mount["all_input_regular_bytes"]
            and storage["only_verified_original_parent_inputs_excluded_from_new_export"] is True
            and storage["parent_complete_retention_is_independent"] is True,
            "Referenced original reconstruction was filtered or its storage charge changed")
    completed = config["step"] - 1 if config["mode"] == "step" else config["step"]
    if completed:
        packet = config["controller_predecessor_admission"]
        for name in ("inputs/consumed_predecessor/ADMITTED_TASK.json", "scientific_result/INPUT_PREDECESSOR/ADMITTED_TASK.json"):
            require(transport.regular(raw, name).read_bytes() == controller_bytes(packet), "Original controller admission bytes differ")
        previous, _, _ = a.admit_predecessor(raw / "inputs/consumed_predecessor", packet["sha256"], protocol,
                                           PROTOCOL, config["ancestor"], config["arm"], completed)
        require(previous["transport_parent"] == parent, "Consumed checkpoint is not the same admitted immediate predecessor")
        admitted = json.loads(controller_bytes(packet))
        require(admitted["provider_binding"]["request_id"] == config["parent_provider_request_id"], "Different provider parent request")
    else:
        require(parent == protocol["initial_transport_anchors"][config["ancestor"]]
                and parent["original_provider_request_id"] == config["parent_provider_request_id"], "Different original initial anchor")
    if config["mode"] == "readout":
        for name in ("inputs/COHORT_READY.json", "scientific_result/COHORT_READY.json"):
            require(transport.regular(raw, name).read_bytes() == controller_bytes(config["controller_cohort_gate"]),
                    "Original complete-cohort controller receipt bytes differ")
    return {"cold_input_admission_sha256": sha(cold_path), "original_input_reference_verified": True,
            "mounted_input_bytes": mount["all_input_regular_bytes"],
            "verified_parent_reconstruction_bytes": storage["verified_parent_reconstruction_bytes"],
            "controller_receipt_channel_and_archive_checkpoint_channel_separately_verified": True}


def scientific_admission(raw, config, result, transport):
    if not result["scientific_exit_succeeded"]:
        return {"scientific_files_qualified": False, "scientific_optimizer_updates": None,
                "no_zero_update_inference_from_missing_success_receipt": True}
    require(result["scientific_process_started"] is True and result["scientific_returncode"] == 0
            and result["scientific_timeout"] is False and "envelope_exception" not in result, "Contradictory scientific exit")
    require(transport.read_json(transport.regular(raw, "ORIGINAL_CONFIG.json")) == config, "Retained original CONFIG changed")
    study = verify_archived_tree(raw, "SEALED_STUDY.tar.gz", "paired-diagnostic-v1", 17, STUDY, transport)
    c, a, protocol = load_science(study)
    verify_archived_tree(raw, "SEALED_BASE.tar.gz", "temporal-logmass-v2", 79, c.BASE_ARCHIVE, transport)
    qualified = verify_archived_tree(raw, "SEALED_QUALIFIED_ESTIMATOR.tar.gz", "paired-global-qualification-v1", 12,
                                     c.QUALIFICATION_ARCHIVE, transport)
    a.verify_frozen_estimator(qualified / "source")
    require(sha(transport.regular(raw, "operations/paired_diagnostic_cold_input_v1.py")) == COLD_HELPER,
            "Actual cold-input source differs")
    task, science = a.verify_task(raw / "scientific_result", result["original_task_sha256"], protocol, PROTOCOL)
    require(all(task[k] == config[k] for k in ("execution_key", "logical_task_id", "mode", "ancestor", "arm", "step")),
            "Different original scientific task")
    cold = verify_cold_reference(raw, config, c, a, protocol, task, transport)
    require("torch" not in sys.modules, "Pure-file scientific verification imported Torch")
    return {"scientific_files_qualified": True, "task_sha256": result["original_task_sha256"],
        "logical_task_id": task["logical_task_id"], "counts": task["counts"], **cold,
        "scientific_optimizer_updates": task["counts"]["optimizer_updates"], "sealed_verify_task_executed_generator": False}
