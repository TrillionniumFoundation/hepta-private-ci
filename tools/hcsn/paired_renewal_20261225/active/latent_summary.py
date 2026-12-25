"""Direction-level descriptive uncertainty and matched timing for the terminal model."""

from pathlib import Path
from statistics import mean, median
import json
import numpy as np
from summarize import intervals


def series(rows):
    return np.array(
        [[f["test"][0], f["test"][1] / 2048, f["wall"], f["process"]] for f in rows]
    )


def analyze(n):
    raw = json.loads(Path("latent_" + str(n) + ".json").read_text())
    assert [s["seed"] for s in raw] == list(range(10))

    def avg(items):
        return mean(items)

    methods = {
        f: [next(v for v in row["records"] if v["method"] == f) for row in raw]
        for f in ["moment", "full", "suffix", "bp"]
    }
    out = {}
    for name, rows in methods.items():
        seq = series(rows)
        for r in rows:
            h = np.array(r["hist"])
            assert (
                len(h) <= 25
                and (np.diff(h[:, 0]) < 1.0e-6).all()
                and (np.diff(h[:, 3]) >= 0).all()
            )
            assert h[-1, 3] <= r["wall"]
            if name != "bp":
                assert r["calls"] == 0
        a = out[name] = dict(
            nll=avg(seq[:, 0]),
            accuracy=avg(seq[:, 1]),
            wall=median(seq[:, 2]),
            process=median(seq[:, 3]),
            cosine=avg(r["cosine"] for r in rows),
        )
        for t in [0.35, 0.30]:
            times = [next((h[3] for h in r["hist"] if h[1] < t), None) for r in rows]
            good = [v for v in times if v is not None]
            a[str(t)] = [len(good), median(good) if good else None]
        for part, num in [("test", 2048)] + ([("long", 1024)] if n == 1024 else []):
            a[part] = {
                k: avg(r[part + "_readout"][k] for r in rows) / num
                for k in ["marginal", "physical", "linear"]
            }
            if part == "long":
                a["long_nll"] = mean(r[part][0] for r in rows)
        print(
            n,
            name,
            *[round(a[k], 5) for k in ["nll", "accuracy", "wall", "cosine"]],
            *[round(a["test"][j], 4) for j in ["physical", "linear"]],
            a["0.35"],
            a["0.3"],
            {k: round(v, 5) for k, v in a.get("long", {}).items()},
        )
    out["oracle"] = {
        k: mean(row["test_true"][k] for row in raw) / 2048
        for k in ["marginal", "physical", "linear"]
    }
    if n == 1024:
        out["oracle_long"] = {
            k: mean(row["long_true"][k] for row in raw) / 1024
            for k in ["marginal", "physical", "linear"]
        }
    out["oracle"]["nll"] = mean(r["oracle"][0] for r in raw)
    a, b = series(methods["suffix"]), series(methods["bp"])
    out["paired"] = {
        name: intervals(a[:, j], b[:, j])
        for j, name in enumerate(["nll", "accuracy", "wall", "process"])
    }
    for target in [0.35, 0.30]:
        elapsed = []
        for left, right in zip(methods["suffix"], methods["bp"], strict=True):
            l, r = (
                next((h[3] for h in v["hist"] if h[1] < target), None)
                for v in [left, right]
            )
            if l and r:
                elapsed.append(r / l)
        out["paired"][str(target)] = dict(
            n=len(elapsed), median_ratio=median(elapsed) if elapsed else None
        )
    print(out["oracle"], out["paired"]["0.3"])
    return out


if __name__ == "__main__":
    Path("latent_summary.json").write_text(
        json.dumps({n: analyze(n) for n in [64, 256, 1024]}, allow_nan=False, indent=2)
        + "\n"
    )
