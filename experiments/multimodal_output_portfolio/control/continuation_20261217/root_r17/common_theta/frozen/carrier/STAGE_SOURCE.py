"""ROOT-only bounded source/JSON materializer; no model or science execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
os.umask(0o077)
ROOTS = {
    "warm": "/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-v1",
    "cold": "/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-cold-v1"}
def need(value, reason):
    if not value:
        raise ValueError(reason)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate metadata key")
        result[key] = value
    return result
need(len(sys.argv) == 3 and sys.argv[1].isdecimal()
     and re.fullmatch("[0-9a-f]{64}", sys.argv[2]), "bound bundle size and digest")
raw = sys.stdin.buffer.read((1 << 20)+1)
need(len(raw) == int(sys.argv[1]) <= 1 << 20 and sha(raw) == sys.argv[2],
     "complete original metadata bundle")
data = json.loads(raw, object_pairs_hook=unique)
need(data["schema"] == "terminal-common-theta-metadata-stage-bundle.v1"
     and data["phase"] in ROOTS and data["root"] == ROOTS[data["phase"]]
     and data["scientific_dispatches"] == data["source_imports"] == 0
     and data["syntax_compile_only"] is True, "no scientific execution in materializer")
root = Path(data["root"])
need(root.is_absolute() and root.parent.resolve() == root.parent and not root.exists(),
     "new canonical task root")
files = data["files"]
need(type(files) is list and len(files) == 25, "fixed complete source/input family")
names, total, bodies = set(), 0, {}
for row in files:
    name = row["name"]
    need(type(name) is str and name not in names and not name.startswith("/")
         and all(part not in ("", ".", "..") for part in name.split("/")), "unique safe artifact name")
    need(type(row["content"]) is str, "complete source text")
    body = row["content"].encode("utf-8")
    need(len(body) == row["bytes"] <= 2 << 20 and sha(body) == row["sha256"],
         "whole unchanged payload")
    need(hashlib.sha1(b"blob "+str(len(body)).encode("ascii")+b"\0"+body).hexdigest()
         == row["git_blob"], "normal Git blob identity")
    names.add(name)
    total += len(body)
    bodies[name] = body
need(total <= 768 << 10 and len([name for name in names if name.startswith("source/")]) == 21,
     "finite full metadata volume")
input_name = "INPUT.json" if data["phase"] == "warm" else "INPUT.template.json"
need(input_name in names and ("INPUT.template.json" if data["phase"] == "warm" else "INPUT.json") not in names,
     "cold INPUT is not dispatchable before warm completion")
cfg = json.loads(bodies[input_name], object_pairs_hook=unique)
need(cfg["task_root"] == str(root) and cfg["phase"] == data["phase"]
     and set(cfg["sources"]) == {name[7:] for name in names if name.startswith("source/")},
     "exact closed staged source set")
for name, pin in cfg["sources"].items():
    body = bodies["source/"+name]
    need(pin["path"] == str(root/"source"/name)
         and len(body) == pin["bytes"] and sha(body) == pin["sha256"], "INPUT source identity")
compiled = []
for name, body in sorted(bodies.items()):
    if name.endswith(".py"):
        compile(body, str(root/name), "exec")
        compiled.append(name)
need(len(compiled) == 22, "all21source files and bootstrap syntax compiled")
root.mkdir(mode=0o700, exist_ok=False)
completed = []
try:
    for row in files:
        name, body = row["name"], bodies[row["name"]]
        path = root/name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(path.parent.resolve() == path.parent, "canonical created parent")
        with path.open("xb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        status = path.lstat()
        need(stat.S_ISREG(status.st_mode) and status.st_nlink == 1 and path.read_bytes() == body,
             "whole staged readback")
        completed.append({key: row[key] for key in ("name", "bytes", "sha256", "git_blob")})
    receipt = dict(schema="terminal-common-theta-metadata-stage-receipt.v1", status="complete",
                   root=str(root), phase=data["phase"], bundle_bytes=len(raw), bundle_sha256=sha(raw),
                   files=completed, materialized_bytes=total, syntax_compiled=compiled,
                   source_imports=0, scientific_dispatches=0, model_calls=0, codec_calls=0,
                   source_text_written_unchanged=True, no_old_files_modified=True)
    with (root/"STAGE_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(receipt, sort_keys=True), flush=True)
except BaseException as error:
    print(json.dumps(dict(status="partial_metadata_stage_retained", error=str(error),
                          root=str(root), completed=completed, scientific_dispatches=0)), flush=True)
    raise
