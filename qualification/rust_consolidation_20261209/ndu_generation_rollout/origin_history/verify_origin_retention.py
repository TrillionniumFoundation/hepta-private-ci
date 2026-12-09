#!/usr/bin/env python3
"""Check bounded NDU source retention and the recorded merge; never update refs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", required=True, type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent
manifest = json.loads((root / "MANIFEST.json").read_text())
for entry in manifest["files"]:
    data = (root / entry["path"]).read_bytes()
    assert len(data) == entry["bytes"], entry["path"]
    assert hashlib.sha256(data).hexdigest() == entry["sha256"], entry["path"]
proof = json.loads((root / "ORIGIN_MERGE_PROOF.json").read_text())
env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
def git(*items):
    return subprocess.check_output(
        ["git", "-c", "protocol.allow=never", *items],
        cwd=args.repo, env=env)
current = proof["current"]
origin = proof["origin"]
base = proof["merge_bases"][0]
assert git("merge-base", "--all", current, origin).decode().splitlines() == [base]
assert git("show", "-s", "--format=%P", origin).decode().split() == [base]
assert git("rev-list", origin, "^" + current).decode().splitlines() == [origin]
paths = git("diff-tree", "--no-commit-id", "-r", "--name-only", "--no-renames",
            base, origin).decode().splitlines()
assert paths == proof["origin_changed_paths"]
assert len(paths) == 5 and not any("hia" in path.casefold() for path in paths)
lib = "codex-rs/hepta-ndu/src/lib.rs"
for entry in proof["origin_blobs"]:
    assert git("rev-parse", origin + ":" + entry["path"]).decode().strip() == entry["origin_blob"]
    assert git("rev-parse", current + ":" + entry["path"]).decode().strip() == entry["retained_blob"]
    if entry["path"] != lib:
        assert entry["origin_blob"] == entry["retained_blob"]
def operation(data):
    assert data.count(b"mod fixed;\n") == 1 and b"mod generation_rollout;" not in data
    assert data.count(b"pub use fixed::mul_q32_ties_even;\n") == 1
    data = data.replace(b"mod fixed;\n", b"mod fixed;\nmod generation_rollout;\n")
    exports = (
        b"pub use generation_rollout::GENERATION_ROLLOUT_MAX_BYTES;\n"
        b"pub use generation_rollout::GenerationRolloutError;\n"
        b"pub use generation_rollout::GenerationRolloutPinsV1;\n"
        b"pub use generation_rollout::GenerationRolloutReceiptV1;\n"
        b"pub use generation_rollout::evaluate_generation_rollout_v1;\n"
    )
    anchor = b"pub use fixed::mul_q32_ties_even;\n"
    return data.replace(anchor, anchor + exports)
assert operation(git("show", base + ":" + lib)) == git("show", origin + ":" + lib)
assert operation(git("show", proof["library_preimage_commit"] + ":" + lib)) == git("show", current + ":" + lib)
assert git("show", proof["executed_source"] + ":" + lib) == git("show", current + ":" + lib)
assert git("rev-parse", current + "^{tree}").decode().strip() == proof["safe_resolved_tree"]
assert hashlib.sha256((root / "merge.stdout").read_bytes()).hexdigest() == proof["stdout_sha256"]
assert hashlib.sha256((root / "merge.stderr").read_bytes()).hexdigest() == proof["stderr_sha256"]
assert hashlib.sha256((root / "origin.diff").read_bytes()).hexdigest() == proof["origin_diff_sha256"]
assert git("diff", "--binary", "--no-renames", base, origin, "--", *paths) == (root / "origin.diff").read_bytes()
history = manifest["history_merge"]
assert git("show", "-s", "--format=%P", history).decode().split() == [current, origin]
assert git("rev-parse", history + "^{tree}").decode().strip() == proof["safe_resolved_tree"]
assert proof["exit_code"] == 1
assert proof["conflict_paths"] == [lib] and proof["raw_tree_difference_paths"] == [lib]
print(json.dumps({"verified": True, "files": len(manifest["files"]),
                  "origin_paths": len(paths), "new_origin_commits": 1,
                  "exact_new_file_blobs": 4, "original_library_insertions": 6,
                  "history_merge": history, "resolved_tree": proof["safe_resolved_tree"]},
                 sort_keys=True))
