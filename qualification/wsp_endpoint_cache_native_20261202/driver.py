#!/usr/bin/env python3
"""One source-frozen old/cached endpoint audit; zero neural forward or policy DP."""
import time
WALL0 = time.monotonic()
import resource
CPU0 = resource.getrusage(resource.RUSAGE_SELF)
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import stat
import subprocess
import sys
import traceback
import preparation as prep

TOTAL_SECONDS = 180.0
CLEANUP_SECONDS = 5.0
LOADER = ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "GLIBC_TUNABLES")
IMPL = "7c8d6e4c7f5fb17755dd95e7aeb056b54fc79eb18c33ae7494ef3f1dc40d8dda"
SOURCE_COMMIT = "1ab43bf67cc1e8008422a1b243cb91b3712603f7"
SOURCE_TREE = "3aaee2a4dd619b1bccfcb15b92acc3336970f693"
ATTEMPTS = []


def budget():
    remaining = TOTAL_SECONDS - (time.monotonic() - WALL0)
    if remaining <= CLEANUP_SECONDS:
        raise TimeoutError("original outer budget exhausted; no further invocation")
    return remaining


def private_directory(path):
    value = Path(path).lstat()
    assert stat.S_ISDIR(value.st_mode) and value.st_uid == os.geteuid()
    assert stat.S_IMODE(value.st_mode) == 0o700


def file_sha(path, maximum, require_owner=True, modes=None):
    stream, before = prep.opened(path, maximum, modes, require_owner)
    with stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        assert prep.metadata(before) == prep.metadata(os.fstat(stream.fileno()))
        assert prep.metadata(before) == prep.metadata(Path(path).lstat())
    return {"bytes": before.st_size, "sha256": digest}


def runtime_check(root, protocol):
    receipt_path = root / "bin/BINARY_RUNTIME_RECEIPT.json"
    raw = prep.read(receipt_path, 65536, protocol["runtime_receipt_sha256"], {0o600})
    receipt = prep.loads(raw)
    assert receipt["schema"] == "hepta.endpoint-cache.research-binary-intake.v1"
    assert receipt["source_commit"] == SOURCE_COMMIT
    assert receipt["source_tree"] == SOURCE_TREE
    assert receipt["build_kind"] == "release"
    assert receipt["implementation_sha256"] == IMPL
    binary = root / "bin/weight-endpoint-cache-research.source-bound.release"
    assert receipt["binary"] == str(binary)
    assert file_sha(binary, 64 * 1024 * 1024, modes={0o500}) == {
        "bytes": protocol["binary_bytes"], "sha256": protocol["binary_sha256"]}
    assert receipt["binary_bytes"] == protocol["binary_bytes"]
    assert receipt["binary_sha256"] == protocol["binary_sha256"]
    assert receipt["loader_environment"] == {key: os.environ.get(key) for key in LOADER}
    assert all(value is None for value in receipt["loader_environment"].values())
    assert list(os.uname()) == receipt["uname"]
    assert list(platform.libc_ver()) == receipt["libc"]
    assert Path("/proc/sys/kernel/random/boot_id").read_text().strip() == receipt["kernel_boot_id"]
    assert receipt["fegetround"] == ctypes.CDLL(None).fegetround() == 0
    libraries = receipt["libraries"]
    assert isinstance(libraries, list) and len(libraries) == 4
    assert len({item["path"] for item in libraries}) == 4
    for item in libraries:
        assert file_sha(Path(item["path"]), 32 * 1024 * 1024, require_owner=False) == {
            "bytes": item["bytes"], "sha256": item["sha256"]}
    python = receipt["python"]
    executable = str(Path(sys.executable).resolve())
    assert executable == python["path"]
    assert file_sha(Path(executable), 64 * 1024 * 1024, require_owner=False) == {
        "bytes": python["bytes"], "sha256": python["sha256"]}
    assert sys.version == python["version"]
    return receipt


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def stop_child(child):
    end = min(WALL0 + TOTAL_SECONDS, time.monotonic() + CLEANUP_SECONDS)
    result = {"attempted": True, "leader_reaped": child.poll() is not None,
              "owned_process_group_disappeared": False, "error": None}
    try:
        if not group_absent(child.pid):
            os.killpg(child.pid, signal.SIGKILL)
        if child.poll() is None:
            try:
                child.wait(timeout=max(0.001, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
        while time.monotonic() < end and not group_absent(child.pid):
            time.sleep(min(0.02, max(0.0, end - time.monotonic())))
        result["leader_reaped"] = child.poll() is not None
        result["owned_process_group_disappeared"] = group_absent(child.pid)
    except BaseException as error:
        result["error"] = type(error).__name__ + ": " + str(error)
    return result


def invoke(out, label, argv, request_info, timeout):
    remaining = budget()
    assert len(ATTEMPTS) < 2
    requested = {
        "schema": "hepta.endpoint-cache.invocation-request.v1",
        "sequence": len(ATTEMPTS), "label": label, "argv": argv,
        "request": request_info, "maximum_wall_seconds": min(timeout, remaining - CLEANUP_SECONDS),
        "neural_forward_calls": 0, "policy_DP_calls": 0,
    }
    prep.write_json(out / (label + ".REQUESTED.json"), requested)
    record = {"sequence": len(ATTEMPTS), "label": label, "started": False,
              "exit_code": None, "error": None, "cleanup": None}
    ATTEMPTS.append(record)
    start = time.monotonic()
    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    child = None
    output_path, error_path = out / (label + ".stdout"), out / (label + ".stderr")
    outfd = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    errfd = os.open(error_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(outfd, "wb") as stdout, os.fdopen(errfd, "wb") as stderr:
        try:
            child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout,
                                     stderr=stderr, start_new_session=True)
            record["started"] = True
            child.wait(timeout=requested["maximum_wall_seconds"])
            if not group_absent(child.pid):
                raise RuntimeError("leader exited with remaining owned group")
            if child.returncode != 0:
                raise RuntimeError("native invocation returned nonzero")
        except BaseException as error:
            record["error"] = type(error).__name__ + ": " + str(error)
            if child is not None:
                record["cleanup"] = stop_child(child)
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record["wall_seconds"] = time.monotonic() - start
    record["child_cpu_seconds"] = (
        after.ru_utime + after.ru_stime - cpu.ru_utime - cpu.ru_stime)
    record["exit_code"] = None if child is None else child.returncode
    record["stdout"] = file_sha(output_path, 4 * 1024 * 1024)
    record["stderr"] = file_sha(error_path, 4 * 1024 * 1024)
    prep.write_json(out / (label + ".RECEIPT.json"), record)
    if record["error"] is not None:
        raise RuntimeError("native failure prefix retained; no retry or later request")
    budget()
    return prep.read(output_path, 4 * 1024 * 1024, record["stdout"]["sha256"])


def verify_result(native, lineage):
    assert native["schema"] == "hepta.normalized-endpoint-cache.audit.v1"
    assert native["profile"] == prep.PROFILE and native["implementation_sha256"] == IMPL
    assert native["checkpoint_sha256"] == prep.CHECKPOINT_SHA
    assert native["rows"] == prep.ROWS and native["endpoint_words_verified"] == 2 * prep.ROWS
    wanted = lineage["historical_endpoint_words_sha256"]
    for key in ("reference_endpoint_words_sha256", "cached_endpoint_words_sha256",
                "historical_endpoint_words_sha256"):
        assert native[key] == wanted
    assert native["factor_words_verified"] == 56 and native["factor_table_bytes"] == 448
    factors = native["factors"]
    assert isinstance(factors, list) and len(factors) == 28
    table = bytearray()
    for index, factor in enumerate(factors):
        assert factor["ell"] == index // 4 and factor["m"] == index % 4
        table.extend(prep.word_hex(factor["f64_le_hex"], 2))
    assert prep.sha(table) == native["factor_table_sha256"]
    assert len(native["worlds"]) == 128
    for current, old in zip(native["worlds"], lineage["worlds"]):
        for key in ("world_id", "public_sha256", "rows", "ordered_state_keys_sha256"):
            assert current[key] == old[key]
        assert current["cached_reference_and_historical_words_equal"] is True
    for key, expected in {
        "cache_construction_factor_evaluations": 28,
        "qualification_reference_table_factor_evaluations": 28,
        "qualification_uncached_endpoint_calls": prep.ROWS,
        "qualification_cached_endpoint_calls": prep.ROWS,
        "cached_endpoint_factor_evaluations": 0,
        "cached_endpoint_lookups": prep.ROWS,
        "model_and_public_admissions": 128, "numerical_admissions": 1,
        "new_neural_forwards": 0, "new_DP_evaluations": 0,
    }.items():
        assert native[key] == expected
    for key in ("full_causal_graph_coverage_proved_by_this_function",
                "new_model_quality_gain_claimed", "wall_time_is_inference_delta",
                "production_eligible"):
        assert native[key] is False
    assert native["caller_raw_words_used_only_for_arithmetic_qualification"] is True
    assert native["NDU_status"] == "Unpriced"
    return {"endpoint_words_equal": 118512, "factor_words_equal": 56,
            "global_endpoint_words_sha256": wanted,
            "factor_table_sha256": native["factor_table_sha256"],
            "ordered_world_and_state_coverage_equal": True}


def run(root, expected_seal):
    os.umask(0o077)
    root = Path(root)
    private_directory(root)
    source = root / "source"
    private_directory(source)
    seal_raw = prep.read(source / "SOURCE_SEAL.json", 65536, expected_seal, {0o600})
    seal = prep.loads(seal_raw)
    captured = {"SOURCE_SEAL.json": seal_raw}
    assert set(seal["files"]) == {"driver.py", "preparation.py", "PROTOCOL.json"}
    for name, item in seal["files"].items():
        captured[name] = prep.read(source / name, 65536, item["sha256"], {0o600})
        assert len(captured[name]) == item["bytes"]
    assert captured["driver.py"] == prep.read(Path(__file__), 65536)
    assert captured["preparation.py"] == prep.read(Path(prep.__file__), 65536)
    protocol = prep.loads(captured["PROTOCOL.json"])
    assert protocol["execution_authorized"] is True
    assert protocol["profile"] == prep.PROFILE
    assert protocol["runtime_source_commit"] == SOURCE_COMMIT
    assert protocol["runtime_source_tree"] == SOURCE_TREE
    assert protocol["implementation_sha256"] == IMPL
    assert protocol["maximum_native_invocations"] == 2
    assert protocol["native_audit_deadline_seconds"] == 30
    assert protocol["outer_total_seconds"] == TOTAL_SECONDS
    assert protocol["worlds"] == 128 and protocol["rows"] == 59256
    assert protocol["new_neural_forward_budget"] == protocol["new_DP_budget"] == 0
    assert protocol["archive_sha256"] == prep.ARCHIVE_SHA
    out = root / "execution_v1"
    out.mkdir(mode=0o700)
    private_directory(out)
    (out / "source").mkdir(mode=0o700)
    for name, raw in captured.items():
        prep.put(out / "source" / name, raw)
    prep.write_json(out / "EXECUTION_INTENT.json", {
        "schema": "hepta.endpoint-cache.execution-intent.v1",
        "source_commit": seal["git_commit"], "source_seal_sha256": expected_seal,
        "maximum_native_invocations": 2, "new_neural_forward_budget": 0,
        "new_DP_budget": 0, "new_worlds": 0, "sequence": "identity then one arithmetic audit",
        "original_expected_words_immutable": True, "automatic_retry": False,
    })
    result = {"schema": "hepta.endpoint-cache.actual-qualification.v1",
              "status": "FAILED_WITH_PREFIX", "success": False, "phase": "runtime_precheck",
              "new_neural_forwards": 0, "new_DP_evaluations": 0, "new_worlds": 0,
              "quality_gain_claimed": False, "NDU_status": "Unpriced",
              "production_cache_owner_verified": False, "production_eligible": False}
    lineage = None
    try:
        runtime = runtime_check(root, protocol)
        prep.write_json(out / "RUNTIME_PRECHECK.json", runtime)
        budget()
        result["phase"] = "authenticated_existing_input_construction"
        lineage = prep.construct(Path(protocol["archive"]), out, IMPL, budget)
        result["phase"] = "native_identity"
        binary = runtime["binary"]
        identity = invoke(out, "IDENTITY", [binary, "--implementation-sha256"], None, 10)
        assert identity.decode().strip() == IMPL
        result["phase"] = "one_native_arithmetic_audit"
        audit_raw = invoke(out, "CACHE_AUDIT", [binary, lineage["request_path"]],
                           {"sha256": lineage["request_sha256"],
                            "bytes": lineage["request_bytes"]}, 45)
        native = prep.loads(audit_raw)
        result["word_audit"] = verify_result(native, lineage)
        result["native_report_sha256"] = prep.sha(audit_raw)
        result["native_report_bytes"] = len(audit_raw)
        result["native_report_wall_seconds"] = native["wall_seconds_including_reference_audit"]
        result["phase"] = "final_input_runtime_and_source_stability"
        assert runtime_check(root, protocol) == runtime
        assert file_sha(Path(protocol["archive"]), prep.ARCHIVE_BYTES) == {
            "bytes": prep.ARCHIVE_BYTES, "sha256": prep.ARCHIVE_SHA}
        assert file_sha(Path(lineage["request_path"]), prep.MAX_REQUEST) == {
            "bytes": lineage["request_bytes"], "sha256": lineage["request_sha256"]}
        budget()
        result["success"] = True
        result["status"] = "ACTUAL_59256_ENDPOINT_WORD_AUDIT_PASS"
    except BaseException as error:
        result["error_type"] = type(error).__name__
        result["error"] = str(error)
        result["traceback"] = traceback.format_exc()
    source_errors = []
    for name, wanted in captured.items():
        try:
            if prep.read(source / name, 65536) != wanted:
                source_errors.append(name + ": changed bytes")
        except BaseException as error:
            source_errors.append(name + ": " + type(error).__name__ + ": " + str(error))
    if source_errors:
        result["success"] = False
        result["status"] = "SOURCE_STABILITY_FAILED_WITH_PREFIX"
    prep.write_json(out / "SOURCE_FINAL_CHECK.json", {"errors": source_errors})
    prep.write_json(out / "ATTEMPTS.json", ATTEMPTS)
    self_cpu = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    result["phase_at_completion"] = result["phase"]
    result["invocations_requested"] = len(ATTEMPTS)
    result["direct_children_started"] = sum(item["started"] for item in ATTEMPTS)
    result["self_cpu_seconds"] = self_cpu.ru_utime + self_cpu.ru_stime - CPU0.ru_utime - CPU0.ru_stime
    result["child_cpu_seconds"] = children.ru_utime + children.ru_stime - CHILD0.ru_utime - CHILD0.ru_stime
    result["wall_seconds"] = time.monotonic() - WALL0
    result["timing_scope"] = "Wall starts after importing time; CPU starts after importing resource; interpreter startup and final serialization excluded."
    result["audit_cost_includes_uncached_reference_and_native_admissions"] = True
    result["audit_wall_is_inference_cost_delta"] = False
    result["source_seal_sha256"] = expected_seal
    result["source_commit"] = seal["git_commit"]
    result["runtime_source_commit"] = SOURCE_COMMIT
    result["runtime_source_tree"] = SOURCE_TREE
    result["binary_sha256"] = protocol["binary_sha256"]
    result["implementation_sha256"] = IMPL
    result["original_archive_sha256"] = prep.ARCHIVE_SHA
    result["automatic_retry"] = False
    prep.write_json(out / "RESULT.json", result)
    manifest = {str(path.relative_to(out)): file_sha(path, 64 * 1024 * 1024)
                for path in sorted(out.rglob("*")) if path.is_file()}
    prep.write_json(out / "MANIFEST.json", manifest)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["success"] else 2


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: driver.py ABSOLUTE_QUALIFICATION_ROOT EXPECTED_SOURCE_SEAL_SHA256")
    raise SystemExit(run(sys.argv[1], sys.argv[2]))
