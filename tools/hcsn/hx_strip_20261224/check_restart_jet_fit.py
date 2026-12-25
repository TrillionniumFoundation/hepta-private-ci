"""Check calibration records. With a corpus, repeat every fit and held-out prediction."""

import argparse
from pathlib import Path
import json
import numpy as np
import restart_jet_fit as m


def compare(x, y):
    if isinstance(x, dict):
        assert set(x) == set(y)
        for k, v in x.items():
            if k not in ("prepare", "fit", "seconds", "query", "apply", "tune"):
                compare(v, y[k])
    elif isinstance(x, list):
        for a, b in zip(x, y, strict=True):
            compare(a, b)
    elif type(x) is float:
        assert abs(x - y) < 1.0e-8 * max(1.0, abs(x)), (x, y)
    else:
        assert x == y


def verify(data):
    ref = json.loads(Path("restart_compile.json").read_text())["cases"][-1]["tests"][0]
    assert data["model"] == m.jet.base.HASH
    for a, b in zip(data["conditions"], (True, False), strict=True):
        assert a["prepare"] > 0 and a["current"] is b
        base = a["rows"][0]
        assert base["base"]["pred"] == ref["pred"]
        for row, k, count in zip(
            a["rows"], ["fixed", "uniform", "train", "fresh"], [1, 7, 13, 13], strict=True
        ):
            assert row["method"] == k and row["current"] is b
            assert (
                row["seconds"] >= row["fit"] >= 0
                and min(row[q] for q in ("tune", "apply", "query")) > 0
            )
            assert len(row["curve"]) == len(m.online.GRID)
            assert row["choice"] == m.online.GRID[np.argmin(row["curve"])]
            assert len(row["trials"]) == count and row["trials"][0] == base["trials"][0]
            assert row["pick"] == np.argmin([t[2] for t in row["trials"]])
            name, step, loss = row["trials"][row["pick"]]
            theta = np.array(row["theta"])
            assert theta.shape == (65,) and abs(theta).max() == step <= 0.05
            assert row["true_loss"] == loss
            assert abs(loss - row["linear_loss"]) <= 2 * row["linear_max"] / np.log(2) + 1.0e-12
            assert 0 <= row["linear_rms"] <= row["linear_max"]
            if k == "uniform":
                assert np.all(theta == step * (1 if name == "larger" else -1))
            info = row["info"]
            if k in ("train", "fresh"):
                assert info["size"] == (892160 if k == "train" else 55296)
                assert len(info["grad"]) == 65 and info["residual"] < 1.0e-10
                assert -1.0e-10 <= info["low"] <= info["diagonal"] <= info["high"]
            else:
                assert not info
            for key in ["base", "online"]:
                score = row[key]
                assert (
                    len(bytes.fromhex(score["pred"])) == 32
                    and 0 <= score["right"] <= score["n"] == 110592
                )
                blocks = np.array(score["blocks"])
                assert (
                    blocks.shape == (108,)
                    and blocks.min() > 0
                    and abs(blocks.mean() - score["bits"]) < 1.0e-11
                )
                delta = blocks - base[key]["blocks"]
                if step == 0:
                    compare(base[key], score)
                print(
                    b,
                    k,
                    key,
                    score["bits"],
                    delta.mean(),
                    (delta < 0).sum(),
                    score["right"] - base[key]["right"],
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root")
    a = p.parse_args()
    data = json.loads(Path("restart_jet_fit.json").read_text())
    verify(data)
    if a.root:
        compare(data, m.run(a.root))
