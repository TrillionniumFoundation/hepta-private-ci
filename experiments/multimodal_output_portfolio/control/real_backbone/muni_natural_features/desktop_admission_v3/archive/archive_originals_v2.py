"""Archive one already-complete Natural36 run through ordinary Git.
No model, metric, training, RNG, credential inspection, force push, or retry.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
SCIENCE = ROOT / "science"
OUT = ROOT / "artifact_archive_v2"
REPO = OUT / "repo"
URL = "https://github.com/TrillionniumFoundation/hepta-private-ci"
BRANCH = "research/ndu-controlled-generation-20261213"
DEST = "experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/desktop_admission_v3/results/desktop_science_20261217_v1"
MANIFEST_SHA = "abd0bedbe4b74e8459e9e819ae36164f9084e159d000694eb56e76f570eee153"
START = time.monotonic()
EVENTS = []
CREATED_OUT = False

def write_json(name, value):
    with (OUT / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")

def git(args, timeout=30, data=None):
    remain = 180 - (time.monotonic() - START)
    if remain <= 0:
        raise RuntimeError("whole transport deadline exhausted")
    completed = subprocess.run(
        ["/usr/bin/git", *args], cwd=REPO if REPO.exists() else OUT,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=min(timeout, remain), check=False,
    )
    if len(completed.stdout) + len(completed.stderr) > 262144:
        raise RuntimeError("Git output bound exceeded")
    event = {"argv": args, "exit_code": completed.returncode,
             "stdout": completed.stdout.decode("utf-8", "replace"),
             "stderr": completed.stderr.decode("utf-8", "replace")}
    EVENTS.append(event)
    write_json("git_step_%02d.json" % len(EVENTS), event)
    if completed.returncode:
        raise RuntimeError("Git step %d failed; no retry" % len(EVENTS))
    return completed.stdout

def read_member(path, expected_size, expected_sha):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise RuntimeError("source is not a single-link regular file")
    if before.st_size != expected_size or expected_size > 3000000:
        raise RuntimeError("source size mismatch")
    data = path.read_bytes()
    after = path.lstat()
    signature = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if signature(before) != signature(after):
        raise RuntimeError("source changed during read")
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise RuntimeError("source SHA256 mismatch")
    return data

def main():
    global CREATED_OUT
    if len(sys.argv) != 2 or len(sys.argv[1]) != 40:
        raise RuntimeError("expected one exact parent commit")
    parent = sys.argv[1]
    if any(c not in "0123456789abcdef" for c in parent):
        raise RuntimeError("invalid parent")
    OUT.mkdir(exist_ok=False)
    CREATED_OUT = True
    manifest_bytes = read_member(SCIENCE / "artifact-manifest.json", 1650, MANIFEST_SHA)
    manifest = json.loads(manifest_bytes)
    if manifest["schema"] != "muni-natural-feature-science-manifest-v1" or not manifest["complete"]:
        raise RuntimeError("science manifest incomplete")
    if manifest["weights_bundled"] is not False or len(manifest["files"]) != 10:
        raise RuntimeError("unexpected manifest")
    expected_names = {
        "clip_weight_bindings.json", "executed_ledger.json", "image_metadata.json",
        "inputs.npz", "muni_weight_bindings.json", "noises.npz", "outputs.npz",
        "paired_effects.npz", "progress.json", "result.json",
    }
    if {entry["path"] for entry in manifest["files"]} != expected_names:
        raise RuntimeError("unexpected science members")
    payloads = {"artifact-manifest.json": manifest_bytes}
    for entry in manifest["files"]:
        payloads[entry["path"]] = read_member(
            SCIENCE / entry["path"], entry["bytes"], entry["sha256"])
    if sum(map(len, payloads.values())) != 5469231:
        raise RuntimeError("total original byte count mismatch")
    result = json.loads(payloads["result.json"])
    if not result["complete"] or result["failures"]:
        raise RuntimeError("science result incomplete")
    write_json("transport_intent.json", {
        "expected_parent": parent, "remote": URL, "branch": BRANCH,
        "destination": DEST, "files": sorted(payloads), "original_bytes": 5469231,
        "science_job": "1a286f5a904-774e-3f92",
        "changes_scientific_bytes": False, "force": False, "retry": False,
    })
    git(["clone", "--filter=blob:none", "--no-checkout", "--depth=1",
         "--single-branch", "--branch", BRANCH, URL, str(REPO)], timeout=75)
    if git(["rev-parse", "HEAD"]).decode().strip() != parent:
        raise RuntimeError("branch advanced; stop without rebase or push")
    git(["read-tree", "HEAD"])
    target = REPO / DEST
    target.mkdir(parents=True, exist_ok=False)
    records = []
    for name, data in sorted(payloads.items()):
        with (target / name).open("xb") as stream:
            stream.write(data)
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        records.append({"path": name, "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(), "git_blob": blob})
    paths = [DEST + "/" + name for name in sorted(payloads)]
    git(["add", "--", *paths])
    changed = git(["diff", "--cached", "--name-status", "-z"]).decode().split("\0")[:-1]
    if len(changed) != 2 * len(paths) or changed[::2] != ["A"] * len(paths) or sorted(changed[1::2]) != paths:
        raise RuntimeError("staged change differs from exact new originals")
    tree = git(["write-tree", "--missing-ok"]).decode().strip()
    expected_tree_entries = {
        DEST + "/" + record["path"]: record["git_blob"] for record in records}
    tree_lines = git(["ls-tree", "-rz", tree, "--", DEST]).split(b"\0")
    actual_entries = {}
    for line in tree_lines:
        if line:
            left, path = line.split(b"\t", 1)
            mode, kind, blob = left.split()
            if (mode, kind) != (b"100644", b"blob"):
                raise RuntimeError("unexpected archive tree entry")
            actual_entries[path.decode()] = blob.decode()
    if actual_entries != expected_tree_entries:
        raise RuntimeError("staged original blob identity mismatch")
    commit = git([
        "-c", "user.name=Hepta Research Automation",
        "-c", "user.email=hepta-research@users.noreply.github.com",
        "commit-tree", tree, "-p", parent,
    ], data=b"research(ndu): preserve complete Natural36 original scientific artifacts\n").decode().strip()
    write_json("push_intent.json", {
        "parent": parent, "tree": tree, "commit": commit, "members": records,
        "non_force": True, "single_attempt": True,
    })
    remote = git(["ls-remote", "--exit-code", "--heads", "origin", BRANCH]).decode().split()
    if remote != [parent, "refs/heads/" + BRANCH]:
        raise RuntimeError("remote head changed before push; stop")
    git(["push", "origin", commit + ":refs/heads/" + BRANCH], timeout=60)
    observed = git(["ls-remote", "--exit-code", "--heads", "origin", BRANCH]).decode().split()
    if observed != [commit, "refs/heads/" + BRANCH]:
        raise RuntimeError("push returned but remote head needs reconciliation")
    receipt = {
        "schema": "natural36-original-artifact-git-transport-v2", "complete": True,
        "parent": parent, "tree": tree, "commit": commit, "members": records,
        "original_bytes": sum(map(len, payloads.values())),
        "elapsed_seconds": time.monotonic() - START,
        "science_rerun": False, "model_loaded": False,
        "git_operation_deadline_seconds": 180, "outer_timeout_seconds": 240,
        "strict_180_second_final_publication_claim": False,
        "ordinary_git_credentials": True, "force_push": False, "retry": False,
    }
    write_json("receipt.json", receipt)
    print(json.dumps({key: receipt[key] for key in
          ("complete", "parent", "tree", "commit", "original_bytes", "elapsed_seconds")}), flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if CREATED_OUT and not (OUT / "failure.json").exists():
            write_json("failure.json", {
                "error_type": type(error).__name__, "message": str(error),
                "elapsed_seconds": time.monotonic() - START,
                "unknown_push_must_be_reconciled": (OUT / "push_intent.json").exists(),
                "retry": False,
            })
        raise
