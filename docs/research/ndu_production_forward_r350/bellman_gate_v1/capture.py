#!/usr/bin/env python3
"""Capture the final scoped source and diffs without changing source files."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys

p = json.load(sys.stdin)
root = Path("/home/qian-qi/ndu-production-forward-main0994-282018-v1")
repo = root / "repo"
out = {"schema": "hepta.production.final-source-capture.v1",
       "commands": [], "files": [], "source_mutations": 0, "test_runs": 0}
def command(args):
    argv = ["git", "--no-pager", "-C", str(repo)] + args
    cp = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        check=False, timeout=45)
    if len(cp.stdout) + len(cp.stderr) > 4 * 1024**2:
        raise ValueError("capture command byte cap")
    row = {"argv": argv, "exit_code": cp.returncode,
           "stdout": cp.stdout.decode("utf-8"), "stderr": cp.stderr.decode("utf-8")}
    out["commands"].append(row)
    if cp.returncode:
        raise RuntimeError("capture command failed")
    return row["stdout"]
def paths(text):
    return text.rstrip("\0").split("\0") if text else []
head = command(["rev-parse", "HEAD"]).strip()
index = command(["write-tree"]).strip()
if head != p["git_HEAD"] or index != p["scoped_index_tree"]:
    raise ValueError("actual seed/index identity changed")
unstaged = paths(command(["diff", "--no-ext-diff", "--no-textconv", "--name-only", "-z"]))
untracked = paths(command(["ls-files", "--others", "--exclude-standard", "-z"]))
all_changed = paths(command(["diff", "--no-ext-diff", "--no-textconv", "--name-only", "-z", "HEAD", "--"]))
out["diff_from_tested_index"] = command(["diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--binary"])
out["diff_from_seed_HEAD"] = command(["diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--binary", "HEAD", "--"])
for name in sorted(set(p["expected"]) | set(unstaged) | set(untracked) | set(all_changed)):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("capture path")
    target = repo.joinpath(*path.parts)
    if not target.exists():
        out["files"].append({"path": name, "deleted": True})
        continue
    if not stat.S_ISREG(target.lstat().st_mode):
        raise ValueError("capture requires a regular file")
    data = target.read_bytes()
    if len(data) > 4 * 1024**2:
        raise ValueError("capture file byte cap")
    actual = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
              "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}
    expected = p["expected"].get(name)
    out["files"].append({"path": name, **actual, "content": data.decode("utf-8"),
                         "expected_pre_fix": expected,
                         "same_as_pre_fix": expected is not None and
                          all(actual[k] == expected[k] for k in ("bytes", "sha256"))})
out.update(complete=True, git_HEAD=head, scoped_index_tree=index,
           whole_codex_tree_before_fix=p["whole_codex_tree"],
           no_changes_from_tested_tree=not unstaged and not untracked,
           unstaged_paths=unstaged, untracked_paths=untracked,
           all_changed_from_seed=all_changed, full_main_worktree=False)
data = (json.dumps(out, sort_keys=True) + "\n").encode()
if len(data) > 8 * 1024**2:
    raise ValueError("capture output byte cap")
with (root / "PRODUCTION_CAPTURE.original.json").open("xb") as f:
    f.write(data)
    f.flush()
    os.fsync(f.fileno())
compressed = gzip.compress(data, compresslevel=6, mtime=0)
print(json.dumps({"schema": "hepta.production.capture.transport.v1", "complete": True,
                  "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                  "gzip_bytes": len(compressed), "gzip_sha256": hashlib.sha256(compressed).hexdigest(),
                  "gzip_base64": base64.b64encode(compressed).decode()}), flush=True)
