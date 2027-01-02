"""Post-hoc interaction and retention checks. Output contains only aggregates."""
import argparse, gzip, hashlib, json
from pathlib import Path
import numpy as np


def require(value, description):
    if not value:
        raise ValueError(description)


def scores(ql):
    arms = {k: np.asarray(v["rows"], dtype=float) for k, v in ql["arms"].items()}
    base = arms["base"]
    n = base[:, 0]
    require(ql["stage"] == "complete" and base.shape == (500, 6) and n.min() >= 2,
            "Qwen run incomplete")
    require(np.array_equal(arms["restore"], base), "restoration changed scoring")
    for _, a in arms.items():
        require(a.shape == base.shape and np.isfinite(a).all() and np.array_equal(a[:, 0], n),
                "invalid paired data")
    delta = arms["edit"] - base
    layer = arms["edit"] - arms["only15"] - arms["only19"] + base
    diff = delta[:, 1] / n
    first = delta[:, 2] / n
    labels = ["joint", "joint_first_contribution", "joint_remaining_contribution",
              "only15", "only19", "interaction", "first_token_interaction", "edit_minus_roll"]
    vals = np.column_stack([diff, first, diff - first,
                            (arms["only15"][:, 1]-base[:, 1])/n,
                            (arms["only19"][:, 1]-base[:, 1])/n,
                            layer[:, 1]/n, layer[:, 2], (arms["edit"][:, 1]-arms["roll"][:, 1])/n])
    require(np.allclose(vals[:, 3:6].sum(1), diff), "contrast decomposition")
    out = {"base_edit_restore_totals": {
        k: dict(nll=float(np.mean(a[:, 1]/n)), tokens=int(n.sum()),
                hits=int(a[:, 3].sum()), exact_forced=int(a[:, 5].sum()))
        for k, a in arms.items() if k in ("base", "edit", "restore")}}
    def describe(mean, boot):
        ci = np.percentile(boot, [2.5, 97.5], axis=0)
        return {k: [round(float(x), 8) for x in (mean[i], *ci[:, i])]
                for i, k in enumerate(labels)}
    # Fix subgroup counts and resample paired question rows, preserving all arms.
    rng = np.random.default_rng(20261213)
    reps, points = [], []
    for tag, ix in (("short", n <= 3), ("long", n >= 4)):
        m = vals[ix]
        require(len(m) == 250, "unexpected median split")
        boot = np.concatenate([m[rng.integers(len(m), size=(250, len(m)))].mean(axis=1)
                               for _ in range(80)])
        out[tag] = dict(n=len(m), improved_nll=int((m[:, 0] < 0).sum()),
                        statistics=describe(m.mean(0), boot))
        reps.append(boot)
        points.append(m.mean(0))
    out["all"] = describe((points[1]+points[0])/2, (reps[1]+reps[0])/2)
    out["long_minus_short"] = describe(points[1]-points[0], reps[1]-reps[0])
    return out


def fashion(f):
    runs = [r for r in f["runs"] if r["target"]]
    controls = [r for r in f["runs"] if not r["target"]]
    require(f["complete"] and len(runs) == 9 and len(controls) == 3, "missing runs")
    require(all(not r["located"] and not r["arms"] for r in controls), "false positive")
    groups = sorted(set(tuple(r["target"]) for r in runs))
    require(len(groups) == 3 and all(len(set(r["seed"] for r in runs
                                             if tuple(r["target"]) == g))==3 for g in groups),
            "unexpected seed/target balance")
    out = {}
    for arm in sorted(runs[0]["arms"]):
        stats = {}
        for bound in (1, 2, 3, 5):
            # Single control plus nine paid trials. First maximizer, including no edit.
            gains = {g: [] for g in groups}
            passed, selected = 0, 0
            for r in runs:
                counts = np.asarray([r["base"]] + r["arms"][arm], dtype=int)
                require(counts.shape == (10, 2, 10), "invalid trial count")
                val = counts[:, 0, :] - counts[0, 0, :]
                feasible = 100*val.min(1) >= -bound*598
                idx = int(np.argmax(np.where(feasible, val.sum(1), -10000)))
                selected += int(idx > 0)
                test = counts[idx, 1, :] - counts[0, 1, :]
                gains[tuple(r["target"])].append(float(test.sum())/100.)
                passed += int(test.sum() > 0 and 100*test.min() >= -bound*1000)
            means = {str(g): round(float(np.mean(v)), 6) for g, v in gains.items()}
            stats[str(bound)] = {"gain_pp": round(float(np.mean(list(gains.values()))), 6),
                                 "selected": selected, "test_gain_and_retention": passed}
            if bound == 2:
                stats[str(bound)]["gain_pp_per_pair"] = means
        out[arm] = stats
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("fashion", "qwen"):
        p.add_argument(key, type=Path, help="Completed JSON or result.json.gz")
    args = p.parse_args()
    result = {"input_json_sha256": {}, "qwen_statistics": "[estimate, marginal p2.5, p97.5], "
              "20000 stratified paired problem bootstrap draws, seed 20261213",
              "fashion_bounds": "Maximum class recall loss, percentage points. "
              "Selected using validation alone, all nine deficient models included."}
    for key, method in [("fashion", fashion), ("qwen", scores)]:
        data = getattr(args, key).read_bytes()
        if data.startswith(b"\x1f\x8b"):
            data = gzip.decompress(data)
        result["input_json_sha256"][key] = hashlib.sha256(data).hexdigest()
        result[key] = method(json.loads(data))
    print(json.dumps(result, indent=2, allow_nan=False))
