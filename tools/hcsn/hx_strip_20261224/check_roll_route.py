"""Audit continuous conditional routing, including all shifted-class counts."""

from pathlib import Path
import json

import numpy as np
from check_roll_spatial import read, correct


def audit():
    tables = {}
    people = {}
    for k in range(11):
        ref = read("roll_subjects") if k == 10 else read(f"roll_cross_{k}")["meta"]
        group = np.array(ref["person"])
        y = np.array(list(ref["truth"]))
        run = read(f"roll_route_{k}")
        assert run["fold"] == k and set(run["runs"]) == {"raw", "tanh", "noqueue", "ssm", "roll"}
        assert run["runs"]["raw"]["group"] == run["runs"]["raw"]["static_raw"]
        for arm, options in run["runs"].items():
            assert set(options) == (
                {"group", "binary", "static_raw"} | ({"dual"} if arm == "roll" else set())
            )
            for opt, rec in options.items():
                assert 0 <= rec["log_mass"] < 1e-5
                scores = rec["choices"]
                assert len(scores) == 6 and max(scores) == rec["validation"]
                assert rec["penalty"] == (1e-5, 0.0001, 0.001, 0.01, 0.1, 1.0)[np.argmax(scores)]
                hit = correct(rec, y)
                pred = np.array(list(rec["guesses"]), dtype=int)
                cm = np.bincount(6 * y.astype(int) + pred, minlength=36).reshape(6, 6)
                key = arm + "_" + opt
                tables.setdefault(key, []).append(cm)
                people.setdefault(key, []).append(
                    [hit[group == i].mean() for i in np.unique(group)]
                )
    print(
        "key person/case rotation and official, off-block, motion confusions, sit vs stand, other static"
    )
    for k, seq in tables.items():
        m = np.sum(seq[:-1], axis=0)
        orig = seq[-1]
        mixed = m[3:, :3].sum() + m[:3, 3:].sum()
        movement = m[:3, :3].sum() - np.trace(m[:3, :3])
        poses = m[3, 4] + m[4, 3]
        other = m[3:, 5].sum() + m[5, 3:].sum() - 2 * m[5, 5]
        assert mixed + movement + poses + other + m.trace() == 10299
        assert orig.sum() == 2947
        a = people[k]
        print(
            k,
            *np.round(
                100
                * np.array(
                    [
                        np.mean(a[:-1]),
                        m.trace() / m.sum(),
                        np.mean(a[-1]),
                        orig.trace() / orig.sum(),
                    ]
                ),
                4,
            ),
            mixed,
            movement,
            poses,
            other,
        )
    return {
        k: dict(rotated=np.sum(seq[:-1], axis=0).tolist(), original=seq[-1].tolist())
        for k, seq in tables.items()
    }


if __name__ == "__main__":
    metrics = audit()
    if Path("roll_route_confusion.json").is_file():
        assert metrics == json.loads(Path("roll_route_confusion.json").read_text())
