from pathlib import Path
import datetime
import difflib
import hashlib
import json
import os
import subprocess
import time
import zipfile

root = Path("/var/tmp/hepta-rsi-1596-recovery/pen-phase-ablation-22e2")
base = Path("/var/tmp/hepta-rsi-1596-recovery/pen-trace-sharding-evidence-v1")
out = base / "finish_v1"
out.mkdir(exist_ok=False)
tested = json.loads((base / "scoped_tests_v1/RESULT.json").read_bytes())
assert tested["return_code"] == 0
paths = [r["path"] for r in tested["source_records"] if "/examples/" in r["path"]]
before = {p: (root / p).read_bytes() for p in paths}
def pin(path, name):
    b = path.read_bytes()
    return {"path": name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()}
env = os.environ.copy()
env.update(tested["settings"])
env["PATH"] = str(Path.home() / ".cargo/bin") + ":" + env.get("PATH", "")
result = {"schema": "hepta.hcsn-pen-trace-sharding.finish.v1",
          "tested_result_sha256": hashlib.sha256((base / "scoped_tests_v1/RESULT.json").read_bytes()).hexdigest(),
          "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "commands": [], "test_rerun_after_fix_or_format": False}
last = before
for label, command in [
    ("fix", ["just", "fix", "-p", "codex-hepta-neuron", "--example", "hcsn_pen_phase_ablation"]),
    ("fmt", ["just", "fmt"]),
    ("diff_check", ["git", "diff", "--check"]),
]:
    start = time.perf_counter_ns()
    with (out / (label + ".stdout.txt")).open("wb") as stdout, (out / (label + ".stderr.txt")).open("wb") as stderr:
        r = subprocess.run(command, cwd=root / "codex-rs", env=env, stdout=stdout, stderr=stderr, check=False)
    now = {p: (root / p).read_bytes() for p in paths}
    item = {"label": label, "command": command, "return_code": r.returncode,
            "elapsed_ns": time.perf_counter_ns() - start,
            "changed_from_previous": [p for p in paths if now[p] != last[p]],
            "stdout": pin(out / (label + ".stdout.txt"), label + ".stdout.txt"),
            "stderr": pin(out / (label + ".stderr.txt"), label + ".stderr.txt")}
    result["commands"].append(item)
    (out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    assert r.returncode == 0, item
    last = now
with zipfile.ZipFile(out / "FINAL_SOURCE.zip", "x", zipfile.ZIP_DEFLATED) as z:
    for path in paths:
        z.write(root / path, path)
patch = ""
for path in paths:
    patch += "".join(difflib.unified_diff(before[path].decode().splitlines(True),
        last[path].decode().splitlines(True), fromfile="tested/" + path, tofile="final/" + path))
(out / "FORMAT.patch").write_text(patch)
source_patch = ""
with zipfile.ZipFile(base / "BASE_FINAL_SOURCE.zip") as z:
    for path in paths:
        old = z.read(path).decode().splitlines(True) if path in z.namelist() else []
        source_patch += "".join(difflib.unified_diff(old, last[path].decode().splitlines(True),
            fromfile="base/" + path if old else "/dev/null", tofile="final/" + path))
(out / "SOURCE.patch").write_text(source_patch)
result["final_sources"] = [pin(root / path, path) for path in paths]
result["git_status"] = subprocess.check_output(["git", "status", "--porcelain", "-uall"], cwd=root, text=True)
result["files"] = [pin(out / name, name) for name in ["FINAL_SOURCE.zip", "FORMAT.patch", "SOURCE.patch"]]
result["finished_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
(out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
