"""Prepare only: exact bytes, AST parsing and runtime identity; no candidate imports."""
import ast
import hashlib
import json
import os
import sys
from pathlib import Path

root = Path("/home/agent/ndu-r399-information-source-v1")
packet = json.loads(Path("/home/agent/ndu-r399-root-v13/INFORMATION_OWNER_SOURCE.json").read_bytes())
names = ("RUN_OWNER.py", "finite_terminal_control.py", "finite_terminal_reference.py",
         "information_partition.py", "information_oracle.py", "qualify_information_partition.py")
expected = {x["name"].split("/")[-1]: x for x in packet["source_files"]}
sources = []
for name in names:
    raw = (root / name).read_bytes()
    if name == "RUN_OWNER.py":
        assert raw == packet["owner"].encode()
    else:
        row = expected[name]
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    ast.parse(raw, filename=str(root / name))
    sources.append({"name": name, "pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}})
inp = (root / "INFORMATION_INPUTS.json").read_bytes()
row = expected["INFORMATION_INPUTS.json"]
assert len(inp) == row["bytes"] and hashlib.sha256(inp).hexdigest() == row["sha256"]
json.loads(inp)
python = Path(sys.executable).resolve(strict=True)
binary = python.read_bytes()
key = "ndu-information-partition-282018-r399-v1"
assert not (Path("/home/agent") / key).exists()
freeze = {
    "schema": "hepta.information-partition.freeze.v1", "key": key,
    "source_root": str(root), "execution_root": str(Path("/home/agent") / key),
    "interpreter": {"path": str(python), "version": sys.version,
                    "pin": {"bytes": len(binary), "sha256": hashlib.sha256(binary).hexdigest()}},
    "sources": sources,
    "input": {"name": "INFORMATION_INPUTS.json",
              "pin": {"bytes": len(inp), "sha256": hashlib.sha256(inp).hexdigest()}},
    "caps": {"cpu_soft_seconds": 10, "cpu_hard_seconds": 15,
             "address_space_bytes": 512 * (1 << 20), "work_alarm_seconds": 40,
             "total_wall_seconds": 45, "per_file_bytes": 16 * (1 << 20),
             "all_output_bytes": 64 * (1 << 20), "minimum_free_bytes": 128 * (1 << 20),
             "open_files": 64},
}
data = (json.dumps(freeze, indent=2, sort_keys=True) + "\n").encode()
with (root / "RUN_FREEZE.json").open("xb") as f:
    f.write(data)
    f.flush()
    os.fsync(f.fileno())
summary = {"status": "SOURCE_PREPARED", "candidate_calls": 0, "AST_files": len(names),
           "freeze_bytes": len(data), "freeze_sha256": hashlib.sha256(data).hexdigest(),
           "source_files": sources, "interpreter": freeze["interpreter"]}
with (root / "PREPARE_RESULT.json").open("xb") as f:
    f.write((json.dumps(summary, indent=2, sort_keys=True) + "\n").encode())
    f.flush()
    os.fsync(f.fileno())
print(json.dumps(summary, sort_keys=True))
