"""Create one immutable task directory from a bounded JSON stdin bundle."""
import hashlib
import json
import re
import sys
from pathlib import Path

raw = sys.stdin.buffer.read(1024 * 1024 + 1)
if len(raw) > 1024 * 1024:
    raise ValueError("STAGE_INPUT_LIMIT")
bundle = json.loads(raw)
if not re.fullmatch(r"pft2-[a-z0-9-]{1,64}", bundle["session"]):
    raise ValueError("TASK_DIRECTORY_NAME")
allowed = {"math_core.py", "tty_owner.py", "reference.py", "MODEL.json", "FULL.json", "shard_0.json", "shard_1.json"}
if not set(bundle["files"]) <= allowed:
    raise ValueError("UNEXPECTED_STAGE_FILE")
decoded = {}
for name, spec in bundle["files"].items():
    content = spec["content"].encode("ascii")
    if hashlib.sha256(content).hexdigest() != spec["sha256"]:
        raise ValueError("STAGE_FILE_IDENTITY")
    decoded[name] = content
root = Path.home() / "HeptaRuntimeTasks"
if root.is_symlink():
    raise ValueError("TASK_ROOT_SYMLINK")
root.mkdir(exist_ok=True)
target = root / bundle["session"]
target.mkdir(exist_ok=False)
for name, content in decoded.items():
    with (target / name).open("xb") as stream:
        stream.write(content)
print(json.dumps({"completed": True, "directory": str(target), "files": {
    name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in decoded.items()
}}, sort_keys=True), flush=True)
