"""Reconstruct matched Flickr8k endpoints and direct-head comparisons after sealing."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


SEEDS = (1543, 1559, 1571)
ARMS = ("full", "noprice", "lif", "attention")
ROLES = ("it", "ti", "ia", "ai", "at", "ta")
BUDGETS = (60, 240, 960, 3840, 6120)
POINTS = ("direct", *(f"s{v}" for v in BUDGETS), "u16", "u64", "u256")


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for block in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def confirm(left, right, name):
    a, b = np.asarray(left), np.asarray(right)
    if a.shape != b.shape or not np.allclose(a, b, rtol=1.e-7, atol=1.e-9):
        raise ValueError(f"inconsistent sealed values for {name}")
    return float(np.max(np.abs(a - b)))


def contrast(diff, draw):
    # Keep seeds fixed, retain all caption/direction correlations within photo.
    photo = diff.mean(axis=0)
    ci = np.percentile(photo[draw].mean(axis=1), (2.5, 97.5), axis=0)
    return dict(mean=photo.mean(axis=0).tolist(), photo_ci=ci.T.tolist(),
                per_seed=diff.mean(axis=1).tolist())


def verify(root):
    sealed = json.loads((root / "VERIFIED.json").read_bytes())
    trained = json.loads((root / "TRAIN.json").read_bytes())
    keys = {f"{s}-{a}" for s in SEEDS for a in ARMS}
    if set(trained) != keys or sealed["binding"] != json.loads((root / "BINDING.json").read_bytes()):
        raise ValueError("training cohort or algorithm fingerprint differs")
    requested = {"direct", *(f"s{v}" for v in BUDGETS)}
    photo, clocks, seen = {}, {}, set()
    total_active = 0.
    rounding = 0.
    for seed in SEEDS:
        if trained[f"{seed}-full"]["initial_trainable_sha256"] != trained[f"{seed}-noprice"]["initial_trainable_sha256"]:
            raise ValueError(f"initial trainables differ at seed {seed}")
        for arm in ARMS:
            key = f"{seed}-{arm}"
            fit = trained[key]
            if (fit["seed"], fit["arm"]) != (seed, arm):
                raise ValueError(f"incorrect training identity for {key}")
            if not (requested <= fit["points"].keys() <= set(POINTS)):
                raise ValueError(f"incorrect registered points for {key}")
            if fit["active_s"] < BUDGETS[-1] or not np.isfinite(fit["active_s"]):
                raise ValueError(f"unfinished optimizer clock for {key}")
            total_active += fit["active_s"]
            for point, ck in fit["points"].items():
                who = (seed, arm, point)
                label = f"{key}/{point}"
                row = sealed["metrics"][label]
                seen.add(label)
                for field in ("step", "active_s", "sha256"):
                    if row[field] != ck[field]:
                        raise ValueError(f"changed {field} for {label}")
                if point == "direct" and (ck["step"] != 0 or ck["active_s"] != 0):
                    raise ValueError(f"nonzero direct-head optimizer cost for {key}")
                if point.startswith("s") and not int(point[1:]) <= ck["active_s"] <= fit["active_s"]:
                    raise ValueError(f"unreached clock for {label}")
                if point.startswith("u") and ck["step"] != int(point[1:]):
                    raise ValueError(f"wrong update at {label}")
                scores = root / key / f"held-{point}.npz"
                if checksum(scores) != row["array_sha256"] or checksum(root / key / f"{point}.pt") != ck["sha256"]:
                    raise ValueError(f"changed physical score or weight file for {label}")
                with np.load(scores, allow_pickle=False) as data:
                    if set(data.files) != set(ROLES):
                        raise ValueError(f"missing direction in {label}")
                    arr = np.asarray([data[k] for k in ROLES], dtype=np.float64)
                if arr.shape != (6, 1000, 4) or not np.isfinite(arr).all():
                    raise ValueError(f"invalid per-photo table for {label}")
                rounding = max(rounding, confirm(arr.mean(1), [row["directions"][r] for r in ROLES], label))
                photo[who] = arr.mean(axis=0)
                rounding = max(rounding, confirm(photo[who].mean(axis=0), row["metrics"], label))
                clocks[who] = fit["cca_seconds"] + ck["active_s"]
    if seen != set(sealed["metrics"]):
        raise ValueError("additional metric rows outside the trained set")
    confirm(total_active, sealed["active_optimizer_seconds"], "total active optimizer clock")
    draw = np.random.default_rng(2443187).integers(1000, size=(2500, 1000), dtype=np.int16)
    by, arms, head = {}, {}, {}
    for point in POINTS:
        complete = {}
        for arm in ARMS:
            if any((s, arm, point) not in photo for s in SEEDS):
                continue
            rows = np.stack([photo[s, arm, point] for s in SEEDS])
            complete[arm] = rows
            by[f"{arm}/{point}"] = dict(
                mean=rows.mean(axis=(0, 1)).tolist(),
                per_seed=rows.mean(axis=1).tolist(),
                mean_cca_plus_optimizer_s=float(np.mean([clocks[s, arm, point] for s in SEEDS])))
            if point != "direct":
                direct = np.stack([photo[s, arm, "direct"] for s in SEEDS])
                head[f"{arm}/{point}-direct"] = contrast(rows - direct, draw)
        for other in ARMS[1:]:
            if "full" not in complete or other not in complete:
                continue
            name = f"full-{other}/{point}"
            arms[name] = contrast(complete["full"] - complete[other], draw)
            for field in ("mean", "photo_ci"):
                rounding = max(rounding, confirm(arms[name][field], sealed["paired"][name][field], name))
    if set(arms) != set(sealed["paired"]):
        raise ValueError("additional registered contrasts")
    return dict(metrics=["R@1", "R@10", "MRR", "NLL"], seeds=SEEDS,
                verified_held_tables=len(seen), optimizer_s=total_active,
                maximum_aggregate_absolute_discrepancy=rounding,
                per_arm=by, full_minus_control=arms, bp_minus_own_direct_head=head,
                uncertainty="Paired bootstrap of 1000 held photos with three fixed seeds; all six directions averaged within photo.",
                timing="CCA plus synchronized optimizer time; excludes preprocessing, I/O and evaluation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.output_directory), allow_nan=False))
