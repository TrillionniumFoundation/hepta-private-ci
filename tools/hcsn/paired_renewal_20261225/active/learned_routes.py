"""Rebuild routing and verify stored scores before comparing encoder decisions."""

from pathlib import Path
import base64
import zlib
import sys
import json

import numpy as np
from relation_data import Corpus, sha
from relation_tokens import prepare
from relation_results import check, remeasure

ARMS = ("phase", "plain", "sigmoid", "lif", "gru", "attention", "conv")
SEEDS = (3911, 3923, 3947)


def read_logits(row, count):
    raw = zlib.decompress(base64.b64decode(row["raw"], validate=True))
    scores = np.frombuffer(raw, dtype="<f4").reshape(count, 34)
    assert np.isfinite(scores).all()
    front = np.take_along_axis(
        scores, np.column_stack([row["first"], row["second"]]), axis=1
    )
    assert np.array_equal(front, np.sort(scores, axis=1)[:, ::-1][:, :2])
    assert all(a != b for a, b in zip(row["first"], row["second"], strict=True))
    return scores


def collect(folder, c, mode, allow_partial=False):
    item, inv, seen = prepare(c, mode)
    result = {}
    sample = {}
    origin = {}
    path = Path("relation_physical.json")
    physical = json.loads(path.read_text())["rows"]
    for seed in SEEDS:
        dest = folder / f"learn_{mode}_{seed}.json"
        if not dest.exists() and allow_partial:
            continue
        data = json.loads(dest.read_text())
        if allow_partial and len(data["records"]) < 7:
            continue
        check(data["source"])
        assert data["mode"] == mode and seed == data["seed"] and data["steps"] == 192
        assert len(data["records"]) == 7 and {
            r["model"] for r in data["records"]
        } == set(ARMS)
        assert len({r["stream"] for r in data["records"]}) == 1
        origin[dest.name] = sha(dest)
        for row in data["records"]:
            assert row["seed"] == seed and [v[0] for v in row["history"]] == [
                1,
                64,
                192,
            ]
            model = row["model"]
            scores = read_logits(row, len(item["queries"]))
            guess = np.asarray(row["first"])[inv]
            triggers = c.route(guess)
            stats = c.measure(triggers, seen)
            remeasure(stats, physical, c.records)
            raw = scores[inv].reshape(len(c.records), 16, -1)
            subject_score = raw[np.arange(len(c.records)), :, c.relation].copy()
            raw[np.arange(len(c.records)), :, c.relation] = -np.inf
            margins = subject_score - raw.max(-1)
            assert not (margins == 0).any()
            assert np.array_equal(triggers, c.template | ((margins > 0) & c.entity))
            if model in ("phase", "plain"):
                assert row["physical"]["n"] == len(item["queries"])
            label = f"{seed}_{model}"
            sample[label] = margins
            result[label] = dict(
                time=row["train"],
                inference=row["test"],
                parameters=row["parameters"],
                physical=row.get("physical"),
                **stats,
            )
    return dict(files=origin, arms=result), sample, seen


def run(small, data, folder, partial=False):
    c = Corpus(small, data)
    result = {}
    for mode in ["full", "half"]:
        info, _, _ = collect(folder, c, mode, partial)
        result[mode] = info
        for name, r in info["arms"].items():
            t = r["test"]
            print(
                mode,
                name,
                t["para"],
                t["other"],
                t["near"],
                t["both"],
                r["parameters"],
                t["new_para"],
                file=sys.stderr,
            )
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            run(*map(Path, sys.argv[1:4]), partial=len(sys.argv) > 4),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
