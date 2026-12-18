"""Bind frozen source and actual limits, then run one equal-NFE trial."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import sys

ASSET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
PREFIX = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2")
FINISH = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1")
DESTINATION = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-equal-nfe-63c8b045-81f0-v1")
COMMIT = "63c8b045b4478c9899cd1198a450214af02670c4"
INPUT_SHA256 = "442fcd3b482e505212ecad3c8689ef1644a6e8ac01bb19989baab0fdaa160091"
PROTOCOL_SHA256 = "18500275edb7958ae738df4874fad7d008f6024800cf9df88362f5407fe2a78c"
EXPECTED = {"admission.py":"78a8557d1cf3c510ed97cfe5522998272ff8e6cd","integrators.py":"07203e54daa46834d3760b614f00d8f5a9e10a7b","reporting.py":"8f0b09c1ad0b9e4655909390e53eede7fa6892f3","run_equal.py":"a78a064643aed5b133a7aec1054e37c99634f6ed","PROTOCOL.json":"8202689a0e242e1503a00399369aca77b9e52fa9","DESIGN_ZH.md":"88629decc1ae3366ee0829b7299315807f4d55fd"}

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

launcher_raw = sys.orig_argv[sys.orig_argv.index("-c") + 1].encode()
launcher_blob = git_blob(launcher_raw)
if sys.argv != ["-c", launcher_blob]:
    raise ValueError("Actual launcher differs from its frozen Git object")
if (not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != "linux"
        or platform.python_version() != "3.12.3"
        or Path(sys.prefix).resolve() != (ASSET / "venv").resolve()):
    raise ValueError("Original isolated Linux Python environment required")
raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576 or hashlib.sha256(raw).hexdigest() != INPUT_SHA256:
    raise ValueError("Exact frozen source input required")
bundle = json.loads(raw)
if (set(bundle) != {"source_commit", "files"} or bundle["source_commit"] != COMMIT
        or set(bundle["files"]) != set(EXPECTED)):
    raise ValueError("Exact published source commit/file set required")
sources, identities = {}, {}
for name, content in bundle["files"].items():
    if type(content) is not str or Path(name).name != name:
        raise ValueError("Flat UTF-8 source files required")
    data = content.encode()
    if git_blob(data) != EXPECTED[name]:
        raise ValueError("Published source differs: " + name)
    if name.endswith(".py"):
        ast.parse(data)
    sources[name] = data
    identities[name] = {"bytes": len(data), "git_blob": EXPECTED[name],
                        "sha256": hashlib.sha256(data).hexdigest()}
if hashlib.sha256(sources["PROTOCOL.json"]).hexdigest() != PROTOCOL_SHA256:
    raise ValueError("Frozen scientific protocol differs")
cgroup_raw = Path("/proc/self/cgroup").read_text()
unified = [line.split(":", 2)[2] for line in cgroup_raw.splitlines() if line.startswith("0::")]
if len(unified) != 1 or ".." in Path(unified[0]).parts:
    raise ValueError("A verifiable unified cgroup is required")
group = Path("/sys/fs/cgroup") / unified[0].lstrip("/")
memory = (group / "memory.max").read_text().strip()
cpu = (group / "cpu.max").read_text().split()
if memory != "4294967296" or len(cpu) != 2 or cpu[0] == "max" or int(cpu[0]) != int(cpu[1]):
    raise ValueError("Actual 4 GiB / one CPU quota contract differs")
limits = {"cgroup": cgroup_raw, "memory_max_bytes": int(memory),
          "cpu_max": cpu, "memory_scope": "Aggregate cgroup MemoryMax",
          "requested_outer_seconds": 660, "science_seconds": 600,
          "h_runtime_owns_outer_supervision": True, "nice": os.getpriority(os.PRIO_PROCESS, 0),
          "cpu_affinity": sorted(os.sched_getaffinity(0))}
DESTINATION.mkdir(exist_ok=False)
directory = DESTINATION / "sources"
directory.mkdir()
for name, data in sources.items():
    with (directory / name).open("xb") as stream:
        stream.write(data)
    if (directory / name).read_bytes() != data:
        raise RuntimeError("Source readback differs")
receipt = {
    "schema": "muni-equal-nfe-source-binding-v1", "source_commit": COMMIT,
    "source_files": identities, "source_input_sha256": INPUT_SHA256,
    "launcher_git_blob": launcher_blob, "protocol_sha256": PROTOCOL_SHA256,
    "created_utc": datetime.now(timezone.utc).isoformat(),
    "asset_root": str(ASSET), "prefix_root": str(PREFIX), "finish_root": str(FINISH),
    "destination": str(DESTINATION), "limits": limits,
    "phase": "published_source_verified_before_scientific_execution",
    "new_experiment": True, "historical_scientific_jobs_replayed": False,
}
with (DESTINATION / "SOURCE_BINDING.json").open("x") as stream:
    json.dump(receipt, stream, indent=2)
    stream.write("\n")
print(json.dumps(receipt), flush=True)
sys.path.insert(0, str(directory))
sys.argv = [str(directory / "run_equal.py"), "--asset-root", str(ASSET),
            "--prefix-root", str(PREFIX), "--finish-root", str(FINISH),
            "--output", str(DESTINATION / "results")]
runpy.run_path(sys.argv[0], run_name="__main__")
