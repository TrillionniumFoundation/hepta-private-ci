"""Run three unchanged qualification entry points from a verified source bundle."""
import base64
import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import runpy
import sys
import time
import traceback

started = time.perf_counter()
sys.dont_write_bytecode = True
assert not sys.flags.optimize, "qualification asserts must remain active"
decoded = gzip.decompress(base64.b64decode(FROZEN_GZIP_BASE64, validate=True))
assert hashlib.sha256(decoded).hexdigest() == SNAPSHOT_SHA256
snapshot = json.loads(decoded)
root = Path.cwd() / "hcsn_qualification_source_32528c"
root.mkdir(exist_ok=False)
source_hashes = {}
for relative, content in snapshot["files"].items():
    path = root / relative
    assert path.resolve().is_relative_to(root.resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8"))
    source_hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert source_hashes[relative] == SOURCE_SHA256[relative]

report = {
    "schema": "hepta.hcsn.three-cloud-qualifications.v1",
    "source_commit": snapshot["commit"],
    "source_sha256": source_hashes,
    "snapshot_sha256": SNAPSHOT_SHA256,
    "execution_context": "HeptaRuntime Colab CPU; unchanged qualification entry points",
    "environment": {"python": platform.python_version(), "platform": platform.platform(),
                    "asserts_active": not bool(sys.flags.optimize)},
    "old_selection_entrypoint_executed": False,
    "scope": "Analytic known-target 37 checks, opposed-polarity 360 flow cases, theta-memory R5 42 checks. "
             "Theta R5 retains its historical synthetic fixed-feature diagnostic; no separate selection "
             "or heldout-evaluation entry point is invoked. No fitting, selection or new variants are added.",
    "sections": {},
}

try:
    import numpy
    import scipy
    report["environment"].update(numpy=numpy.__version__, scipy=scipy.__version__)
except BaseException:
    report["environment_import_error"] = traceback.format_exc()


def run_section(name, relative, output_name):
    path, output = root / relative, Path.cwd() / output_name
    old_args, old_path = sys.argv[:], sys.path[:]
    out, err = io.StringIO(), io.StringIO()
    record = {"entrypoint": relative, "passed": False, "exit_code": 0}
    section_started = time.perf_counter()
    sys.argv = [str(path), "--output", str(output)]
    sys.path.insert(0, str(path.parent))
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            runpy.run_path(str(path), run_name="__main__")
    except SystemExit as exc:
        record["exit_code"] = exc.code if isinstance(exc.code, int) else 1
        if record["exit_code"]:
            record["error"] = traceback.format_exc()
    except BaseException:
        record["exit_code"] = 1
        record["error"] = traceback.format_exc()
    finally:
        sys.argv, sys.path[:] = old_args, old_path
    record.update(stdout=out.getvalue(), stderr=err.getvalue(),
                  elapsed_seconds=time.perf_counter() - section_started)
    if output.exists():
        raw = output.read_bytes()
        record["result_sha256"] = hashlib.sha256(raw).hexdigest()
        record["result_bytes"] = len(raw)
        payload = json.loads(raw)
        record["result"] = payload
        if name == "analytic":
            accepted = (payload.get("checked") == payload.get("passed") == 37
                        and payload.get("all_checks_passed") is True)
        elif name == "opposed":
            accepted = (payload.get("all_checks_passed") is True
                        and payload.get("independent_flow", {}).get("cases") == 360
                        and len(payload.get("cases", [])) == 360)
        else:
            accepted = (payload.get("qualification_revision") == 5
                        and payload.get("checked") == payload.get("passed") == 42)
        record["passed"] = bool(record["exit_code"] == 0 and accepted)
    report["sections"][name] = record
    print(json.dumps({"section": name, "passed": record["passed"],
                      "exit_code": record["exit_code"],
                      "elapsed_seconds": record["elapsed_seconds"]}), flush=True)


run_section("analytic", "tools/hcsn/analytic_target_20261229/qualify.py", "analytic.json")
run_section("opposed", "tools/hcsn/hx_opposed_20261229/qualify.py", "opposed.json")
run_section("theta_r5", "tools/hcsn/theta_memory_20261229/qualify.py", "theta_r5.json")
report["source_unchanged_after"] = all(
    hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    for path, digest in source_hashes.items())
report["elapsed_seconds"] = time.perf_counter() - started
report["all_sections_passed"] = (len(report["sections"]) == 3
    and all(section["passed"] for section in report["sections"].values())
    and report["source_unchanged_after"] and "environment_import_error" not in report)
Path("RESULTS.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
print(json.dumps({key: report[key] for key in
                  ["source_commit", "environment", "source_unchanged_after",
                   "elapsed_seconds", "all_sections_passed"]}, indent=2), flush=True)
if not report["all_sections_passed"]:
    raise SystemExit(1)
