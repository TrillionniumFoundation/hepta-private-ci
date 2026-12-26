"""Recompute validation choices, classification and offset diagnosis from seven paths."""

from pathlib import Path
from hashlib import sha256
import json, sys
import numpy as np
from av_group_results import ORDER, KEYS, DEN, unpack, contrast
from soft_record import decode
from relation_results import read, check


def run(folder):
    base = read("av_group_results.json")
    check(base["files"])
    spec = read("av_cohort_raw.json")["spec"]
    panels = unpack(spec)
    rng = np.random.default_rng(9713)
    ix = [rng.integers(0, n, (10000, n)) for n in [16, 11]]
    draws = {p: ix[i // 2] for i, p in enumerate(ORDER)}
    result = {}
    src = {"av_contrast_results.py": sha256(Path(__file__).read_bytes()).hexdigest()}
    for k in KEYS:
        file = f"av_path_{k}.json"
        src[file] = sha256((folder / file).read_bytes()).hexdigest()
        v = read(folder / file)
        check(v["source"])
        x = v["result"]
        assert x["encoding"] == k
        rows = x["rows"]
        assert [r["penalty"] for r in rows] == [0.001, 0.01, 0.1, 1.0]
        labels = ["1", "4", "16", "64", "inf", "0"]
        for r in rows:
            assert set(r["valid"]) == set(labels) and max(r["error"].values()) < 1e-7
            assert 0 < r["span"][0] <= r["span"][1] < 1
            ordered = [r["stats"][a] for a in sorted(labels, key=float)]
            assert ordered[-1]["group"] < 1e-16
            assert all(
                a["group"] + 1e-9 >= b["group"] and a["regular"] <= b["regular"] + 1e-9
                for a, b in zip(ordered, ordered[1:])
            )

        def best(keys):
            return max(
                ((a, j) for a in keys for j in range(4)),
                key=lambda p: rows[p[1]]["valid"][p[0]],
            )

        choice = {l: (l, best(["1"])[1]) for l in labels}
        choice.update(group=best(["0"]), best=best(labels))
        out = {}
        hit = {}
        for t, (level, j) in choice.items():
            z = x["selected"][t]
            assert (
                z["strength"] == level
                and z["penalty"] == rows[j]["penalty"]
                and z["validation"] == rows[j]["valid"][level]
            )
            hit[t] = {}
            for p, answer in zip(ORDER, z["answers"], strict=True):
                y, actors, idx, d = panels[p]
                pred = decode(answer)
                assert y.shape == pred.shape and pred.max() <= 5
                hit[t][p] = {
                    "hits": np.bincount(idx[pred == y], minlength=len(actors)).tolist()
                }
            if t in ["1", "group"]:
                old = base["models"][k + ("_plain" if t == "1" else "_group")]
                assert all(hit[t][p]["hits"] == old["full"][p]["hits"] for p in ORDER)
            diag = decode(z["diagnostic"])
            assert diag.shape == (396,) and diag.max() <= 5
            out[t] = dict(
                level=level,
                penalty=z["penalty"],
                valid=z["validation"],
                counts=[sum(hit[t][p]["hits"]) for p in ORDER],
                offset=z["mean_rms"],
                diagnostic=int((diag == panels["extra"][0]).sum()),
            )
        main = contrast(hit["4"], hit["1"], draws)
        info = {a: sum(r["cost"][a]["cpu"] for r in rows) for a in rows[0]["cost"]}
        result[k] = dict(
            selected=out,
            primary=main,
            clock=info,
            max_diff=max(max(r["error"].values()) for r in rows),
            r_min=min(r["span"][0] for r in rows),
            r_max=max(r["span"][1] for r in rows),
        )
    return dict(source=src, order=ORDER, den=DEN, models=result)


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
