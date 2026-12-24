"""Matched uncertainty over 27 actors, not over correlated slots, directions, scripts, or seeds."""

import argparse
import json
from pathlib import Path
import numpy as np
from roll_switch import read, DIRECTIONS


def summary():
    k = read("roll_keys_5")
    g = np.array(k["group"])
    a = np.array(k["actor"])[g > 1]
    g = g[g > 1]
    earlier = [read(f"roll_switch_{i}") for i in range(6)]
    edited = [read(f"roll_fisher_{i}") for i in range(6)]
    selected = read("roll_distant")
    field = read("roll_field_delay")
    samples = read("roll_risk")

    def mat(source, key):
        return np.asarray([source[d][key] for d in DIRECTIONS]).mean(0) / 6

    def mean(tag, metric, route="set"):
        return np.mean([mat(doc[tag][route], metric) for doc in earlier if tag in doc], axis=0)

    def after(tag, method):
        return np.mean(
            [np.mean(doc[tag][method]["wins"], axis=0) / 6 for doc in edited if tag in doc], axis=0
        )

    scores = {}
    for tag in ("roll", "lif", "tanh", "attention", "write_roll", "write_tanh", "raw"):
        scores[tag] = mean(tag, "assignment")
        scores[tag + "_row"] = mean(tag, "assignment", "row")
        scores[tag + "_512"] = mean(tag, "strong_512")
        for method in ("write", "lbfgs"):
            scores[tag + "_" + method] = after(tag, method)
    for name, z in (("tower", selected), ("field", field)):
        for alpha in ("1", "64"):
            for outcome in (
                "assignment",
                "covered",
                "immediate",
                "strong_4096",
                "strong_4096_bits",
                "gate_4096",
                "tanh_4096",
            ):
                scores[f"{name}_{alpha}_{outcome}"] = mat(z[alpha], outcome) / (
                    8 if outcome.endswith("_bits") else 1
                )
    for alpha, u in samples.items():
        for name in ("bytes", "bits", "invalid"):
            scores[f"draws_{alpha}_{name}"] = mat(u, name) / (512 if name == "bits" else 64)
    comparisons = [
        ("roll", "roll_row"),
        ("roll", "lif"),
        ("roll", "tanh"),
        ("roll", "attention"),
        ("roll", "write_roll"),
        ("raw_write", "raw"),
        ("raw_write", "raw_lbfgs"),
        ("raw_write", "roll"),
        ("roll_write", "roll"),
        ("write_roll_write", "write_roll"),
        ("raw_write", "write_roll_write"),
        ("draws_64_bytes", "draws_1_bytes"),
        ("draws_64_bits", "draws_1_bits"),
    ]
    for prefix in ("tower", "field"):
        top = prefix + "_64_strong_4096"
        comparisons.extend(
            [
                (top, prefix + "_1_strong_4096"),
                (top, prefix + "_64_tanh_4096"),
                (top, prefix + "_64_gate_4096"),
                (prefix + "_1_strong_4096", prefix + "_1_immediate"),
            ]
        )
    comparisons.append(("field_64_strong_4096", "tower_64_strong_4096"))
    out = {}
    for name, keep in (
        ("all", g > 1),
        ("familiar", g == 2),
        ("new", g == 3),
        ("unique", (g == 3) & (a != 1013)),
    ):
        people = np.unique(a[keep])
        n = len(people)
        idx = np.random.default_rng(261224).integers(0, n, size=(20000, n))
        y = {
            k: 100 * np.array([v[keep & (a == u)].mean() for u in people])
            for k, v in scores.items()
        }
        estimates = {k: float(v.mean()) for k, v in y.items()}
        rows = {}
        for v, w in comparisons:
            e = y[v] - y[w]
            iv = np.quantile(e[idx].mean(1), [0.025, 0.975])
            rows[v + " vs " + w] = dict(
                mean=float(e.mean()),
                wins=int((e > 1e-10).sum()),
                ties=int((abs(e) <= 1e-10).sum()),
                lo=float(iv[0]),
                hi=float(iv[1]),
            )
        out[name] = dict(n=n, means=estimates, rows=rows)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", type=Path)
    args = ap.parse_args()
    data = summary()
    if args.save:
        args.save.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n")
    else:
        old = read("roll_actors")
        for part, r in data.items():
            assert r["n"] == old[part]["n"] == (26 if part == "unique" else 27)
            for key, u in r["means"].items():
                assert abs(u - old[part]["means"][key]) < 1e-9
            for key, row in r["rows"].items():
                assert all(abs(v - old[part]["rows"][key][j]) < 1e-9 for j, v in row.items())
    for name, r in data["all"]["rows"].items():
        print(name, *(round(v, 5) for v in r.values()))
