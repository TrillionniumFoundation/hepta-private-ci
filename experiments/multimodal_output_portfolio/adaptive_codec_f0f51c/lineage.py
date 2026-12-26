"""Find real pathname and content variation under the seven frozen component roots."""

import argparse
import json
import os
import subprocess
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from inventory import FOCUS, checked_batch
from material import KEYS

CODES = (".rs", ".py", ".hia", ".cu", ".c", ".cpp", ".h", ".ts", ".js")
PATTERNS = (
    "hcsn",
    "qvi",
    "ndu",
    "joint_entropic",
    "encoder",
    "decoder",
    "multimodal",
    "feedback_generation",
    "learning_iteration",
    "portfolio",
    "merton",
    "hia-asm",
    "agentd",
)


def run(work):
    tips = [line.split("\t") for line in (work / "tips.tsv").read_text().splitlines()]
    if len(tips) != 5902 or len({t[0] for t in tips}) != 5902:
        raise ValueError("unexpected names")
    main = next(t for t in tips if t[0] == "refs/heads/main")
    seen = {}
    for part in sorted((work / "read-batches").glob("part-*.json")):
        for oid, n, h, flags in json.loads(part.read_bytes()):
            if oid in seen:
                raise ValueError("duplicate receipt")
            seen[oid] = (n, flags)
    bit = {t: 1 << KEYS.index(t.encode()) for t in PATTERNS}
    report = {}
    private = {}
    with subprocess.Popen(
        [
            "git",
            "--no-lazy-fetch",
            "--git-dir",
            str(work / "inventory.git"),
            "cat-file",
            "--batch",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:

        @lru_cache(None)
        def children(oid):
            raw = checked_batch(proc, oid.encode(), b"tree")
            i = 0
            entries = []
            while i < len(raw):
                end = raw.index(0, i)
                mode, path = raw[i:end].split(b" ", 1)
                oid = raw[end + 1 : end + 21].hex()
                i = end + 21
                entries.append((mode, path.decode("utf8", "surrogateescape"), oid))
            if i != len(raw):
                raise ValueError("truncated tree")
            return entries

        for pos, name in enumerate(FOCUS, 7):
            roots = {t[pos] for t in tips} - {"-"}
            paths = defaultdict(set)
            current = {}
            visited = set()

            def walk(
                prefix, oid, is_main, visited=visited, paths=paths, current=current
            ):
                unique = (prefix, oid)
                if unique in visited:
                    return
                visited.add(unique)
                for mode, rel, child in children(oid):
                    path = prefix + rel
                    if mode == b"40000":
                        walk(path + "/", child, is_main)
                    elif mode in (b"100644", b"100755", b"120000"):
                        paths[path].add(child)
                        if is_main:
                            current[path] = child
                    elif mode != b"160000":
                        raise ValueError(mode)

            walk("", main[pos], True)
            for root in sorted(roots):
                walk("", root, False)
            ids = set().union(*paths.values())
            source = set().union(*(v for p, v in paths.items() if p.endswith(CODES)))
            rust = set().union(*(v for p, v in paths.items() if p.endswith(".rs")))
            hia = set().union(*(v for p, v in paths.items() if p.endswith(".hia")))
            mainids = set(current.values())
            missing = ids - seen.keys()

            def counts(values):
                return {
                    k: sum(
                        bool(seen[t][1] & m)
                        for t in values
                        if t in seen and seen[t][1] >= 0
                    )
                    for k, m in bit.items()
                }

            distribution = Counter(len(p) for p in paths.values())
            stats = {
                "trees": len(roots),
                "main_paths": len(current),
                "path_union": len(paths),
                "path_content_pairs": sum(map(len, paths.values())),
                "path_variants": dict(sorted(distribution.items())),
                "unique_objects": len(ids),
                "unique_objects_absent_from_component_main": len(ids - mainids),
                "main_paths_changed_elsewhere": sum(len(paths[p]) > 1 for p in current),
                "unique_source": len(source),
                "unique_rust": len(rust),
                "unique_hia": len(hia),
                "source_word_counts": counts(source),
                "rust_word_counts": counts(rust),
                "hia_word_counts": counts(hia),
                "missing_receipts": len(missing),
            }
            report[name] = stats
            private[name] = {p: sorted(v) for p, v in paths.items()}
            print(
                name,
                stats["trees"],
                len(paths),
                len(ids),
                len(source),
                len(missing),
                flush=True,
            )
        proc.stdin.close()
    if proc.returncode:
        raise ValueError("git exit")
    return report, private


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("work", type=Path)
    a.add_argument("result", type=Path)
    a.add_argument("index", type=Path)
    opts = a.parse_args()
    os.umask(0o077)
    report, private = run(opts.work)
    with opts.index.open("x") as f:
        print(json.dumps(private), file=f)
    if any(s["missing_receipts"] for s in report.values()):
        raise ValueError("missing receipts, wait for full scan")
    with opts.result.open("x") as f:
        print(json.dumps(report, indent=2), file=f)
