"""Participant-balanced and pooled outcomes. Trace each error to a single true/predicted pair."""

import json
from collections import Counter
from pathlib import Path
import numpy as np

from check_roll_spatial import read, correct, KEY


def review():
    persons = {}
    confusion = {}
    times = {}
    selected = {}
    residual = 0.0
    for fold in range(11):
        if fold == 10:
            meta = read("roll_subjects")
        else:
            baseline = read(f"roll_cross_{fold}")
            meta = baseline["meta"]
        y = np.array(list(meta["truth"]))
        person = np.array(meta["person"])
        record = read(f"roll_heads_{fold}")
        assert record["fold"] == fold and record["source"] == KEY
        arms = record["rows"]
        assert set(arms) == {
            "roll",
            "noqueue",
            "linearized",
            "call",
            "put",
            "ssm",
            "tanh",
            "raw",
            "lif",
        }
        for name, value in arms.items():
            heads = value["linear"]
            assert list(heads) == ["ridge", "lda", "balanced", "groups"]
            assert value["choose"] == max(heads, key=lambda k: heads[k]["selected"])
            residual = max(residual, value["identity"])
            assert 0 <= value["identity"] < 1e-7
            if name != "raw":
                old = (
                    read(f"roll_spatial_{name}_1_log")
                    if fold == 10
                    else baseline["rows"]["write_" + name]
                )
                assert heads["ridge"]["guesses"] == old["guesses"]
            for key, r in heads.items():
                assert r["selected"] == max(r["choices"])
                assert len(r["choices"]) == (24 if key == "groups" else 6)
            options = dict(**heads, selected=heads[value["choose"]])
            if name in ("raw", "roll", "tanh", "ssm"):
                kr = value["kernel"]
                assert kr["validation"] == max(kr["choices"]) and len(kr["choices"]) == 9
                assert kr["storage"] == (1024 + 2) * (48 if name == "raw" else 128) + (1024 + 1) * 6
                options["kernel"] = kr
            if fold < 10:
                selected.setdefault(name, Counter())[value["choose"]] += 1
                times.setdefault(name, []).append(
                    [value["feature_time"], value["time"], value.get("kernel", {}).get("time", 0)]
                )
            for key, row in options.items():
                code = name + "_" + key
                hit = correct(row, y)
                pred = np.array(list(row["guesses"])).astype(int)
                matrix = np.bincount(6 * y.astype(int) + pred, minlength=36).reshape(6, 6)
                assert matrix.trace() == hit.sum()
                confusion.setdefault(code, []).append(matrix)
                persons.setdefault(code, []).append(
                    [hit[person == who].mean() for who in np.unique(person)]
                )
    print("peak 21-coordinate identity error", residual)
    print(
        "activation/readout, 30-person, 10299-window, 9-person, 2947-window, 3<->4, activity-family errors"
    )
    summary = {}
    for tag, p in persons.items():
        m = np.sum(confusion[tag][:10], axis=0)
        orig = confusion[tag][10]
        assert m.sum() == 10299 and orig.sum() == 2947
        mix = m[:3, 3:].sum() + m[3:, :3].sum()
        print(
            tag,
            *np.round(
                100
                * np.array(
                    [
                        np.mean(p[:10]),
                        m.trace() / m.sum(),
                        np.mean(p[-1]),
                        orig.trace() / orig.sum(),
                    ]
                ),
                4,
            ),
            int(m[3, 4] + m[4, 3]),
            mix,
        )
        summary[tag] = dict(rotated=m.tolist(), original=orig.tolist())
    for a in selected:
        print(a, dict(selected[a]), np.round(np.median(times[a], 0), 4))
    return summary


if __name__ == "__main__":
    totals = review()
    if Path("roll_confusion.json").exists():
        assert totals == json.loads(Path("roll_confusion.json").read_text())
