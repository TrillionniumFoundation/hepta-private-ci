"""Stage exactly reviewed sources once, run one bounded child, and preserve outer receipts."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
ASSET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
PREFIX = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2")
FINISH = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1")
EQUAL = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-equal-nfe-63c8b045-81f0-v1/sources")
EXPECTED = {"owner.py": "d996e5914e52bc479d8919493af649fc98f085d6", "adapter.py": "ff0e8f60935725ca91ce0b90fe6e1684cdcfc599", "run_adapter.py": "4072e1763de9e930185b5fef5e22672b4799fcd2", "DESIGN_ZH.md": "a230ec75d16f5abedbb6189b8ed28d33c424b88f", "PROTOCOL.json": "d439e61e17ecba94aa4eb5f347913aa89048027d"}


def identity(data):
    return {"bytes": len(data), "git_blob": hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest(), "sha256": hashlib.sha256(data).hexdigest()}


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


if len(sys.argv) != 3 or not all(re.fullmatch("[0-9a-f]{40}", x) for x in sys.argv[1:]):
    raise ValueError("Full published science commit and launcher Git blob are required")
COMMIT, LAUNCHER = sys.argv[1:]
script = sys.orig_argv[sys.orig_argv.index("-c") + 1]
if identity(script.encode())["git_blob"] != LAUNCHER:
    raise ValueError("Executed launcher text differs from its frozen Git object")
raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576:
    raise ValueError("Source input exceeds one MiB")
bundle = json.loads(raw)
if set(bundle) != {"source_commit", "files"} or bundle["source_commit"] != COMMIT or set(bundle["files"]) != set(EXPECTED):
    raise ValueError("Exact reviewed source set and commit are required")
sources = {}
for name, text in bundle["files"].items():
    if type(text) is not str or identity(text.encode())["git_blob"] != EXPECTED[name]:
        raise ValueError("Frozen source content differs: " + name)
    sources[name] = text.encode()
protocol = json.loads(sources["PROTOCOL.json"])
destination = ASSET.parent / ("ndu-real-owner-" + COMMIT[:8] + "-81f0-v1")
destination.mkdir(exist_ok=False)
directory = destination / "sources"
directory.mkdir()
argv = [sys.executable, "-B", str(directory / "run_adapter.py"), "--asset-root", str(ASSET), "--prefix-root", str(PREFIX), "--finish-root", str(FINISH), "--equal-sources", str(EQUAL), "--owner-source", str(directory / "owner.py"), "--output", str(destination / "results")]
start = {"schema": "muni-real-owner-outer-v1", "created_utc": datetime.now(timezone.utc).isoformat(), "source_commit": COMMIT, "launcher_git_blob": LAUNCHER, "source_input_sha256": hashlib.sha256(raw).hexdigest(), "source_files": {name: identity(data) for name, data in sources.items()}, "argv": argv, "destination": str(destination), "resources": protocol["runtime"], "science_dispatched": False}
write_new(destination / "START.json", start)
started, proc, fatal, code, timed_out = time.monotonic(), None, None, None, False
before, after, new_after = {}, {}, {}
try:
    for name, data in sources.items():
        with (directory / name).open("xb") as stream:
            stream.write(data)
        if (directory / name).read_bytes() != data:
            raise RuntimeError("Staged source readback differs")
    if sys.platform != "linux" or platform.python_version() != protocol["runtime"]["python"] or Path(sys.prefix).resolve() != (ASSET / "venv").resolve():
        raise ValueError("The exact original Linux CPU venv is required")
    versions = {name: importlib.metadata.version(name) for name in protocol["runtime"]["packages"]}
    if versions != protocol["runtime"]["packages"] or any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("Pinned dependency versions and one-thread environment required")
    for name, expected in protocol["equal_sources_git_blobs"].items():
        before[name] = identity((EQUAL / name).read_bytes())
        if before[name]["git_blob"] != expected:
            raise ValueError("Final published equal-NFE source differs: " + name)
    if before["PROTOCOL.json"]["sha256"] != protocol["equal_protocol_sha256"]:
        raise ValueError("Final published admission protocol SHA256 differs")
    write_new(destination / "ADMISSION.json", {"python": sys.version, "platform": platform.platform(), "versions": versions, "equal_source_commit": protocol["equal_generation_source_commit"], "equal_sources": before, "model_imported_by_launcher": False})
    write_new(destination / "SOURCE_BINDING.json", {"schema": "muni-real-owner-source-binding-v1", "source_commit": COMMIT, "source_files": start["source_files"], "source_input_sha256": start["source_input_sha256"], "launcher_git_blob": LAUNCHER, "equal_generation_source_commit": protocol["equal_generation_source_commit"], "owner_source_git_blob": protocol["owner_source_git_blob"], "created_utc": datetime.now(timezone.utc).isoformat(), "source_directory": str(directory), "phase": "published_sources_and_environment_verified"})
    with (destination / "STDOUT.raw.txt").open("xb") as stdout, (destination / "STDERR.raw.txt").open("xb") as stderr:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
        write_new(destination / "DISPATCH.json", {"created_utc": datetime.now(timezone.utc).isoformat(), "pid": proc.pid, "science_dispatched": True, "argv": argv})
        try:
            code = proc.wait(timeout=protocol["runtime"]["science_seconds"] + 20)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGKILL)
            code = proc.wait(timeout=10)
    new_after = {name: identity((directory / name).read_bytes()) for name in EXPECTED}
    if any(new_after[name]["git_blob"] != digest for name, digest in EXPECTED.items()):
        raise RuntimeError("Scientific source changed during execution")
    after = {name: identity((EQUAL / name).read_bytes()) for name in before}
    if after != before:
        raise RuntimeError("Legacy equal-NFE admission source changed during execution")
except BaseException:
    fatal = traceback.format_exc()
    if proc is not None and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
        code = proc.wait(timeout=10)
end = {"source_commit": COMMIT, "finished_utc": datetime.now(timezone.utc).isoformat(), "wall_seconds": time.monotonic() - started, "science_dispatched": proc is not None, "exit_code": code, "timed_out": timed_out, "fatal": fatal, "source_binding": start["source_files"], "new_sources_after": new_after, "equal_sources_before": before, "equal_sources_after": after, "files": {str(path.relative_to(destination)): identity(path.read_bytes()) for path in sorted(destination.rglob("*")) if path.is_file()}}
write_new(destination / "END.json", end)
print(json.dumps({"source_commit": COMMIT, "destination": str(destination), "science_dispatched": end["science_dispatched"], "exit_code": code, "timed_out": timed_out, "fatal": fatal, "wall_seconds": end["wall_seconds"]}), flush=True)
raise SystemExit(0 if code == 0 and not fatal and not timed_out else 4)
