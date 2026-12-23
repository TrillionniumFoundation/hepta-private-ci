"""One authorized Native readback stage; no Cargo or existing Rust tests."""
import hashlib
import json
import os
import resource
from pathlib import Path
import subprocess
import sys
import time
sys.dont_write_bytecode = True


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    hasher, total = hashlib.sha256(), 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > 8589934592:
                raise ValueError("BINARY_BYTE_LIMIT")
            hasher.update(chunk)
    return hasher.hexdigest()


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("core", "state_id"):
        raise ValueError("STAGE_REQUIRED")
    stage = sys.argv[1]
    base = Path(__file__).resolve().parent
    prepared = base / "prepared_v1"
    auth = json.loads((base / ("RUN_AUTHORIZATION_" + stage + ".json")).read_bytes())
    manifest_bytes = (base / "SOURCE_MANIFEST.json").read_bytes()
    prepared_bytes = (prepared / "PREPARED.json").read_bytes()
    if (auth["schema"] != "hepta.native-readback.run-authorization.v1"
            or auth["parent_authorized"] is not True or auth["stage"] != stage
            or auth["source_manifest_sha256"] != sha(manifest_bytes)
            or auth["prepared_sha256"] != sha(prepared_bytes)):
        raise ValueError("ROOT_RUN_AUTHORIZATION_REQUIRED")
    manifest, preparation = json.loads(manifest_bytes), json.loads(prepared_bytes)
    for entry in manifest["files"]:
        data = (base / entry["path"]).read_bytes()
        if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
            raise ValueError("FROZEN_SOURCE_CHANGED")
    records = {r["path"]: r for r in preparation["files"]}
    def pinned(relative):
        data = (prepared / relative).read_bytes()
        expected = records[relative]
        if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
            raise ValueError("PREPARED_INPUT_CHANGED")
        return data
    binary = Path(auth["binary_path"]).resolve()
    binary_sha = file_sha(binary)
    receipt_bytes = Path(auth["compile_receipt_path"]).read_bytes()
    if binary_sha != auth["binary_sha256"] or sha(receipt_bytes) != auth["compile_receipt_sha256"]:
        raise ValueError("COMPILED_BINARY_BINDING")
    receipt = json.loads(receipt_bytes)
    if (receipt["schema"] != "hepta.native-readback.compile-receipt.v1"
            or receipt["stage"] != stage or receipt["exit_code"] != 0
            or receipt["binary_sha256"] != binary_sha
            or receipt["source_manifest_sha256"] != sha(manifest_bytes)
            or receipt["prepared_sha256"] != sha(prepared_bytes)
            or receipt["native_commit"] != preparation["native_commit"]
            or receipt["toolchain"] != "1.96.0"
            or receipt["tests_executed"] is not False
            or receipt["locked_dependency_identity_verified"] is not True
            or receipt["native_sources_unchanged"] is not True):
        raise ValueError("COMPILE_RECEIPT_ADMISSION")
    # Root binds this receipt to actual H job/argv/terminal logs; the runner
    # verifies identities and does not reconstruct a build from declarations.
    from bridge_io import CASES, target_readback, state_readback
    output = base / ("run_" + stage + "_v1")
    output.mkdir(exist_ok=False)
    def write(name, data):
        with (output / name).open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    start, failed, results = time.monotonic_ns(), None, []
    for case in CASES:
        if failed is not None:
            results.append(dict(case=case, status="not_run_due_prior_failure", cause=failed))
            continue
        before = time.monotonic_ns()
        stdin, stdout, stderr, returncode, launch_attempted = b"", b"", b"", None, False
        try:
            stdin = pinned("cases/" + case + "/" + stage + ".stdin")
            binding = json.loads(pinned("cases/" + case + "/BINDING.json"))
            remaining = 90 - (time.monotonic_ns() - start) / 10**9
            if remaining <= 0:
                raise TimeoutError("STAGE_WALL_LIMIT")
            launch_attempted = True
            done = subprocess.run([str(binary)], input=stdin, capture_output=True,
                                  timeout=min(10, remaining), check=False)
            stdout, stderr, returncode = done.stdout, done.stderr, done.returncode
            if len(stdout) > 131072 or len(stderr) > 131072:
                raise ValueError("NATIVE_OUTPUT_LIMIT")
            if returncode != 0 or stderr:
                raise ValueError("NATIVE_PROCESS_FAILED")
            verify = target_readback if stage == "core" else state_readback
            checks = verify(stdout, case, binding["graph"], binding["packet"],
                            binding["producer_manifest_sha256"])
            row = dict(case=case, status="readback_verified", checks=checks)
        except Exception as error:
            if isinstance(error, subprocess.TimeoutExpired):
                stdout, stderr = error.stdout or b"", error.stderr or b""
            failed = dict(case=case, type=type(error).__name__, message=str(error))
            row = dict(case=case, status="failed", error=failed)
        write(case + ".stdout", stdout)
        write(case + ".stderr", stderr)
        row.update(returncode=returncode, wall_ns=time.monotonic_ns()-before,
                   input_sha256=sha(stdin) if stdin else None, launch_attempted=launch_attempted,
                   stdout_sha256=sha(stdout), stderr_sha256=sha(stderr),
                   binary_sha256=binary_sha)
        results.append(row)
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = dict(schema="hepta.native-readback.stage-result.v1", stage=stage, cases=results,
                  resource_usage=dict(parent_cpu_seconds=own.ru_utime+own.ru_stime,
                      children_cpu_seconds=children.ru_utime+children.ru_stime,
                      parent_peak_rss_kib=own.ru_maxrss, children_peak_rss_kib=children.ru_maxrss),
                  authorization=auth, failure=failed, wall_ns=time.monotonic_ns()-start,
                  native_numeric_error_certified=False, full_graph_model_materialized=False,
                  actual_backend_verified=False, general_recursive_NDU_closed=False)
    data = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    write("RESULT.json", data)
    print(json.dumps(dict(path=str(output / "RESULT.json"), sha256=sha(data), failure=failed)))
    return 0 if failed is None else 1
if __name__ == "__main__":
    sys.exit(main())
