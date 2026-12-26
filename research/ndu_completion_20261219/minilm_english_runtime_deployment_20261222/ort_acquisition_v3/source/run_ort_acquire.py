"""One original Owner for a fixed 24-range successor; both failures stay read-only."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v3")
SOURCE, OUTPUT = ROOT / "source_v1", ROOT / "run_v1"
OLD = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1")
AUTH_PATH = ROOT / "transport_v1" / "AUTH.acquire.json"
FILENAME = "onnxruntime-1.24.1-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
FULL = {"bytes": 17097531, "sha256": "557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13"}
FIRST_PREFIX = {"bytes": 1572864, "sha256": "af7b18139927f60e85df864632b27b73b5543438adf9d2ec4f8d671c93698805"}
PREFIX = {"bytes": 4980736, "sha256": "d8a12c6efe22f07437964a2383e9f2ed9d3e548bed24b6ed105911c105824e3c"}
RESUME = Path("/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v2")
OLD_PREFIX = OLD / "wheelhouse_v1" / FILENAME
COPIED = ROOT / "wheelhouse_v1" / (FILENAME + ".prefix")
TARGET = ROOT / "wheelhouse_v1" / FILENAME
STARTED = time.monotonic()
DEADLINE, FINAL = STARTED + 1020, STARTED + 1060
BOOT_BYTES = 0


def need(ok, name):
    if not ok:
        raise RuntimeError(name)


def signature(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def boot_read(path, cap):
    global BOOT_BYTES
    need(time.monotonic() < STARTED + 30 and path.resolve(strict=True) == path, "fixed_boot_path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "fixed_boot_regular")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(signature(os.fstat(stream.fileno())) == signature(before), "boot_open_identity")
        raw = stream.read(cap + 1)
        BOOT_BYTES += len(raw)
        need(BOOT_BYTES <= 2 << 20 and len(raw) == before.st_size
             and signature(os.fstat(stream.fileno())) == signature(before), "bounded_complete_boot")
    need(signature(path.lstat()) == signature(before), "boot_after_identity")
    return raw, {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}, signature(before)


need(len(sys.argv) == 3 and sys.argv[1] == "--auth-sha256"
     and sys.executable == "/usr/bin/python3.14"
     and sys.flags.isolated == sys.flags.no_site == 1 and sys.dont_write_bytecode,
     "fixed_interpreter_and_arguments")
auth_raw, auth_pin, auth_meta = boot_read(AUTH_PATH, 65536)
need(auth_pin["sha256"] == sys.argv[2], "approved_full_auth")
AUTH = json.loads(auth_raw)
need(AUTH["schema"] == "hepta.minilm.ort-segmented-acquisition-authority.v1"
     and AUTH["approved"] is True and AUTH["source"] == str(SOURCE)
     and AUTH["output"] == str(OUTPUT), "explicit_new_acquisition_authority")
freeze_raw, freeze_pin, freeze_meta = boot_read(SOURCE / "SOURCE_FREEZE.json", 65536)
need(freeze_pin == AUTH["source_freeze"], "approved_source_freeze")
FREEZE = json.loads(freeze_raw)
need(FREEZE["schema"] == "hepta.minilm.ort-segmented-source-freeze.v1"
     and FREEZE["source"] == str(SOURCE) and len(FREEZE["files"]) == 8, "exact_eight_sources")
BOOT_SOURCES = {}
for name, expected in sorted(FREEZE["files"].items()):
    need(name and "/" not in name and "\\" not in name and name not in (".", ".."), "source_basename")
    raw, pin, meta = boot_read(SOURCE / name, 1 << 20)
    need(pin == expected, "source_before_import:" + name)
    BOOT_SOURCES[name] = {"pin": pin, "metadata": meta}
sys.path.insert(0, str(SOURCE))
import byte_inputs as io
import acquire_support as support

need(io.ROOT == support.ROOT == ROOT and io.SOURCE == SOURCE, "same_fixed_root")
io.READ_CAP, io.READ_CALL_CAP = 256 << 20, 4096
io.WRITE_CAP, io.METADATA_LIMIT = 16 << 20, 4 << 20
LIMITS = {"host_seconds": 1080, "work_seconds": 1020, "final_seconds": 1060,
    "owner_seconds": 930, "network_seconds": 900, "socket_seconds": 10,
    "memory_max_bytes": 268435456, "cpu_quota_percent": 100,
    "parent_read_bytes": 256 << 20, "parent_read_calls": 4096,
    "parent_write_bytes": 16 << 20, "child_source_and_prefix_read_bytes": 16 << 20,
    "network_body_bytes": FULL["bytes"] - PREFIX["bytes"] + 24, "child_wheel_write_bytes": FULL["bytes"],
    "new_root_disk_bytes": 64 << 20, "free_reserve_bytes": 2 << 30,
    "stdout_bytes": 65536, "stderr_bytes": 1 << 20,
    "owner_attempts": 1, "HTTP_requests": 24, "segment_bytes": 524288, "segment_seconds": 60, "redirects": 0, "retries": 0,
    "installations": 0, "numeric_forwards": 0}
need(AUTH["limits"] == LIMITS, "exact_finite_resource_contract")
STATE = {"schema": "hepta.minilm.ort-segmented-acquisition-result.v1",
    "passed": False, "first_error": None, "cleanup_errors": [], "commands": [],
    "source_freeze": freeze_pin, "source_before": BOOT_SOURCES, "source_after": None,
    "auth_pin": auth_pin, "limits": LIMITS, "original_before": None, "original_after": None,
    "owner_runtime_before": None, "owner_runtime_after": None,
    "copied_prefix": None, "response": None, "wheel_observation": None,
    "wheel_accepted_for_future_deployment": False, "installation_attempts": 0,
    "numeric_forward_calls": 0, "numeric_epoch_admitted": False, "retries": 0}
disk = support.Disk()
OLD_INPUTS = {}
OLD_TOTAL = 0


def remember(path, expected, deadline, cap=4 << 20, keep=False):
    global OLD_TOTAL
    key = str(path)
    need(type(expected["bytes"]) is int and 0 <= expected["bytes"] <= cap, "bounded_original_pin")
    if key not in OLD_INPUTS:
        need(len(OLD_INPUTS) < 64 and OLD_TOTAL + expected["bytes"] <= 16 << 20,
             "complete_original_input_total_cap")
    pin, raw, meta = io.read_file(path, deadline, cap, keep=keep)
    need(pin == expected, "original_full_pin:" + key)
    row = {"pin": pin, "metadata": meta}
    need(key not in OLD_INPUTS or OLD_INPUTS[key] == row, "same_prior_input_during_admission")
    if key not in OLD_INPUTS:
        OLD_TOTAL += pin["bytes"]
    OLD_INPUTS[key] = row
    STATE["original_before"] = dict(OLD_INPUTS)
    return raw, meta


def current_owner(deadline):
    spec, _, _ = support.read_json(SOURCE / "OWNER_RUNTIME.json", deadline, 65536)
    need(spec["schema"] == "hepta.minilm.original-owner7-runtime.v1"
         and len(spec["files"]) == 15, "original_qualified_owner_runtime")
    result = {}
    for path, expected in sorted(spec["files"].items()):
        pin, _, meta = io.read_file(Path(path), deadline, 32 << 20, single=False)
        need(pin == expected, "same_owner_runtime:" + path)
        result[path] = {"pin": pin, "metadata": meta}
    return result


def original_evidence():
    binding = AUTH["original_failure"]
    H = binding["H"]
    need(binding["accepted_by_Root"] is True
         and binding["publication"] == "0638a45be5cfe2b985433c5481b1390ce74d0a15"
         and H["job_id"] == "1a2b229feb6-d253-2f274" and H["exit_code"] == 1
         and all(H[k] is True for k in ("complete", "durable", "terminal"))
         and type(H["request_digest"]) is str and len(H["request_digest"]) == 64,
         "closed_original_failed_H")
    root = OLD / "deploy_v1"
    raw, _ = remember(root / "OUTPUT_MANIFEST.json", binding["manifest_pin"], DEADLINE, 65536, True)
    mf = json.loads(raw)
    names = {"RESULT.json", "jobs/00.json"} | {
        "commands/fetch_00." + name for name in ("argv.json", "stdin.bin", "stdout.bin", "stderr.bin", "receipt.json")}
    need(mf["schema"] == "hepta.minilm.deployment-output-manifest.v1"
         and mf["stage"] == "deploy" and set(mf["files"]) == names, "exact_failed_output_inventory")
    values = {}
    for name in sorted(names):
        raw, _ = remember(root / name, mf["files"][name], DEADLINE, 4 << 20, True)
        if name.endswith(".json"):
            values[name] = json.loads(raw)
    result, receipt, job = values["RESULT.json"], values["commands/fetch_00.receipt.json"], values["jobs/00.json"]
    need(mf["files"]["RESULT.json"] == binding["result_pin"]
         and mf["files"]["commands/fetch_00.receipt.json"] == binding["receipt_pin"]
         and mf["files"]["jobs/00.json"] == binding["job_pin"], "explicit_original_result_receipt_job")
    need(result["schema"] == "hepta.minilm.bounded-deployment-result.v1"
         and result["stage"] == "deploy" and result["passed"] is False
         and result["first_error"] is not None and not result["cleanup_errors"]
         and not result["python_cleanup"] and result["numeric_forward_calls"] == 0
         and result["inference_library_imports"] == 0 and result["training_calls"] == 0
         and len(result["commands"]) == 1 and result["commands"][0]["name"] == "fetch_00"
         and result["commands"][0]["receipt"] == receipt, "preserved_failed_stage_not_installation")
    need(receipt["started"] is True and receipt["passed"] is False and receipt["returncode"] == -9
         and receipt["first_error"]["message"] == "absolute_deadline"
         and receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True
         and receipt["process_group_absent"] is True and receipt["cleanup_error"] is None
         and receipt["eof"] == {"stdout": True, "stderr": True}
         and receipt["linux_subreaper"]["restored"] is True, "closed_original_failed_owner")
    legacy, legacy_pin, _ = support.read_json(SOURCE / "LEGACY_SOURCE_FREEZE.json", DEADLINE, 65536)
    need(result["source_freeze"] == legacy_pin
         and result["source_before"] == result["source_after"] == legacy["files"], "same_original_frozen_source")
    remember(OLD / "source_v1" / "SOURCE_FREEZE.json", legacy_pin, DEADLINE, 65536)
    for name, expected in sorted(legacy["files"].items()):
        need(name and "/" not in name and "\\" not in name and name not in (".", ".."), "legacy_source_name")
        remember(OLD / "source_v1" / name, expected, DEADLINE, 1 << 20)
    need(job["schema"] == "hepta.minilm.single-acquisition.v1"
         and job["kind"] == "wheel" and job["index"] == 0
         and job["bytes"] == FULL["bytes"] and job["sha256"] == FULL["sha256"]
         and job["byte_cap"] == FULL["bytes"] and job["output"] == str(OLD_PREFIX),
         "original_exact_ORT_job")
    need(len(result["acquisitions"]) == 1
         and result["acquisitions"][0]["complete"] is False
         and result["acquisitions"][0]["path"] == str(OLD_PREFIX)
         and result["acquisitions"][0]["job_pin"] == binding["job_pin"], "original_failed_acquisition")
    row = result["acquisitions"][0]["prefix"]
    prefix, meta = remember(OLD_PREFIX, FIRST_PREFIX, DEADLINE, FIRST_PREFIX["bytes"], True)
    need(row["pin"] == FIRST_PREFIX and row["metadata"] == meta and row["not_accepted"] is True,
         "same_original_unaccepted_prefix")
    STATE["original_before"] = dict(OLD_INPUTS)
    STATE["original_H"] = H
    return prefix, job["url"]


def resume_evidence(url):
    binding = AUTH["resume_failure"]
    H = binding["H"]
    need(binding["accepted_by_Root"] is True
         and binding["publication"] == "571968ddaee8d1c770d7763d241e10a7e7ed0ab0"
         and H["job_id"] == "1a2b2848821-d253-2fa6f"
         and H["request_digest"] == "e63cad40b9ae7ec9dd2818b040cd91c1dac12c2fb26681d3d677c2eba8a01d41"
         and H["exit_code"] == 1 and all(H[k] is True for k in ("complete", "durable", "terminal")),
         "closed_connection_reset_H")
    raw, _ = remember(RESUME / "run_v1/OUTPUT_MANIFEST.json", binding["manifest_pin"],
                      DEADLINE, 65536, True)
    mf = json.loads(raw)
    names = {"run_v1/RESULT.json", "run_v1/JOB.json",
             "wheelhouse_v1/" + FILENAME, "wheelhouse_v1/" + FILENAME + ".prefix"} | {
        "run_v1/commands/acquire_ort_resume." + suffix for suffix in
        ("argv.json", "stdin.bin", "stdout.bin", "stderr.bin", "receipt.json")}
    need(mf["schema"] == "hepta.minilm.ort-acquisition-output-manifest.v1"
         and mf["scope"] == str(RESUME) and set(mf["files"]) == names
         and mf["complete_wheel_inventory"] is True
         and mf["installations"] == mf["forwards"] == 0, "exact_failed_resume_inventory")
    values = {}
    for name in sorted(names):
        kept = name.endswith(".json") or name.endswith(".stdout.bin") or name == "wheelhouse_v1/" + FILENAME
        raw, _ = remember(RESUME / name, mf["files"][name], DEADLINE, FULL["bytes"], kept)
        if name.endswith(".json") or name.endswith(".stdout.bin"):
            values[name] = json.loads(raw)
        elif name == "wheelhouse_v1/" + FILENAME:
            prefix = raw
    result = values["run_v1/RESULT.json"]
    receipt = values["run_v1/commands/acquire_ort_resume.receipt.json"]
    response = values["run_v1/commands/acquire_ort_resume.stdout.bin"]
    job = values["run_v1/JOB.json"]
    need(mf["files"]["run_v1/RESULT.json"] == binding["result_pin"]
         and mf["files"]["run_v1/JOB.json"] == binding["job_pin"]
         and mf["files"]["run_v1/commands/acquire_ort_resume.receipt.json"] == binding["receipt_pin"]
         and mf["files"]["run_v1/commands/acquire_ort_resume.stdout.bin"] == binding["stdout_pin"],
         "explicit_failed_resume_originals")
    need(result["schema"] == "hepta.minilm.ort-prefix-acquisition-result.v1"
         and result["passed"] is False and result["first_error"] is not None
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["wheel_accepted_for_future_deployment"] is False
         and result["installation_attempts"] == result["numeric_forward_calls"] == result["retries"] == 0
         and result["numeric_epoch_admitted"] is False
         and result["original_before"] == result["original_after"]
         and result["source_before"] == result["source_after"]
         and result["owner_runtime_before"] == result["owner_runtime_after"],
         "failed_resume_identity_closure_not_success")
    prior_freeze, prior_pin, _ = support.read_json(SOURCE / "PRIOR_SOURCE_FREEZE.json", DEADLINE, 65536)
    need(result["source_freeze"] == prior_pin
         and {name: row["pin"] for name, row in result["source_before"].items()} == prior_freeze["files"],
         "same_failed_resume_source")
    remember(RESUME / "source_v1/SOURCE_FREEZE.json", prior_pin, DEADLINE, 65536)
    for name, expected in sorted(prior_freeze["files"].items()):
        need(name and "/" not in name and "\\" not in name and name not in (".", ".."), "prior_source_name")
        _, meta = remember(RESUME / "source_v1" / name, expected, DEADLINE, 1 << 20)
        need(result["source_before"][name] == {"pin": expected, "metadata": meta}, "prior_source_current")
    need(all(OLD_INPUTS.get(path) == row for path, row in result["original_before"].items()),
         "first_failure_inputs_still_same")
    need(len(result["commands"]) == 1 and result["commands"][0]["name"] == "acquire_ort_resume"
         and result["commands"][0]["receipt"] == receipt
         and result["commands"][0]["receipt_pin"] == binding["receipt_pin"]
         and receipt["started"] is True and receipt["passed"] is False and receipt["returncode"] == 1
         and receipt["first_error"]["message"] == "child_exit_nonzero"
         and receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True
         and receipt["process_group_absent"] is True and receipt["cleanup_error"] is None
         and receipt["eof"] == {"stdout": True, "stderr": True}
         and receipt["linux_subreaper"]["restored"] is True, "fully_closed_failed_resume_owner")
    need(job["schema"] == "hepta.minilm.ort-resume-job.v1" and job["url"] == url
         and job["full"] == FULL and job["prefix"] == FIRST_PREFIX
         and job["sources"] == prior_freeze["files"]
         and job["output"] == str(RESUME / "wheelhouse_v1" / FILENAME)
         and response["job_pin"] == binding["job_pin"], "same_original_job_and_URL")
    need(response["schema"] == "hepta.minilm.ort-resume-response.v1" and response["complete"] is False
         and response["error"]["type"] == "ConnectionResetError" and not response["cleanup_errors"]
         and response["request_attempts"] == 1 and response["response_status"] == 206
         and response["range"] == "bytes=1572864-"
         and response["response_headers"]["Content-Range"] == ["bytes 1572864-17097530/17097531"]
         and response["network_bytes"] == 3407872 and response["seed_bytes"] == FIRST_PREFIX["bytes"]
         and response["written_bytes"] == PREFIX["bytes"] and response["written_sha256"] == PREFIX["sha256"]
         and response["redirects_followed"] == response["retries"] == 0
         and response["default_https_verified"] is True
         and response["source_before"] == response["source_after"] == result["source_before"],
         "actual_connection_reset_partial")
    target = RESUME / "wheelhouse_v1" / FILENAME
    need(mf["files"]["wheelhouse_v1/" + FILENAME] == PREFIX
         and mf["files"]["wheelhouse_v1/" + FILENAME + ".prefix"] == FIRST_PREFIX
         and result["wheel_observation"] == {"path": str(target), **OLD_INPUTS[str(target)]},
         "same_complete_observed_partial_file")
    STATE["resume_H"] = H
    STATE["resume_failure"] = {"publication": binding["publication"], "result_pin": binding["result_pin"],
        "manifest_pin": binding["manifest_pin"], "stdout_pin": binding["stdout_pin"],
        "partial_path": str(target), "partial": OLD_INPUTS[str(target)],
        "original_response_error": response["error"], "accepted_as_complete_wheel": False}
    return prefix


def put(path, value):
    before = len(io.CLEANUP)
    io.write_json(path, value)
    pin, raw, meta = io.read_file(path, FINAL, 4 << 20, keep=True)
    need(json.loads(raw) == value and len(io.CLEANUP) == before, "written_evidence_complete_close")
    return {"pin": pin, "metadata": meta}


def after_sources():
    result = {}
    for name, before in sorted(BOOT_SOURCES.items()):
        pin, _, meta = io.read_file(SOURCE / name, FINAL, 1 << 20)
        result[name] = {"pin": pin, "metadata": meta}
        need(result[name] == before, "source_after_exact:" + name)
    pin, _, meta = io.read_file(SOURCE / "SOURCE_FREEZE.json", FINAL, 65536)
    need(pin == freeze_pin and meta == freeze_meta, "freeze_after_exact")
    pin, _, meta = io.read_file(AUTH_PATH, FINAL, 65536)
    need(pin == auth_pin and meta == auth_meta, "auth_after_exact")
    return result


def phases():
    STATE["owner_runtime_before"] = current_owner(DEADLINE)
    _, url = original_evidence()
    prefix = resume_evidence(url)
    import ort_response
    ort_response.url_gate(url)
    import owned_command as owner
    need(ort_response.FULL == FULL and ort_response.PREFIX == PREFIX, "same_response_contract")
    support.fresh(ROOT / "wheelhouse_v1")
    disk.admit(DEADLINE)
    io.write_new(COPIED, prefix)
    pin, _, meta = io.read_file(COPIED, DEADLINE, PREFIX["bytes"])
    need(pin == PREFIX, "new_copy_complete_prefix")
    STATE["copied_prefix"] = {"path": str(COPIED), "pin": pin, "metadata": meta}
    job = {"schema": "hepta.minilm.ort-segmented-job.v1", "url": url,
        "full": FULL, "prefix": PREFIX, "copied_prefix": str(COPIED),
        "copied_prefix_metadata": meta, "output": str(TARGET),
        "deadline": min(DEADLINE, time.monotonic() + 900), "sources": FREEZE["files"],
        "segments": ort_response.fixed_segments(), "segment_seconds": 60}
    put(OUTPUT / "JOB.json", job)
    job_pin = io.file_identity(OUTPUT / "JOB.json", DEADLINE, 65536)
    argv = [sys.executable, "-I", "-S", "-B", str(SOURCE / "ort_response.py"),
            str(OUTPUT / "JOB.json"), job_pin["sha256"]]
    env = {"PATH": "/usr/bin:/bin", "HOME": str(OUTPUT / "home"),
        "TMPDIR": str(OUTPUT / "tmp"), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "TZ": "UTC", "PYTHONDONTWRITEBYTECODE": "1"}
    command = {"name": "acquire_ort_segments", "attempted": True, "receipt": None,
               "receipt_pin": None, "job_pin": job_pin}
    STATE["commands"].append(command)
    primary = None
    try:
        result = owner.run(argv, SOURCE, env, OUTPUT / "commands", command["name"],
            min(DEADLINE, time.monotonic() + 930), 65536, stderr_limit=1 << 20,
            disk_root=ROOT, disk_limit=64 << 20, disk_measure=disk)
        response = json.loads(result["stdout"])
        STATE["response"] = response
        need(response["schema"] == "hepta.minilm.ort-segmented-response.v1"
             and response["job_pin"] == job_pin and response["complete"] is True
             and response["request_attempts"] == response["completed_segments"] == 24
             and response["redirects_followed"] == 0
             and response["retries"] == response["numeric_forwards"] == response["installation_attempts"] == 0
             and response["default_https_verified"] is True
             and response["written_bytes"] == FULL["bytes"]
             and response["written_sha256"] == FULL["sha256"], "one_complete_fixed_response")
        need(response["segments_expected"] == job["segments"] and len(response["segments"]) == 24
             and all({key: row[key] for key in ("index", "start", "end")} == expected
                     and row["complete"] is True and row["response_status"] == 206
                     and row["eof_observed"] is True and row["response_closed"] is True
                     for row, expected in zip(response["segments"], job["segments"]))
             and response["network_bytes"] == FULL["bytes"] - PREFIX["bytes"]
             and response["seed_bytes"] == PREFIX["bytes"], "exact_twenty_four_segment_assembly")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            receipt, pin, _ = support.read_json(
                OUTPUT / "commands" / "acquire_ort_segments.receipt.json", FINAL, 2 << 20)
            command["receipt"], command["receipt_pin"] = receipt, pin
        except BaseException as exc:
            STATE["cleanup_errors"].append({"phase": "owner_receipt", "type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise
    receipt = command["receipt"]
    need(receipt["passed"] is True and receipt["returncode"] == 0
         and receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True
         and receipt["process_group_absent"] is True and receipt["cleanup_error"] is None
         and receipt["eof"] == {"stdout": True, "stderr": True}
         and receipt["linux_subreaper"]["restored"] is True, "complete_original_owner_chain")
    STATE["passed"] = True


support.fresh(OUTPUT)
for name in ("commands", "home", "tmp"):
    support.fresh(OUTPUT / name)
try:
    phases()
except BaseException as exc:
    STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    STATE["passed"] = False
finally:
    try:
        observed = {}
        for path, before in sorted(OLD_INPUTS.items()):
            pin, _, meta = io.read_file(Path(path), FINAL, FULL["bytes"])
            observed[path] = {"pin": pin, "metadata": meta}
            need(observed[path] == before, "original_after_unchanged:" + path)
        STATE["original_after"] = observed
        need(STATE["original_before"] == observed, "complete_original_set_unchanged")
    except BaseException as exc:
        STATE["cleanup_errors"].append({"phase": "original_after", "type": type(exc).__name__, "message": str(exc)})
    for field, action, before in (
            ("source_after", after_sources, "source_before"),
            ("owner_runtime_after", lambda: current_owner(FINAL), "owner_runtime_before")):
        try:
            STATE[field] = action()
            need(STATE[field] == STATE[before], "after_equal:" + field)
        except BaseException as exc:
            STATE["cleanup_errors"].append({"phase": field, "type": type(exc).__name__, "message": str(exc)})
    try:
        if STATE["copied_prefix"] is not None:
            pin, _, meta = io.read_file(COPIED, FINAL, PREFIX["bytes"])
            need({"path": str(COPIED), "pin": pin, "metadata": meta} == STATE["copied_prefix"],
                 "copied_prefix_retained_unchanged")
        if TARGET.exists():
            command = STATE["commands"][0] if STATE["commands"] else {}
            receipt = command.get("receipt")
            if receipt and receipt["process_group_absent"] is True:
                pin, _, meta = io.read_file(TARGET, FINAL, FULL["bytes"])
                STATE["wheel_observation"] = {"path": str(TARGET), "pin": pin, "metadata": meta}
                if STATE["passed"]:
                    need(pin == FULL, "post_owner_complete_wheel")
            else:
                STATE["wheel_observation"] = {"path": str(TARGET),
                    "pin": None, "not_hashed_possible_writer": True}
        if STATE["passed"]:
            need(STATE["wheel_observation"] is not None
                 and STATE["wheel_observation"]["pin"] == FULL, "required_complete_wheel")
        need(not list((OUTPUT / "tmp").iterdir()) and not list((OUTPUT / "home").iterdir()),
             "empty_owned_temporary_directories")
        disk.sample(ROOT, FINAL, strict=True)
    except BaseException as exc:
        STATE["cleanup_errors"].append({"phase": "artifact_and_disk_after", "type": type(exc).__name__, "message": str(exc)})
    STATE["python_cleanup"] = list(io.CLEANUP)
    STATE["IO_before_result"] = dict(io.IO)
    STATE["disk"] = disk.report()
    STATE["elapsed_ns_before_result"] = int((time.monotonic() - STARTED) * 1e9)
    STATE["passed"] = STATE["passed"] and not STATE["cleanup_errors"] and not io.CLEANUP
    STATE["wheel_accepted_for_future_deployment"] = bool(STATE["passed"])
    late = None
    try:
        put(OUTPUT / "RESULT.json", STATE)
        outputs = support.inventory(OUTPUT, FINAL, 8 << 20, 32)
        receipt = STATE["commands"][0].get("receipt") if STATE["commands"] else None
        no_possible_child_writer = not STATE["commands"] or (
            receipt is not None and receipt.get("process_group_absent") is True)
        wheels = support.inventory(ROOT / "wheelhouse_v1", FINAL, 32 << 20, 2) if (
            no_possible_child_writer and (ROOT / "wheelhouse_v1").exists()) else {"files": {}}
        entries = {"run_v1/" + key: value["pin"] for key, value in outputs["files"].items()}
        entries.update({"wheelhouse_v1/" + key: value["pin"] for key, value in wheels["files"].items()})
        if STATE["passed"]:
            need(entries.get("wheelhouse_v1/" + FILENAME) == FULL
                 and entries.get("wheelhouse_v1/" + FILENAME + ".prefix") == PREFIX,
                 "final_manifest_exact_wheel_and_prefix")
        put(OUTPUT / "OUTPUT_MANIFEST.json", {"schema": "hepta.minilm.ort-segmented-output-manifest.v1",
            "scope": str(ROOT), "files": entries, "complete_wheel_inventory": no_possible_child_writer,
            "installations": 0, "forwards": 0})
        need(not io.CLEANUP, "late_output_cleanup")
    except BaseException as exc:
        late = {"type": type(exc).__name__, "message": str(exc)}
    summary = {"passed": bool(STATE["passed"] and late is None and not io.CLEANUP),
        "first_error": STATE["first_error"], "late_output_error": late,
        "cleanup_errors": STATE["cleanup_errors"], "python_cleanup": list(io.CLEANUP),
        "owner_attempts": len(STATE["commands"]), "installations": 0, "numeric_forwards": 0}
    sys.stdout.write(json.dumps(summary, sort_keys=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()
raise SystemExit(0 if summary["passed"] else 1)
