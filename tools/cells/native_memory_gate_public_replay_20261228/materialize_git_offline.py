"""Materialize pinned Git blobs with all Git transports disabled.

This is the current entry point. materialize_git.py is preserved as historical
source; its old network_fetches field was not a network measurement.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import json

from restore import exact_layout, git_identity, identity, load_lock, need, pin, safe, verify_git_files


def environment():
    env = os.environ.copy()
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(name, None)
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return env


def git_args(repository, *args):
    return ["git", "--no-replace-objects", "-c", "protocol.allow=never",
            "-C", str(repository), *args]


def run_git(repository, *args, commands):
    command = git_args(repository, *args)
    started = time.perf_counter()
    proc = subprocess.run(command, env=environment(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    commands.append({"command": command, "returncode": proc.returncode,
                     "stdout_identity": identity(proc.stdout),
                     "stderr": proc.stderr.decode("utf-8", errors="replace"),
                     "wall_seconds": time.perf_counter()-started})
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, command, output=proc.stdout, stderr=proc.stderr)
    return proc.stdout


def read_blob(repository, row, commands):
    need(re.fullmatch(r"[0-9a-f]{40}", row["commit"]) is not None, "complete fixed commit")
    need(re.fullmatch(r"[0-9a-f]{40}", row["git_blob_sha1"]) is not None, "complete fixed Git blob")
    spec = row["commit"]+":"+row["path"]
    object_id = run_git(repository, "rev-parse", "--verify", spec, commands=commands).decode().strip()
    need(object_id == row["git_blob_sha1"], "fixed commit path identity")
    raw = run_git(repository, "cat-file", "blob", object_id, commands=commands)
    need(identity(raw) == {k:row[k] for k in ("bytes","sha256")} and git_identity(raw) == object_id,
         "Git bytes identity")
    return raw


def materialize(repository, output, lock, report):
    report["passed"] = False
    need(not output.exists() and not output.is_symlink(), "materialization destination must be absent")
    for row in lock["files"]:
        safe(output, row["path"])
        need(re.fullmatch(r"[0-9a-f]{40}", row["commit"]) is not None, "complete fixed commit")
        need(re.fullmatch(r"[0-9a-f]{40}", row["git_blob_sha1"]) is not None, "complete fixed Git blob")
    output.mkdir(parents=True)
    for row in lock["files"]:
        raw = read_blob(repository, row, report["git_commands"])
        destination = safe(output, row["path"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw)
        report["files"].append({k:row[k] for k in ("path","commit","bytes","sha256","git_blob_sha1")})
    verify_git_files(output, lock)
    exact_layout(output, {row["path"] for row in lock["files"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--source-lock", type=Path, default=Path(__file__).with_name("SOURCE_LOCK.json"))
    args = parser.parse_args()
    need(not args.receipt.exists() and not args.receipt.is_symlink(), "receipt must be absent")
    started = time.perf_counter()
    report = {"schema":"hepta.native-memory-gate-public-replay.offline-git-materialization.v1",
              "passed":False, "files":[], "git_commands":[],
              "git_transport_policy":{"GIT_ALLOW_PROTOCOL":"","GIT_NO_LAZY_FETCH":"1",
                                      "GIT_TERMINAL_PROMPT":"0","protocol.allow":"never",
                                      "replace_objects":False},
              "network_activity_measured":False, "explicit_fetch_commands":0,
              "new_native_calls":0, "new_training_steps":0,
              "scope":"Only existing Git objects are read. Missing objects reject; no automatic source acquisition. Transport policy is not a packet-capture measurement."}
    try:
        report["source_lock"] = pin(args.source_lock)
        report["implementation"] = {"materializer":pin(Path(__file__)),
                                    "restore":pin(Path(__file__).with_name("restore.py"))}
        lock = load_lock(args.source_lock)
        materialize(args.git_repository, args.output, lock, report)
        report["passed"] = True
    except BaseException as exc:
        report["passed"] = False
        report["error"] = {"type":type(exc).__name__, "message":str(exc)}
        if isinstance(exc, subprocess.CalledProcessError):
            report["error"]["stderr"] = exc.stderr.decode("utf-8", errors="replace")
    report["wall_seconds"] = time.perf_counter()-started
    with args.receipt.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"passed":report["passed"], "files":len(report["files"]),
                      "git_commands":len(report["git_commands"]), "wall_seconds":report["wall_seconds"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
