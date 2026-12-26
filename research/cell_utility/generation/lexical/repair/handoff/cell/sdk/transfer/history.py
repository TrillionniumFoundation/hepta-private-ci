"""Optional offline provenance check, using only existing local public git objects."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from .......data import require
from .....simulator import REV
from ..observation.fixture import extra

RELEASES = {"v0.2.0": "f8de30c298689cbe0117d76a378e7315a17e5bd8",
            "v1.0.0": "17e07b1da2bbc0cadfddeea36412686e0604127b",
            "v2.0.0": "989d3285ae669e49503324bdb9981bf14fccedeb"}


def git(repo, *args):
    return subprocess.check_output(["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(repo), *args])


def archives(repo, rev):
    rows = git(repo, "ls-tree", "-r", rev, "--", "data/tau2/results/final").decode().splitlines()
    blobs = {s.split()[2] for s in rows if "_telecom" in s and s.endswith(".json")}
    domain = git(repo, "rev-parse", rev+":data/tau2/domains/telecom/tasks_full.json").decode().strip()
    return blobs, domain


def audit(repo, releases):
    blobs, full = archives(repo, REV)
    require(len(blobs) == 18, "known public teacher simulations")
    table = {}
    for tag, rev in RELEASES.items():
        other, source = archives(releases, rev)
        table[tag] = dict(shared_archives=len(blobs & other), count=len(other), same_full=full == source)
    base = set(json.loads(extra(repo, "split_tasks.json"))["base"])
    commits = Counter()
    trials = 0
    for oid in sorted(blobs):
        item = json.loads(git(repo, "cat-file", "blob", oid))
        freq = Counter(t["task_id"] for t in item["simulations"])
        require(set(freq) == base and set(freq.values()) == {4}, "common official tasks")
        trials += sum(freq.values())
        commits[item["info"]["git_commit"]] += 1
        del item
    return dict(archive_commits=commits, same_tasks=len(base), trials=trials, releases=table)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, indent=2))
