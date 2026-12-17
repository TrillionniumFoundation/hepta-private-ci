"""One source-audited stdlib child and durable bounded-prefix evidence.

Only this Popen process group is eligible for cleanup.  Complete waited child
cost is recorded; this is not a runtime proof about arbitrary descendants.
"""
import time
ENTRY = time.monotonic()
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import zipfile

MiB = 1024 ** 2
LIMITS = {"combined_CPU_seconds": 10, "whole_wall_seconds": 30,
          "prefix_bytes": 946641, "prefix_files": 2, "child_CPU_soft_hard": [8, 9],
          "child_AS_bytes": 384 * MiB, "child_file_size_bytes": 16 * MiB,
          "setup_wait_verify_alarm_seconds": 25, "owned_child_cleanup_seconds": 3,
          "outer_timeout_seconds": 35, "minimum_free_bytes": 64 * MiB,
          "emergency_reserve_bytes": MiB, "reader_stdout_bytes": 8 * MiB,
          "all_raw_output_bytes": 8 * MiB}
EXPECTED = [(198550, "92f508f4e06ec524254259f9c091c35269c2f16e91930d38bd397d4f3a7b4a47"),
            (748091, "53fd1f4dbc54d35abf6d5746ee93e50041ca332f0f92dc2c3e761d7a3e810a00")]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def cpu(r):
    return r.ru_utime + r.ru_stime


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_once(path, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw, "RECEIPT_READBACK")
    return {"bytes": len(raw), "sha256": sha(raw)}


def expiry(*unused):
    raise TimeoutError("FIXED_SETUP_WAIT_VERIFY_DEADLINE")


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (384 * MiB, 384 * MiB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * MiB, 16 * MiB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def tool_pin():
    path = Path(sys.executable).resolve(strict=True)
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= 32 * MiB, "PYTHON_BINARY_BOUND")
    raw = path.read_bytes()
    after = path.stat()
    sig = lambda s: [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]
    need(sig(before) == sig(after) and len(raw) == before.st_size, "PYTHON_BINARY_CHANGED")
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw), "signature": sig(after),
            "version": sys.version, "numeric_profile": "standard library only; no numerical model backend"}


def cost(child_entry, waited):
    own = cpu(resource.getrusage(resource.RUSAGE_SELF))
    child_delta = cpu(resource.getrusage(resource.RUSAGE_CHILDREN)) - child_entry
    direct = waited["CPU_seconds"] if waited is not None else 0.0
    return {"full_owner_CPU_seconds": own, "waited_direct_child_CPU_seconds": direct,
            "entry_RUSAGE_CHILDREN_CPU_seconds": child_entry,
            "RUSAGE_CHILDREN_delta_CPU_seconds": child_delta,
            "combined_CPU_seconds": own + max(direct, child_delta),
            "entry_wall_seconds": time.monotonic() - ENTRY,
            "cost_scope": "full owner plus maximum of waited direct-child CPU and waited-children delta; no unknown-family completeness claim"}


def within(c):
    numeric = [v for k, v in c.items() if k != "cost_scope"]
    return all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in numeric) and c["combined_CPU_seconds"] <= 10 and c["entry_wall_seconds"] <= 30


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("PYTHON_OPTIMIZE_FORBIDDEN")
    work = Path(__file__).resolve().parent
    out = work / "actual_v1"
    raw_dir = out / "raw"
    owned = False
    reserve_owned = False
    child = None
    waited = None
    cleanup_error = None
    publication_error = None
    inputs = {}
    child_entry = cpu(resource.getrusage(resource.RUSAGE_CHILDREN))
    result = {"schema": "hepta.fixed-declared-prefix-owner.v1", "status": "FAILED", "error": None,
              "process_launch_attempts": 0, "scientific_child_launches": 0, "original_data_write_operations": 0,
              "complete_unknown_descendant_family_proven": False,
              "no_original_producer_import_or_model_execution": True,
              "atomic_cross_file_snapshot": False, "policy_value_or_prediction_quality_certified": False,
              "result_cost_is_pre_archive_snapshot": True}
    signal.signal(signal.SIGALRM, expiry)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 25 - (time.monotonic() - ENTRY)))
    try:
        need(len(sys.argv) == 1, "NO_DYNAMIC_ARGUMENTS")
        need(sys.version.split()[0] == "3.14.4", "PREDECLARED_STDLIB_VERSION")
        protocol_raw = (work / "PROTOCOL_FROZEN.json").read_bytes()
        protocol = json.loads(protocol_raw)
        need(protocol["review_status"] == "APPROVED_FIXED_METHOD", "NOT_APPROVED")
        need(protocol["limits"] == LIMITS, "FIXED_LIMITS_CHANGED")
        for name, spec in protocol["execution_inputs"].items():
            need(name in {"read_prefixes.py", "run_once.py", "CLAIMS.private.json"}, "INPUT_NAME")
            path = work / name
            need(not path.is_symlink() and path.is_file(), "FIXED_SOURCE_TYPE")
            raw = path.read_bytes()
            need({"bytes": len(raw), "sha256": sha(raw)} == spec, "FIXED_INPUT_PIN:" + name)
            inputs[name] = raw
        need(set(inputs) == {"read_prefixes.py", "run_once.py", "CLAIMS.private.json"}, "COMPLETE_SOURCE_SET")
        inputs["PROTOCOL_FROZEN.json"] = protocol_raw
        claims = json.loads(inputs["CLAIMS.private.json"])
        need([(t["prefix"]["bytes"], t["prefix"]["sha256"]) for t in claims["targets"]] == EXPECTED, "FIXED_TWO_CLAIMS")
        result.update(protocol_sha256=sha(protocol_raw), source_sha256=sha(inputs["read_prefixes.py"]),
                      owner_sha256=sha(inputs["run_once.py"]), claims_sha256=sha(inputs["CLAIMS.private.json"]))
        result["python_before"] = tool_pin()
        fs = os.statvfs(work)
        need(fs.f_bavail * fs.f_frsize >= 64 * MiB + MiB, "OUTPUT_CAPACITY_64MIB_PLUS_RESERVE")
        out.mkdir(mode=0o700)
        owned = True
        raw_dir.mkdir(mode=0o700)
        write_once(out / "FIXED_INPUTS_MANIFEST.json", {n: {"bytes": len(b), "sha256": sha(b)} for n, b in inputs.items()})
        reserve = out / "EMERGENCY_RECEIPT_RESERVE.private"
        reserve_bytes = hashlib.shake_256(b"hepta.fixed-declared-prefix-owner.reserve.v1").digest(MiB)
        with reserve.open("xb") as f:
            reserve_owned = True
            f.write(reserve_bytes)
            f.flush()
            os.fsync(f.fileno())
        need(reserve.read_bytes() == reserve_bytes and reserve.stat().st_blocks * 512 >= MiB, "PHYSICALLY_ALLOCATED_RESERVE")
        sync_dir(out)
        with (out / "reader.stdout").open("xb") as stdout, (out / "reader.stderr").open("xb") as stderr:
            result["process_launch_attempts"] = 1
            child = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(work / "read_prefixes.py")],
                cwd=work, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": "0"},
                start_new_session=True, preexec_fn=child_limits)
            result["scientific_child_launches"] = 1
            pid, status, usage = os.wait4(child.pid, 0)
            waited = {"pid": pid, "raw_status": status, "exit_code": os.waitstatus_to_exitcode(status),
                      "CPU_seconds": cpu(usage), "maxrss_platform_units": usage.ru_maxrss}
            child.returncode = waited["exit_code"]
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        need(waited["exit_code"] == 0, "READER_EXIT")
        observed_raw = (out / "reader.stdout").read_bytes()
        need(len(observed_raw) <= 8 * MiB, "READER_OUTPUT_BOUND")
        observed = json.loads(observed_raw)
        need(observed["source_sha256"] == result["source_sha256"] and observed["claims_sha256"] == result["claims_sha256"], "READER_IDENTITY")
        need(observed["data_observation_complete"] is True and observed["error"] is None and
             observed["status"] == "COMPLETE_BOUNDED_READONLY_OBSERVATION_NOT_EFFECT_CERTIFICATE", "INCOMPLETE_OBSERVATION")
        need(observed["total_original_prefix_bytes_read"] == 946641 and len(observed["read_evidence"]) == 2 and
             [t["index"] for t in observed["targets"]] == [0, 1], "FIXED_COMPLETE_EXTENT")
        for i, ((count, digest), evidence) in enumerate(zip(EXPECTED, observed["read_evidence"])):
            need(evidence["index"] == i and evidence["read_bytes"] == count and evidence["actual_prefix_sha256"] == digest and
                 evidence["complete_declared_length"] is True and evidence["claimed_prefix_sha_matches"] is True and
                 evidence["stable_read_version"] is True and evidence["original_suffix_read"] is False, "PREFIX_BINDING")
            need(pin(raw_dir / (str(i) + ".PREFIX.private.jsonl")) == {"bytes": count, "sha256": digest}, "RETAINED_RAW_BINDING")
        allowed = {str(i) + suffix for i in range(2) for suffix in
                   (".PREFIX.private.jsonl", ".REQUEST_OBJECT.private.json", ".FORECAST_OBJECT.private.json")}
        raw_files = list(raw_dir.iterdir())
        need(all(x.is_file() and not x.is_symlink() and x.name in allowed for x in raw_files), "RAW_OUTPUT_SET")
        need(sum(x.stat().st_size for x in raw_files) <= 8 * MiB, "RAW_OUTPUT_SIZE")
        for target in observed["targets"]:
            need(target["data_interpretation_complete"] is True and target["error"] is None, "TARGET_PARSE_INCOMPLETE")
            for field in ("request", "forecast"):
                item = target[field].get("recovered_object")
                if item is not None:
                    need(item["file"] in allowed and pin(raw_dir / item["file"]) == {k: item[k] for k in ("bytes", "sha256")}, "RECOVERED_OBJECT_BINDING")
        result["python_after"] = tool_pin()
        need(result["python_after"] == result["python_before"], "PYTHON_BINARY_CHANGED")
        need(all((work / n).read_bytes() == b for n, b in inputs.items()), "SOURCE_CHANGED")
        result.update(status="COMPLETE_BOUNDED_READONLY_OBSERVATION_NOT_EFFECT_CERTIFICATE",
                      data_bytes=946641, prefix_files=2, complete_prefix_bindings=True,
                      all_independent_versions_stable=observed["all_independent_versions_stable"],
                      input_content_bound_count=sum(t["input_content_bound_to_claim"] for t in observed["targets"]),
                      canonical_forecast_recovered_count=sum(t["forecast"]["canonical_object_recovered"] for t in observed["targets"]),
                      qualified_768_feature_tensor_count=0,
                      default_EUR_USD_profile_mismatch_count=sum(t["profile_instrument_mismatch_preserved"] for t in observed["targets"]))
    except BaseException as exc:
        result["status"] = "FAILED"
        result["error"] = type(exc).__name__ + ":" + str(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if child is not None and waited is None:
            try:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                deadline = time.monotonic() + 3
                while True:
                    pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                    if pid:
                        break
                    need(time.monotonic() < deadline, "OWNED_CHILD_REAP_DEADLINE")
                    time.sleep(0.01)
                waited = {"pid": pid, "raw_status": status, "exit_code": os.waitstatus_to_exitcode(status),
                          "CPU_seconds": cpu(usage), "maxrss_platform_units": usage.ru_maxrss}
                child.returncode = waited["exit_code"]
            except BaseException as exc:
                cleanup_error = type(exc).__name__ + ":" + str(exc)
                result["status"] = "FAILED"
        result["waited_child"] = waited
        result["cleanup_error"] = cleanup_error
        result["cost_before_retention"] = cost(child_entry, waited)
        if not within(result["cost_before_retention"]) or cleanup_error is not None or (child is not None and waited is None):
            result["status"] = "FAILED"
        result_pin = archive_pin = complete_cost_pin = None
        if owned:
            try:
                if reserve_owned:
                    (out / "EMERGENCY_RECEIPT_RESERVE.private").unlink()
                    reserve_owned = False
                retained = {}
                for name in ["reader.stdout", "reader.stderr", "FIXED_INPUTS_MANIFEST.json"]:
                    path = out / name
                    if path.exists():
                        retained[name] = pin(path)
                if raw_dir.exists():
                    for path in sorted(raw_dir.iterdir()):
                        need(path.is_file() and not path.is_symlink(), "RETAINED_PREFIX_FILE_TYPE")
                        retained["raw/" + path.name] = pin(path)
                result["retained_output_pins"] = retained
                result["failed_prefix_or_unknown_child_work_is_not_zero_work"] = True
                result_pin = write_once(out / "RESULT.json", result)
                payloads = {"source/" + n: b for n, b in inputs.items()}
                for name in retained:
                    payloads["actual/" + name] = (out / name).read_bytes()
                payloads["actual/RESULT.json"] = (out / "RESULT.json").read_bytes()
                archive = out / "COMPLETE_DECLARED_PREFIX_EVIDENCE.private.zip"
                with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as z:
                    for name, data in payloads.items():
                        z.writestr(name, data)
                with archive.open("rb") as f:
                    os.fsync(f.fileno())
                with zipfile.ZipFile(archive, "r") as z:
                    need(z.namelist() == list(payloads) and all(z.read(n) == b for n, b in payloads.items()), "COMPLETE_ZIP_READBACK")
                archive_pin = pin(archive)
                sync_dir(out)
            except BaseException as exc:
                publication_error = type(exc).__name__ + ":" + str(exc)
        c = cost(child_entry, waited)
        provisional = (result["status"] == "COMPLETE_BOUNDED_READONLY_OBSERVATION_NOT_EFFECT_CERTIFICATE" and
            publication_error is None and result_pin is not None and archive_pin is not None and within(c))
        complete = {"schema": "hepta.fixed-prefix-complete-cost.v1", "status": "PASS" if provisional else "FAILED",
                    "protocol_sha256": result.get("protocol_sha256"), "source_sha256": result.get("source_sha256"),
                    "owner_sha256": result.get("owner_sha256"), "cost": c, "result": result_pin, "archive": archive_pin,
                    "publication_error": publication_error, "original_outer_exit_and_final_stdout_required": True}
        if owned:
            try:
                complete_cost_pin = write_once(out / "COMPLETE_COST.json", complete)
                sync_dir(out)
                sync_dir(work)
            except BaseException as exc:
                publication_error = type(exc).__name__ + ":" + str(exc)
        final_cost = cost(child_entry, waited)
        passed = provisional and publication_error is None and complete_cost_pin is not None and within(final_cost)
        final = {"status": "PASS" if passed else "FAILED", "result": result_pin,
                 "archive": archive_pin, "complete_cost": complete_cost_pin, "final_cost": final_cost,
                 "publication_error": publication_error, "fallback_result_if_not_persisted": result if result_pin is None else None,
                 "no_prediction_or_policy_quality_claim": True}
        print(json.dumps(final, sort_keys=True, allow_nan=False), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
