#!/usr/bin/env python3
"""Read-only source admission, then exec the repository's normal Bellman test."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

p = json.load(sys.stdin)
root = Path(p["root"])
repo = root / "repo"
report = {"schema": "hepta.production.bellman-test-admission.v1",
          "commands": [], "files": [], "configs": [], "normal_test_exec_admitted": False}

def checked(argv, expected=None):
    cp = subprocess.run(argv, cwd=repo / "codex-rs", check=False,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    item = {"argv": argv, "returncode": cp.returncode,
            "stdout": cp.stdout.decode("utf-8"), "stderr": cp.stderr.decode("utf-8")}
    report["commands"].append(item)
    if cp.returncode != 0 or (expected is not None and item["stdout"] != expected):
        raise RuntimeError("preflight command failed: " + repr(argv))
    return item["stdout"]

def pin(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("source must be a regular file: " + str(path))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

try:
    if p["schema"] != "hepta.production.bellman-test-input.v1":
        raise ValueError("input schema")
    if str(root) != "/home/qian-qi/ndu-production-forward-main0994-282018-v1":
        raise ValueError("fixed task root")
    if not stat.S_ISDIR(root.lstat().st_mode) or not stat.S_ISDIR(repo.lstat().st_mode):
        raise ValueError("task root must be real directories")
    stage_file = root / "STAGING_RESULT.original.json"
    if pin(stage_file) != p["stage_identity"]:
        raise ValueError("complete previous stage identity")
    stage = json.loads(stage_file.read_text(encoding="utf-8"))
    if not stage["complete"] or stage["first_error"] is not None or stage["late_errors"]:
        raise ValueError("previous stage not successful")
    for key, value in p["env"].items():
        if os.environ.get(key) != value:
            raise ValueError("frozen environment differs: " + key)
    checked(["git", "-C", str(repo), "rev-parse", "HEAD"], stage["git_HEAD"] + "\n")
    checked(["git", "-C", str(repo), "write-tree"], stage["scoped_index_tree"] + "\n")
    checked(["git", "-C", str(repo), "diff", "--name-only", "-z"], "")
    checked(["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard", "-z"], "")
    changed = checked(["git", "-C", str(repo), "diff", "--cached", "--name-only", "-z"])
    if sorted(changed.rstrip("\0").split("\0")) != sorted(x["path"] for x in stage["files"]):
        raise ValueError("scoped changes differ")
    for item in stage["files"] + stage["contracts"]:
        wanted = item.get("after", item)
        actual = pin(repo / item["path"])
        if actual != {"bytes": wanted["bytes"], "sha256": wanted["sha256"]}:
            raise ValueError("current source changed: " + item["path"])
        report["files"].append({"path": item["path"], **actual})
    if Path(p["env"]["CARGO_TARGET_DIR"]).exists():
        raise ValueError("first test requires absent isolated target")
    for argv in [["/home/qian-qi/.cargo/bin/rustc", "-Vv"],
                 ["/home/qian-qi/.cargo/bin/cargo", "nextest", "--version"],
                 ["/home/qian-qi/.cargo/bin/just", "--version"]]:
        checked(argv)
    config_root = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    user_config = Path(os.environ.get("NEXTEST_USER_CONFIG_FILE") or
                       (config_root / "nextest/config.toml"))
    for path in [repo / "codex-rs/.config/nextest.toml", user_config]:
        report["configs"].append({"path": str(path), "exists": path.exists(),
                                  **(pin(path) if path.exists() else {})})
    report.update(source_equivalent_branch_head=stage["source_equivalent_branch_head"],
                  git_HEAD=stage["git_HEAD"], scoped_index_tree=stage["scoped_index_tree"],
                  whole_codex_tree=stage["whole_codex_tree"], env=p["env"],
                  argv=p["argv"], cwd=str(repo / "codex-rs"), normal_test_exec_admitted=True,
                  nextest_profile_from_repository="local",
                  test_timeout_and_retries_override=False)
    print(json.dumps(report, sort_keys=True), flush=True)
except BaseException:
    report["normal_test_exec_admitted"] = False
    print(json.dumps(report, sort_keys=True), flush=True)
    raise
os.chdir(repo / "codex-rs")
os.execvpe(p["argv"][0], p["argv"], dict(os.environ))
