"""Prepare one immutable partial Git checkout; never run scientific code."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

config = json.loads(sys.argv[1])
destination = Path(config["destination"])
assert destination.is_absolute()
freeze = config["freeze_commit"]
assert len(freeze) == 40 and all(c in "0123456789abcdef" for c in freeze)
for name in config["files"]:
    assert not name.startswith("/") and ".." not in Path(name).parts
record = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
cgroup = Path("/sys/fs/cgroup") / record.split("::", 1)[1].lstrip("/")
limits = {name: (cgroup / name).read_text().strip() for name in ("memory.max", "cpu.max")}
assert limits["memory.max"] == "2147483648"
quota, period = map(int, limits["cpu.max"].split())
assert quota == period
receipt = {
    "schema": "hepta-frozen-source-preparation.v1",
    "freeze_commit": freeze,
    "destination": str(destination),
    "python": platform.python_version(),
    "executable": sys.executable,
    "git": shutil.which("git"),
    "resource_limits": limits,
    "scientific_execution": False,
}
if config["require_scipy"]:
    import numpy
    import scipy
    from scipy.optimize import linprog
    assert callable(linprog)
    receipt["numpy"] = numpy.__version__
    receipt["scipy"] = scipy.__version__
    receipt["native_threads_after_import"] = len(list(Path("/proc/self/task").iterdir()))
destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
assert destination.parent.resolve() == destination.parent
destination.mkdir(mode=0o700)
def git(*args):
    result = subprocess.run(["git", "-C", str(destination), *args],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=120, check=False)
    if result.returncode:
        raise RuntimeError("git failed: " + repr(list(args)) + "\n" +
                           result.stderr.decode("utf-8", "replace")[-8000:])
    return result.stdout
try:
    git("init", "-q")
    git("remote", "add", "origin", "https://github.com/TrillionniumFoundation/hepta-private-ci.git")
    git("fetch", "--depth=1", "--filter=blob:none", "origin", freeze)
    assert git("rev-parse", freeze + "^{commit}").decode().strip() == freeze
    git("checkout", freeze, "--", *config["files"])
    manifest = {}
    for name in config["files"]:
        raw = (destination / name).read_bytes()
        assert raw == git("show", freeze + ":" + name)
        manifest[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                          "git_blob": git("rev-parse", freeze + ":" + name).decode().strip()}
    receipt.update(status="ready", files=manifest)
except Exception as error:
    receipt.update(status="failed", error_type=type(error).__name__, error=str(error))
    raise
finally:
    (destination / "SOURCE_PREPARATION_RECEIPT.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True))
