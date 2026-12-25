"""Verify fixed-history causal scores. Supply the pinned object to recheck every kernel case."""

import argparse
import json
from pathlib import Path
import numpy as np
import cdf_validation as m


def check(obj=None):
    d = json.loads(Path("cdf_validation.json").read_text())
    assert d["object"] == m.OBJECT
    assert d["integer"] == dict(
        rows=24868,
        rejected=568,
        result="21cfeb2f7c6ba55cb646d837a692c3ffcf56524216f42fb6d45dd40d7839d16e",
    )
    assert d["cells"] == 121440
    assert (m.CAP + 8 * 8192) * m.SCALE + (m.CAP + 8 * 8192) // 2 < 1 << 63
    if obj:
        lib = m.interface(obj)
        assert d["integer"] == m.stress(lib)
        assert m.small(lib) == d["cells"]
    docs = {key: json.loads(Path(f"online_{key}.json").read_text()) for key in m.lm.HOME}
    assert [(r["key"], r["t"]) for r in d["runs"]] == [(k, t) for k in docs for t in (64, 1024)]
    for r in d["runs"]:
        ref = docs[r["key"]]
        case = next(a for a in ref["cases"] if a["t"] == r["t"])
        v = r["v"]
        assert v == ref["v"] and r["n"] == r["t"] * case["n"]
        assert r["offset"] == case["validation"]["offset"] == 6
        assert r["calls"] == v * r["nonempty"] and 0 < r["nonempty"] <= min(
            8 * r["n"], r["matched"]
        )
        assert r["workspace"] == 1024 * 10 + 97 * 2 * 9 + 16
        assert len(bytes.fromhex(r["cdf"])) == 32
        assert 0 < r["zero"] < r["elements"] == v * r["n"]
        assert 0 < r["raw"] <= 10 / m.SCALE and 0 < r["safe"] <= (10 + v) / m.SCALE
        assert set(r["results"]) == {"online", "z", "hedge"}
        assert r["results"]["online"]["error"] == r["safe"]
        for name, z in r["results"].items():
            previous = case["results"][name]
            assert z["changes"] == z["unguaranteed"] == z["ties"] == 0
            assert z["old"] == previous["bpc"] and z["ref"] == previous["right"] == z["right"]
            assert z["digest"] == previous["digest"] and abs(z["bpc"] - z["old"]) < 2e-7
            assert 0 < z["error"] < 2.1e-4
        times = np.array(r["timing"])
        assert times.shape == (5, 2) and times.min() > 0
        print(r["key"], r["t"], r["raw"], r["zero"], np.median(times, axis=0))
    assert [sum(r[k] for r in d["runs"]) for k in ("n", "calls", "elements", "zero")] == [
        372032,
        49097393,
        28980544,
        2353803,
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--object", type=Path)
    check(parser.parse_args().object)
