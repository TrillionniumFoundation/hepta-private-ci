"""Check table-free Q30 generation, conformance, and full matched speaker replays."""

import argparse
import json
from pathlib import Path
import numpy as np
import renewal_fixed as f
import renewal_hia as h
from renewal_bounds import bounds
from renewal_reload import record, load_rows


def probe(d):
    assert d["integer"] == h.checksum()
    assert d["price"]["points"] == 1000001 and d["fp64"] < 2e-12
    b = bounds()
    assert b["step"] < 5.76e-7 and b["whole"] < 2.425e-6 and b["same"] < 8.77e-7
    assert 0 < d["price"]["peak"][0] < b["price"] and 0 < d["price"]["peak"][1] < b["hit"]
    assert (d["steps"], d["width"]) == (4096, 12)
    for r, n in zip(d["trials"], [0, 4, 32, 256], strict=True):
        bound = b["same" if n else "whole"]
        assert r["n"] == n and r["changes"] == 0 and 0 < r["signal"] <= 6 * bound
        assert r["state"][0] <= bound and r["state"][1] <= (0 if n else bound)


def check(records, rows):
    assert len(rows) == len(records) == 40 and len({v["id"] for v in rows}) == 40
    total = sum(r["test"] for r in rows)
    assert total == 77904 and all(sum(r["clips"]) == 0 for r in rows)
    print("samples", total, "peaks", max(v["peak1"] for v in rows), max(v["drive"] for v in rows))
    print("first ns", np.median([np.array(v["time"]) * 1e9 / (v["test"] * 192) for v in rows], 0))
    for v in rows:
        base = records[v["id"]]
        assert v["model"] == base["model"] and v["test"] == base["test"] and len(v["cases"]) == 4
        assert 0 < v["peak1"] < 6 * bounds()["whole"] and 0 < v["drive"] < 2e-6
        for j, n in enumerate((0, 4, 32, 256)):
            a = v["cases"][j]
            assert a["n"] == n and a["head"] == base["cases"][max(j - 1, 0)]["model"]
            assert 0 <= a["sample"] <= a["event"] <= 192 * a["sample"]
            assert 0 <= a["same"] <= a["peak"] and a["same"] < 4e-6
            if a["event"] == 0:
                assert a["count"][0] == a["count"][1] and a["same"] == a["peak"]
            for m in range(2):
                assert abs(a["correct"][0][m] - a["correct"][1][m]) <= a["flip"][m]
                assert 0 <= a["cleanflip"][m] <= a["flip"][m] <= a["near"][m]
                assert a["flip"][m] - a["cleanflip"][m] <= a["sample"]
                assert 0 <= a["clean"][m] <= a["logit"][m]
                assert 0 <= a["price"][m] < 2.1e-7
                assert len(bytes.fromhex(a["predictions"][m])) == 32
            assert (a["predictions"][0] == a["predictions"][1]) == (sum(a["flip"]) == 0)
            t = np.array(sum(a["time"], []))
            assert np.all(np.isfinite(t)) and np.all(t[:-1] > 0) and (t[-1] > 0) == bool(n)
    for j, (delta, samp, flip) in enumerate([(0, 0, 0), (2, 1, 1), (17, 8, 0), (146, 67, 0)]):
        a = [v["cases"][j] for v in rows]
        assert sum(x["event"] for x in a) == delta and sum(x["sample"] for x in a) == samp
        for k in ("flip", "cleanflip"):
            assert np.sum([x[k] for x in a], 0).tolist() == [flip, 0]
        print(
            a[0]["n"],
            "event",
            delta,
            "sample",
            samp,
            "flip",
            flip,
            "max",
            max(x["peak"] for x in a),
        )
        print(
            "ns",
            np.median(
                [np.array(sum(v["cases"][j]["time"], [])) * 1e9 / (v["test"] * 192) for v in rows],
                0,
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path)
    opt = p.parse_args()
    assert Path("renewal.hepta").read_text() == f.build()
    d = json.loads(Path("renewal_probe.json").read_text())
    probe(d)
    if opt.object:
        from renewal_probe import compare

        result = compare(h.setup(h.interface(opt.object, True)))
        probe(result)
        assert result["integer"] == d["integer"]
    records = {record(r): r for i in range(5) for r in load_rows(Path("."), i)}
    check(records, json.loads(Path("renewal_shd.json").read_text()))
