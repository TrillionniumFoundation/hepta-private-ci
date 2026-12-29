"""Execute only the unchanged analytic R2 qualifier from the fixed source bundle."""
import base64
import contextlib
import gzip
import hashlib
import io
import json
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
root = Path.cwd() / "analytic_r2_source_7079125"
root.mkdir(exist_ok=False)
for relative, content in snapshot["files"].items():
    path = root / relative
    assert path.resolve().is_relative_to(root.resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == SOURCE_SHA256[relative]

entrypoint = "tools/hcsn/analytic_target_20261229/qualify.py"
report = {
    "schema": "hepta.hcsn.analytic-portable-cloud.v2",
    "source_commit": snapshot["commit"], "source_sha256": SOURCE_SHA256,
    "snapshot_sha256": SNAPSHOT_SHA256,
    "execution_context": "HeptaRuntime Colab CPU; one unchanged analytic R2 entry point",
    "environment": {"python": platform.python_version(), "platform": platform.platform(),
                    "asserts_active": not bool(sys.flags.optimize)},
    "only_executed_entrypoint": entrypoint,
    "old_selection_entrypoint_executed": False,
    "opposed_or_theta_qualification_reexecuted": False,
    "scope": "Known-target analytic construction qualification; not a new holdout contest or training comparison.",
}
path = root / entrypoint
output = Path.cwd() / "analytic_r2.json"
old_args, old_path = sys.argv[:], sys.path[:]
out, err = io.StringIO(), io.StringIO()
section = {"entrypoint": entrypoint, "passed": False, "exit_code": 0}
section_started = time.perf_counter()
sys.argv = [str(path), "--output", str(output)]
sys.path.insert(0, str(path.parent))
try:
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        runpy.run_path(str(path), run_name="__main__")
except SystemExit as exc:
    section["exit_code"] = exc.code if isinstance(exc.code, int) else 1
    if section["exit_code"]:
        section["error"] = traceback.format_exc()
except BaseException:
    section["exit_code"] = 1
    section["error"] = traceback.format_exc()
finally:
    sys.argv, sys.path[:] = old_args, old_path
section.update(stdout=out.getvalue(), stderr=err.getvalue(),
               elapsed_seconds=time.perf_counter() - section_started)
if output.exists():
    raw = output.read_bytes()
    section["result_sha256"] = hashlib.sha256(raw).hexdigest()
    section["result_bytes"] = len(raw)
    result = json.loads(raw)
    section["result"] = result
    section["passed"] = (section["exit_code"] == 0 and result.get("qualification_revision") == 2
                         and result.get("checked") == result.get("passed") == 41
                         and result.get("all_checks_passed") is True)
    report["environment"].update(result["environment"])
report["section"] = section
report["source_unchanged_after"] = all(
    hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    for path, digest in SOURCE_SHA256.items())
report["elapsed_seconds"] = time.perf_counter() - started
report["all_checks_passed"] = bool(section["passed"] and report["source_unchanged_after"])
Path("RESULTS.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
print(json.dumps({key: report[key] for key in
                  ["source_commit", "environment", "source_unchanged_after",
                   "elapsed_seconds", "all_checks_passed"]}, indent=2), flush=True)
if not report["all_checks_passed"]:
    raise SystemExit(1)
