"""One already authorized eight-case input-control invocation; never run science."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
REPO = ROOT / "repo"
EXPECTED = ROOT / "INPUT_RECOVERY_RECEIPT.json"
SOURCE = "16bcf1e31a33f30b5ae42bd45c2b38d06881561e"
COMMAND = ["python3", "-B", "-m", "unittest",
           "tools.hcsn.task_edit_20261230_r2.test_input_contract", "-v"]
EXPECTED_TESTS = {
    "test_f32_overflow_refused_before_return_or_archive",
    "test_finite_f32_boundary_keeps_exact_immutable_roundtrip",
    "test_score_rejects_complex_field_and_design_before_cast",
    "test_field_hash_rejects_complex_before_materialization",
    "test_fit_rejects_complex_design_or_labels_before_fitting",
    "test_rank_witness_rejects_complex_before_reduction",
    "test_protection_geometry_rejects_complex_before_svd",
    "test_real_score_and_rank_preserve_exact_results",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sources(expected):
    rows = []
    for item in expected:
        raw = (REPO / item["path"]).read_bytes()
        actual = dict(path=item["path"], bytes=len(raw), sha256=sha(raw),
                      git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())
        if actual != item:
            raise ValueError("Fixed source or dependency changed: " + item["path"])
        rows.append(actual)
    return rows


def main():
    destination = ROOT / "run1"
    destination.mkdir(exist_ok=False)
    started = time.monotonic()
    record = {
        "schema": "hepta.task-edit-zero-fit-controls-execution.v1",
        "test_source_commit": SOURCE,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": COMMAND,
        "cwd": str(REPO),
        "maximum_test_subprocess_seconds": 60,
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "repository_module_imports_in_this_wrapper": 0,
        "tests_started": False,
        "returncode": None,
        "timed_out": False,
        "error": None,
        "scope": "Input validation controls only; no old preflight, registered panel, fitting or HIA execution",
    }
    expected = json.loads(EXPECTED.read_text())["files"]
    try:
        if len(expected) != 30 or len({item["path"] for item in expected}) != 30:
            raise ValueError("Exactly 30 fixed input files required")
        record["sources_before"] = sources(expected)
        record["environment"] = {
            "python": platform.python_version(),
            "executable": sys.executable,
            "resolved_python3": shutil.which("python3"),
            "numpy_distribution": importlib.metadata.version("numpy"),
            "scipy_distribution": importlib.metadata.version("scipy"),
            "numpy_origin": importlib.util.find_spec("numpy").origin,
            "scipy_origin": importlib.util.find_spec("scipy").origin,
            "package_record_scope": "metadata/origins in the same interpreter environment; target imports actual NumPy/SciPy",
        }
        stdout_path, stderr_path = destination / "stdout.log", destination / "stderr.log"
        with stdout_path.open("xb") as out, stderr_path.open("xb") as err:
            child_started = time.monotonic()
            process = subprocess.Popen(COMMAND, cwd=REPO, stdout=out, stderr=err)
            record["tests_started"] = True
            record["pid"] = process.pid
            try:
                record["returncode"] = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                process.kill()
                record["returncode"] = process.wait()
            record["test_subprocess_seconds"] = time.monotonic() - child_started
        record["sources_after"] = sources(expected)
        record["source_bytes_unchanged"] = record["sources_before"] == record["sources_after"]
        stdout, stderr = stdout_path.read_bytes(), stderr_path.read_bytes()
        record["stdout"] = {"bytes": len(stdout), "sha256": sha(stdout)}
        record["stderr"] = {"bytes": len(stderr), "sha256": sha(stderr)}
        text = stderr.decode("utf-8", errors="strict")
        successes = re.findall(r"^(test_[A-Za-z0-9_]+) \(([^)]+)\) \.\.\. ok$", text, re.MULTILINE)
        namespace = "tools.hcsn.task_edit_20261230_r2.test_input_contract.InputContractChecks"
        names = [name for name, _ in successes]
        record["test_successes"] = [{"name": name, "qualified": qualified} for name, qualified in successes]
        record["expected_test_names"] = sorted(EXPECTED_TESTS)
        record["tests_exactly_matched"] = (
            Counter(names) == Counter(EXPECTED_TESTS)
            and all(qualified in (namespace, namespace + "." + name) for name, qualified in successes)
            and re.search(r"^Ran 8 tests in [0-9.]+s$", text, re.MULTILINE) is not None
            and text.rstrip().endswith("OK")
        )
    except BaseException as error:
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        try:
            record["sources_after_failure"] = sources(expected)
        except BaseException as identity_error:
            record["source_failure"] = {"type": type(identity_error).__name__, "message": str(identity_error)}
    record["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    record["wrapper_elapsed_seconds"] = time.monotonic() - started
    record["accepted"] = (
        record["error"] is None and record["tests_started"] and not record["timed_out"]
        and record["returncode"] == 0 and record.get("source_bytes_unchanged") is True
        and record.get("tests_exactly_matched") is True
    )
    record["forbidden_call_scope"] = (
        "The fixed eight tests replace load_cells/Stem.step/ObservationBank/leaf/merge/"
        "transport/ridge_recover/objective/SVD with throwing sentinels and assert zero calls."
        " No general PoUW cost or task-quality claim."
    )
    raw = (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode()
    (destination / "RESULT.json").write_bytes(raw)
    print(json.dumps({"accepted": record["accepted"], "returncode": record["returncode"],
                      "tests_started": record["tests_started"], "timed_out": record["timed_out"],
                      "error": record["error"], "result_sha256": sha(raw),
                      "wrapper_elapsed_seconds": record["wrapper_elapsed_seconds"]}))
    return 0 if record["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
