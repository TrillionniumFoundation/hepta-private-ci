"""Publish an already verified raw artifact to one new owned evidence branch."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

OWNED = Path("/home/qian-qi/.local/state/hepta-cell-research/git-recovery-ca1a-20261208-v2")
REPO = "/home/qian-qi/.local/state/hepta-cell-research/git-checkpoint-ca1a-v1/repo.git"
BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/observability_complete_evidence_v1")
PREFIX = "qualification/hcsn_continuation_20261207/clock_sensitivity/observability/evidence_complete_v1/"
BRANCH = "work/hepta-cell-observability-evidence-20261208-v1"
PARENT = "23f3e771d552e5a792703500e75fc111355c6b64"
STEM = "observability-evidence-20261208-v2"
EXPECTED = "c3a20a2c9bb026b929e8dee7e51701add9a77c93f6dd8cd7955bddc600470a89"


def file_sha(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        while part := source.read(1024 * 1024):
            result.update(part)
    return result.hexdigest()


def write_new(path, content):
    with path.open("xb") as output:
        output.write(content)
        output.flush()
        os.fsync(output.fileno())


def main():
    payload = json.load(sys.stdin)
    script = payload["script"].encode()
    if hashlib.sha256(script).hexdigest() != payload["script_sha256"]:
        raise ValueError("publication_source_pin")
    root = OWNED / STEM
    root.mkdir(exist_ok=False)
    write_new(root / "publisher.py", script)
    env = dict(os.environ, GIT_INDEX_FILE=str(root / "index"), GIT_NO_LAZY_FETCH="1",
               GIT_AUTHOR_NAME="Hepta Research Agent",
               GIT_AUTHOR_EMAIL="hepta-research-agent@example.invalid",
               GIT_COMMITTER_NAME="Hepta Research Agent",
               GIT_COMMITTER_EMAIL="hepta-research-agent@example.invalid")
    receipt = {"schema": "hepta.owned-raw-evidence-publication.v1", "branch": BRANCH,
               "parent": PARENT, "archive_sha256": EXPECTED, "steps": [],
               "push_attempted": False, "prior_github_readback": "NOT_FOUND 404"}

    def git(args, stdin=None, timeout=30):
        command = ["git", "--git-dir=" + REPO] + args
        process = subprocess.run(command, input=stdin, capture_output=True, env=env, timeout=timeout)
        clean = lambda b: "<remote URL redacted>" if b"://" in b else b.decode(errors="replace")
        receipt["steps"].append({"argv": args, "returncode": process.returncode,
                                 "stdout": clean(process.stdout), "stderr": clean(process.stderr)})
        if process.returncode:
            raise RuntimeError("git stage failed: " + args[0])
        return process.stdout.decode().strip()

    try:
        original = BASE / "FULL_ARTIFACT.tar.gz"
        completion = json.loads((BASE / "COMPLETE.json").read_text())
        if completion["archive_sha256"] != EXPECTED or file_sha(original) != EXPECTED:
            raise ValueError("complete_archive_pin")
        if original.stat().st_size != 56451437 or completion["complete_members_verified"] != 266:
            raise ValueError("complete_archive_extent")
        if git(["rev-parse", PARENT]) != PARENT:
            raise ValueError("source_parent")
        check = subprocess.run(["git", "--git-dir=" + REPO, "show-ref", "--verify",
                                "--quiet", "refs/heads/" + BRANCH], env=env)
        if check.returncode != 1:
            raise ValueError("evidence_ref_must_be_absent")
        archive_blob = git(["hash-object", "-w", str(original)])
        if git(["cat-file", "-s", archive_blob]) != str(original.stat().st_size):
            raise ValueError("git_blob_extent")
        reader = subprocess.Popen(["git", "--git-dir=" + REPO, "cat-file", "blob", archive_blob],
                                  stdout=subprocess.PIPE, env=env)
        result = hashlib.sha256()
        while part := reader.stdout.read(1024 * 1024):
            result.update(part)
        if reader.wait() != 0 or result.hexdigest() != EXPECTED:
            raise ValueError("git_blob_readback")
        storage = {"schema": "hepta.complete-remote-evidence-storage.v1", "branch": BRANCH,
                   "parent_source_commit": PARENT, "archive_sha256": EXPECTED,
                   "archive_bytes": original.stat().st_size, "archive_git_blob": archive_blob,
                   "member_count": 266, "index_sha256": completion["index_sha256"],
                   "publisher_sha256": payload["script_sha256"],
                   "large_archive_downloaded_to_local_workspace": False,
                   "authority": "UNANCHORED; HCSN HOLD; no adoption",
                   "original_unknown_execution_and_cost": "UNKNOWN"}
        storage_bytes = (json.dumps(storage, indent=2) + "\n").encode()
        write_new(root / "REMOTE_ARTIFACT.json", storage_bytes)
        storage_blob = git(["hash-object", "-w", "--stdin"], storage_bytes)
        source_blob = git(["hash-object", "-w", "--stdin"], script)
        git(["read-tree", PARENT])
        for name, blob in (("FULL_ARTIFACT.tar.gz", archive_blob),
                           ("REMOTE_ARTIFACT.json", storage_blob),
                           ("publish_raw_artifact.py", source_blob)):
            git(["update-index", "--add", "--cacheinfo", "100644," + blob + "," + PREFIX + name])
        tree = git(["write-tree", "--missing-ok"])
        before = set(git(["ls-tree", "-r", PARENT]).splitlines())
        after = set(git(["ls-tree", "-r", tree]).splitlines())
        expected_additions = {
            "100644 blob " + archive_blob + "\t" + PREFIX + "FULL_ARTIFACT.tar.gz",
            "100644 blob " + storage_blob + "\t" + PREFIX + "REMOTE_ARTIFACT.json",
            "100644 blob " + source_blob + "\t" + PREFIX + "publish_raw_artifact.py"}
        if before - after or after - before != expected_additions:
            raise ValueError("evidence_tree_changed_unrelated_original_objects")
        receipt["unchanged_parent_tree_entries"] = len(before)
        message = b"research: retain complete failed observation originals and unknown provenance\n"
        commit = git(["commit-tree", tree, "-p", PARENT], message)
        git(["update-ref", "refs/heads/" + BRANCH, commit, "0" * 40])
        receipt.update(commit=commit, tree=tree, archive_git_blob=archive_blob,
                       metadata_git_blob=storage_blob, publisher_git_blob=source_blob)
        write_new(root / "PUSH_ATTEMPT.json", (json.dumps({
            "commit": commit, "branch": BRANCH, "started_unix_ns": time.time_ns()}) + "\n").encode())
        receipt["push_attempted"] = True
        git(["-c", "pack.threads=1", "push", "--porcelain", "origin",
             commit + ":refs/heads/" + BRANCH], timeout=120)
        receipt["push_status"] = "RETURNED_SUCCESS"
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        receipt["push_status"] = "UNKNOWN" if receipt["push_attempted"] else "NOT_ATTEMPTED"
    finally:
        write_new(root / "PUBLICATION.json", (json.dumps(receipt, indent=2) + "\n").encode())
        print(json.dumps(receipt))


if __name__ == "__main__":
    main()
