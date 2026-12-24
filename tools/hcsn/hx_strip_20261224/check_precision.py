"""Recheck the weak-signal diagnosis and repeat synthetic contract/gradient probes."""

from pathlib import Path
import json
import math

import torch
from centered_precision import check, extra
from delta_flow import CenteredFlow
from delta_contract import run as contracts
from roundoff import trial
from test_precision import validation


def load(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text())


def main():
    torch.set_num_threads(1)
    validation()
    p, r, c, z = [load(k) for k in ("precision", "roundoff", "centered", "delta_contract")]
    assert p["source"] == r["source"] == c["source"] == load("flow_write")["digits"]["source"]
    assert len(p["results"]) == 72 and len(c["results"]) == 40
    assert p["baseline"] == 419 and p["samples"] == 450
    assert r["results"] == [
        u for u in c["results"] if u["mode"] in ("wire", "double", "low", "decode", "population")
    ]
    A = {(v["dtype"], v["gain"], v["steps"]): v for v in p["results"]}
    for k in ("torch.float64", "torch.float32"):
        for g in (0.0001, 0.0005, 0.001, 0.0025, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8):
            for i in range(3):
                u = A[k, g, i]
                assert 0 <= u["flips"] <= 450 and abs(u["correct"] - 419) <= u["flips"]
                assert 0 <= u["score"] <= u["max"] and math.isfinite(u["drive"])
    B = {(v["mode"], v["gain"]): v for v in c["results"]}
    op = CenteredFlow()
    fresh = trial(extra(op))
    for row in fresh["results"]:
        k, g = row["mode"], row["gain"]
        v = B[k, g]
        assert v["flips"] == row["flips"] and 0 <= v["flips"] <= 450
        for field in ("score", "extra", "wire"):
            assert math.isclose(row[field], v[field], abs_tol=2e-7, rel_tol=3e-4), (row, v)
        if k == "low":
            assert v["flips"] == A["torch.float32", g, 0]["flips"]
            print(
                g,
                [
                    (m, B[m, g]["flips"], B[m, g]["score"])
                    for m in ("low", "centered", "correction2")
                ],
            )
    for tag, n in (("wire", 0), ("decode", 0), ("population", 23), ("low", 23), ("centered", 0)):
        assert B[tag, 0.0001]["flips"] == n
    assert len(check(op)) == len(c["checks"]) == 7
    for row in c["checks"]:
        assert 0 <= row["delta"] < 1e-5 and 0 <= row["gradient"] < 1e-5
    current = contracts()
    for d in (z, current):
        assert len(d["unit"]) == 20 and len(d["network"]) == 6
        for a in d["unit"]:
            assert max(a["score"], *a["vjp"]) < 3e-5
        for a in d["network"]:
            assert len(a["centered"]["vjp"]) == 4 + 2 * a["depth"]
            assert max(a["centered"]["score"], *a["centered"]["vjp"]) < 0.00025
        print(max(max(dv["centered"]["vjp"]) for dv in d["network"]))


if __name__ == "__main__":
    main()
