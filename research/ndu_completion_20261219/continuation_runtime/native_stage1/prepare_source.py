"""Fetch only fixed source identities into a new isolated Mac checkout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-completion-execution-ec2b-20261219-v1")
CHECKOUT = ROOT / "checkout"
OBJECTS = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-completion-control-ec2b-20261219-v4/checkout/.git/objects")
COMMIT = "5b2ebed1d86051dae1007498bec718f7a0ed9b9d"
TREE = "e8b9aa456eeb8fae10ac3d2ffd9aef37ca150765"
LOGS = ROOT / "preparation-logs"
LOGS.mkdir(exist_ok=False)
env = dict(os.environ)
env["PATH"] = "/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin"
env["GIT_NO_LAZY_FETCH"] = "1"
started = time.monotonic()
receipt = {"schema": "ndu-completion-execution-native-preparation.ec2b.v1",
           "requested_commit": COMMIT, "requested_tree": TREE,
           "started_unix": time.time(), "commands": [],
           "checkout": str(CHECKOUT), "read_only_alternates": str(OBJECTS)}

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def persist():
    receipt["elapsed_seconds"] = time.monotonic() - started
    (ROOT / "preparation.json").write_text(json.dumps(receipt, indent=2) + "\n")

def command(label, args, stdin=None):
    out, err = LOGS / (label + ".stdout"), LOGS / (label + ".stderr")
    began = time.monotonic()
    with out.open("wb") as stdout, err.open("wb") as stderr:
        result = subprocess.run(args, input=stdin, cwd=CHECKOUT, env=env,
                                stdout=stdout, stderr=stderr, timeout=240)
    receipt["commands"].append({"label": label, "args": args,
        "exit_code": result.returncode, "elapsed_seconds": time.monotonic() - began,
        "stdout": str(out), "stderr": str(err),
        "stdout_identity": identity(out), "stderr_identity": identity(err)})
    persist()
    print(json.dumps({"phase": label, "exit": result.returncode}), flush=True)
    if result.returncode:
        raise RuntimeError(label + " failed")
    return out.read_bytes()

try:
    if not OBJECTS.is_dir() or CHECKOUT.exists():
        raise RuntimeError("missing baseline objects or checkout is not fresh")
    CHECKOUT.mkdir()
    command("init", ["git", "init"])
    (CHECKOUT / ".git/objects/info/alternates").write_text(str(OBJECTS) + "\n")
    command("origin", ["git", "remote", "add", "origin",
                       "https://github.com/TrillionniumFoundation/hepta-private-ci.git"])
    command("fetch", ["git", "fetch", "--filter=blob:none", "--depth=32", "origin", COMMIT])
    head = command("commit", ["git", "rev-parse", "FETCH_HEAD"]).decode().strip()
    tree = command("tree", ["git", "rev-parse", COMMIT + "^{tree}"]).decode().strip()
    if (head, tree) != (COMMIT, TREE):
        raise RuntimeError("fetched identity mismatch")
    entries = []
    for row in command("tree-entries", ["git", "ls-tree", "-r", "-z", COMMIT]).split(b"\0"):
        if not row:
            continue
        meta, name = row.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        path = name.decode()
        if kind == "blob" and ("/" not in path or path.split("/")[0] in {"codex-rs", "scripts", ".cargo"}):
            entries.append({"mode": mode, "oid": oid, "path": path})
    raw = command("blob-presence", ["git", "cat-file", "--batch-check"],
                  "".join(row["oid"] + "\n" for row in entries).encode())
    status = raw.decode().splitlines()
    if len(status) != len(entries):
        raise RuntimeError("incomplete blob inventory")
    receipt["missing_blobs"] = [row for row, state in zip(entries, status) if state.endswith(" missing")]
    receipt["observed_commit"], receipt["observed_tree"] = head, tree
    receipt["selected_blob_count"] = len(entries)
    receipt["prepared"] = True
    print(json.dumps({"prepared": True, "missing_blobs": receipt["missing_blobs"]}), flush=True)
except BaseException as exc:
    receipt["prepared"] = False
    receipt["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    raise
finally:
    receipt["finished_unix"] = time.time()
    receipt["launcher"] = identity(Path(__file__))
    persist()

