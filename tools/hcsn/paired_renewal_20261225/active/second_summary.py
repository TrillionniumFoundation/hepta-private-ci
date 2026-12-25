"""Aggregate paired threshold times while exposing non-hits and initialization hits."""

from pathlib import Path
import json
import numpy as np
from statistics import mean, median
from summarize import intervals


def aggregate(rows, n):
    records = [r for r in rows if r["n"] == n]
    assert [r["seed"] for r in records] == list(range(18000, 18024))
    groups = ["suffix", "probit", "newton", "lbfgs", "bp"]
    data = {k: [] for k in groups}
    for r in records:
        assert sorted(a["method"] for a in r["records"]) == sorted(groups)
        h0 = r["records"][0]["hist"][0]
        for a in r["records"]:
            log = np.array(a["hist"])
            assert 1 <= len(log) <= 25 and np.isfinite(log).all()
            assert np.allclose(h0[:3], log[0, :3], rtol=1e-12, atol=1e-10)
            assert (np.diff(log[:, 0]) <= 1.0e-6).all() and (
                np.diff(log[:, 3]) >= 0.0
            ).all()
            assert a["wall"] >= log[-1, -1] and a["process"] > 0.0
            data[a["method"]].append(a)
    out = {}
    for k, A in data.items():
        rec = out[k] = dict(
            nll=mean(a["test"][0] for a in A),
            accuracy=mean(a["test"][1] for a in A) / 2048,
            cosine=mean(a["cosine"] for a in A),
            wall=median(a["wall"] for a in A),
            process=median(a["process"] for a in A),
            steps=median(len(a["hist"]) - 1 for a in A),
        )
        rec["accuracy_minus_bp"] = intervals(
            np.array([a["test"][1] for a in A]) / 2048,
            np.array([a["test"][1] for a in data["bp"]]) / 2048,
        )

        def first(threshold, r):
            return next((v[3] for v in r["hist"] if v[1] < threshold), None)

        for threshold in [0.35, 0.3, 0.24 if n == 256 else 0.18]:
            times = [first(threshold, a) for a in A]
            warm = [a["hist"][0][1] < threshold for a in A]
            reached = [v for v in times if v is not None]
            r = rec[str(threshold)] = dict(
                reached=len(reached),
                initial=sum(warm),
                median=median(reached) if reached else None,
            )
            for b in ["bp", "suffix", "lbfgs"]:
                ratios = [
                    (first(threshold, ctrl) / t, initial)
                    for t, ctrl, initial in zip(times, data[b], warm, strict=True)
                    if t and first(threshold, ctrl)
                ]
                strict = [v for v, hit in ratios if not hit]
                r[b + "_over_this"] = [
                    len(ratios),
                    median(v for v, h in ratios) if ratios else None,
                    len(strict),
                    median(strict) if strict else None,
                ]
        e = rec[str(0.24 if n == 256 else 0.18)]
        print(
            n,
            k,
            round(rec["accuracy"] * 100, 3),
            round(rec["nll"], 5),
            rec["steps"],
            e["initial"],
            e["reached"],
            round(e["median"] * 1000, 2) if e["median"] else None,
            e["bp_over_this"],
        )
    return out


if __name__ == "__main__":
    raw = sum([json.loads(Path(f"new_{i}.json").read_text()) for i in range(6)], [])
    Path("second_summary.json").write_text(
        json.dumps(
            {n: aggregate(raw, n) for n in [256, 1024]}, indent=2, allow_nan=False
        )
        + "\n"
    )
