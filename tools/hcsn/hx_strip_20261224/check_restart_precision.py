"""Relative-distance coding checks, domain rejections and noisy layer writing."""

import json
import argparse
from pathlib import Path
import torch
import numpy as np
import restart_precision as c
import restart_wire as w


def tests():
    low, mid, hi = c.interval()
    d = torch.linspace(-6, 6, 8193, dtype=torch.double)
    y = w.boundary(d)
    for code in c.CODES:
        packet = c.encode(y, code)
        result = c.decode(packet, code)
        assert float(abs(w.drive(result) - d).max()) < c.bound(code) + 5e-8
        assert float((result[1:] - result[:-1]).min()) >= 0
        assert c.decode(c.encode(torch.tensor(mid, dtype=torch.double), code), code) == mid
        for v in [low, hi, float("nan"), 0.0, 1.0]:
            try:
                c.encode(torch.tensor(v, dtype=torch.double), code)
            except ValueError:
                continue
            raise AssertionError("bad source accepted")
    for k, t in c.FLOATS.items():
        for bad in (0.0, float("nan"), float("inf"), 2 * c.GAIN):
            try:
                c.decode(torch.tensor([bad], dtype=t), k)
            except ValueError:
                continue
            raise AssertionError("bad floating point")
    for s in (-2049, 2048):
        try:
            c.decode(torch.tensor(s, dtype=torch.int16), "log12")
        except ValueError:
            continue
        raise AssertionError("12-bit range")
    for n, typ in ((8, torch.int8), (12, torch.int16), (16, torch.int16)):
        x = torch.arange(-(1 << (n - 1)), 1 << (n - 1), dtype=torch.int32).to(typ)
        y = c.decode(x, "log" + str(n))
        assert ((y > low) & (y < hi)).all()


def scan():
    d = json.loads(Path("restart_precision.json").read_text())
    assert [r["limit"] for r in d["rows"]] == [1, 3, 6, 8, 10, 12, 18]
    for r in d["rows"]:
        assert r["count"] == 32768
        for k, m in r["codes"].items():
            assert 0 <= m["illegal"] <= m["outside"] <= r["count"]
            assert m["inside"] <= m["prefix"] <= r["count"] - m["illegal"]
            assert c.bound(k) == m["analytic"]
            if r["limit"] <= 6:
                assert m["outside"] == 0 and m["prefix"] == r["count"]
                assert m["max_all"] < c.bound(k) + 5e-8
        v = r["codes"]["fp16"]
        print(r["limit"], v["illegal"], v["outside"], v["max_all"])
    assert d["rows"][-1]["codes"]["fp32"]["illegal"] > 0
    new = c.writes()
    for k, ref in d["writes"].items():
        assert np.allclose(new[k]["errors"], ref["errors"], atol=1e-9)
        assert all(q <= v + 1e-12 for q, v in zip(ref["errors"], ref["bound"]))
    return d


if __name__ == "__main__":
    torch.set_num_threads(1)
    a = argparse.ArgumentParser()
    a.add_argument("--full", action="store_true")
    tests()
    ref = scan()
    if a.parse_args().full:
        d = c.run(4096)
        for r, old in zip(d["rows"], ref["rows"]):
            for k, m in r["codes"].items():
                assert m["illegal"] == old["codes"][k]["illegal"]
