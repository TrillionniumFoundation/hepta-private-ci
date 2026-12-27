"""Single-request support test, no deployment batch statistics or paid critic inputs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from drift import outcome, roots, WIDTH
from native import build
from replay import MANIFEST, policy, read


class RankIndex:
    """Exact membership in a union of axis-aligned boxes in marginal rank space."""

    def __init__(self, features):
        self.sorted = np.sort(features, axis=0)
        self.ref = self.ranks(features)

    def ranks(self, features):
        if features.shape[1] != WIDTH or not np.isfinite(features).all():
            raise ValueError("finite V2 root features required")
        return np.stack([np.searchsorted(s, x, "left") for s, x in
                         zip(self.sorted.T, features.T)], 1).astype(np.int16)

    def distances(self, features):
        return np.array([np.max(np.abs(self.ref - x), axis=1).min()
                         for x in self.ranks(features)])

    def compile(self, radius):
        """Each table entry is a bitset of reference IDs for one rank and coordinate."""
        n = len(self.ref)
        if type(radius) is not int or not 0 <= radius <= n:
            raise ValueError("invalid rank radius")
        tables = []
        for column in self.ref.T:
            bins = [0] * (n + 1)
            for index, rank in enumerate(column):
                bins[int(rank)] |= 1 << index
            prefix = [0]
            for members in bins:
                prefix.append(prefix[-1] | members)
            tables.append([prefix[min(n + 1, t + radius + 1)] ^ prefix[max(0, t - radius)]
                           for t in range(n + 1)])
        self.tables = tables

    def query(self, features):
        all_rows = (1 << len(self.ref)) - 1
        decisions = []
        for row in self.ranks(features):
            hits = all_rows
            for table, x in zip(self.tables, row):
                hits &= table[int(x)]
                if not hits:
                    break
            decisions.append(bool(hits))
        return np.array(decisions)


def run(root, call):
    manifest = (root / "artifact-manifest.json").read_bytes()
    if sha256(manifest).hexdigest() != MANIFEST:
        raise ValueError("wrong manifest")
    pins = {row["path"]: row["sha256"] for row in json.loads(manifest)["files"]}
    names = sorted(k[9:-9] for k in pins if k.startswith("evidence_") and k.endswith("_gate.npz"))
    if len(names) != 12:
        raise ValueError("unexpected model count")
    records = []
    for name in names:
        ref = RankIndex(roots(root, pins, name + "_select"))
        cal = ref.distances(roots(root, pins, name + "_gate"))
        rank = (32*(len(cal) + 1) + 32)//33
        cutoff = int(np.sort(cal)[rank-1])
        ref.compile(cutoff)
        record = dict(model=name, rank=rank, cutoff=cutoff)
        for split in ("test", "ood"):
            label = name + "_" + split
            x = roots(root, pins, label)
            approved = ref.query(x)
            np.testing.assert_array_equal(approved, ref.distances(x) <= cutoff)
            scores, gains, _ = read(root, pins, label)
            chosen = np.zeros(len(x), dtype=np.int64)
            if approved.any():
                chosen[approved] = policy(call, scores[approved], 0., False)
            record[split] = outcome(gains, approved, chosen)
        records.append(record)
    summary = {}
    for split in ("test", "ood"):
        vals = [r[split] for r in records]
        summary[split] = dict(requests=sum(v["requests"] for v in vals),
                              queried=sum(v["queried"] for v in vals),
                              mean_mac=float(np.mean([v["mean_mac"] for v in vals])),
                              gain=float(np.mean([v["gain"] for v in vals])),
                              seed_gain={s: float(np.mean([r[split]["gain"] for r in records
                                         if r["model"].startswith(s+"_")])) for s in ("11", "23", "37")})
    return dict(manifest_sha256=MANIFEST, summary=summary, records=records)


if __name__ == "__main__":
    with build(sys.argv[1]) as (call, _, report):
        output = run(Path(sys.argv[2]), call)
        output["build"] = report
        print(json.dumps(output, indent=2, allow_nan=False))
