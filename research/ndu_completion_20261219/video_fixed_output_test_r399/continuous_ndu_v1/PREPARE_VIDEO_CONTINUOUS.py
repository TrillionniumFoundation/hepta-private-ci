"""Freeze exact source/input/interpreter bytes; AST only, no candidate import."""
import ast
import difflib
import hashlib
import json
import os
import sys
from pathlib import Path

root = Path("/home/agent/ndu-r399-video-continuous-source-v1")
records = Path("/home/agent/ndu-r399-root-v13")
packet = json.loads((records / "VIDEO_CONTINUOUS_OWNER_SOURCE.json").read_bytes())
names = ("RUN_OWNER.py", "video_quadratic_io.py", "video_quadratic_coefficients.py",
         "video_continuous_ndu_v2.py", "qualify_saved_video.py")
expected = {x["name"]: x for x in packet["source_files"]}
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
sources = []
for name in names:
    raw = (root / name).read_bytes()
    row = expected[name]
    assert raw == row["content"].encode()
    if "source_pin" in row:
        assert pin(raw) == row["source_pin"]
    ast.parse(raw, filename=str(root / name))
    sources.append({"name": name, "pin": pin(raw)})
inp = (root / "VIDEO_INPUTS.json").read_bytes()
assert json.loads(inp) == packet["inputs"]
external = []
for key, size, sha in (
        ("archive_path", 13596842, "11fa4d0c31179df0ae41c4b602ba2d4be8d716fcfc7e37698e1b0d7eb9e64450"),
        ("binding_path", 21424, "26ff669998f0e56d73d84cd771da619c48ca5c6e3efdb2d94d5dd684985cfb34")):
    path = Path(packet["inputs"][key])
    raw = path.read_bytes()
    assert pin(raw) == {"bytes": size, "sha256": sha}
    external.append({"role": key, "path": str(path), "pin": pin(raw)})
python = Path(sys.executable).resolve(strict=True)
binary = python.read_bytes()
key = packet["key"]
assert not (Path("/home/agent") / key).exists()
caps = {"cpu_soft_seconds": 120, "cpu_hard_seconds": 150,
        "address_space_bytes": 512 * (1 << 20), "work_alarm_seconds": 180,
        "total_wall_seconds": 195, "per_file_bytes": 64 * (1 << 20),
        "all_output_bytes": 68 * (1 << 20), "minimum_free_bytes": 256 * (1 << 20),
        "open_files": 64,
        "output_file_caps": {"START.json": 256 * 1024, "RESULT.json": 64 * (1 << 20),
                             "FINISH.json": 64 * 1024, "FAILURE.json": 1 << 20,
                             "EXIT_FAILURE.json": 1 << 20}}
freeze = {
    "schema": "hepta.video-continuous.freeze.v1", "key": key,
    "source_root": str(root), "execution_root": str(Path("/home/agent") / key),
    "interpreter": {"path": str(python), "version": sys.version, "pin": pin(binary)},
    "sources": sources, "input": {"name": "VIDEO_INPUTS.json", "pin": pin(inp)},
    "external_input_preparation_observations": external, "caps": caps,
}
def create(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with (root / name).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return pin(raw)
freeze_pin = create("RUN_FREEZE.json", freeze)
summary = {"status": "SOURCE_PREPARED", "candidate_calls": 0, "AST_files": len(names),
           "freeze": freeze_pin, "source_files": sources,
           "external_input_preparation_observations": external,
           "interpreter": freeze["interpreter"], "caps": caps}
create("PREPARE_RESULT.json", summary)
diff = "".join(difflib.unified_diff(packet["original_owner"].splitlines(True),
                                   packet["owner"].splitlines(True),
                                   fromfile="information_owner_before.py",
                                   tofile="video_owner_after.py"))
with (records / "VIDEO_CONTINUOUS_OWNER.diff").open("x") as f:
    f.write(diff)
print(json.dumps(summary, sort_keys=True))
