"""Count exact-path intersections over distinct branch trees, including merges."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

PATHS = {
    "roles": "codex-rs/hepta-types/src/cell_role.rs",
    "split": "codex-rs/hepta-agentd/src/cell_split_owner.rs",
    "iteration": "codex-rs/hepta-learning-artifacts/src/learning_iteration.rs",
    "cli": "codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs",
    "temporal": "codex-rs/hepta-neuron/src/cell_kernel.rs",
    "memory": "codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs",
    "forecast": "codex-rs/hepta-agentd/src/intelligence_forecast_read.rs",
    "handoff": "codex-rs/hepta-agentd/src/learning_owner.rs",
    "joint": "hia/joint_module_roles.json",
    "plasticity": "hia/neuron_temporal_credit.hepta",
}


def census(path):
    raw = path.read_bytes()
    refs = [row.split(b"\t")[0] for row in raw.splitlines()]
    with subprocess.Popen(["git", "--no-lazy-fetch", "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        def read(oid, kind):
            proc.stdin.write(oid+b"\n")
            proc.stdin.flush()
            key, actual, size = proc.stdout.readline().split()
            data = proc.stdout.read(int(size))
            if (key, actual, proc.stdout.read(1)) != (oid, kind, b"\n"):
                raise ValueError(oid)
            return data

        @lru_cache(None)
        def entries(tree):
            body = read(tree, b"tree")
            result = {}
            n = 0
            while n < len(body):
                k = body.index(b"\0", n)
                mode, name = body[n:k].split(b" ", 1)
                result[name] = (mode, body[k+1:k+21].hex().encode())
                n = k+21
            return result

        def present(tree, path):
            mode = b"40000"
            for name in path.encode().split(b"/"):
                if mode != b"40000" or name not in entries(tree):
                    return False
                mode, tree = entries(tree)[name]
            return mode in (b"100644", b"100755")

        roots = {s: read(s, b"commit").splitlines()[0].split()[1] for s in set(refs)}
        by_root = {root: {name for name, p in PATHS.items() if present(root, p)}
                   for root in set(roots.values())}
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("reader")

    def summary(items):
        names = list(PATHS)
        masks = Counter(" ".join(k for k in names if k in keys) for keys in items)
        return dict(n=len(items), counts={k: sum(k in row for row in items) for k in names},
                    pairs={f"{x}+{y}": sum(x in v and y in v for v in items)
                           for x, y in combinations(names, 2)},
                    all_present=sum(len(v) == len(names) for v in items), combinations=dict(masks))

    return dict(snapshot=sha256(raw).hexdigest(), paths=PATHS,
                branches=summary([by_root[roots[s]] for s in refs]),
                unique_roots=summary(list(by_root.values())))


if __name__ == "__main__":
    print(json.dumps(census(Path(sys.argv[1])), sort_keys=True, indent=2))
