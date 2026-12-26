"""Metadata-only preparation; no upstream or NumPy/SciPy numerical imports."""
import ast
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shlex
import sys

root = Path(__file__).resolve().parent
vendor = root / "vendor"
upstream = json.loads((root / "UPSTREAM_SOURCE_MANIFEST.json").read_bytes())


def pin(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(name, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    with (root / name).open("xb") as stream:
        stream.write(data)
    return pin(root / name)


sources = []
for record in upstream["files"]:
    path = vendor / record["path"]
    item = pin(path)
    assert item["bytes"] == record["bytes"] and item["sha256"] == record["sha256"]
    blob = b"blob " + str(item["bytes"]).encode() + b"\0" + path.read_bytes()
    assert hashlib.sha1(blob).hexdigest() == record["git_blob"]
    sources.append({**item, "relative_path": record["path"]})
for name in ("capture_official.py", "run_official_once.py"):
    ast.parse((root / name).read_bytes(), filename=str(root / name))
python = Path(sys.executable).resolve()
assert str(python) == "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"
versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy")}
assert versions == {"numpy": "2.3.5", "scipy": "1.17.0"}
execution = root / "actual"
claim = root / "CLAIM.json"
assert not execution.exists() and not claim.exists()
environment = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "WSP_MAX_RANK": "64"}
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    environment[name] = "1"
protocol = {"schema": "hepta.alter.official-example-protocol.v1", "key": "wsp601614-alter-official-minimal-ridge-20261221-v1",
            "status_at_freeze": "NOT_EXECUTED", "repository": upstream["repository"], "commit": upstream["commit"],
            "source_pins": sources, "harness_pins": [pin(root / n) for n in ("capture_official.py", "run_official_once.py", "METHOD_ZH.md", "UPSTREAM_SOURCE_MANIFEST.json", "freeze_metadata.py")],
            "interpreter": pin(python), "package_versions": versions, "environment": environment,
            "official_entry": str(vendor / "examples/minimal_ridge.py"), "capture_entry": str(root / "capture_official.py"),
            "vendor_root": str(vendor), "execution_root": str(execution), "claim": str(claim),
            "parent_cpu": [8, 10], "child_cpu": [7, 8], "capture_bytes": 524288,
            "scope": {"official_example_executions": 1, "fixed_seed": 0, "random_synthetic_matrices": True,
                      "real_model_checkpoints": 0, "VLA_episodes": 0, "Hepta_head_Actor_DP_native_calls": 0,
                      "gradient_optimizer_updates": 0, "upstream_analytic_gradient_residual_check": True,
                      "full_paper_or_model_quality_reproduction": False, "retry": False}}
protocol_pin = save("PROTOCOL.json", protocol)
argv = [str(python), "-I", "-B", str(root / "run_official_once.py"), protocol_pin["path"], protocol_pin["sha256"]]
request = {"tool": "exec_command", "arguments": {"cmd": shlex.join(argv), "workdir": "/", "shell": "/bin/bash", "login": False, "yield_time_ms": 1000, "max_output_tokens": 2000}, "exact_argv": argv, "one_execution": True}
request_pin = save("EXECUTION_REQUEST.json", request)
print(json.dumps({"protocol": protocol_pin, "request": request_pin, "source_files": len(sources), "versions": versions, "target_imports_or_execution": 0}))
