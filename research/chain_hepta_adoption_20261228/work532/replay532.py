"""Replay the unmodified Chain v1 checker on two complete, pinned input projections.

Run with Python 3.11+ in a local Chain Git repository containing both commits.
No branch, working tree or real index is modified. Results contain no log text.
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ARCHIVE = "5d59b9540268914794a62e8fa237caf999499314"
OBSERVED = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
TREES = {ARCHIVE: "30ee65c0752693f4eecc90f924972279f00c0c73",
         OBSERVED: "2cf04cbc100c84c59eb8c834532816dcbf116673"}
PREFIX = "evidence/pon-v1/"
MANIFEST = PREFIX + "manifest.json"
CHECK = "scripts/ci/check_pon_evidence.py"
CHECK_BLOB = "550e12d05a335358ef58919c8ab1998a0d8538bc"
MANIFEST_SHA256 = "b0d8d0e3ffdd9a11b554384380e1b337e3caf463abd121b4531555d63ade3eeb"
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
           GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args, data=b"", env=ENV):
    return subprocess.check_output(["git", *args], input=data, env=env)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def tree(ref):
    require(git("rev-parse", ref+"^{tree}").decode().strip() == TREES[ref], "tree")
    raw = git("ls-tree", "-r", "-z", ref)
    return {name.decode(): info.split()[2].decode()
            for row in raw.split(b"\0") if row
            for info, name in [row.split(b"\t", 1)] if info.split()[0] in (b"100644", b"100755")}


def read_all(ids):
    want = sorted(set(ids))
    data = git("cat-file", "--batch", data=("\n".join(want)+"\n").encode())
    result = {}
    i = 0
    for obj in want:
        j = data.index(b"\n", i)
        parts = data[i:j].split()
        require(len(parts) == 3 and parts[:2] == [obj.encode(), b"blob"], "missing blob")
        n = int(parts[2])
        b = data[j+1:j+1+n]
        require(len(b) == n and data[j+1+n:j+2+n] == b"\n", "batch length")
        require(hashlib.sha1(b"blob %d\0" % n + b).hexdigest() == obj, "Git blob identity")
        result[obj] = b
        i = j+2+n
    require(i == len(data), "trailing batch")
    return result


def measure(mapping, blobs, expected):
    observed = {n: digest(blobs[mapping[n]]) for n in sorted(expected)}
    changed = [n for n in observed if observed[n] != expected[n]]
    return dict(total=len(expected), matching=len(expected)-len(changed),
                bytes=sum(len(blobs[mapping[n]]) for n in observed),
                root_of_sorted_pairs=digest(json.dumps(sorted(observed.items()),
                                             separators=(",", ":")).encode()),
                changed_groups=dict(Counter(n.split("/")[0] for n in changed)),
                mismatched=changed if len(expected) < 50 else None)


def replay(ref, mapping, blobs, paths):
    # Each projection uses a fresh index loaded from its own committed tree.
    # Run the same pinned current checker in both cases, without changing input files.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        env = dict(ENV, GIT_DIR=git("rev-parse", "--absolute-git-dir").decode().strip(),
                   GIT_INDEX_FILE=str(root / "projected.index"), GIT_WORK_TREE=str(root))
        git("read-tree", ref, env=env)
        for n in sorted(paths):
            p = root / n
            require(p.resolve().is_relative_to(root), "projection path")
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(blobs[mapping[n]])
        checker = root / CHECK
        checker.parent.mkdir(exist_ok=True, parents=True)
        checker.write_bytes(blobs[CHECK_BLOB])
        proc = subprocess.run([sys.executable, "-ISB", str(checker)], cwd=root,
                              env=env, capture_output=True, timeout=120)
        out = dict(exit_code=proc.returncode, same_checker_in_tree=mapping.get(CHECK)==CHECK_BLOB)
        if proc.returncode == 0:
            j = json.loads(proc.stdout)
            require(j["independent_accepted"] is False and j["production_activation"] is False
                    and j["tracked_artifacts_verified"] is True, "scope")
            out["receipt"] = j
        else:
            last = proc.stderr.splitlines()[-1].decode()
            require(last.startswith("ValueError: evidence digest mismatch ") or
                    last.startswith("ValueError: stale historical evidence "), "unexpected checker failure")
            out["failure"] = last
        return out


def run():
    trees = {ref: tree(ref) for ref in TREES}
    raw = git("cat-file", "blob", OBSERVED+":"+MANIFEST)
    require(digest(raw) == MANIFEST_SHA256, "manifest bytes")
    m = json.loads(raw)
    e = {PREFIX+n: h for n, h in m["files"].items()}
    s = m["source_files_sha256"]
    paths = set(e) | set(s) | {MANIFEST}
    require(len(s)==704 and len(e)==43 and len(paths)==748 and CHECK not in paths, "coverage")
    require(all(t[MANIFEST]==trees[OBSERVED][MANIFEST] for t in trees.values()), "manifest drift")
    require(trees[OBSERVED][CHECK] == CHECK_BLOB, "checker drift")
    blobs = read_all([t[n] for t in trees.values() for n in paths | {CHECK}])
    out = {"manifest_sha256": digest(raw), "checker_blob": CHECK_BLOB, "unique_blobs": len(blobs),
           "production_activation": False, "independent_accepted": False}
    for ref, mapping in trees.items():
        out[ref] = dict(tree=TREES[ref], evidence=measure(mapping, blobs, e),
                        sources=measure(mapping, blobs, s), checker=replay(ref, mapping, blobs, paths))
    # Controlled, temporary cross-products isolate the meaning of current_match.
    # They do not describe a committed tree and cannot change a CI conclusion.
    out["diagnostic_only"] = {}
    for aref, sref in ((ARCHIVE, OBSERVED), (OBSERVED, ARCHIVE)):
        proj = {**trees[sref], **{n: trees[aref][n] for n in e}}
        name = "archived_evidence_observed_source" if aref == ARCHIVE else "observed_evidence_archived_source"
        out["diagnostic_only"][name] = replay(sref, proj, blobs, paths)
    out["different_source_blobs"] = sum(trees[ARCHIVE][n]!=trees[OBSERVED][n] for n in s)
    out["different_evidence_blobs"] = sorted(n for n in e if trees[ARCHIVE][n]!=trees[OBSERVED][n])
    return out


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=True, sort_keys=True, indent=2))
