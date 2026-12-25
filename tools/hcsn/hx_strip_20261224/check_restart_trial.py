"""Check all paired full-batch fits. No raw speech files are read."""

import json
import re
from pathlib import Path
import numpy as np

KEYS = ("linear", "literal", "inverse", "forward", "bp", "momentum")


def validate(doc):
    i = doc["index"]
    old = json.loads(
        Path("nominal_audio_" + ("official_0" if i == -1 else f"fold_{i}") + ".json").read_text()
    )
    assert all(doc[k] == old[k] for k in ("train", "test", "counts"))
    for label, n in (("shared", 1), ("local", 8)):
        a = doc[label]
        assert a["rank"] == [71] * n and 1 <= a["condition"] < 1e10
        assert a["setup"] > 0 and a["wall"] > 0
        assert abs(a["base"] - 3.8 * 8 * doc["train"]) < 1e-6
        assert set(a["rows"]) == set(KEYS)
        for j, k in enumerate(KEYS):
            r = a["rows"][k]
            assert len(r["pre"]) == len(r["times"]) == (0 if j < 3 else 12)
            assert 0 < r["error"] < a["base"] and 0 <= r["projected"] <= r["error"]
            assert all(x > 0 for x in (r["cpu"], r["wall"], r["query"], r["loss"], r["norm"]))
            assert 0 < r["train"] <= doc["train"] and r["right"] == sum(r["speaker"])
            assert all(0 <= m <= l for m, l in zip(r["speaker"], doc["counts"], strict=True))
            assert all(re.fullmatch("[0-9a-f]{64}", r[t]) for t in ("pred", "weights"))
            if j >= 3:
                assert abs(r["pre"][0] - a["base"]) < 1e-6
                assert min(np.diff([0, *r["times"], r["cpu"]])) > 0
                assert np.isfinite(r["pre"]).all()
            if k in ("forward", "linear"):
                assert r["projected"] / a["base"] < 4e-12
        assert a["rows"]["forward"]["error"] < 1.218**2 * min(
            v["error"] for k, v in a["rows"].items() if k != "linear"
        )


def report(docs):
    for label in ("shared", "local"):
        for k in KEYS:
            total = docs[0][label]["rows"][k]["right"] / docs[0]["test"]
            scores = []
            times = []
            errors = []
            query = []
            project = []
            for d in docs:
                a = d[label]
                r = a["rows"][k]
                errors.append(r["error"] / a["base"])
                project.append((r["projected"] / a["base"]) ** 0.5)
                if d["index"] >= 0:
                    scores.extend(s / n for s, n in zip(r["speaker"], d["counts"]) if n)
                    times.append(a["setup"] + r["cpu"])
                    query.append(r["query"])
            assert len(scores) == 10 and len(times) == 5
            print(
                label,
                k,
                100 * total,
                100 * np.mean(scores),
                np.mean(errors),
                np.median(times),
                np.median(query),
                max(project),
            )


if __name__ == "__main__":
    docs = []
    for i in range(-1, 5):
        v = json.loads(Path(f"restart_trial_{i}.json").read_text())
        assert v["index"] == i
        validate(v)
        docs.append(v)
    report(docs)
