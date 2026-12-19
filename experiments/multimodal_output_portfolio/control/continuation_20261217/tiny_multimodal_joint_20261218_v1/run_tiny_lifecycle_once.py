"""Independent tiny synthetic owner: one execute, immediate normal collection."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time

CLI = "/home/qian-qi/.local/bin/hepta-compute"
SCIENCE_SHA256 = "eed469698c80ae5beef2f4583de94e1b3fcde0168642bfffdacb5d3488eb047e"
CAP = 2097152
WHOLE = 2100
START = time.monotonic()
WALL_START = time.time()
DEADLINE = START + WHOLE
ARTIFACTS = ["tiny_multimodal_bundle.zip", "tiny_multimodal_receipt.json"]
OUT = None
UNSAFE = False
LAST = None
FROZEN_SOURCE = None
ADAPTER_JOB = None
REPORT = {"schema": "hepta.ndu.tiny-multimodal-owner-candidate.v1", "phases": [],
          "execute_dispatch_count": 0, "collect_dispatch_count": 0,
          "compute_terminal_succeeded": False, "artifacts_received_verified": False,
          "synthetic_mechanism_gate_passed": False, "release_confirmed": False}


def sha_file(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            state.update(chunk)
    return state.hexdigest()


def save(name, value):
    path = OUT / name
    temporary = path.with_name(path.name + ".preparing")
    with temporary.open("xb") as stream:
        stream.write((json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def group_absent(pid):
    try:
        os.killpg(pid, 0)
        return False
    except ProcessLookupError:
        return True


def cleanup(proc, detail):
    global UNSAFE
    until = time.monotonic() + 2
    try:
        if not group_absent(proc.pid):
            detail.setdefault("cleanup_signals", []).append({"signal": "SIGTERM", "attempted": True})
            os.killpg(proc.pid, signal.SIGTERM)
            short = min(until, time.monotonic() + 0.5)
            while time.monotonic() < short and not group_absent(proc.pid):
                time.sleep(0.05)
            if not group_absent(proc.pid):
                detail.setdefault("cleanup_signals", []).append({"signal": "SIGKILL", "attempted": True})
                os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=max(0.001, until - time.monotonic()))
        detail["leader_reaped"] = True
        while time.monotonic() < until and not group_absent(proc.pid):
            time.sleep(0.05)
        detail["group_absent"] = group_absent(proc.pid)
    except BaseException as exc:
        detail["cleanup_error"] = type(exc).__name__
    finally:
        UNSAFE = detail.get("group_absent") is not True or bool(detail.get("cleanup_error"))


def phase(name, argv, seconds, reserve=0):
    global UNSAFE
    if UNSAFE or time.monotonic() + reserve >= DEADLINE:
        raise RuntimeError("UNSAFE_OR_PARENT_DEADLINE")
    budget = min(seconds, DEADLINE - time.monotonic() - reserve)
    detail = {"name": name, "argv": argv, "dispatch_intent": True,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "started_monotonic": time.monotonic(), "timeout_seconds": budget}
    REPORT["phases"].append(detail)
    save(name + ".intent.json", detail)
    proc = None
    dispatch_error = None
    stdout, stderr = OUT / (name + ".stdout"), OUT / (name + ".stderr")
    with stdout.open("xb", buffering=0) as out, stderr.open("xb", buffering=0) as err:
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    start_new_session=True)
            detail["owned_process_group"] = proc.pid
            until = time.monotonic() + budget
            while proc.poll() is None:
                if time.monotonic() >= until:
                    detail["timeout"] = True
                    break
                if max(os.fstat(out.fileno()).st_size, os.fstat(err.fileno()).st_size) > CAP:
                    detail["output_observation_limit_exceeded"] = True
                    break
                time.sleep(0.05)
        except BaseException as exc:
            dispatch_error = exc
            detail["dispatch_error"] = type(exc).__name__
        finally:
            if proc is not None:
                cleanup(proc, detail)
                detail["returncode"] = proc.returncode
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    detail["finished_monotonic"] = time.monotonic()
    for key, path in (("stdout", stdout), ("stderr", stderr)):
        detail[key] = {"path": str(path), "bytes": path.stat().st_size, "sha256": sha_file(path)}
        if path.stat().st_size > CAP:
            detail["output_observation_limit_exceeded"] = True
    save(name + ".receipt.json", detail)
    if dispatch_error is not None:
        raise dispatch_error
    if UNSAFE:
        raise RuntimeError("OWNED_GROUP_ABSENCE_UNCONFIRMED")
    if detail.get("output_observation_limit_exceeded"):
        raise RuntimeError("RAW_OUTPUT_OVER_LIMIT_PRESERVED")
    try:
        payload = json.loads(stdout.read_bytes())
    except (ValueError, UnicodeError):
        payload = None
    return payload, detail


def record(payload, cfg, expected):
    global LAST, FROZEN_SOURCE, ADAPTER_JOB
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        return None
    row = payload.get("result")
    if not isinstance(row, dict):
        raise RuntimeError("NORMAL_CLI_RECORD_MISSING")
    provider_key = "hc-" + hashlib.sha256(cfg["request_id"].encode()).hexdigest()[:40]
    if row.get("provider_request_id") != provider_key or row.get("provision_key") != provider_key:
        raise RuntimeError("NORMAL_PROVIDER_BINDING_MISMATCH")
    canonical = json.dumps(expected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if (row.get("request_id") != cfg["request_id"] or row.get("provider") != "colab"
            or row.get("account") != "qiqian" or row.get("intent") != expected
            or row.get("digest") != hashlib.sha256(canonical).hexdigest()):
        raise RuntimeError("NORMAL_CLI_IDENTITY_MISMATCH")
    if FROZEN_SOURCE is None:
        frozen = Path(row.get("source", ""))
        if (not frozen.is_absolute() or frozen.is_symlink() or frozen.stat().st_size != cfg["source_bytes"]
                or sha_file(frozen) != cfg["source_sha256"]):
            raise RuntimeError("ROUTER_FROZEN_SOURCE_MISMATCH")
        FROZEN_SOURCE = str(frozen)
    elif row.get("source") != FROZEN_SOURCE:
        raise RuntimeError("ROUTER_FROZEN_SOURCE_PATH_CHANGED")
    job = row.get("adapter_job_id")
    if ADAPTER_JOB is not None and job != ADAPTER_JOB:
        raise RuntimeError("ORIGINAL_ADAPTER_JOB_CHANGED")
    if job is not None:
        ADAPTER_JOB = job
    LAST = row
    return row


def terminal(row):
    if not row or row.get("state") != "REMOTE_TERMINAL":
        return False
    obs = row.get("receipts", {}).get("observation", {})
    return (obs.get("state") in ("succeeded", "failed", "cancelled", "timed_out")
            and obs.get("cloud_execution_stopped") is True
            and obs.get("job_id") == ADAPTER_JOB and ADAPTER_JOB is not None
            and row.get("outcome", {}).get("compute_succeeded") is (obs.get("state") == "succeeded"))


def verify_outputs(row, envelope_bytes):
    base = Path(row["outputs"]["directory"])
    if not base.is_absolute() or base.is_symlink() or base.resolve() != base:
        raise RuntimeError("OUTPUT_DIRECTORY_UNSAFE")
    files, logs = row["outputs"].get("files", []), row["outputs"].get("logs", {})
    if sorted(item.get("name") for item in files) != ARTIFACTS or set(logs) != {"stdout", "stderr"}:
        raise RuntimeError("INCOMPLETE_OUTPUT_SET")
    if row["outputs"].get("missing_expected_artifacts"):
        raise RuntimeError("MISSING_EXPECTED_ARTIFACTS")
    total = envelope_bytes
    per_artifact_cap = {"tiny_multimodal_bundle.zip": 1048576, "tiny_multimodal_receipt.json": 65536}
    for item in files + list(logs.values()):
        if "name" in item and item["bytes"] > per_artifact_cap[item["name"]]:
            raise RuntimeError("DECLARED_SMALL_ARTIFACT_LIMIT_EXCEEDED")
        path = Path(item["path"])
        if not path.is_absolute() or path.is_symlink() or not path.resolve().is_relative_to(base):
            raise RuntimeError("OUTPUT_PATH_UNSAFE")
        if (type(item.get("bytes")) is not int or not 0 <= item["bytes"] <= CAP
                or path.stat().st_size != item["bytes"] or sha_file(path) != item["sha256"]):
            raise RuntimeError("OUTPUT_BYTES_MISMATCH")
        total += item["bytes"]
        if "name" in item:
            promised = row.get("artifact_manifest", {}).get(item["name"], {})
            if promised.get("size") != item["bytes"] or promised.get("sha256") != item["sha256"]:
                raise RuntimeError("TERMINAL_MANIFEST_MISMATCH")
        elif item.get("complete") is not True:
            raise RuntimeError("INCOMPLETE_LOG")
    REPORT["aggregate_received_bytes_including_envelope"] = total
    if total > CAP:
        raise RuntimeError("AGGREGATE_OUTPUT_OVER_LIMIT_ORIGINALS_RETAINED")
    REPORT["artifacts_received_verified"] = True


def main():
    global OUT
    with Path(sys.argv[1]).open("rb") as stream:
        cfg_raw = stream.read(65537)
    if len(cfg_raw) > 65536:
        raise RuntimeError("CONTROLLER_CONFIGURATION_TOO_LARGE")
    cfg = json.loads(cfg_raw)
    os.umask(0o077)
    target = Path(cfg["task_dir"])
    if not target.is_absolute() or target.exists() or target.parent.resolve() != target.parent:
        raise RuntimeError("TASK_DIRECTORY_NOT_FRESH_OR_CANONICAL")
    target.mkdir(mode=0o700)
    OUT = target
    REPORT["controller_source_sha256"] = sha_file(__file__)
    REPORT["configuration_sha256"] = hashlib.sha256(cfg_raw).hexdigest()
    REPORT["observed_free_disk_bytes"] = shutil.disk_usage(OUT).free
    if REPORT["observed_free_disk_bytes"] < 67108864:
        raise RuntimeError("HOST_OUTPUT_SPACE_PRECHECK_FAILED")
    if cfg.get("source_sha256") != SCIENCE_SHA256:
        raise RuntimeError("FROZEN_TINY_SCIENCE_SOURCE_REQUIRED")
    REPORT["admission"] = {"scope": "source-initialized synthetic tiny model",
                           "external_model_or_input_refs": [], "normal_profile_unchanged": True}
    source = Path(cfg["source_path"])
    if (not source.is_absolute() or source.is_symlink()
            or source.stat().st_size != cfg["source_bytes"] or not 0 < cfg["source_bytes"] <= 262144
            or sha_file(source) != cfg["source_sha256"]):
        raise RuntimeError("SOURCE_IDENTITY_INVALID")
    expected = {"source_sha256": cfg["source_sha256"], "timeout": 600, "accelerator": "T4",
                "requested_provider": "colab", "requested_account": "qiqian",
                "artifacts": ARTIFACTS, "kaggle_internet": False, "kaggle_private": True}
    argv = [CLI, "plan", "--provider", "colab", "--account", "qiqian", "--accelerator", "T4",
            "--timeout", "600", "--request-id", cfg["request_id"], "--source", str(source)]
    for name in ARTIFACTS:
        argv.extend(["--artifact", name])
    payload, detail = phase("01_plan", argv + ["--json"], 120, reserve=315)
    row = record(payload, cfg, expected)
    if (detail.get("timeout") is True or detail.get("returncode") != 0 or row is None or row.get("state") != "PLANNED"
            or row.get("effects") or row.get("receipts") or row.get("lease_until", 0) <= time.time() + 30
            or not WALL_START <= datetime.datetime.fromisoformat(row["created_at"]).timestamp() <= time.time()):
        raise RuntimeError("PLAN_NOT_A_FRESH_ADMITTED_RECORD")
    REPORT["execute_dispatch_count"] = 1
    save("execute_once.intent.json", REPORT)
    payload, _ = phase("02_execute", [CLI, "execute", "--request-id", cfg["request_id"]], 1200, reserve=315)
    row = record(payload, cfg, expected)
    for index in range(2):
        if terminal(row):
            break
        if time.monotonic() + 435 >= DEADLINE:
            raise RuntimeError("ORIGINAL_OUTCOME_UNKNOWN_WITH_COLLECTION_RESERVE")
        if index:
            time.sleep(5)
        payload, _ = phase("03_inspect_" + str(index), [CLI, "inspect", "--request-id", cfg["request_id"]], 120, reserve=315)
        row = record(payload, cfg, expected)
    if not terminal(row):
        raise RuntimeError("ORIGINAL_REMOTE_COMPLETION_UNCONFIRMED")
    REPORT["terminal_received_monotonic"] = time.monotonic()
    REPORT["compute_terminal_succeeded"] = row.get("outcome", {}).get("compute_succeeded") is True
    REPORT["collect_dispatch_count"] = 1
    save("collect_once.intent.json", REPORT)
    REPORT["collect_dispatch_monotonic"] = time.monotonic()
    payload, detail = phase("04_collect", [CLI, "collect", "--request-id", cfg["request_id"], "--max-bytes", str(CAP)], 300)
    row = record(payload, cfg, expected)
    if detail.get("timeout") is True or detail.get("returncode") != 0 or row is None:
        raise RuntimeError("NORMAL_COLLECTION_NOT_CONFIRMED")
    verify_outputs(row, detail["stdout"]["bytes"])
    REPORT["release_confirmed"] = row.get("state") == "COLLECTED" and row.get("receipts", {}).get("release", {}).get("phase") == "released"
    REPORT["terminal_state"] = row.get("state")
    if not REPORT["release_confirmed"]:
        raise RuntimeError("ORIGINAL_RELEASE_NOT_CONFIRMED")
    REPORT["status"] = "TRANSPORT_VERIFIED_NUMERICAL_GATE_SEPARATE"


if __name__ == "__main__":
    code = 2
    try:
        main()
        code = 0
    except BaseException as exc:
        REPORT.update(status="NOT_ACCEPTED", error_type=type(exc).__name__, error=str(exc))
    finally:
        REPORT["elapsed_seconds"] = time.monotonic() - START
        REPORT["within_command_deadline_at_publication_check"] = time.monotonic() <= DEADLINE
        REPORT["strict_final_publication_within_2100_proved"] = False
        if not REPORT["within_command_deadline_at_publication_check"]:
            code = 2
        if OUT is not None and OUT.is_dir():
            save("owner_receipt.json", REPORT)
        print(json.dumps({"status": REPORT.get("status"), "error": REPORT.get("error"),
                          "execute_dispatch_count": REPORT["execute_dispatch_count"],
                          "collect_dispatch_count": REPORT["collect_dispatch_count"]}))
    raise SystemExit(code)
