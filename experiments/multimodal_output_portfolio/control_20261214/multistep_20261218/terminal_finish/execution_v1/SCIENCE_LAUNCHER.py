"""Materialize exact published sources in one exclusive namespace, then execute once."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

sys.dont_write_bytecode = True
ASSET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
PREFIX = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2")
DESTINATION = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1")
COMMIT = "5a5f5233ede3fd57b75df5cc5a190e46d9804f19"
EXPECTED = {"terminal_action.py":"1e57def735bc50a9c945b831bd14a779eef18032","finish_runtime.py":"c1cee750c6cc2f37e4a6866fd62003f630a4390a","finish_metrics.py":"36fc044ea3ea6d67d102711dc7765f2ae5571c6c","run_finish.py":"cdd1549163baf8c65370bc76886cea6c2bdeec16","PROTOCOL.json":"f15103855a1171db7c88e26f4fb5c3c55195184b","DESIGN_ZH.md":"e1cf8c4fd084b68694952f88e5d14dae6126b82d"}

raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576:
    raise ValueError("source input exceeds one MiB")
bundle = json.loads(raw)
if set(bundle) != {"source_commit", "files"} or bundle["source_commit"] != COMMIT or set(bundle["files"]) != set(EXPECTED):
    raise ValueError("exact source commit and file set required")
sources, identities = {}, {}
for name, content in bundle["files"].items():
    if type(content) is not str or Path(name).name != name:
        raise ValueError("flat UTF-8 source files required")
    data = content.encode("utf-8")
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != EXPECTED[name]:
        raise ValueError("source Git object differs: " + name)
    if name.endswith(".py"):
        ast.parse(data)
    sources[name] = data
    identities[name] = {"bytes": len(data), "git_blob": actual, "sha256": hashlib.sha256(data).hexdigest()}
if Path(sys.prefix).resolve() != (ASSET / "venv").resolve() or sys.platform != "linux":
    raise ValueError("the original Linux CPU venv is required")
DESTINATION.mkdir(exist_ok=False)
directory = DESTINATION / "sources"
directory.mkdir()
for name, data in sources.items():
    with (directory / name).open("xb") as handle:
        handle.write(data)
    if (directory / name).read_bytes() != data:
        raise RuntimeError("source readback differs")
receipt = {"schema": "muni-terminal-finish-source-binding-v1", "source_commit": COMMIT,
           "source_files": identities, "source_input_sha256": hashlib.sha256(raw).hexdigest(),
           "launcher_git_blob": sys.argv[1], "created_utc": datetime.now(timezone.utc).isoformat(),
           "asset_root": str(ASSET), "prefix_root": str(PREFIX),
           "destination": str(DESTINATION), "phase": "published_source_verified",
           "new_experiment": True, "original_prefix_job_replayed": False}
with (DESTINATION / "SOURCE_BINDING.json").open("x") as handle:
    handle.write(json.dumps(receipt, indent=2) + chr(10))
print(json.dumps(receipt), flush=True)
os.execv(sys.executable, [sys.executable, "-B", str(directory / "run_finish.py"),
                         "--asset-root", str(ASSET), "--prefix-root", str(PREFIX),
                         "--output", str(DESTINATION / "results")])
