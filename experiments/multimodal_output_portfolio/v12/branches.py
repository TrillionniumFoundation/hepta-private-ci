"""Content-addressed census of every head. Run against a bare blobless clone."""
import collections
import hashlib
import json
import subprocess
import sys
from functools import lru_cache

PATH = "experiments/multimodal_output_portfolio"
TARGETS = [PATH, "codex-rs/hepta-ndu", "codex-rs/hepta-neuron",
           "docs/learning/NDU_FBSDE_SPEC.md", "codex-rs/hepta-control-plane",
           "codex-rs/hepta-intelligence", "codex-rs/hepta-infer-core"]
OTHER = ("control", "independent_audit_20261213")


def count(repo):
    git = ["git", "--no-lazy-fetch", "-C", repo]
    lines = subprocess.check_output(git + ["for-each-ref", "--sort=refname",
                                    "--format=%(refname) %(objectname) %(tree)", "refs/heads"])
    heads = [x.split() for x in lines.decode().splitlines()]
    pipe = subprocess.Popen(git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    @lru_cache(None)
    def tree(key):
        pipe.stdin.write(key.encode()+b"\n")
        pipe.stdin.flush()
        oid, kind, size = pipe.stdout.readline().split()
        assert kind == b"tree" and oid.decode() == key
        blob = pipe.stdout.read(int(size))
        assert pipe.stdout.read(1) == b"\n"
        assert hashlib.sha1(b"tree " + size + b"\0" + blob).hexdigest() == key
        result = {}
        pos = 0
        while pos < len(blob):
            end = blob.index(b"\0", pos)
            mode, name = blob[pos:end].split(b" ", 1)
            result[name.decode(errors="surrogateescape")] = (mode, blob[end+1:end+21].hex())
            pos = end+21
        return result

    @lru_cache(None)
    def walk(key):
        n = 0
        for mode, obj in tree(key).values():
            if mode == b"40000":
                n += walk(obj)
            else:
                leaves.add((mode, obj))
                n += 1
        return n

    leaves = set()
    counts = [walk(root) for _, _, root in heads]
    result = dict(heads=len(heads), commits=len(set(h[1] for h in heads)),
                  roots=len(set(h[2] for h in heads)), directory_objects=walk.cache_info().misses,
                  unique_mode_object_pairs=len(leaves), path_instances=sum(counts),
                  min_paths=min(counts), max_paths=max(counts),
                  ref_manifest_sha256=hashlib.sha256(lines).hexdigest())
    pipe.stdin.close()
    assert pipe.wait() == 0
    for path in TARGETS:
        groups = collections.defaultdict(list)
        for ref, commit, key in heads:
            for part in path.split("/"):
                if part not in tree(key):
                    break
                _, key = tree(key)[part]
            else:
                groups[key].append([ref.removeprefix("refs/heads/"), commit])
        row = dict(heads=sum(map(len, groups.values())), versions=len(groups))
        if path == PATH:
            subtrees = {}
            for key, refs in groups.items():
                for d, (mode, oid) in tree(key).items():
                    if mode != b"40000" or d not in OTHER and not (d.startswith("v") and d[1:].isdigit()):
                        continue
                    subtrees.setdefault(d, {}).setdefault(oid, []).extend(refs)
            row["generations"] = {d:dict(heads=sum(map(len, v.values())), versions=len(v),
                                          refs=sum(v.values(), []) if sum(map(len,v.values())) <= 8 else None)
                                  for d,v in sorted(subtrees.items())}
        result[path] = row
    return result


if __name__ == "__main__":
    print(json.dumps(count(sys.argv[1]), indent=2, sort_keys=True))
