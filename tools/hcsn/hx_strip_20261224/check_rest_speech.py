"""Check matched forecasts, score gaps, native parity and reversal counts on SHD."""

import json
from pathlib import Path

import numpy as np

from rest_hia import proof, LEVELS, OBJECT
from roll_audio import SEEDS, REGIMES


def audit():
    limits = proof()["bounds"]
    all_rows = {m: [] for m in REGIMES}
    times = []
    for i, seed in enumerate(SEEDS):
        new = json.loads(Path(f"roll_rest_{i}.json").read_text())
        old = json.loads(Path(f"roll_audio_official_{i}.json").read_text())
        assert set(new["runs"]) == set(REGIMES)
        assert new["seed"] == old["seed"] == seed and new["object"] == OBJECT
        for k, row in new["runs"].items():
            ref = old["runs"][k + "_compensated"]
            assert ref["pred"] == row["before"] and ref["right"] == row["right"]
            assert len(bytes.fromhex(row["checksum"])) == 32 and row["words"] == 2264 * 8 * 24 * 2
            t = np.array(row["seconds"])
            assert t.shape == (7, 2) and np.isfinite(t).all() and t.min() > 0
            times.extend(t)
            assert len(row["rows"]) == len(LEVELS)
            data = []
            for r, b, limit in zip(row["rows"], LEVELS, limits):
                assert r["bits"] == b and 0 < min(r["error"]) <= max(r["error"]) <= limit
                assert 0 < min(r["peak"]) <= max(r["peak"]) <= 0.5 and 0 < r["logits"] < np.inf
                assert r["right"] == sum(r["speaker"]) == ref["right"] + r["gain"] - r["loss"]
                assert 0 <= r["gain"] and 0 <= r["loss"] and r["gain"] + r["loss"] <= r["flips"]
                assert 0 <= r["flips"] <= 2264 - r["safe"] <= 2264
                assert len(bytes.fromhex(r["pred"])) == 32
                assert (r["flips"] == 0) == (r["pred"] == ref["pred"])
                if not r["flips"]:
                    assert r["speaker"] == ref["speaker"]
                assert all(0 <= a <= c for a, c in zip(r["speaker"], old["counts"]))
                data.append(
                    [
                        b,
                        r["right"],
                        r["flips"],
                        r["gain"],
                        r["loss"],
                        r["safe"],
                        max(r["error"]),
                        r["logits"],
                        max(r["peak"]),
                    ]
                )
            all_rows[k].append(data)
    for k, r in all_rows.items():
        print(k, "flips across five seeds", np.array(r)[:, :, 2].sum(0))
    full = np.concatenate(list(all_rows.values()))
    assert full.shape == (15, 5, 9)
    print("bits right flips gain loss safe max(stage,logit,boundary)")
    for j, b in enumerate(LEVELS):
        data = full[:, j]
        print(b, *data[:, 1:6].sum(0).astype(int), *data[:, 6:].max(0))
    assert not full[:, -1, 2].any()
    print("105 batched calls per target, median C and HIA times", np.median(times, 0))


if __name__ == "__main__":
    audit()
