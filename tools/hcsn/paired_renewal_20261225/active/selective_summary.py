"""Rebuild per-direction evidence for the bounded, single-write test."""

import json
from pathlib import Path
import numpy as np


def build():
    r = json.loads(Path("selective.json").read_text())
    rows = r["rows"]
    assert [a["seed"] for a in rows] == list(range(20))
    cert = np.asarray([a["cosine"] for a in rows]) >= 0.75
    result = dict(guaranteed=cert.sum(0).tolist())
    for part in ["short", "long"]:
        group = [a[part] for a in rows]
        n = group[0]["n"]
        agg = {}
        for model in ["hcsn", "linear", "attention", "blind"]:
            v = np.array([g[model] for g in group])
            assert (v >= 0).all() and (v <= n).all()
            agg[model] = dict(
                accuracy=(v.mean(0) / n).tolist(),
                worst=(v.min(0) / n).tolist(),
                correct=v.sum(0).tolist(),
            )
            if model == "hcsn":
                mask = cert if part == "short" else cert[:, [-1]]
                assert (v[mask] == n).all()
        assert sum(s.get("decision_changes", 0) for s in group) == 0
        agg["packet"] = max(s.get("max_packet", 0.0) for s in group)
        result[part] = agg
    return result


if __name__ == "__main__":
    Path("selective_summary.json").write_text(
        json.dumps(build(), allow_nan=False, indent=2) + "\n"
    )
