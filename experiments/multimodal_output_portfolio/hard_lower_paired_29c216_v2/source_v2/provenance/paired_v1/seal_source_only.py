"""Create-only source metadata/AST/ZIP freeze. Never import the candidate.

This builder is permitted source preparation, not a mathematical experiment,
installer, actual normal, model/codec/native invocation or target reader.
"""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import os
import zipfile

PROFILE = "ndu.mm4.hard-lower.paired-once.v1"
LOWER = "2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479"
BASE = "128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
PUBLIC = "170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d"
REMOTE = "/home/qian-qi/work/ndu-hard-lower-paired-29c21622-20261227-v1"
KEY = "ndu-hard-lower-paired-first-29c21622-20261227-v1"
MAX_SOURCE = 8 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def raw_json(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def keep(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError("Complete source-only byte readback")
    return pin(raw)


def save(path, value):
    return keep(path, raw_json(value))


def resource_limits():
    # This metadata is independently checked below against the AST constants;
    # do not import or call hl_contract.limits while preparing source.
    return {
        "math_per_arm": {"wall_seconds": 1100, "cpu_soft_hard": [1150, 1200],
            "address_space_bytes": 2 << 30, "logical_unique_raw_bytes": 8 << 30,
            "evidence_disk_bytes": 2 << 30, "metadata_bytes": 32 << 20},
        "readback_per_arm": {"wall_seconds": 700, "cpu_soft_hard": [600, 650],
            "address_space_bytes": 2 << 30, "archive_bytes": 9 << 28},
        "outer": {"wall_seconds": 3700, "normal_timeout_seconds": 3800,
            "normal_cgroup_memory_max_bytes": 3 << 30,
            "cpu_soft": 90, "cpu_hard_before_last_fork": 1250,
            "cpu_hard_after_last_fork": 120, "address_space_soft_bytes": 512 << 20,
            "address_space_hard_before_last_fork": 2 << 30,
            "address_space_hard_after_last_fork": 512 << 20,
            "required_free_disk_bytes": 12 << 30, "child_log_cap_per_stream": 1 << 20},
        "native_separate_process": {"cpu_soft_hard": [20, 25],
            "address_space_bytes": 128 << 20, "command_seconds": 5,
            "accumulated_IO_seconds": 60},
        "cpu600_art96_cloud_profile_admitted": False,
        "limits_are_caps_not_measured_consumption": True}


def simple_literal(node):
    # Only JSON-like literals and integer left shifts in a constant assignment.
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.LShift):
        left, right = simple_literal(node.left), simple_literal(node.right)
        if type(left) is not int or type(right) is not int or not 0 <= right <= 40:
            raise ValueError("Bounded source resource constant")
        return left << right
    return ast.literal_eval(node)


def main(a):
    root, canonical = Path(a.root), Path(a.canonical)
    if root.resolve() != canonical.resolve():
        raise ValueError("One physical source root and canonical project symlink")
    for name in ("SOURCE_MANIFEST.json", "SOURCE_ONLY.zip", "HANDOFF.json", "STATIC_CHECK.json"):
        if (root / name).exists():
            raise FileExistsError("Do not overwrite a frozen package: " + name)

    copies = json.loads((root / "metadata/INHERITED_ORIGINS.json").read_bytes())["copies"]
    inherited = []
    for item in copies:
        wanted = {k: item[k] for k in ("bytes", "sha256")}
        actual = pin((root / item["destination"]).read_bytes())
        original = pin(Path(item["source"]).read_bytes())
        if actual != wanted or original != wanted:
            raise ValueError("Inherited source or original changed: " + item["destination"])
        inherited.append({"name": item["destination"], **actual,
                          "original_source_same_bytes": True})
    for directory, expected in (("dependencies/base", BASE), ("dependencies/lower", LOWER)):
        path = root / directory / "SOURCE_MANIFEST.json"
        raw = path.read_bytes()
        if pin(raw)["sha256"] != expected:
            raise ValueError("Whole inherited source manifest")
        for name, wanted in json.loads(raw)["files"].items():
            if pin((path.parent / name).read_bytes()) != wanted:
                raise ValueError("Whole inherited member: " + directory + "/" + name)
    pure_pins = json.loads((root / "provenance/lower_pure_actual/PINS.json").read_bytes())
    for name, wanted in pure_pins.items():
        if pin((root / "provenance/lower_pure_actual" / name).read_bytes()) != wanted:
            raise ValueError("Already completed pure qualification original: " + name)
    save(root / "metadata/INHERITANCE_CHECK.json", {
        "schema": "ndu.mm4.hard-lower.source-inheritance-check.v1",
        "files": inherited, "full_base_manifest": BASE, "full_lower_manifest": LOWER,
        "actual_lower_prerequisite_files": pure_pins,
        "scope": "full bytes only; no candidate imports or numerical replay"})

    contract_ast = ast.parse((root / "source/hl_contract.py").read_bytes())
    constants = {node.targets[0].id: simple_literal(node.value)
                 for node in contract_ast.body
                 if isinstance(node, ast.Assign) and len(node.targets) == 1
                 and isinstance(node.targets[0], ast.Name)}
    expected_constants = {
        "PROFILE": PROFILE, "LOWER_SOURCE": LOWER, "BASE_SOURCE": BASE, "PUBLIC_SOURCE": PUBLIC,
        "SOURCE_BYTES_CAP": 8 << 20, "FILE_CAP": 32 << 20, "METADATA_CAP": 32 << 20,
        "RAW_UNIQUE_CAP": 8 << 30, "EVIDENCE_DISK_CAP": 2 << 30,
        "ARM_ARCHIVE_CAP": 9 << 28, "MAX_ENTRIES": 24000,
        "MAX_ARCHIVE_MEMBERS": 100000, "MATH_WALL": 1100,
        "MATH_CPU": (1150, 1200), "READBACK_WALL": 700,
        "READBACK_CPU": (600, 650), "CHILD_AS": 2 << 30,
        "OUTER_WALL": 3700, "NORMAL_WALL": 3800, "NORMAL_MEMORY": 3 << 30,
        "OUTER_CPU_SOFT": 90, "OUTER_INHERITED_CPU_HARD": 1250,
        "OUTER_FINAL_CPU_HARD": 120, "OUTER_AS": 512 << 20,
        "FREE_DISK": 12 << 30, "CHILD_LOG_CAP": 1 << 20,
        "SOURCE_INSTALL_WALL": 60, "SOURCE_INSTALL_CPU": (40, 45),
        "SOURCE_INSTALL_AS": 256 << 20, "ROG_ROOT": REMOTE, "NORMAL_KEY": KEY}
    if any(constants[name] != value for name, value in expected_constants.items()):
        raise ValueError("Explicit source resource/count template values differ")

    protocol = {
        "schema": "ndu.mm4.hard-lower.paired-protocol.v1", "profile": PROFILE,
        "state": "SOURCE_ONLY_NOT_EXECUTED", "cohort": {
            "original_ordinals": [2, 3], "episodes": ["P18_08", "P31_06"],
            "stage": "previously-exposed-development", "public_binding_sha256": PUBLIC,
            "N7_or_future_holdout_access": False},
        "inherited_base_source": BASE, "inherited_lower_source": LOWER,
        "entry": "source/run_pair.py", "installer": "executor/prepare_install.py",
        "same_original_58_array_checkpoint": True, "original_shared_BEFORE_only": True,
        "step": {"numerator": "1", "denominator": "16"},
        "normalization": "each original block g/max(abs(g)); zero block stays zero",
        "proposal": "original simultaneous projection; boxes4 except modal_drive16",
        "arms": {
            "joint": {"active_new_blocks": 11, "objective": "fixed lower recursive NDU",
                "independent_before_gradient": True, "hard_endpoint_calls": [1491, 1491],
                "lower_providers": [18, 18], "LINEARIZE": 32, "VJP": 8,
                "hard_bundles": 96, "hard_payloads": 384},
            "direct": {"active_new_blocks": 8, "fixed_training_mask": 15,
                "objective": "per-row lower minus static15 then context CE",
                "independent_before_gradient": True, "hard_endpoint_calls": [749, 749],
                "lower_providers": [2, 2], "LINEARIZE": 0, "VJP": 0,
                "hard_bundles": 64, "hard_payloads": 256,
                "frozen_blocks": ["modal_drive", "critic_weight", "critic_bias"]}},
        "inputs_calls_per_arm": 65, "checkpoint_calls_per_arm": 61,
        "recorder_total_success_path": 4732,
        "lower_inner_calls_success_path": 200, "native_nonstderr_callbacks": 167,
        "hard_payloads_total": 640, "codec_decodes_total_with_public": 1296,
        "new_private_target_source_reads": 0, "old_export_reads_per_arm": 3,
        "new_foundation_encoder_calls": 0, "new_FD_LP_line_search_terminal_qualification_calls": 0,
        "frozen_definition_transfer": "Joint BEFORE definition only, after complete Joint all-return readback",
        "fixed_preferences_gate": "actual coefficients/weights/increments/current-fee words; old weights alone insufficient",
        "success_does_not_require_positive_gain": True, "automatic_adoption": False,
        "automatic_retry": False, "resource_limits": resource_limits(),
        "actual_job_id": None, "actual_source_installation": None,
        "root_review_and_actual_publication_required": True}
    save(root / "PROTOCOL.json", protocol)
    binding = {"schema": "ndu.mm4.hard-lower.root-run-binding.v1", "profile": PROFILE,
        "source_manifest_sha256": None, "normal_key": KEY,
        "output_root": REMOTE + "/first_paired_v1",
        "publication": {"commit": None, "source_manifest_sha256": None,
            "root_review": {"path": REMOTE + "/controls/ROOT_SOURCE_REVIEW.json",
                            "bytes": None, "sha256": None}},
        "resource_limits": resource_limits(), "stage": "previously-exposed-development",
        "no_retry": True, "automatic_adoption": False}
    save(root / "templates/ROOT_RUN_BINDING.template.json", binding)
    save(root / "templates/ROOT_SOURCE_REVIEW.template.json", {
        "schema": "ndu.mm4.hard-lower.root-source-review.v1", "source_manifest_sha256": None,
        "source_review_passed": False, "scientific_start_authorized_by_root": False,
        "reviewer": None, "actual_source_preparation": None, "actual_dependency_and_resource_checks": None,
        "template_not_an_authorization": True})
    save(root / "templates/NORMAL_REQUEST.template.json", {
        "host": "rog", "executable": "/usr/bin/python3.14",
        "args": ["-I", "-B", "-u", REMOTE + "/source_package/source/run_pair.py",
            "--root", REMOTE + "/source_package", "--source-sha", "<SOURCE_MANIFEST_SHA256>",
            "--binding", REMOTE + "/controls/ROOT_RUN_BINDING.json",
            "--binding-sha", "<ROOT_RUN_BINDING_SHA256>", "--output", REMOTE + "/first_paired_v1"],
        "cwd": REMOTE, "idempotency_key": KEY, "cpu_quota_percent": 100,
        "memory_max_bytes": 3 << 30, "nice": 15, "timeout_seconds": 3800})
    save(root / "templates/SOURCE_INSTALL_REQUEST.template.json", {
        "host": "rog", "executable": "/usr/bin/python3.14",
        "args": ["-I", "-B", "-u", REMOTE + "/incoming/prepare_install.py",
            "--archive", REMOTE + "/incoming/SOURCE_ONLY.zip",
            "--archive-sha", "<SOURCE_ONLY_ZIP_SHA256>", "--archive-bytes", "<SOURCE_ONLY_ZIP_BYTES>",
            "--source-sha", "<SOURCE_MANIFEST_SHA256>",
            "--destination", REMOTE + "/source_package",
            "--report-dir", REMOTE + "/source_install_once_v1"],
        "cwd": "/home/qian-qi/work", "idempotency_key": "ndu-hard-lower-paired-source-only-29c21622-20261227-v1",
        "cpu_quota_percent": 100, "memory_max_bytes": 256 << 20, "nice": 15,
        "timeout_seconds": 90})
    save(root / "templates/EXPECTED_ACTUAL_OUTPUTS.json", {
        "not_existing_actual_pins": True,
        "normal_originals": ["REQUEST", "START", "STATUS", "LOGS", "complete stdout", "complete stderr"],
        "outer": ["RECEIPT.json", "CONTROL.original.zip", "CONTROL_ARCHIVE_READBACK.json"],
        "each_arm_math": ["ADMISSION.json", "ENVIRONMENT_BEFORE.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
            "LOADED_FILES_BEFORE.json", "LOADED_FILES_AFTER.json", "BEFORE_WORDS.json", "FIXED_FEES.json",
            "HARD_BEFORE.json", "HARD_AFTER.json", "LOWER_BEFORE.json", "LOWER_AFTER.json",
            "NEW11_BEFORE.npz", "NEW11_AFTER.npz", "GRADIENTS_NEW11.npz", "DIRECTIONS_NEW11.npz",
            "ALL_HARD_PAYLOAD_COMPARISONS.json", "RESULT.json", "PROCESS.json", "evidence/INDEX.json",
            "every referenced blob/entry/seal/comparison"],
        "Joint_additional": ["FROZEN_LOWER_EXPORT.json", "BINDING_RETURN.json"],
        "Direct_additional": ["JOINT_DEFINITION_RECEIVED.original.json", "JOINT_READBACK_RECEIVED.original.json"],
        "each_arm_reader": ["READBACK_RESULT.json", "READBACK_JOURNAL.jsonl", "ARCHIVE_READBACK.json",
            "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "MATH_CHILD_CONTROL.original.json", "complete arm original.zip"],
        "all_failed_prefixes_and_original_errors_required": True,
        "readback_success_does_not_change_failed_math_status": True})

    syntax = []
    for path in sorted(root.rglob("*.py")):
        raw = path.read_bytes(); name = path.relative_to(root).as_posix()
        node = ast.parse(raw, filename=name)
        compile(node, name, "exec", dont_inherit=True)
        syntax.append({"name": name, **pin(raw), "AST_compile_only": True})
    save(root / "STATIC_CHECK.json", {
        "schema": "ndu.mm4.hard-lower.paired-source-check.v1", "AST_compile_only": syntax,
        "inherited_copies": len(inherited), "pure_actual_originals": len(pure_pins),
        "resource_literals_compared_without_import": expected_constants,
        "count_peer_scope": "limited inherited-path decomposition only; new outer peer pending",
        "candidate_imports": 0, "candidate_functions": 0, "scientific_runs": 0,
        "new_private_target_reads": 0, "remote_or_Git_actions": 0})
    payloads = {p.relative_to(root).as_posix(): pin(p.read_bytes())
                for p in sorted(root.rglob("*")) if p.is_file()}
    if len(payloads) + 1 > 512 or sum(x["bytes"] for x in payloads.values()) > MAX_SOURCE - (256 << 10):
        raise ValueError("Complete bounded source package")
    if any(Path(name).suffix in (".pyc", ".so") or "__pycache__" in Path(name).parts for name in payloads):
        raise ValueError("No unrecorded compiled candidate artifact")
    manifest = {"schema": "ndu.mm4.hard-lower.paired-source-manifest.v1",
        "profile": PROFILE, "state": "SOURCE_ONLY_NOT_EXECUTED", "files": payloads,
        "unchanged_base_source_manifest_sha256": BASE,
        "unchanged_lower_source_manifest_sha256": LOWER}
    manifest_pin = save(root / "SOURCE_MANIFEST.json", manifest)
    all_members = dict(payloads); all_members["SOURCE_MANIFEST.json"] = manifest_pin
    with zipfile.ZipFile(root / "SOURCE_ONLY.zip", "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(all_members):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100444 << 16
            z.writestr(info, (root / name).read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with (root / "SOURCE_ONLY.zip").open("rb") as f:
        os.fsync(f.fileno())
    with zipfile.ZipFile(root / "SOURCE_ONLY.zip") as z:
        if z.namelist() != sorted(all_members):
            raise ValueError("Whole frozen package members")
        for name, wanted in all_members.items():
            if pin(z.read(name)) != wanted:
                raise ValueError("Complete source ZIP EOF/CRC/SHA")
    archive_raw = (root / "SOURCE_ONLY.zip").read_bytes()
    archive_pin = pin(archive_raw)
    persistent = Path(a.persistent_zip)
    keep(persistent, archive_raw)
    handoff = {
        "schema": "ndu.mm4.hard-lower.paired-source-handoff.v1", "profile": PROFILE,
        "status": "FROZEN_SOURCE_ONLY_NOT_EXECUTED", "canonical_root": str(canonical),
        "physical_root": str(root.resolve()), "source_manifest": manifest_pin,
        "source_payload_members": len(payloads), "archive_members": len(all_members),
        "complete_source_bytes": sum(x["bytes"] for x in all_members.values()),
        "source_archive": {"path": str(canonical / "SOURCE_ONLY.zip"), **archive_pin},
        "persistent_source_archive": {"path": str(persistent), **archive_pin},
        "complete_source_archive_readback": True,
        "entry": "source/run_pair.py", "installer": "executor/prepare_install.py",
        "installer_pin": payloads["executor/prepare_install.py"],
        "AST_compile_only_count": len(syntax), "candidate_imports_functions_scientific_runs": 0,
        "same_old_development_cohort": ["P18_08", "P31_06"],
        "old_23_kernel_before58_and_fees_unchanged": True,
        "joint11_direct8_fixed_mask15_independent_step": "1/16",
        "successful_path_counts": {"Recorder": 4732, "LINEARIZE": 32, "VJP": 8,
            "lower_provider": 40, "lower_inner_calls": 200, "hard_payloads": 640,
            "public_decode": 16, "hard_codec_decode": 1280, "old_target_export_reads": 6,
            "new_private_target_source_reads": 0, "new_foundation_encoder_calls": 0},
        "pure8_prerequisite": {"job_id": "1a2b9b2e7aa-49c7-1876", "new_runs": 0,
            "archive": pure_pins["fixed_eight_first_v1.ORIGINALS.original.zip"]},
        "resource_limits": resource_limits(),
        "remaining_actual_admission": ["independent full new-outer source review", "root publication/source review",
            "create-only source installation", "actual root binding and exact old ROG inputs/environment",
            "actual12GiB free space and accepted3800s/3GiB normal contract", "root sole scientific START"],
        "actual_results_or_gain": None, "automatic_adoption_or_retry": False,
        "N7_or_holdout_access": False, "root_is_sole_Git_and_scientific_writer": True}
    handoff_pin = save(root / "HANDOFF.json", handoff)
    keep(Path(a.persistent_handoff), (root / "HANDOFF.json").read_bytes())
    for name in all_members:
        (root / name).chmod(0o444)
    print(json.dumps({"handoff": handoff_pin, "source_manifest": manifest_pin,
                      "archive": archive_pin, "payloads": len(payloads),
                      "AST_compile_only": len(syntax), "scientific_runs": 0}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("root", "canonical", "persistent-zip", "persistent-handoff"):
        parser.add_argument("--" + key, required=True)
    main(parser.parse_args())
