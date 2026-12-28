"""Exploratory pre-query batch feedback using the 60 already computed root features."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from native import build
from replay import INITIAL, KAPPA, MAC, MANIFEST, QUERY, policy, read

BLOCK = 32
WIDTH = 60


def roots(root, pins, label):
    name = f"evidence_{label}.npz"
    path = root / name
    if sha256(path.read_bytes()).hexdigest() != pins[name]:
        raise ValueError("wrong root evidence")
    with np.load(path, allow_pickle=False) as f:
        x = f["all_open__root_features"]
    if x.shape != (1024, WIDTH) or not np.isfinite(x).all():
        raise ValueError("invalid panel")
    return x


def distance(sorted_reference, x):
    """Integer numerator of the largest marginal two-sample KS distance, ties included."""
    n = len(sorted_reference)
    m = len(x)
    if n % m:
        raise ValueError("expected integer sample ratio")
    best = 0
    for reference, values in zip(sorted_reference.T, x.T):
        values = np.sort(values)
        # Every absolute maximum is reached immediately before or after a
        # jump of the block CDF. Check both sides of every tied value.
        for side in ("left", "right"):
            a = np.searchsorted(reference, values, side=side)
            b = np.searchsorted(values, values, side=side)
            best = max(best, int(np.max(np.abs(a - (n//m)*b))))
    return best


def batch_scores(reference, features):
    return np.asarray([distance(reference, x) for x in np.split(features, len(features)//BLOCK)])


def deploy(call, reference, cutoff, features, scores):
    stats = batch_scores(reference, features)
    approved = np.repeat(stats <= cutoff, BLOCK)
    chosen = np.zeros(len(features), dtype=np.int64)
    if approved.any():
        chosen[approved] = policy(call, scores[approved], 0., False)
    return approved, chosen, stats


def outcome(gains, approved, chosen):
    net = gains[np.arange(len(chosen)), chosen] - KAPPA*QUERY*approved
    mac = MAC[chosen] + QUERY*approved
    if np.any(~approved & ((mac != INITIAL) | (net != 0))):
        raise AssertionError("rejected blocks must match unqueried emit")
    return dict(requests=len(chosen), queried=int(approved.sum()),
                mean_mac=float(mac.mean()), gain=float(net.mean()),
                action_sha256=sha256(chosen.astype("u1").tobytes()).hexdigest())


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
        reference = np.sort(roots(root, pins, name + "_select"), axis=0)
        calibration = batch_scores(reference, roots(root, pins, name + "_gate"))
        cutoff = int(calibration.max())
        row = dict(model=name, cutoff=cutoff)
        panels = []
        for split in ("test", "ood"):
            label = name + "_" + split
            features = roots(root, pins, label)
            scores, gains, _ = read(root, pins, label)
            panels.append((features, scores, gains))
        # Alternate IID and OOD in each mixed block as a composition stress.
        # This uses those same 2048 rows once more, not an independent sample.
        panels.append(tuple(np.stack(parts, 1).reshape(-1, parts[0].shape[1])
                            for parts in zip(*panels)))
        for split, (features, scores, gains) in zip(("test", "ood", "mixed"), panels):
            queried, chosen, stats = deploy(call, reference, cutoff, features, scores)
            row[split] = outcome(gains, queried, chosen)
            row[split]["scores"] = stats.tolist()
            if split == "mixed":
                row["mixed_iid"] = outcome(gains[::2], queried[::2], chosen[::2])
                row["mixed_ood"] = outcome(gains[1::2], queried[1::2], chosen[1::2])
        records.append(row)

    summary = {}
    for split in ("test", "ood", "mixed", "mixed_iid", "mixed_ood"):
        vals = [r[split] for r in records]
        summary[split] = dict(requests=sum(v["requests"] for v in vals),
                              queried=sum(v["queried"] for v in vals),
                              mean_mac=float(np.mean([v["mean_mac"] for v in vals])),
                              gain=float(np.mean([v["gain"] for v in vals])),
                              seed_gain={s: float(np.mean([r[split]["gain"] for r in records
                                         if r["model"].startswith(s+"_")])) for s in ("11", "23", "37")})
    return dict(manifest_sha256=MANIFEST, block=BLOCK, width=WIDTH, summary=summary, records=records)


if __name__ == "__main__":
    with build(sys.argv[1]) as (call, _, report):
        output = run(Path(sys.argv[2]), call)
        output["build"] = report
        print(json.dumps(output, indent=2, allow_nan=False))
