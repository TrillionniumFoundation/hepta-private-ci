"""Speaker-level paired analysis on the full RAVDESS evaluation split."""

import argparse
import re
import numpy as np
import torch
import roll_switch as sw
import roll_fast_bits as fast
import roll_rav as rv


def validate():
    doc = sw.read("roll_rav")
    meta = doc["source"]
    assert [m["actor"] for m in meta] == list(range(1, 25))
    for m in meta:
        assert re.fullmatch("md5:[a-f0-9]{32}", m["release"])
        assert re.fullmatch("[a-f0-9]{64}", m["digest"])
        assert m["size"] > 0 and 8 <= m["frames"][0] <= m["frames"][1] <= 400
    assert len(set(m["digest"] for m in meta)) == 24
    assert len(set(m["release"] for m in meta)) == 24
    source = sw.read("roll_rav_models")
    for i in range(5):
        keys = sw.read(f"roll_keys_{i}")
        for k, v in source[str(i)].items():
            assert v["scores"] == keys["models"][k]["sha"] and v["seed"] == keys["seed"]
    assert set(doc["keys"]) == {"raw", "bipolar"}
    assert set(doc["towers"]) == {"roll", "tanh", "attention", "lif"}
    for d in doc["keys"].values():
        assert sorted(d) == sorted((*fast.ARMS, "tuned", "paired"))
        for a, b in zip(d["adam"], d["adam_compact"]):
            for k in ("wins", "fair", "nll", "ties"):
                assert np.allclose(a[k], b[k], atol=1e-10, rtol=1e-10)
    table = {}
    for family, methods in [*doc["keys"].items(), ("tower", doc["towers"])]:
        for k, seeds in methods.items():
            assert len(seeds) == (1 if k == "paired" else 5)
            for s in seeds:
                assert re.fullmatch("[a-f0-9]{64}", s["digest"])
                for name in ("wins", "fair", "ties", "nll"):
                    a = np.asarray(s[name])
                    assert a.shape == (24, 2) and np.isfinite(a).all() and a.min() >= -1e-10
                    if name != "nll":
                        assert a.max() <= 48 + 1e-10
                assert np.all(
                    np.abs(np.subtract(s["fair"], s["wins"])) <= np.array(s["ties"]) + 1e-10
                )
            table[family + "." + k] = {
                k: np.mean([s[k] for s in seeds], 0) for k in ("fair", "nll", "ties", "wins")
            }
    return table


def summary(table):
    idx = np.random.default_rng(261224).integers(24, size=(20000, 24))
    for k, v in table.items():
        a = v["fair"] * 100 / 48
        print(
            k,
            *np.round(
                [
                    a.mean(),
                    *a.mean(0),
                    v["nll"].mean(),
                    v["wins"].mean() * 100 / 48,
                    v["ties"].mean() * 100 / 48,
                ],
                5,
            ),
        )

    def contrast(a, b):
        d = (table[a]["fair"] - table[b]["fair"]).mean(1) * 100 / 48
        lo, hi = np.quantile(d[idx].mean(1), [0.025, 0.975])
        print(
            a, b, *np.round([d.mean(), lo, hi], 5), int((d > 1e-10).sum()), int((d < -1e-10).sum())
        )

    for k in ("raw", "bipolar"):
        for c in ("adam_compact", "tuned", "paired", "full"):
            contrast(k + ".joint_8", k + "." + c)
    for k in ("joint_8", "paired", "adam_compact"):
        contrast("bipolar." + k, "raw." + k)
    for k in ("tanh", "lif", "attention"):
        contrast("tower.roll", "tower." + k)


def ties():
    p = np.tile(np.eye(6, dtype=bool), (192, 1, 1))
    s = rv.score(np.zeros_like(p, dtype=float), p)
    assert np.allclose(s["fair"], 8) and np.allclose(s["nll"], np.log(6))
    assert np.allclose(s["ties"], 48)
    s = rv.score(p.astype(float) * 50, p)
    assert np.allclose(s["fair"], 48) and np.allclose(s["nll"], 0) and np.allclose(s["ties"], 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    ties()
    summary(validate())
    if args.replay:
        assert rv.test() == sw.read("roll_rav")
