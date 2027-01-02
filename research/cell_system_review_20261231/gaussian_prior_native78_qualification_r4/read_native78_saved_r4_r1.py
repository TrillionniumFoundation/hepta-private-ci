"""Independent saved native78 R4 review. No saved program, oracle or native code runs."""
import time
START = time.monotonic()
CPU_START = time.process_time()
import signal
import resource
import sys
import os
import json
import hashlib
import math
import re
import stat
import struct
import io
import zipfile
import zlib
import traceback
from pathlib import Path, PurePosixPath

CHECKS = 0
OUT = None
WRITTEN = 0
UNCOMPRESSED = 0
DECODED_MEMBERS = 0
MiB = 1 << 20
GOOD = 17648
CORE_REFUSALS = (0xFFFFFFFF, 0xFFFFFFFD, 0xFFFFFFFC)
REPOSITORY = 'TrillionniumFoundation/hepta-private-ci'
WORKFLOW = '.github/workflows/hepta-gaussian-prior-native-r4.yml'
COMPILER_COMMIT = 'dc7c2d68440cc030426054e19665b6f20a85290a'
LIMITS = {'cpu_soft_hard_seconds': [30, 35], 'address_space_bytes': 536870912, 'reader_wall_seconds': 60, 'outer_timeout_seconds': 70, 'outer_kill_wait_seconds': 5, 'outer_archive_bytes_cap': 67108864, 'all_unique_decoded_payload_bytes_cap': 134217728, 'archive_entry_count_cap': 2048, 'single_member_bytes_cap': 33554432, 'single_json_or_jsonl_bytes_cap': 8388608, 'output_file_bytes_cap': 8388608, 'complete_stdout_stderr_each_bytes_cap': 4194304, 'automatic_retries': 0, 'child_processes_created_by_reader': 0}
ORIGINAL_PLAN = {'bytes': 12566, 'sha256': '1bde0090869431f8f0055b1d0023ae6527e156b03fb8ea1e1c2627ced8a1a569'}
ORIGINAL_ARCHIVE = {'bytes': 44854420, 'sha256': '8d942816a91639019577a12a88549d454df46009217c29922007c645ffc5a453'}
NESTED = {'compile': {'bytes': 454447, 'sha256': 'f4de40435612f5edb05e47281eaaaff7c105bddc1029c3a3c0aecfbd099c0e5f', 'members': 15, 'expanded_bytes': 452601}, 'native': {'bytes': 12668341, 'sha256': '06239a5f8a8c3553366811e21b4a2d9a776d2ac2a551db150b34d1d599cad660', 'members': 168, 'expanded_bytes': 12647175}, 'accepted_reference': {'bytes': 9002077, 'sha256': '8f3c808950bc463b85822795880208beec1f29e8fe06e721b57977dc96938590', 'members': 167, 'expanded_bytes': 8981657}}
CONTROL_MANIFEST = {'bytes': 7998, 'sha256': '6cd213b0b2a0d2a5d92e8f0af4adf4be3c33c8cc5713d6a7b426731609c140d4'}
ORIGINAL_CORE = {'bytes': 62809, 'sha256': '6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4'}
RUNTIME_PROTOCOL = {'bytes': 11593, 'sha256': '4fb8c63bdf571d21b02429da6054c55a77be6951715869bd7f77cf5a2a89108d'}
ORIGINAL_ELF = {'bytes': 76696, 'sha256': '86ee62c3521daa978c0d96d1303b6ea768cdbdb5a26902f35c452fa332509f1c'}
ORIGINAL_CANONICAL = {'bytes': 145702, 'sha256': 'bb6231d6370a82017deef92c1e82c1b7d39e5e82d5c45f0b46f3ea3fa4c75424'}
ELF_EXPORTS = ['add64', 'f0', 'gm_history_valid', 'gm_sum_valid', 'gm_term', 'gp_div_normal', 'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam']
SCALAR_EXPORTS = ['add64', 'gm_history_valid', 'gm_sum_valid', 'gm_term', 'gp_div_normal', 'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam']
COMPILE_CALL_COUNTS = {'assemble_program': 1, 'build_program_machine': 0, 'compile_program_machine': 1, 'emit_program_machine': 2, 'verify_program': 6}
ORIGINAL_STAGE_LIMITS = {'compile': {'address_space_bytes': 2147483648, 'cgroup_memory_bytes': 2147483648, 'cpu_soft_hard_seconds': [180, 190], 'entry': 'source/compile_stage.py', 'max_artifact_bytes': 67108864, 'outer_timeout_seconds': 315, 'wall_trigger_seconds': 300}, 'native': {'address_space_bytes': 536870912, 'cgroup_memory_bytes': 2147483648, 'cpu_soft_hard_seconds': [60, 65], 'entry': 'source/native_stage.py', 'max_artifact_bytes': 67108864, 'outer_timeout_seconds': 120, 'wall_trigger_seconds': 90}}
JOB_STEPS = [(1, 'Set up job'), (2, 'Record original Actions identity'), (3, 'Checkout the exact reviewed capsule and workflow'), (4, 'Checkout only fixed official compiler inputs'), (5, 'Select the fixed interpreter version'), (6, 'Download the one independently accepted original reference artifact'), (7, 'Freeze actual environment and exact single-run request'), (8, 'Compile once and execute the frozen 78 native calls once'), (9, 'Preserve original complete or partial evidence'), (10, 'Record status before immutable upload'), (11, 'Upload immutable original evidence even after failure'), (12, 'Require every original qualification and custody step'), (22, 'Post Select the fixed interpreter version'), (23, 'Post Checkout only fixed official compiler inputs'), (24, 'Post Checkout the exact reviewed capsule and workflow'), (25, 'Complete job')]


def need(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise ValueError(message)


def expire(signum, frame):
    raise TimeoutError("original saved-reader wall budget")


def pairs(items):
    result = {}
    for name, value in items:
        if name in result:
            raise ValueError("duplicate JSON key")
        result[name] = value
    return result


def reject_constant(value):
    raise ValueError("non-finite JSON constant")


def obj(raw):
    need(type(raw) in (str, bytes) and len(raw) <= 8 * MiB, "bounded JSON object input")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def pinned(data, wanted, label):
    need(type(wanted) is dict and set(wanted) == {"bytes", "sha256"}, label + ": pin shape")
    need(type(wanted["bytes"]) is int and wanted["bytes"] >= 0, label + ": byte type")
    need(type(wanted["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", wanted["sha256"]) is not None,
         label + ": SHA shape")
    need(pin(data) == wanted, label + ": full bytes")


def read_regular(path, cap):
    path = Path(path)
    first = path.lstat()
    need(stat.S_ISREG(first.st_mode) and not path.is_symlink(), "regular original input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need((first.st_dev, first.st_ino) == (before.st_dev, before.st_ino), "opened original identity")
        need(0 <= before.st_size <= cap, "bounded original input")
        data = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(data) == before.st_size and len(data) <= cap, "whole original input")
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         "original input unchanged while read")
    return data


def relative(name):
    need(type(name) is str and 0 < len(name) <= 512 and "\\" not in name, "bounded path")
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p) == name and
         all(part not in ("", ".", "..") for part in p.parts), "canonical relative path")
    return name


def zip_map(raw, cap_members, stored=False):
    global UNCOMPRESSED, DECODED_MEMBERS
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        DECODED_MEMBERS += len(rows)
        need(DECODED_MEMBERS <= 2048, "aggregate bounded original archive member count")
        need(0 < len(rows) <= cap_members, "bounded ZIP member count")
        need(len({v.filename for v in rows}) == len(rows), "unique ZIP members")
        UNCOMPRESSED += sum(v.file_size for v in rows)
        need(UNCOMPRESSED <= 128 * MiB, "combined outer and inner uncompressed budget")
        for row in rows:
            relative(row.filename)
            kind = stat.S_IFMT(row.external_attr >> 16)
            need(not row.is_dir() and kind in (0, stat.S_IFREG) and
                 not row.flag_bits & 1 and 0 <= row.file_size <= 32 * MiB, "regular bounded ZIP entry")
            need(row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "known ZIP compression")
            need(not stored or row.compress_type == zipfile.ZIP_STORED, "actual original stored compression")
            data = z.read(row)  # The ZIP implementation checks the stored CRC here.
            need(len(data) == row.file_size, "complete CRC-checked ZIP member")
            result[row.filename] = data
    return result


def file_subset(files, prefix):
    return {name[len(prefix):]: data for name, data in files.items() if name.startswith(prefix)}


def complete_dictionary_manifest(files, rows, self_name):
    need(type(rows) is dict and set(files) == set(rows) | {self_name}, "closed dictionary namespace")
    for name, wanted in rows.items():
        relative(name)
        pinned(files[name], wanted, "manifest " + name)


def complete_list_manifest(files, rows, self_name):
    need(type(rows) is list and len(rows) == len({v["path"] for v in rows}), "unique list manifest")
    need(set(files) == {v["path"] for v in rows} | {self_name}, "closed list namespace")
    for row in rows:
        need(set(row) == {"path", "bytes", "sha256"}, "list manifest row shape")
        name = relative(row["path"])
        pinned(files[name], {k: row[k] for k in ("bytes", "sha256")}, "inner manifest " + name)


def save(name, value):
    global WRITTEN
    data = encode(value)
    need(WRITTEN + len(data) <= 6 * MiB, "bounded reader sidecar aggregate")
    path = OUT / relative(name)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    WRITTEN += len(data)
    return pin(data)


def fsync_output():
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def property_text(data):
    result = {}
    for line in data.decode("utf-8").splitlines():
        need("=" in line, "complete property line")
        key, value = line.split("=", 1)
        need(key not in result, "unique property name")
        result[key] = value
    return result


def finite_cost(value, maximum, label):
    need(type(value) in (int, float) and math.isfinite(value) and 0 <= value < maximum, label)


def unhex(text, limit, label):
    need(type(text) is str and len(text) <= 2 * limit and len(text) % 2 == 0 and
         re.fullmatch("[0-9a-f]*", text) is not None, label + ": canonical hexadecimal")
    return bytes.fromhex(text)


def api_body(raw):
    wrapper = obj(raw)
    need(wrapper.get("isError") is not True, "successful original API wrapper")
    value = wrapper["structuredContent"]
    if type(value.get("content")) is str:
        return obj(value["content"])
    return value


def uint(value, label, maximum=(1 << 64) - 1):
    need(type(value) is int and 0 <= value <= maximum, label)
    return value


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def original_authority(inputs, binding):
    spec = binding["original"]
    run = api_body(inputs["run"])
    jobs = api_body(inputs["jobs_full"])
    artifacts = api_body(inputs["artifacts_full"])
    need(run["id"] == spec["run_id"] == 53314664500 and
         run["run_attempt"] == spec["attempt"] == 1 and
         run["head_sha"] == spec["head_sha"] == "71e645f82782bb8ea7dcb3ed016405d93f763e12" and
         run["status"] == "completed" and run["conclusion"] == "success" and
         run["event"] == "push" and run["head_branch"] == "main" and
         run["repository"]["full_name"] == REPOSITORY and run["path"] == WORKFLOW,
         "original authoritative successful first run")
    need(jobs["total_count"] == len(jobs["jobs"]) == 1, "complete single original job")
    job = jobs["jobs"][0]
    need(job["id"] == spec["job_id"] == 165109401164 and job["run_id"] == run["id"] and
         job["run_attempt"] == 1 and job["head_sha"] == run["head_sha"] and
         job["status"] == "completed" and job["conclusion"] == "success",
         "same original job head and attempt")
    need([(row["number"], row["name"]) for row in job["steps"]] == JOB_STEPS and
         len(job["steps"]) == 16 and all(row["status"] == "completed" and
         row["conclusion"] == "success" for row in job["steps"]), "complete original sixteen steps")
    normalized = api_body(inputs["jobs"])["jobs"]
    need(len(normalized) == 1 and all(normalized[0][k] == job[k] for k in
         ("id", "name", "run_id", "status", "conclusion")), "normalized original job agrees")
    need(normalized[0]["steps"] == [{k: row[k] for k in ("name", "status", "conclusion", "number")}
         for row in job["steps"]], "normalized complete steps agree")
    need(artifacts["total_count"] == len(artifacts["artifacts"]) == 1, "complete single original artifact")
    artifact = artifacts["artifacts"][0]
    need(artifact["id"] == spec["artifact_id"] == 18474386898 and
         artifact["size_in_bytes"] == ORIGINAL_ARCHIVE["bytes"] and artifact["expired"] is False and
         artifact["digest"] == "sha256:" + ORIGINAL_ARCHIVE["sha256"] and
         artifact["name"] == spec["artifact_name"] and
         artifact["workflow_run"]["id"] == run["id"] and
         artifact["workflow_run"]["head_sha"] == run["head_sha"], "original artifact identity")
    normalized_artifacts = api_body(inputs["artifacts"])["artifacts"]
    need(len(normalized_artifacts) == 1 and all(normalized_artifacts[0][k] == artifact[k]
         for k in normalized_artifacts[0]), "normalized artifact agrees with full API")
    original_log_return = obj(inputs["job_log_tool"])
    need(original_log_return.get("isError") is False, "successful original log tool return")
    log = original_log_return["structuredContent"]["content"]
    need(type(log) is str and inputs["job_log"] == log.encode("utf-8") + b"\n",
         "saved log is exactly the complete original tool payload plus one transport LF")
    need(len(log) == 44648 and str(artifact["id"]) in log and ORIGINAL_ARCHIVE["sha256"] in log,
         "complete original log and upload artifact identity")
    return {"run_id": run["id"], "job_id": job["id"], "attempt": 1,
            "head_sha": run["head_sha"], "artifact_id": artifact["id"], "steps": 16,
            "complete_API_total_counts": [jobs["total_count"], artifacts["total_count"]],
            "job_log_characters": len(log), "saved_log_characters": len(inputs["job_log"].decode("utf-8")),
            "saved_log_exact_single_transport_LF": True}


def actions_identity(actions, binding):
    spec = binding["original"]
    expected = {"repository": REPOSITORY, "sha": spec["head_sha"], "workflow_sha": spec["head_sha"],
                "run_id": str(spec["run_id"]), "run_attempt": "1", "event_name": "push",
                "ref": "refs/heads/main", "phase": "native", "job": "qualification",
                "runner_os": "Linux", "runner_arch": "X64",
                "workflow_ref": REPOSITORY + "/" + WORKFLOW + "@refs/heads/main"}
    need(actions == expected, "exact original Actions identity")


def outer_archive(inputs, binding):
    pinned(inputs["archive"], ORIGINAL_ARCHIVE, "original R4 outer ZIP")
    full = zip_map(inputs["archive"], 875, stored=True)
    need(len(full) == 875 and UNCOMPRESSED == 44538462, "all original outer members and bytes")
    art_prefix = "hepta-gaussian-prior-native-r4-53314664500-1-artifact/"
    boot_prefix = "hepta-gaussian-prior-native-r4-53314664500-1-bootstrap/"
    art = file_subset(full, art_prefix)
    boot = file_subset(full, boot_prefix)
    need(len(art) + len(boot) == len(full) and
         set(boot) == {"START.json", "STATUS_BEFORE_UPLOAD.json"}, "two closed original roots")
    start = obj(boot["START.json"])
    need(start == {"repository": REPOSITORY, "sha": binding["original"]["head_sha"],
         "run_id": "53314664500", "run_attempt": "1", "event_name": "push", "native_calls": 0},
         "original bootstrap intent")
    status = obj(boot["STATUS_BEFORE_UPLOAD.json"])
    need(status == {"status_before_upload": "success", "sha": binding["original"]["head_sha"],
         "run_id": "53314664500", "run_attempt": "1",
         "requires_external_final_run_job_and_artifact_acceptance": True}, "bootstrap upload status")
    manifest = obj(art["ARTIFACT_MANIFEST.json"])
    actions_identity(manifest["actions"], binding)
    need(manifest["schema"] == "hepta.prior-migration.artifact-manifest.r1" and
         len(manifest["files"]) == 872, "original complete outer manifest")
    complete_dictionary_manifest(art, manifest["files"], "ARTIFACT_MANIFEST.json")
    custody = obj(art["ARTIFACT_CUSTODY.json"])
    actions_identity(custody["actions"], binding)
    need(custody["retained_failure_paths"] == [] and custody["in_job_closure_observed"] is True and
         custody["requires_external_job_and_artifact_API_identity_readback"] is True and
         custody["new_native_calls"] == 0 and custody["payload_files"] == 871 and
         custody["payload_bytes"] == sum(len(v) for k, v in art.items()
         if k not in ("ARTIFACT_CUSTODY.json", "ARTIFACT_MANIFEST.json")), "complete original custody")
    return art, {"members": len(full), "expanded_bytes": 44538462,
                 "manifest_payloads": 872, "bootstrap_files": len(boot)}


def closed_stage(art, stage):
    prefix = "stages/" + stage + "/"
    need(set(file_subset(art, prefix)) == {"STAGE_RAW.zip", "CLOSED.json"}, "closed stage namespace")
    closed = obj(art[prefix + "CLOSED.json"])
    spec = NESTED[stage]
    raw = art[prefix + "STAGE_RAW.zip"]
    pinned(raw, {k: spec[k] for k in ("bytes", "sha256")}, "original " + stage + " ZIP")
    need(closed["archive"]["archive"] == pin(raw) and
         closed["requires_original_outer_exit_zero_and_no_FAILURE"] is True, "stage closure")
    before_count = UNCOMPRESSED
    files = zip_map(raw, spec["members"], stored=True)
    need(len(files) == spec["members"] and UNCOMPRESSED - before_count == spec["expanded_bytes"],
         "complete original stage member inventory")
    rows = obj(files["ARCHIVE_MANIFEST.json"])["files"]
    complete_list_manifest(files, rows, "ARCHIVE_MANIFEST.json")
    need(closed["archive"] == {"archive": pin(raw), "members": len(files),
         "payload_files": len(files) - 1, "payload_bytes": sum(len(v) for k, v in files.items()
         if k != "ARCHIVE_MANIFEST.json"), "compression": "ZIP_STORED", "all_crc_and_hashes": True},
         "complete stage closure counts")
    pinned(files["RESULT.json"], closed["result"], "original stage result")
    need(not any("FAILURE" in n or "COUNTS_AT_FAILURE" in n for n in files), "no partial/failure stage record")
    result = obj(files["RESULT.json"])
    need(result["schema"] == "hepta.prior-migration.stage-result.r1" and
         result["stage"] == stage and result["status"] == "passed" and
         result["owner_calls"] == result["model_training"] == result["new_statistical_samples"] == 0 and
         result["formal_B3"] is False, "original finite stage scope")
    return files, result, closed



def source_and_saved_environment(art, compiled, native, inputs, binding):
    published = file_subset(art, "published_capsule/")
    frozen = file_subset(art, "frozen/")
    manifest_raw = published["CONTROL_MANIFEST_R1.json"]
    pinned(manifest_raw, CONTROL_MANIFEST, "reviewed R4 control manifest")
    manifest_api = obj(inputs["fixed_manifest"])["structuredContent"]
    workflow_api = obj(inputs["fixed_workflow"])["structuredContent"]
    need(manifest_api["content"].encode() == manifest_raw and
         manifest_api["sha"] == git_blob(manifest_raw) == "bd09817fa8cdb63b5609b81be2b0f654ce23ed50",
         "fixed commit manifest full readback")
    need(workflow_api["content"].encode() == art["published_workflow.yml"] and
         workflow_api["sha"] == git_blob(art["published_workflow.yml"]) ==
         "222eb19f6a800b3bb457c814945623fec29fc617", "fixed commit workflow full readback")
    manifest = obj(manifest_raw)
    need(manifest["repository"] == REPOSITORY and len(manifest["files"]) == 53 and
         len(published) == 54, "all published control files")
    complete_dictionary_manifest(published, manifest["files"], "CONTROL_MANIFEST_R1.json")
    additions = {"PROTOCOL_R1.private.json", "FROZEN_ENVIRONMENT_R1.private.json",
                 "inputs/REFERENCE_ACCEPTED.zip"}
    need(set(frozen) == set(published) | additions and len(frozen) == 57,
         "exact frozen namespace additions")
    need(all(frozen[name] == raw for name, raw in published.items()), "every reviewed source copied exactly")
    prototype = frozen["prototype/gaussian_prior_migration_words_r0.hepta"]
    pinned(prototype, ORIGINAL_CORE, "unchanged prior Core")
    need(git_blob(prototype) == "44e83c6b1d1ce78e4edf05e9810537a7901f6cf3", "original Core Git identity")
    protocol = obj(frozen["PROTOCOL_R1.private.json"])
    protocol_pin = pin(frozen["PROTOCOL_R1.private.json"])
    need(protocol_pin == RUNTIME_PROTOCOL and protocol["schema"] == "hepta.prior-migration.runtime.r1",
         "original actual runtime protocol")
    actions_identity(protocol["actions"], binding)
    need(protocol["execution_identity"] == protocol["actions"] and
         protocol["operation_key"] == "hepta-prior-native-r4-53314664500-1", "original actual operation key")
    expected_files = {name: pin(raw) for name, raw in frozen.items()}
    need(protocol["files"] == {name: row for name, row in expected_files.items()
         if name not in ("PROTOCOL_R1.private.json", "FROZEN_ENVIRONMENT_R1.private.json")},
         "complete runtime source pin set")
    pinned(frozen["FROZEN_ENVIRONMENT_R1.private.json"], protocol["environment"], "frozen original environment")
    env = obj(frozen["FROZEN_ENVIRONMENT_R1.private.json"])
    need(env["status"] == "observed" and env["input_before_after"] == protocol["files"] and
         env["native_calls"] == env["VM_calls"] == env["candidate_imports"] == env["new_samples"] == 0 and
         env["official_function_entries"] == [], "original environment-only preparation")
    need(art["probe/FROZEN_ENVIRONMENT_R1.private.json"] == frozen["FROZEN_ENVIRONMENT_R1.private.json"],
         "same original environment observation")
    env_plan = obj(art["control/ENVIRONMENT_PLAN.private.json"])
    need(env_plan["files"] == protocol["files"] and
         env_plan["compiler_source_root"] == protocol["compiler_source_root"], "exact environment input plan")
    for stage, raw in (("compile", compiled), ("native", native)):
        for name in ("SOURCE_BEFORE.private.json", "SOURCE_AFTER.private.json"):
            need(obj(raw[name]) == expected_files, "full original source guard " + stage + "/" + name)
    need(obj(art["saved_reader/SOURCE_BEFORE.private.json"]) == expected_files,
         "original in-job reader source observation")
    official = file_subset(art, "official_compiler/")
    inv_raw = official["SOURCE_COMPLETE_READBACK.json"]
    need(inv_raw == frozen["inputs/COMPILER_SOURCE_INVENTORY.json"], "same complete official inventory")
    inventory = obj(inv_raw)
    need(inventory["repository"] == "TrillionniumFoundation/Hepta" and
         inventory["revision"] == COMPILER_COMMIT and len(inventory["files"]) == 250,
         "fixed official package projection")
    names = set()
    total = 0
    for row in inventory["files"]:
        name = relative(row["path"])
        need(name not in names, "unique official source")
        names.add(name)
        pinned(official[name], {k: row[k] for k in ("bytes", "sha256")}, "official source " + name)
        need(git_blob(official[name]) == row["git_blob"], "complete upstream Git blob " + name)
        total += row["bytes"]
    need(set(official) == names | {"SOURCE_COMPLETE_READBACK.json"} and total == 3820564,
         "complete official package namespace and bytes")
    official_pins = {name: pin(raw) for name, raw in official.items()}
    for stage, raw in (("compile", compiled), ("native", native)):
        for name in ("COMPILER_BEFORE.private.json", "COMPILER_AFTER.private.json"):
            need(obj(raw[name]) == official_pins, "complete original compiler guard " + stage + "/" + name)
    need(env["official_inventory"] == pin(inv_raw) and env["linker"] == protocol["linker"],
         "environment compiler and linker identity")
    stdlib = env["stdlib"]
    need(type(stdlib["files"]) is dict and 0 < len(stdlib["files"]) <= 4096 and
         sum(uint(v["bytes"], "stdlib byte count") for v in stdlib["files"].values()) <= 192 * MiB,
         "complete saved stdlib inventory budget")
    allowed = dict(stdlib["files"])
    for name, wanted in official_pins.items():
        allowed[protocol["compiler_source_root"] + "/" + name] = wanted
    for name, wanted in protocol["files"].items():
        allowed[protocol["frozen_root"] + "/" + name] = wanted
    observation = env["observation"]
    need(observation["implementation"] == "cpython" and observation["system"] == "Linux" and
         observation["machine"] == "x86_64" and observation["byteorder"] == "little" and
         observation["pointer_bits"] == observation["long_bits"] == 64 and
         observation["version"].startswith("3.12.16 ") and
         observation["flags"] == {"isolated": 1, "no_site": 1, "dont_write_bytecode": True},
         "actual fixed compiler runtime observations")
    for stage, raw in (("compile", compiled), ("native", native)):
        for name in ("ENVIRONMENT_BEFORE.private.json", "ENVIRONMENT_AFTER.private.json"):
            actual = obj(raw[name])
            for key in ("python", "version", "implementation", "system", "machine", "byteorder",
                        "pointer_bits", "long_bits", "flags", "affinity"):
                need(actual[key] == observation[key], "saved runtime identity " + stage + "/" + name + "/" + key)
            for module, row in actual["loaded_modules"].items():
                need(row["path"] in allowed and {k: row[k] for k in ("bytes", "sha256")} == allowed[row["path"]],
                     "saved loaded module closure " + module)
            need(actual["mappings"]["deleted_mappings"] == [] and
                 actual["mappings"]["files"] == observation["mappings"]["files"],
                 "saved before/after mapping closure")
    before_summary = {"published_files": 54, "frozen_files": 57, "official_files": 250,
                      "official_bytes": total, "source_guards": 5, "compiler_guards": 4,
                      "environment_observations": 4, "stdlib_files": len(stdlib["files"]),
                      "stdlib_bytes": sum(v["bytes"] for v in stdlib["files"].values()),
                      "Core": ORIGINAL_CORE, "official_revision": COMPILER_COMMIT,
                      "remote_guards_are_saved_observations_not_new_live_filesystem_reads": True}
    return frozen, protocol, env, before_summary


def accepted_reference(art, frozen, protocol):
    index_raw = frozen["inputs/ACCEPTED_REFERENCE_ARTIFACT_FILES_R0.json"]
    index = obj(index_raw)
    reference_files = file_subset(art, "reference_input/")
    need(index["member_count"] == len(index["files"]) == len(reference_files) == 406 and
         set(reference_files) == set(index["files"]), "complete accepted reference artifact namespace")
    need(index["expanded_bytes"] == sum(len(v) for v in reference_files.values()) == 15401880,
         "complete accepted reference artifact lengths")
    for name, wanted in index["files"].items():
        pinned(reference_files[name], {k: wanted[k] for k in ("bytes", "sha256")}, "accepted reference member")
        need(zlib.crc32(reference_files[name]) == wanted["crc32"], "accepted reference original CRC32")
    transport = obj(art["control/REFERENCE_TRANSPORT_RESULT.private.json"])
    need(transport["status"] == "passed" and transport["members"] == index["files"] and
         transport["expanded_bytes"] == 15401880 and transport["index"] == pin(index_raw) and
         transport["new_native_calls"] == transport["new_reference_evaluations"] == 0 and
         transport["all_member_bytes_original_length_SHA256_CRC32_checked"] is True,
         "same original reference transport")
    accepted = protocol["reference_acceptance"]
    need(accepted["accepted"] is True and accepted["actual_reference_native_calls"] == 0 and
         accepted["actual_reference_standard_cases"] == 51 and accepted["actual_planned_native_calls"] == 78 and
         accepted["original_final_job_exit_zero"] is True and accepted["independent_reader_whole_exit_code"] == 0,
         "separately accepted original reference")
    accepted_raw = frozen["inputs/REFERENCE_ACCEPTED.zip"]
    need(reference_files[index["reference_member"]] == accepted_raw, "both complete accepted archive copies")
    spec = NESTED["accepted_reference"]
    pinned(accepted_raw, {k: spec[k] for k in ("bytes", "sha256")}, "original accepted reference inner archive")
    need(accepted["archive"] == pin(accepted_raw) == transport["inner_archive"] == index["reference_archive"],
         "same original inner archive pin")
    before_count = UNCOMPRESSED
    reference = zip_map(accepted_raw, 167, stored=True)
    need(len(reference) == 167 and UNCOMPRESSED - before_count == 8981657, "accepted reference inner namespace size")
    complete_list_manifest(reference, obj(reference["ARCHIVE_MANIFEST.json"])["files"], "ARCHIVE_MANIFEST.json")
    pinned(reference["RESULT.json"], accepted["result"], "accepted reference result")
    reference_result = obj(reference["RESULT.json"])
    need(reference_result["status"] == "passed" and reference_result["stage"] == "reference" and
         reference_result["standard_evaluations"] == 51 and reference_result["success"] == 13 and
         reference_result["core_refusal"] == 38 and reference_result["native_calls"] == 0,
         "frozen reference classification")
    pinned(reference["REFERENCE_BINDING.json"], accepted["binding"], "accepted reference binding")
    rb = obj(reference["REFERENCE_BINDING.json"])
    need(rb["candidate"] == ORIGINAL_CORE and
         rb["prototype_manifest"] == pin(frozen["prototype/SOURCE_MANIFEST_R0.json"]) and
         rb["actual_native_calls"] == 0 and rb["planned_native_calls"] == 78 and
         set(rb["files"]) == {"STANDARD_EXPECTED.jsonl", "INDEPENDENT_CERTIFICATES.jsonl", "CALL_INVENTORY_R1.json"},
         "same candidate and complete expected corpus")
    for name, wanted in rb["files"].items():
        pinned(reference[name], wanted, "accepted original corpus " + name)
    prior_review = obj(frozen["inputs/REFERENCE_SAVED_REVIEW_R1.json"])
    need(prior_review["status"] == "passed" and prior_review["outer_exit_code"] == 0 and
         prior_review["reader_attempts_R1"] == 1 and prior_review["automatic_retries"] == 0 and
         prior_review["actual_new_reference_evaluations"] == prior_review["actual_new_HIA_or_native_calls"] == 0,
         "prior independent reference review remains separate")
    need(pin(frozen["inputs/REFERENCE_SAVED_REVIEW_R1.json"]) == accepted["independent_saved_review"] ==
         transport["independent_review"], "prior review complete identity")
    need(reference["CALL_INVENTORY_R1.json"] == frozen["inputs/CALL_INVENTORY_R1.json"],
         "exact original fixed 78-call inventory")
    lines = reference["STANDARD_EXPECTED.jsonl"].splitlines(keepends=True)
    need(len(lines) == 51 and all(line.endswith(b"\n") for line in lines), "all fifty-one original standard rows")
    standards = [obj(line) for line in lines]
    inventory = obj(reference["CALL_INVENTORY_R1.json"])
    calls = inventory["calls"]
    need([row["ordinal"] for row in standards] == list(range(51)) and
         [row["id"] for row in standards] == inventory["standard_ids"] and
         [row["ordinal"] for row in calls] == list(range(78)) and
         len({row["id"] for row in calls}) == 78, "unchanged ordered corpus identifiers")
    need(sum(row["expected_return"] == GOOD for row in standards) == 13 and
         sum(row["expected_return"] in CORE_REFUSALS for row in standards) == 38,
         "fixed positive and refusal standard counts")
    return standards, calls, {"original_artifact_members": 406, "inner_members": 167,
        "standard_rows": 51, "positive_standards": 13, "Core_refusals": 38,
        "reference_archive": pin(accepted_raw), "reference_regenerations": 0,
        "saved_reference_review": pin(frozen["inputs/REFERENCE_SAVED_REVIEW_R1.json"])}



def original_commands(art):
    prefixes = sorted(name[:-len(".result.json")] for name in art
                      if (name.startswith("control/commands/") or name.startswith("services/")) and
                      "/commands/" in name and name.endswith(".result.json"))
    expected = {"control/commands/" + n for n in
                ("environment_probe", "official_revision", "service_permission", "saved_review")}
    expected |= {"services/" + stage + "/control/commands/" + n for stage in ("compile", "native") for n in
                 ("unit_before_creation", "start_original_service", "original_running_identity",
                  "original_terminal_0", "pre_stop_identity", "stop_original_service", "after_stop_identity")}
    need(set(prefixes) == expected and len(prefixes) == 18, "eighteen complete original command records")
    result = {}
    for prefix in prefixes:
        receipt = obj(art[prefix + ".result.json"])
        request = obj(art[prefix + ".request.json"])
        need(receipt["exit_code"] == 0 and receipt["error"] is None and
             receipt["original_leader_reaped"] is True and receipt["pidfd_bound"] is True and
             type(receipt["original_pid"]) is int and receipt["original_pid"] > 0,
             "successful original command and reaped original leader")
        need(receipt["descendant_isolation_qualified"] is False,
             "command receipt does not claim arbitrary descendant isolation")
        need(receipt["cleanup"] is None, "no command cleanup failure")
        for stream in ("stdout", "stderr"):
            pinned(art[prefix + "." + stream], receipt[stream], "original command " + stream)
        need(art[prefix + ".stderr"] == b"", "empty original successful command stderr")
        finite_cost(receipt["elapsed_seconds"], 120, "bounded saved command elapsed")
        result[prefix] = (request, receipt)
    return result


def held_group(c):
    capture = c["cgroup_capture"]
    directory = capture["directory"]
    need(capture["captured_while_original_running"] is True and
         capture["original_path"] == c["cgroup"] and
         capture["filesystem_path"] == capture["fd_link"] == "/sys/fs/cgroup" + c["cgroup"],
         "original running cgroup descriptor capture")
    need(directory["type"] == stat.S_IFDIR and directory["device"] > 0 and directory["inode"] > 0,
         "captured real cgroup directory")
    observations = c["cgroup_observations"]
    need([v["label"] for v in observations] ==
         ["original_terminal_0.empty_control_group", "before_stop",
          "pre_stop_identity.empty_control_group", "after_stop"], "complete saved cgroup observation sequence")
    for observation in observations + [c["cgroup_before_stop"], c["cgroup_after_stop"]]:
        need(observation["status"] == "observed" and observation["mode"] == "removed_held_original" and
             observation["original_group_empty"] is True and
             observation["original_path"] == c["cgroup"] and
             observation["filesystem_path"] == capture["filesystem_path"] and
             observation["captured_directory"] == directory and
             observation["path_before"] is None and observation["path_after"] is None,
             "actually removed held original cgroup")
        for label in ("descriptor_before", "descriptor_after"):
            need(all(observation[label][k] == directory[k] for k in ("device", "inode", "type")),
                 "held descriptor did not change identity")
        need(observation["fd_link_before"] == observation["fd_link_after"] ==
             capture["filesystem_path"] + " (deleted)", "held deleted link evidence")
    need(c["cgroup_before_stop"] == observations[1] and c["cgroup_after_stop"] == observations[-1],
         "same final cgroup records")
    need(c["cgroup_limits"] == {"cpu.max": "100000 100000", "memory.max": "2147483648",
                              "memory.swap.max": "0", "pids.max": "64"}, "observed cgroup limits")


def service_start(art, c, pre, request, expected_argv, commands, unit_name, stage):
    props = {
        "Description": c["description"], "RemainAfterExit": "yes", "MemoryMax": str(2 << 30),
        "MemorySwapMax": "0", "TasksMax": "64", "CPUQuota": "100%", "CPUQuotaPeriodSec": "100ms",
        "RuntimeMaxSec": "315" if stage == "compile" else "120", "TimeoutStopSec": "5", "KillMode": "control-group", "OOMPolicy": "stop",
        "StandardOutput": "append:" + request["cwd"] + "/control/NATIVE_STDOUT.txt",
        "StandardError": "append:" + request["cwd"] + "/control/NATIVE_STDERR.txt",
    }
    need(c["service_properties"] == props, "exact original service resource properties")
    dispatch = obj(art["services/" + stage + "/control/SERVICE_DISPATCH_INTENT_R1.private.json"])
    need(dispatch["actions"] == c["actions"] and dispatch["automatic_retries"] == 0 and
         dispatch["original_request"] == request and
         dispatch["unit_absent_observation"] == c["unit_before_creation"], "single original dispatch intent")
    start = c["service_start_argv"]
    need(dispatch["argv"] == start, "same service-start intent")
    need(start[:6] == [c["tools"]["sudo"]["path"], "-n", "--", c["tools"]["systemd-run"]["path"],
                       "--quiet", "--service-type=exec"], "official service-start command prefix")
    split = start.index("--", 6)
    options = start[6:split]
    need(len(options) == 4 + len(props) and len(set(options)) == len(options), "closed service options")
    for key, value in props.items():
        need("--property=" + key + "=" + value in options, "exact systemd property " + key)
    nonprops = [v for v in options if not v.startswith("--property=")]
    need(len(nonprops) == 4 and "--unit=" + unit_name in nonprops and
         "--working-directory=" + request["cwd"] in nonprops and
         sum(bool(re.fullmatch(r"--uid=[0-9]+", v)) for v in nonprops) == 1 and
         sum(bool(re.fullmatch(r"--gid=[0-9]+", v)) for v in nonprops) == 1,
         "closed uid/gid/unit/working-directory options")
    expected_tail = [c["tools"]["env"]["path"], "-i"]
    expected_tail += [k + "=" + v for k, v in sorted(c["environment"].items())]
    expected_tail += expected_argv
    need(start[split + 1:] == expected_tail, "exact env-i and original stage child invocation")
    prefix = "services/" + stage + "/control/commands/start_original_service"
    need(commands[prefix][0]["argv"] == start and commands[prefix][1] == c["service_start_result"],
         "real original start receipt")


def original_stage(art, raw, protocol, env, binding, result, closed, stage, pre, commands):
    control_raw = art["services/" + stage + "/ORIGINAL_CONTROL.private.json"]
    c = obj(control_raw)
    actions_identity(c["actions"], binding)
    need(c["stage"] == stage and c["systemd_scope_closed"] is True and
         c["main_pidfd_exited"] is True and c["cgroup_observed_empty"] is True and
         c["service_start_attempted"] is True and not c.get("service_cleanup_error") and
         not c.get("error") and c["stop_returncode"] == 0 and c["stop_terminal_class"] == "inactive",
         "strict original successful service closure")
    unit_name = "hepta-prior-r1-" + stage + "-" + str(binding["original"]["run_id"]) + "-1"
    need(c["unit"] == unit_name and c["cgroup"] == "/system.slice/" + unit_name + ".service",
         "original service and cgroup names")
    need(c["native_process_cgroup"] == "0::" + c["cgroup"] + "\n", "original cgroup membership")
    before, terminal, stopped = c["unit_before"], c["unit_after_main"], c["unit_after_stop"]
    invocation = c["invocation"]
    need(type(invocation) is str and re.fullmatch("[0-9a-f]{32}", invocation) is not None and
         int(before["MainPID"]) > 0 and before["MainPID"] == before["ExecMainPID"],
         "original invocation and timeout leader")
    pid = before["MainPID"]
    need(before["ActiveState"] == "active" and before["SubState"] == "running" and
         before["ControlGroup"] == c["cgroup"], "original leader was running in captured group")
    for unit in (before, terminal, c["unit_before_stop"]):
        need(unit["Id"] == unit_name + ".service" and unit["Description"] == c["description"] and
             unit["InvocationID"] == invocation and unit["ExecMainPID"] == pid,
             "same retained original service identity")
    for unit in (terminal, c["unit_before_stop"]):
        need(unit["ActiveState"] == "active" and unit["SubState"] == "exited" and
             unit["Result"] == "success" and unit["MainPID"] == "0" and
             unit["ExecMainCode"] == "1" and unit["ExecMainStatus"] == "0" and
             unit["ControlGroup"] == "", "normal original terminal success remains strict")
    for unit in (c["unit_before_creation"], stopped):
        need(unit["Id"] == unit_name + ".service" and unit["LoadState"] == "not-found" and
             unit["ActiveState"] == "inactive" and unit["MainPID"] == "0" and
             unit["ControlGroup"] == "" and unit["InvocationID"] == "",
             "original unit absent before creation and after explicit stop")
    fdinfo = {}
    for line in c["pidfd_fdinfo_before"].splitlines():
        key, value = line.split(":", 1)
        need(key not in fdinfo, "unique pidfd field")
        fdinfo[key] = value.strip()
    need(fdinfo["Pid"] == pid and fdinfo["NSpid"] == pid, "pidfd bound to original timeout leader")
    held_group(c)
    original_limits = ORIGINAL_STAGE_LIMITS[stage]
    need(protocol["stages"][stage] == original_limits, "original fixed stage limits")
    need(obj(raw["INTENT.private.json"]) ==
         {"automatic_retries": 0, "execution_identity": protocol["actions"], "limits": original_limits,
          "protocol": binding["runtime_protocol"], "stage": stage},
         "actual stage intent and installed-limit contract")
    finite_cost(result["elapsed_prepublication_seconds"], original_limits["wall_trigger_seconds"], "original stage wall")
    finite_cost(result["CPU_prepublication_seconds"], original_limits["cpu_soft_hard_seconds"][0], "original process CPU")
    finite_cost(c["native_service_wall_seconds"], original_limits["outer_timeout_seconds"], "original service wall")
    need(type(result["peak_rss_kib"]) is int and result["peak_rss_kib"] > 0 and
         type(result["actual_pid"]) is int and result["actual_pid"] > 0,
         "actual original stage process observations")
    observations = c["systemd_observations"]
    labels = ["unit_before_creation", "original_running_identity", "original_terminal_0",
              "pre_stop_identity", "after_stop_identity"]
    need([v["label"] for v in observations] == labels, "complete systemd property sequence")
    expected_properties = [c["unit_before_creation"], before, terminal, c["unit_before_stop"], stopped]
    for observation, expected in zip(observations, expected_properties):
        prefix = "services/" + stage + "/control/commands/" + observation["label"]
        need(observation["properties"] == expected == property_text(art[prefix + ".stdout"]) and
             observation["stdout_text"].encode() == art[prefix + ".stdout"] and
             observation["stderr_text"].encode() == art[prefix + ".stderr"] and
             observation["terminal"] == commands[prefix][1], "original property stdout and command receipt")
    request_raw = art["services/" + stage + "/control/ORIGINAL_STAGE_REQUEST_R1.private.json"]
    request = obj(request_raw)
    need(request == c["execution_request"] and request_raw.decode() == c["execution_request_original_text"],
         "complete exact original stage request")
    pinned(request_raw, c["execution_request_pin"], "original request identity")
    python = env["observation"]["python"]["path"]
    expected_argv = [
        protocol["timeout"]["path"], "--signal=TERM", "--kill-after=5s", str(original_limits["outer_timeout_seconds"]) + "s",
        python, "-I", "-S", "-B", protocol["frozen_root"] + "/" + original_limits["entry"],
        protocol["frozen_root"], binding["runtime_protocol"]["sha256"],
    ]
    if stage == "native":
        expected_argv += [protocol["work"] + "/control/COMPILE_HANDOFF.private.json",
                          pin(art["control/COMPILE_HANDOFF.private.json"])["sha256"]]
    need(request["native_argv"] == expected_argv and
         request["environment"] == c["environment"] == protocol["native_process_environment"] and
         request["protocol"] == binding["runtime_protocol"] and request["actions"] == protocol["actions"] and
         request["automatic_retries"] == 0 and
         request["operation_key"] == protocol["operation_key"] + "-" + stage and
         request["cwd"] == protocol["work"] + "/services/" + stage,
         "exact original stage argv and environment")
    need(c["tools"] == pre["control_tools"] and c["tools"]["timeout"] == protocol["timeout"],
         "same original control-tool identities")
    service_start(art, c, pre, request, expected_argv, commands, unit_name, stage)
    need(art["control/commands/official_revision.stdout"].decode().strip() == binding["compiler_commit"],
         "actual fixed compiler checkout revision")
    stdout = obj(art["services/" + stage + "/control/NATIVE_STDOUT.txt"])
    need(stdout == {"stage": stage, "result": closed["result"], "archive": closed["archive"]["archive"]} and
         art["services/" + stage + "/control/NATIVE_STDERR.txt"] == b"", "original stage complete stdout/stderr")
    return c, {
        "stage": stage, "strict_successful_terminal": True, "main_pidfd_exited": True,
        "original_held_group_removed": True, "original_service_stopped": True,
        "process_pid": result["actual_pid"], "timeout_leader_pid": int(pid),
        "original_service_wall_seconds": c["native_service_wall_seconds"],
        "process_prepublication_wall_seconds": result["elapsed_prepublication_seconds"],
        "process_prepublication_CPU_seconds": result["CPU_prepublication_seconds"],
        "process_peak_rss_kib": result["peak_rss_kib"],
        "systemd_CPUUsageNSec_literal": terminal["CPUUsageNSec"],
        "systemd_MemoryPeak_literal": terminal["MemoryPeak"],
        "systemd_post_stop_CPUUsageNSec_literal": stopped["CPUUsageNSec"],
        "systemd_post_stop_MemoryPeak_literal": stopped["MemoryPeak"],
        "systemd_fields_not_reinterpreted_as_verified_descendant_peak": True,
        "aggregate_CPU_limit_not_claimed": True,
        "unobserved_allocation_peak_bytes": None,
    }


def process_scope(art, compiled, native, protocol, env, binding, compile_result,
                  native_result, compile_closed, native_closed):
    pre_raw = art["control/PREEXECUTION_BINDING.private.json"]
    pre = obj(pre_raw)
    actions_identity(pre["actions"], binding)
    need(pre["source_manifest"] == CONTROL_MANIFEST and pre["protocol"] == RUNTIME_PROTOCOL and
         pre["environment"] == protocol["environment"] and
         pre["native_calls_so_far"] == pre["official_calls_so_far"] == pre["reference_calls_so_far"] == 0,
         "original preexecution binding and zero prior candidate calls")
    need(obj(art["control/PREPARATION_CLOSED.json"]) ==
         {"binding": pin(pre_raw), "native_calls": 0}, "original preparation closure")
    need(pre["native_process_environment"] == protocol["native_process_environment"] and
         pre["environment_python_path"] == env["observation"]["python"]["path"] and
         pre["accepted_reference_transport"] == pin(art["control/REFERENCE_TRANSPORT_RESULT.private.json"]),
         "original environment and accepted reference transport binding")
    need(obj(art["control/ACTIONS_CONTEXT.private.json"]) == protocol["actions"] and
         obj(art["control/CONTROL_TOOLS.private.json"]) == pre["control_tools"],
         "same saved original identity and control tools")
    commands = original_commands(art)
    controls = {}
    summaries = []
    for stage, raw, result, closed in (("compile", compiled, compile_result, compile_closed),
                                        ("native", native, native_result, native_closed)):
        control, summary = original_stage(art, raw, protocol, env, binding, result, closed,
                                          stage, pre, commands)
        controls[stage] = control
        summaries.append(summary)
    handoff_raw = art["control/COMPILE_HANDOFF.private.json"]
    handoff = obj(handoff_raw)
    need(native["COMPILE_HANDOFF.private.json"] == handoff_raw and handoff == {
        "schema": "hepta.prior-migration.compile-closure.r1",
        "artifact": pin(compiled["PRIOR_MIGRATION.so"]),
        "artifact_path": protocol["work"] + "/stages/compile/raw/PRIOR_MIGRATION.so",
        "compile_archive": pin(art["stages/compile/STAGE_RAW.zip"]),
        "compile_result": pin(compiled["RESULT.json"]),
        "original_group_closed": True, "original_service_exit_zero": True,
        "original_service_invocation": controls["compile"]["invocation"],
        "protocol": RUNTIME_PROTOCOL}, "original closed compilation handed to the native stage")
    closure = obj(art["control/IN_JOB_CLOSURE.json"])
    actions_identity(closure["actions"], binding)
    need(closure["status"] == "passed_in_job" and closure["phase"] == "native" and
         closure["native_calls"] == 78 and closure["automatic_retries"] == 0 and
         closure["reference_not_yet_native_permission"] is False and
         closure["requires_external_job_exit_zero_and_complete_artifact_readback"] is True and
         closure["source_manifest"] == CONTROL_MANIFEST and closure["protocol"] == RUNTIME_PROTOCOL and
         closure["services"] == [{"stage": stage, "control":
         pin(art["services/" + stage + "/ORIGINAL_CONTROL.private.json"])}
         for stage in ("compile", "native")], "original in-job closure of both original services")
    need(set(file_subset(art, "stages/")) == {
        "compile/CLOSED.json", "compile/STAGE_RAW.zip", "native/CLOSED.json", "native/STAGE_RAW.zip"},
        "only the original compile and native stages")
    review_request_raw = art["control/SAVED_REVIEW_REQUEST.private.json"]
    review_request = obj(review_request_raw)
    need(review_request == {"frozen_root": protocol["frozen_root"],
        "native_closed": pin(art["stages/native/CLOSED.json"]),
        "output": protocol["work"] + "/saved_reader", "protocol": RUNTIME_PROTOCOL,
        "work": protocol["work"]}, "original in-job saved review request")
    original_review_command = commands["control/commands/saved_review"][0]
    need(original_review_command == {
        "argv": [protocol["timeout"]["path"], "--signal=TERM", "--kill-after=3s", "70s",
                 env["observation"]["python"]["path"], "-I", "-S", "-B",
                 protocol["frozen_root"] + "/source/review_saved.py",
                 protocol["work"] + "/control/SAVED_REVIEW_REQUEST.private.json",
                 pin(review_request_raw)["sha256"]],
        "automatic_retries": 0, "cwd": protocol["work"],
        "environment": protocol["native_process_environment"], "stream_cap_each": MiB,
        "timeout_seconds": 75}, "complete original in-job review argv and limits")
    original_review = obj(art["saved_reader/RESULT.json"])
    need(original_review["status"] == "passed" and
         original_review["shared_layout_checker_not_independent_of_child"] is True and
         original_review["original_native_calls"] == 78 and original_review["saved_records_checked"] == 156 and
         original_review["accepted_reference_positive_comparisons"] == 13 and
         original_review["actual_new_native_calls"] == original_review["actual_new_reference_evaluations"] ==
         original_review["new_statistical_samples"] == original_review["owner_operations"] == 0 and
         original_review["full_backing_and_redzones"] is True and
         original_review["fresh_history_bit_replay"] is False and
         original_review["original_compile_controls"] == {stage: pin(art["services/" + stage +
         "/ORIGINAL_CONTROL.private.json"]) for stage in ("compile", "native")} and
         original_review["original_native_closed"] == pin(art["stages/native/CLOSED.json"]),
         "original shared-checker review is preserved without claiming independence")
    review_pin = pin(art["saved_reader/RESULT.json"])
    need(obj(art["saved_reader/CLOSED.json"]) == {"new_native_calls": 0, "result": review_pin} and
         obj(art["control/commands/saved_review.stdout"]) == {"result": review_pin, "status": "passed"},
         "original in-job review closure and stdout")
    return {"original_command_records": len(commands), "stages": summaries,
            "original_in_job_review": review_pin,
            "original_shared_checker_not_used_for_external_layout_checks": True,
            "process_cpu_and_RSS_are_original_observations_only": True,
            "per_call_CPU_RSS_external_cost": None,
            "unobserved_allocation_address_or_peak_not_inferred": True}



def elf_inventory(raw):
    need(len(raw) >= 64 and raw[:16] == b"\x7fELF\x02\x01\x01" + b"\0" * 9,
         "saved ELF64 little-endian identification")
    header = struct.unpack_from("<HHIQQQIHHHHHH", raw, 16)
    kind, machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, shstr = header
    need((kind, machine, version, ehsize, shsize) == (3, 62, 1, 64, 64) and
         0 < shnum <= 128 and 0 < shstr < shnum and shoff >= 64 and
         shoff + shnum * shsize <= len(raw), "bounded AMD64 shared ELF section table")
    need(0 < phnum <= 32 and phsize == 56 and phoff >= 64 and phoff + phnum * phsize <= len(raw),
         "bounded ELF program table")
    for index in range(phnum):
        ptype, pflags, offset, address, physical, filesz, memsz, align = struct.unpack_from(
            "<IIQQQQQQ", raw, phoff + 56 * index)
        need(offset <= len(raw) and filesz <= len(raw) - offset and filesz <= memsz,
             "bounded saved ELF program contents")
        if ptype == 1:
            need(not (pflags & 1 and pflags & 2), "no writable executable PT_LOAD segment")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + 64 * i) for i in range(shnum)]
    def contents(section):
        offset, size = section[4:6]
        need(offset <= len(raw) and size <= len(raw) - offset, "bounded ELF section contents")
        return raw[offset:offset + size]
    def string(table, start):
        need(type(start) is int and 0 <= start < len(table), "bounded ELF name offset")
        end = table.find(b"\0", start)
        need(end >= start, "terminated ELF name")
        return table[start:end].decode("ascii")
    names = contents(sections[shstr])
    named = {}
    for section in sections:
        name = string(names, section[0])
        need(name not in named, "unique ELF section names")
        named[name] = section
        if section[1] != 8:
            contents(section)
    dyn = named[".dynsym"]
    need(dyn[1] == 11 and dyn[9] == 24 and dyn[5] % 24 == 0 and
         0 < dyn[6] < shnum and sections[dyn[6]][1] == 3, "bounded dynamic symbols and string table")
    symbols, strings = contents(dyn), contents(sections[dyn[6]])
    exports, imports = set(), set()
    for offset in range(0, len(symbols), 24):
        nameoff, info, other, index, value, size = struct.unpack_from("<IBBHQQ", symbols, offset)
        if nameoff == 0:
            continue
        name = string(strings, nameoff)
        if info >> 4 not in (1, 2) or other & 3 not in (0, 3):
            continue
        if index == 0:
            need(name not in imports, "unique unresolved import")
            imports.add(name)
        else:
            need(info & 15 == 2 and index < shnum, "defined function export")
            need(name not in exports, "unique dynamic export")
            exports.add(name)
    need(sorted(exports) == ELF_EXPORTS and sorted(imports) == ["abort", "calloc", "free"],
         "exact original eleven exports and three trusted runtime imports")
    return {"format": "ELF64", "kind": "ET_DYN", "machine": 62,
            "exports": sorted(exports), "imports": sorted(imports), "sections": shnum,
            "program_headers": phnum, "loaded_or_executed_by_reader": False}


def compile_evidence(art, compiled, native, result, protocol, env):
    elf = compiled["PRIOR_MIGRATION.so"]
    pinned(elf, ORIGINAL_ELF, "original R4 compiled machine code")
    need(elf == native["COMPILED_ELF.so"] and result["artifact"] == ORIGINAL_ELF,
         "exact original machine-code handoff")
    inventory = elf_inventory(elf)
    canonical_raw = compiled["CANONICAL_CORE.json"]
    pinned(canonical_raw, ORIGINAL_CANONICAL, "original assembled standalone Core")
    canonical = obj(canonical_raw)
    need(set(canonical) == {"functions", "module", "schema"} and
         canonical["schema"] == "hepta.hia.program.v9", "original standalone Core schema")
    functions = canonical["functions"]
    need(len(functions) == 27 and len({fn["name"] for fn in functions}) == 27,
         "all twenty-seven original functions")
    blocks = [block for fn in functions for block in fn["blocks"]]
    graph = {"functions": len(functions), "blocks": len(blocks),
             "ops_and_terminators": sum(len(block["ops"]) + 1 for block in blocks)}
    need(graph == result["graph"] == {"functions": 27, "blocks": 170, "ops_and_terminators": 1234},
         "independent canonical graph inventory")
    f0 = next(fn for fn in functions if fn["name"] == "f0")
    need([p["type"] for p in f0["params"]] == ["readbuf", "mutbuf", "mutbuf"] and
         f0["returns"] == ["u32"], "original single borrowed three-buffer entry")
    report = obj(compiled["CORE_REPORT.json"])
    need(report["ok"] is True and report["functions_checked"] == 27 and report["blocks_checked"] == 170 and
         report["input_sha256"] == report["program_sha256"] == ORIGINAL_CANONICAL["sha256"] and
         report["normalization"]["core_sha256"] == ORIGINAL_CANONICAL["sha256"] and
         report["normalization"]["public_scalar_entrypoints"] == SCALAR_EXPORTS and
         report["claims"]["backend_refinement_proved"] is False and
         report["claims"]["whole_language_soundness_proved"] is False,
         "actual official verifier report and its explicit proof limits")
    counts = obj(compiled["COMPILER_CALLS.json"])
    expected_counts = {"VM_function_entries": 0, "native_loader_entries": 0}
    for name, count in COMPILE_CALL_COUNTS.items():
        expected_counts[name + "_entered"] = count
        expected_counts[name + "_return_event"] = count
    need(counts == expected_counts == result["compiler_calls"] and
         protocol["compile_call_counts"] == COMPILE_CALL_COUNTS,
         "balanced original official API entry and return counters")
    contract = {"API_sequence": "verify_emit_guarded_compile", "ELF_exports": ELF_EXPORTS,
                "borrowed_exports": [["f0", 21073]], "parent_death_guard": True,
                "scalar_exports": SCALAR_EXPORTS}
    need(protocol["compile_contract"] == contract and result["scalar_exports"] == SCALAR_EXPORTS and
         result["ELF_exports"] == ELF_EXPORTS and result["borrowed_exports"] == [["f0", 21073]] and
         result["official_API_sequence"] == "verify_emit_guarded_compile" and
         result["parent_death_guarded_linker"] is True and result["hosted_direct_only"] is True and
         result["formal_B3"] is False and result["native_calls"] == 0,
         "exact original hosted direct API contract")
    receipt = obj(compiled["BUILD_RECEIPT.private.json"])
    need(receipt["schema"] == "hepta.hia.program.direct-native.v1" and receipt["ok"] is True and
         receipt["status"] == "native_emitted_not_executed" and receipt["kind"] == "shared" and
         receipt["profile"] == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1" and
         receipt["target"] == "x86_64-unknown-linux-gnu" and
         {"bytes": receipt["artifact_bytes"], "sha256": receipt["artifact_sha256"]} == ORIGINAL_ELF and
         receipt["input_sha256"] == receipt["core_sha256"] == ORIGINAL_CANONICAL["sha256"] and
         receipt["exports"] == ELF_EXPORTS and receipt["foreign_buffer_exports"] == [["f0", 21073]] and
         receipt["parent_death_guarded_linker"] is True and
         receipt["binary_inventory"]["dynamic_exports"] == inventory["exports"] and
         receipt["binary_inventory"]["unresolved_imports"] == inventory["imports"],
         "complete original direct compiler artifact receipt")
    for name in ("backend_refinement_proved", "fallback_used", "native_execution_qualified",
                 "self_hosted", "whole_language_soundness_proved"):
        need(receipt["claims"][name] is False, "no expanded compiler claim " + name)
    need(receipt["claims"]["direct_machine_code"] is True and
         receipt["claims"]["external_linker_used"] is True and
         receipt["claims"]["standalone_core_reverified"] is True and
         set(receipt["function_frames"]) == {fn["name"] for fn in functions},
         "original direct compiler route and complete function frame inventory")
    for frame in receipt["function_frames"].values():
        uint(frame, "recorded finite machine stack frame", 1 << 20)
    linker = receipt["toolchain"]
    need(linker["path"] == protocol["linker"]["path"] and linker["sha256"] == protocol["linker"]["sha256"] and
         linker["role"] == "link_generated_object_only" and linker["mode"] == "gnu-ld" and
         linker["version"] == "GNU ld (GNU Binutils for Ubuntu) 2.42", "original linker identity")
    links = obj(compiled["LINK_COMMANDS.private.json"])
    need(type(links) is list and len(links) == 2, "two complete original linker commands")
    guard_source = art["official_compiler/hepta/hia_agent_exec.py"]
    python = env["observation"]["python"]["path"]
    for link in links:
        need(link["returncode"] == 0 and link["status"] == "completed" and
             link["stdout_complete"] is True and link["stderr_complete"] is True,
             "complete successful original guarded linker command")
        for stream in ("stdout", "stderr"):
            captured = unhex(link[stream + "_hex"], MiB, "linker " + stream)
            need(len(captured) == uint(link[stream + "_total_bytes"], "original linker stream size", MiB),
                 "full original linker output")
        need(link["stderr_total_bytes"] == 0, "original linker stderr empty")
        guard = link["process_guard"]
        need(guard["module"] == "hepta.hia_agent_exec" and
             guard["profile"] == "linux-pdeathsig-sigkill-exec-v1" and
             guard["sha256"] == pin(guard_source)["sha256"] and
             guard["capture_argv"] == [python, "-B", "-E", "-s", "-m", "hepta.hia_agent_exec",
                                       str(result["actual_pid"])] + link["argv"],
             "actual official parent-death guard and exact original compiler PID")
    need(links[0]["argv"] == [linker["path"], "--version"] and
         unhex(links[0]["stdout_hex"], MiB, "linker version").decode().splitlines()[0] == linker["version"],
         "original complete linker version observation")
    flags = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack", "-z", "relro",
             "-z", "now", "--build-id=none", "--hash-style=both"]
    argv = links[1]["argv"]
    need(receipt["flags"] == flags and argv[:1 + len(flags)] == [linker["path"]] + flags and
         len(argv) == 1 + len(flags) + 4 and argv[-3:-1] == ["-lc", "-o"],
         "closed original direct shared link command")
    object_path, output_path = argv[-4], argv[-1]
    need(object_path.endswith("/program.o") and output_path == object_path[:-1] + "so" and
         object_path.startswith(protocol["work"] + "/stages/compile/raw/.hia-direct-") and
         "/.." not in object_path and receipt["output"] ==
         protocol["work"] + "/stages/compile/raw/PRIOR_MIGRATION.so", "bounded original temporary link paths")
    return {"ELF": ORIGINAL_ELF, "canonical_Core": ORIGINAL_CANONICAL, "graph": graph,
            "saved_official_call_counts": counts, "ELF_inventory": inventory,
            "guarded_linker_commands": 2, "formal_B3": False, "hosted_direct_only": True,
            "new_compiler_or_native_entries": 0}



def independent_call_order(standards, saved_calls):
    calls = []
    for group, indices in (("standard", range(51)), ("repeat", range(13))):
        for index in indices:
            calls.append({"ordinal": len(calls), "id": group + "/" + standards[index]["id"],
                          "group": group, "standard_index": index, "layout": "disjoint"})
    for layout in ("extent", "null", "overflow"):
        for index, label in enumerate(("source", "output", "workspace")):
            calls.append({"ordinal": len(calls), "id": "abi/" + layout + "/" + label,
                          "group": "abi", "standard_index": 5, "layout": layout, "range": index})
    for left, right in ((0, 1), (0, 2), (1, 2)):
        calls.append({"ordinal": len(calls), "id": "abi/alias/" + str(left) + "_" + str(right),
                      "group": "abi", "standard_index": 5, "layout": "alias", "pair": [left, right]})
    for order in ("source_output", "output_source"):
        calls.append({"ordinal": len(calls), "id": "adjacency/" + order,
                      "group": "adjacency", "standard_index": 5, "layout": "adjacent", "order": order})
    need(encode(calls) == encode(saved_calls) and len(calls) == 78,
         "independently reconstructed exact original finite call order")
    need(all(standards[i]["expected_return"] == GOOD for i in range(13)) and
         all(standards[i]["expected_return"] in CORE_REFUSALS for i in range(13, 51)),
         "thirteen positive standard fixtures precede thirty-eight Core refusals")
    return calls


def independent_layout(case, standard):
    # Pure byte construction. No import, evaluation or invocation of any saved helper.
    # The accepted reference supplies complete output bytes; no numerical reference is recomputed.
    source = unhex(standard["source_hex"], 21074, "accepted standard source")
    output = unhex(standard["output_before_hex"], 17649, "accepted output fill")
    work = unhex(standard["workspace_before_hex"], 1, "accepted workspace fill")
    output_after = unhex(standard["output_after_hex"], 17649, "accepted complete output")
    work_after = unhex(standard["workspace_after_hex"], 1, "accepted complete workspace")
    need(len(output_after) == len(output) and work_after == work,
         "accepted output size and immutable workspace contract")
    red = b"\xc7" * 32
    payloads = [source, output, work]
    lengths = [len(v) for v in payloads]
    before = [red + (v if v else b"\x5d") + red for v in payloads]
    ranges = [{"allocation": i, "offset": 32, "length": length} for i, length in enumerate(lengths)]
    expected = uint(standard["expected_return"], "accepted standard return")
    kind = case["layout"]
    if kind == "extent":
        selected = case["range"]
        before[selected] = red + b"\x5d" * 21074 + red
        ranges[selected] = {"allocation": selected, "offset": 32, "length": 21074}
        expected = 1 << 32
    elif kind in ("null", "overflow"):
        selected = case["range"]
        literal, length, expected = (0, 1, 2 << 32) if kind == "null" else ((1 << 64) - 8, 16, 3 << 32)
        ranges[selected] = {"literal": str(literal), "length": length}
    elif kind == "alias":
        left, right = case["pair"]
        need((left, right) in ((0, 1), (0, 2), (1, 2)), "one of the three exact ABI alias pairs")
        lengths[2] = 1 if 2 in (left, right) else lengths[2]
        shared = bytearray(b"\xa5" * max(lengths[left], lengths[right]))
        if left == 0:
            shared[:len(source)] = source
        before[left] = red + bytes(shared) + red
        ranges[left] = {"allocation": left, "offset": 32, "length": lengths[left]}
        ranges[right] = {"allocation": left, "offset": 32, "length": lengths[right]}
        expected = 4 << 32
    elif kind == "adjacent":
        need((len(source), len(output), len(work)) == (21072, 17648, 0), "positive adjacency fixture")
        if case["order"] == "source_output":
            joined, source_offset, output_offset = source + output, 32, 32 + len(source)
        else:
            need(case["order"] == "output_source", "second adjacency order")
            joined, source_offset, output_offset = output + source, 32 + len(output), 32
        before = [red + joined + red, red + b"\x5d" + red]
        ranges = [{"allocation": 0, "offset": source_offset, "length": len(source)},
                  {"allocation": 0, "offset": output_offset, "length": len(output)},
                  {"allocation": 1, "offset": 32, "length": 0}]
        expected = GOOD
    else:
        need(kind == "disjoint", "closed layout set")
    after = list(before)
    if expected == GOOD:
        need(len(output_after) == 17648 and standard["expected_return"] == GOOD,
             "only accepted positive reference can supply an output")
        out = ranges[1]
        index, offset = out["allocation"], out["offset"]
        after[index] = before[index][:offset] + output_after + before[index][offset + len(output_after):]
    elif kind == "disjoint":
        need(output_after == output, "accepted Core refusals preserve the complete output")
    return before, ranges, after, expected


def recorded_pointer_layout(arguments, ranges, backing, case):
    need(type(arguments) is list and len(arguments) == 6, "six actual native argument words")
    words = []
    for text in arguments:
        need(type(text) is str and re.fullmatch(r"0|[1-9][0-9]*", text) is not None and len(text) <= 20,
             "canonical unsigned-decimal native argument")
        words.append(uint(int(text), "native argument fits u64"))
    bases = {}
    for index, spec in enumerate(ranges):
        pointer, length = words[2 * index:2 * index + 2]
        need(length == spec["length"], "actual length equals independently reconstructed layout")
        if "literal" in spec:
            need(pointer == int(spec["literal"]), "exact saved null or overflow pointer literal")
            if case["layout"] == "null":
                need(pointer == 0 and length == 1, "actual NULL ABI refusal")
            else:
                need(pointer == (1 << 64) - 8 and length == 16 and pointer + length > 1 << 64,
                     "actual integer-end overflow ABI refusal")
            continue
        allocation, offset = spec["allocation"], spec["offset"]
        need(0 <= allocation < len(backing) and offset >= 32 and
             offset + length <= len(backing[allocation]) - 32 and pointer >= offset,
             "declared range lies inside the saved owned backing with its redzones")
        base = pointer - offset
        need(base > 0 and base + len(backing[allocation]) <= 1 << 64,
             "nonzero nonoverflowing derived backing address")
        need(allocation not in bases or bases[allocation] == base,
             "all pointers into one saved allocation derive the same base")
        bases[allocation] = base
    intervals = sorted((base, base + len(backing[i]), i) for i, base in bases.items())
    need(all(left[1] <= right[0] for left, right in zip(intervals, intervals[1:])),
         "distinct referenced owned allocations do not overlap")
    if case["layout"] == "alias":
        left, right = case["pair"]
        need(words[2 * left] == words[2 * right] and words[2 * left + 1] > 0 and
             words[2 * right + 1] > 0, "actual shared nonempty pointer pair for alias refusal")
    if case["layout"] == "adjacent":
        a, alen, b, blen = words[:4]
        need((a + alen == b) if case["order"] == "source_output" else (b + blen == a),
             "actual adjacent nonoverlapping source and output ranges")
    return {"referenced_allocations": sorted(bases),
            "unlocated_saved_allocations": sorted(set(range(len(backing))) - set(bases))}


def sealed_mapping(native, env):
    mapping = obj(native["SEALED_MAPPING.private.json"])
    need(mapping["artifact"] == ORIGINAL_ELF and mapping["loader"] == "official _sealed_native_functions",
         "same original sealed machine-code artifact")
    address_text = mapping["address"]
    need(type(address_text) is str and re.fullmatch(r"[1-9][0-9]*", address_text) is not None,
         "saved native entry address")
    address = uint(int(address_text), "saved native entry fits u64")
    maps = mapping["maps"]
    need(maps["files"] == env["observation"]["mappings"]["files"],
         "native entry interval has the original file-backed mapping identities")
    raw = maps["raw_text"]
    need(type(raw) is str and len(raw.encode()) <= MiB and raw.endswith("\n"), "complete bounded proc maps text")
    deleted = []
    executable_contains_entry = 0
    unique_memfd = set()
    file_paths = set()
    intervals = []
    for line in raw.splitlines():
        fields = line.split(maxsplit=5)
        need(len(fields) in (5, 6), "complete saved proc maps row")
        span, permission, offset, device, inode = fields[:5]
        name = fields[5] if len(fields) == 6 else ""
        need(re.fullmatch(r"[0-9a-f]+-[0-9a-f]+", span) is not None and
             re.fullmatch(r"[r-][w-][x-][ps]", permission) is not None and
             re.fullmatch(r"[0-9a-f]+", offset) is not None and
             re.fullmatch(r"[0-9a-f]+:[0-9a-f]+", device) is not None and inode.isdecimal(),
             "canonical saved proc maps fields")
        start, end = (int(v, 16) for v in span.split("-"))
        need(0 <= start < end <= 1 << 64, "bounded saved mapping span")
        intervals.append((start, end))
        if name.endswith(" (deleted)"):
            need(name == "/memfd:hia-selfhost-compiler (deleted)" and int(inode) > 0 and
                 not (permission[1] == "w" and permission[2] == "x"), "only the original sealed-code memfd")
            deleted.append({"range": span, "permissions": permission, "device": device, "inode": inode, "name": name})
            unique_memfd.add((device, inode))
            executable_contains_entry += int(permission == "r-xp" and start <= address < end)
        elif name.startswith("/"):
            file_paths.add(name)
    need(deleted == maps["deleted_mappings"] and len(deleted) == 3 and len(unique_memfd) == 1 and
         executable_contains_entry == 1 and file_paths == set(maps["files"]),
         "same sealed code mapping, complete file set, and actual executable entry range")
    need(all(a[1] <= b[0] for a, b in zip(intervals, intervals[1:])), "saved maps are ordered and nonoverlapping")
    return {"saved_mapping_segments": len(intervals), "sealed_deleted_segments": len(deleted),
            "actual_entry_in_original_executable_mapping": True,
            "memfd_label_does_not_establish_self_hosted_compilation": True,
            "reader_dereferences_recorded_addresses": False}


def native_evidence(native, standards, saved_calls, result, env):
    calls = independent_call_order(standards, saved_calls)
    expected_names = {"calls/%03d.%s" % (i, suffix) for i in range(78)
                      for suffix in ("intent.private.json", "return.json")}
    need({name for name in native if name.startswith("calls/")} == expected_names,
         "exactly seventy-eight original intents and complete returns")
    counters = {"success": 0, "core_refusal": 0, "abi_extent": 0, "abi_null": 0,
                "abi_overflow": 0, "abi_alias": 0, "entered": 0, "completed": 0}
    groups = {"standard": 0, "repeat": 0, "abi": 0, "adjacency": 0}
    elapsed = 0
    rows = []
    standard_returns = {}
    total_before_bytes = total_after_bytes = 0
    for case in calls:
        index = case["ordinal"]
        standard = standards[case["standard_index"]]
        intent_raw = native["calls/%03d.intent.private.json" % index]
        returned_raw = native["calls/%03d.return.json" % index]
        intent, returned = obj(intent_raw), obj(returned_raw)
        need(set(intent) == {"actual_arguments_decimal", "artifact", "expected_return", "group", "id",
                            "layout", "ordinal", "owned_before_hex", "ranges", "standard_index"} and
             set(returned) == {"id", "native_elapsed_ns", "ordinal", "owned_after_hex", "return"},
             "complete fixed record schemas")
        need(intent["id"] == returned["id"] == case["id"] and
             uint(intent["ordinal"], "intent ordinal") == uint(returned["ordinal"], "return ordinal") == index and
             intent["group"] == case["group"] and
             uint(intent["standard_index"], "standard index", 50) == case["standard_index"] and
             intent["artifact"] == ORIGINAL_ELF and encode(intent["layout"]) == encode(case),
             "original per-call identity, case order and machine code")
        before, ranges, after, expected = independent_layout(case, standard)
        need(encode(intent["ranges"]) == encode(ranges), "independent declared range layout")
        need(type(intent["owned_before_hex"]) is list and type(returned["owned_after_hex"]) is list and
             len(intent["owned_before_hex"]) == len(returned["owned_after_hex"]) == len(before),
             "all owned backing arrays captured before and after")
        actual_before = [unhex(value, 40000, "full original backing before") for value in intent["owned_before_hex"]]
        actual_after = [unhex(value, 40000, "full original backing after") for value in returned["owned_after_hex"]]
        need(actual_before == before and actual_after == after,
             "all original backing bytes and thirty-two-byte redzones exactly match independent layout")
        need(uint(intent["expected_return"], "recorded expected return") ==
             uint(returned["return"], "actual returned word") == expected, "actual full return word")
        pointer_summary = recorded_pointer_layout(intent["actual_arguments_decimal"], ranges, before, case)
        nanoseconds = uint(returned["native_elapsed_ns"], "saved per-call elapsed nanoseconds", 90_000_000_000)
        elapsed += nanoseconds
        total_before_bytes += sum(map(len, actual_before))
        total_after_bytes += sum(map(len, actual_after))
        groups[case["group"]] += 1
        counters["entered"] += 1
        counters["completed"] += 1
        if expected == GOOD:
            counters["success"] += 1
        elif expected in CORE_REFUSALS:
            counters["core_refusal"] += 1
            need(actual_before == actual_after, "all Core refusals preserve every backing byte")
        else:
            label = {1 << 32: "abi_extent", 2 << 32: "abi_null", 3 << 32: "abi_overflow", 4 << 32: "abi_alias"}[expected]
            counters[label] += 1
            need(actual_before == actual_after, "all ABI refusals preserve every backing byte")
        if case["group"] == "standard":
            standard_returns[case["standard_index"]] = (actual_before, actual_after, expected)
        elif case["group"] == "repeat":
            need((actual_before, actual_after, expected) == standard_returns[case["standard_index"]],
                 "same-input repeat agrees byte-for-byte with its original standard call")
        rows.append({"ordinal": index, "id": case["id"], "group": case["group"],
                     "intent": pin(intent_raw), "return_record": pin(returned_raw),
                     "actual_return": expected, "captured_before_bytes": sum(map(len, actual_before)),
                     "captured_after_bytes": sum(map(len, actual_after)),
                     "native_elapsed_ns": nanoseconds, **pointer_summary})
    need(counters == result["native_calls"] == {"success": 28, "core_refusal": 38,
         "abi_extent": 3, "abi_null": 3, "abi_overflow": 3, "abi_alias": 3, "entered": 78, "completed": 78} and
         groups == result["groups"] == {"standard": 51, "repeat": 13, "abi": 12, "adjacency": 2} and
         elapsed == result["native_elapsed_ns_sum"] and
         result["full_backing_bytes_preserved_or_exact_output"] is True and
         result["reference_operator_calls"] == result["old_native_calls"] == 0 and
         result["same_input_repeat_not_composition_idempotence"] is True,
         "independently counted complete finite native record set")
    save("CALLS_REVIEW.json", rows)
    return {"calls": counters, "groups": groups, "full_saved_records": 156,
            "positive_standard_fixtures": 13, "successful_same_input_repeats": 13,
            "successful_adjacency_checks": 2, "total_successful_calls": 28,
            "total_refusals": 50, "full_backing_before_bytes": total_before_bytes,
            "full_backing_after_bytes": total_after_bytes, "native_elapsed_ns_sum": elapsed,
            "mapping": sealed_mapping(native, env), "new_statistical_samples": 0,
            "reference_recomputations": 0, "shared_case_layout_checker_imported": False,
            "same_input_repeats_do_not_prove_composition_idempotence": True,
            "unknown_unreferenced_allocation_addresses_not_inferred": True,
            "natural_OOM_or_allocator_failure_recovery_qualified": False}



def main():
    global OUT
    # Limits cover this one non-spawning reader, beginning before any artifact read.
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MiB, 512 * MiB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * MiB, 8 * MiB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    before_mask = sorted(int(v) for v in signal.pthread_sigmask(signal.SIG_BLOCK, set()))
    before_xcpu = int(signal.getsignal(signal.SIGXCPU))
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    after_mask = sorted(int(v) for v in signal.pthread_sigmask(signal.SIG_BLOCK, set()))
    need(int(signal.SIGALRM) not in after_mask and int(signal.SIGXCPU) not in after_mask and
         signal.getsignal(signal.SIGXCPU) == signal.SIG_DFL, "actual reader signal preflight")
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 60 - (time.monotonic() - START)))
    need(len(sys.argv) == 3 and sys.flags.isolated == 1 and sys.flags.no_site == 1 and
         sys.dont_write_bytecode is True, "isolated explicit reader invocation")
    binding_raw = read_regular(sys.argv[1], 65536)
    need(hashlib.sha256(binding_raw).hexdigest() == sys.argv[2], "exact frozen reader binding")
    binding = obj(binding_raw)
    need(binding["schema"] == "hepta.prior-native78-r4.saved-reader-binding.r1" and
         binding["limits"] == LIMITS and binding["attempts"] == 1 and binding["automatic_retries"] == 0 and
         binding["control_manifest"] == CONTROL_MANIFEST and binding["runtime_protocol"] == RUNTIME_PROTOCOL and
         binding["compiler_commit"] == COMPILER_COMMIT, "one frozen independent read contract")
    source = read_regular(__file__, MiB)
    pinned(source, binding["reader"], "frozen independent reader source")
    OUT = Path(binding["output"])
    OUT.mkdir(mode=0o700)
    need(resource.getrlimit(resource.RLIMIT_CPU) == (30, 35) and
         resource.getrlimit(resource.RLIMIT_AS) == (512 * MiB, 512 * MiB), "actual installed reader limits")
    signals = {
        "mask_before": before_mask, "mask_after": after_mask,
        "SIGXCPU_disposition_before": before_xcpu,
        "SIGXCPU_disposition_after": int(signal.getsignal(signal.SIGXCPU)), "SIGALRM_handler": "expire",
        "effective_CPU_soft_hard_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "effective_AS_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
    }
    save("INTENT.private.json", {"schema": "hepta.prior-native78-r4.saved-reader-intent.r1",
         "binding": pin(binding_raw), "reader": binding["reader"], "limits": LIMITS,
         "signal_preflight": signals, "attempts": 1, "automatic_retries": 0,
         "new_native_calls": 0, "new_reference_evaluations": 0})
    need(set(binding["inputs"]) == {"archive", "run", "jobs", "artifacts", "jobs_full", "artifacts_full",
         "job_log", "job_log_tool", "fixed_manifest", "fixed_workflow", "plan"}, "complete frozen evidence input namespace")
    inputs = {}
    for name, row in binding["inputs"].items():
        data = read_regular(row["path"], 64 * MiB if name == "archive" else 2 * MiB)
        pinned(data, row["pin"], "original reader input " + name)
        inputs[name] = data
    pinned(inputs["plan"], ORIGINAL_PLAN, "previously root-reviewed exact read plan")
    plan = obj(inputs["plan"])
    need(plan["limits"] == LIMITS and plan["original"] == binding["original"] and
         plan["actual_new_reader_runs"] == plan["actual_new_native_or_reference_calls"] == 0,
         "unchanged preexecution plan and original identities")
    authority = original_authority(inputs, binding)
    art, outer_summary = outer_archive(inputs, binding)
    need(not any(PurePosixPath(name).name.startswith("FAILURE") for name in art), "no original late failure")
    compiled, compile_result, compile_closed = closed_stage(art, "compile")
    native, native_result, native_closed = closed_stage(art, "native")
    need(compile_result["protocol"] == native_result["protocol"] == RUNTIME_PROTOCOL,
         "same original protocol across both executed stages")
    frozen, protocol, environment, sources = source_and_saved_environment(art, compiled, native, inputs, binding)
    need(protocol["scope"] == {"ABI": 12, "ABI_refusals": 12, "Core_refusals": 38,
         "adjacency": 2, "repeat": 13, "standard": 51, "success": 28, "total": 78},
         "original finite qualification scope remains unchanged")
    standards, calls, accepted = accepted_reference(art, frozen, protocol)
    controls = process_scope(art, compiled, native, protocol, environment, binding, compile_result,
                              native_result, compile_closed, native_closed)
    compilation = compile_evidence(art, compiled, native, compile_result, protocol, environment)
    records = native_evidence(native, standards, calls, native_result, environment)
    need(UNCOMPRESSED == 66619895 and DECODED_MEMBERS == 1225,
         "all unique decoded outer and three inner namespaces counted exactly once")
    save("ORIGINAL_COST_OBSERVATIONS.private.json", controls)
    save("SOURCE_AND_COMPILE_REVIEW.json", {"source": sources, "compile": compilation,
                                           "accepted_reference": accepted})
    for name, row in binding["inputs"].items():
        after = read_regular(row["path"], 64 * MiB if name == "archive" else 2 * MiB)
        need(after == inputs[name], "original input unchanged after complete saved review " + name)
    need(read_regular(__file__, MiB) == source and read_regular(sys.argv[1], 65536) == binding_raw,
         "reader and binding unchanged after full inspection")
    forbidden = {"ctypes", "case_io", "call_layout", "native_stage", "compile_stage", "planned_cases",
                 "reference_words", "oracle_lift", "materialize_reference", "review_saved", "subprocess"}
    need(not any(name == "hepta" or name.startswith("hepta.") or name.split(".")[0] in forbidden
                 for name in sys.modules), "no candidate/compiler/shared checker/native loader imported")
    report = {
        "schema": "hepta.prior-native78-r4.external-saved-review.r1", "status": "accepted",
        "original_authority": authority, "original_archive": ORIGINAL_ARCHIVE,
        "outer_inventory": outer_summary, "nested_archives": NESTED,
        "total_decoded_members": DECODED_MEMBERS, "total_decoded_payload_bytes": UNCOMPRESSED,
        "complete_original_CRC_lengths_hashes_and_namespaces": True,
        "source_and_saved_environment": sources, "original_compilation": compilation,
        "accepted_reference": accepted, "original_process_closure": controls, "native_records": records,
        "reader_source": binding["reader"], "reader_binding": pin(binding_raw), "approved_plan": ORIGINAL_PLAN,
        "signal_preflight": signals, "checks_before_publication": CHECKS,
        "reader_elapsed_before_publication_seconds": time.monotonic() - START,
        "reader_CPU_before_publication_seconds": time.process_time() - CPU_START,
        "reader_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "actual_new_HIA_VM_native_calls": 0, "actual_new_reference_evaluations": 0,
        "actual_new_statistical_samples": 0, "formal_B3_qualification": False,
        "worker_current_use_or_owner_adoption_authorized": False,
        "original_R3_failure_is_not_superseded": True,
        "scope": "Finite original R4 hosted-direct machine code and complete saved returns against the previously accepted reference; no production ABI, worker, owner, natural OOM or migration-adoption qualification.",
        "requires_original_outer_exit_zero_and_no_FAILURE": True,
    }
    need(time.monotonic() - START < 60, "reader wall before result publication")
    result_pin = save("RESULT.json", report)
    save("CLOSED.json", {"result": result_pin, "reader": binding["reader"], "binding": pin(binding_raw),
         "actual_new_reference_evaluations": 0, "actual_new_native_calls": 0,
         "requires_outer_exit_zero_and_no_FAILURE": True})
    fsync_output()
    need(time.monotonic() - START < 60, "reader final wall after fsync")
    print(encode({"status": "accepted", "result": result_pin, "checks": CHECKS}).decode(), end="", flush=True)
    need(time.monotonic() - START < 60, "reader wall after stdout")


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT is not None and OUT.is_dir():
            try:
                save("FAILURE.json", {"schema": "hepta.prior-native78-r4.saved-reader-failure.r1",
                     "status": "failed", "type": type(error).__name__, "message": str(error),
                     "traceback": traceback.format_exc(), "checks": CHECKS,
                     "actual_new_native_calls": 0, "actual_new_reference_evaluations": 0})
                fsync_output()
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)

