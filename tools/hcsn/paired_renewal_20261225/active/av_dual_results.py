"""Same-gap timing and held-out scoring audit for the fixed-kernel dual."""

from pathlib import Path
from hashlib import sha256
from statistics import median
import sys, json
import numpy as np
from relation_results import read, check
from soft_record import decode
from av_group_results import ORDER

METHODS = "cholesky spectral reverse explicit shifted".split()


def audit(folder, key):
    blob = read(folder / f"av_dual_{key}.json")
    check(blob["source"])
    assert len(blob["fixture"]) == 3 * 5
    data = blob["result"]
    assert data["encoding"] == key
    raw = read(f"av_cohort_{key}.json")
    standard = raw["results"][key + "_plain"]
    labels = np.concatenate([decode(raw["spec"]["parts"][p]["labels"]) for p in ORDER])
    old = np.concatenate([decode(standard["full"][p]) for p in ORDER])
    turns = data["train"]
    assert len(turns) == 5 and all(
        m["order"] == METHODS[i:] + METHODS[:i] for i, m in enumerate(turns)
    )

    def times(field, method):
        vals = []
        for item in turns:
            tm = item["elapsed"]
            core = tm[method][field]
            inc = tm["gram"][field] + tm["features"][field]
            assert 0 < core < 1e4 and 0 < inc < 1e4
            vals.append([core, core + inc])
        return np.array(vals)

    results = {}
    assert set(data["methods"]) == set(METHODS)
    for name in METHODS:
        a = data["methods"][name]
        assert len(a["gaps"]) == len(a["steps"]) == len(a["hits"]) == 4
        assert (
            all(0 <= v <= 512 for v in a["steps"])
            and min(a["gaps"]) >= 0
            and a["passed"] == (max(a["gaps"]) <= 1e-9)
        )
        assert a["selected"] == [0.001, 0.01, 0.1, 1.0][a["hits"].index(max(a["hits"]))]
        pred = decode(a["prediction"])
        assert (
            pred.shape == (910,)
            and pred.max() <= 5
            and int((pred != old).sum()) == a["switches"]
        )
        if name == "cholesky":
            assert a["weight"] == standard["fit"]["weights"] and a["switches"] == 0
        answers = [int(q.sum()) for q in np.split(pred == labels, [288, 384, 780])]
        info = dict(
            passed=a["passed"],
            steps=a["steps"],
            worst=max(a["gaps"]),
            penalty=a["selected"],
            valid=max(a["hits"]),
            changes=a["switches"],
            test=answers,
        )
        for field in ("cpu", "wall"):
            t = times(field, name)
            info[field] = dict(
                head=median(t[:, 0]),
                full=median(t[:, 1]),
                relative_to_reverse=np.median(
                    times(field, "reverse") / t, axis=0
                ).tolist()
                if a["passed"] and data["methods"]["reverse"]["passed"]
                else None,
            )
        results[name] = info
    return results


def run(folder):
    names = ["raw", "speed", "warm"]
    sources = {
        p.name: sha256(p.read_bytes()).hexdigest()
        for p in [
            Path(__file__),
            Path("av_group_results.py"),
            *[folder / f"av_dual_{k}.json" for k in names],
        ]
    }
    return dict(source=sources, models={k: audit(folder, k) for k in names})


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
