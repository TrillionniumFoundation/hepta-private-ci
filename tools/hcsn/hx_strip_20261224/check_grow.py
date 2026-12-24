"""Recompute the fixed-trial figures, gain identities and first-passage times."""

import random
from statistics import mean, median, stdev
import json

from check_chart import digest, load
from grow_package import GROW_MODES, WIDTH, COUNT, build_grow
from check_gains import check


def verify(result, labels, sha, rawhash, size, program):
    raw = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
    assert digest(program.encode()) == sha and digest(raw) == rawhash and len(raw) == size
    for k in ("n", "v", "test", "torch", "device", "cuda", "dataset", "checks"):
        assert result[k] == load("smooth_t4")[k]
    expected = []
    for s in (11, 37, 83, 127, 211):
        order = labels.copy()
        random.Random(s).shuffle(order)
        expected.extend((s, k) for k in order)
    rows = result["results"]
    assert [(r["seed"], r["mode"]) for r in rows] == expected
    lookup = {(r["seed"], r["mode"]): r for r in rows}
    for r in rows:
        assert r["device"] == "cuda" and r["parameters"] == 4843
        assert 0 <= r["correct"] <= 10000 and len(bytes.fromhex(r["pred"])) == 32
        _, a = r["mode"].split("_")
        expected_epochs = ([0] if a != "bp" else []) + (
            list(range(1, 13)) if a in ("bp", "tune") else []
        )
        h = r["history"]
        assert [e for e, n, t in h] == expected_epochs
        assert all(0 <= n <= 5000 and t > 0 for e, n, t in h)
        assert all(u[2] < v[2] for u, v in zip(h, h[1:]))
        assert {
            str(k): next(e for e, n, t in h if n >= 50 * k)
            for k in (90, 95, 97)
            if max(n for e, n, t in h) >= 50 * k
        } == {k: z[0] for k, z in r["marks"].items()}
        for e, correct in r["marks"].values():
            if e == expected_epochs[-1]:
                assert correct == r["correct"]
        p = r["program"]
        if a == "bp":
            assert p is None
            continue
        assert max(p["fit_error"], p["defect"]) < 1e-8 and p["write_error"] < 2e-4
        if a == "subset":
            assert not p["path"]
            continue
        assert len(p["path"]) == len(set(i for i, v in p["path"])) == WIDTH
        assert all(0 <= i < COUNT and v >= 0 for i, v in p["path"])
        assert abs(sum(v for i, v in p["path"]) + p["objective"] - p["base"]) < 1e-8
        if a == "tune":
            x = lookup[r["seed"], "boundary_select"]
            assert p == x["program"] and h[0][:2] == x["history"][0][:2]
    for name in labels:
        c = [r for r in rows if r["mode"] == name]
        acc = [r["correct"] / 100 for r in c]
        print(
            name,
            "test,sd,val,fit,query,peak",
            mean(acc),
            stdev(acc),
            mean(r["history"][-1][1] / 50 for r in c),
            median(r["history"][-1][2] for r in c),
            median(r["query"] for r in c) * 1e3,
            max(r["peak"] for r in c) / 2**20,
        )
        for k in [90, 95, 97]:
            passed = [r for r in c if str(k) in r["marks"]]
            if passed:
                t = [next(t for e, n, t in r["history"] if n >= 50 * k) for r in passed]
                print(k, len(t), median(t), mean(r["marks"][str(k)][1] / 100 for r in passed))
        if c[0]["program"]:
            print("objective", mean(r["program"]["objective"] for r in c))
    print("worst write", max(r["program"]["write_error"] for r in rows if r["program"]))


if __name__ == "__main__":
    check()
    verify(
        load("grow_t4"),
        GROW_MODES,
        "7bdda3aa1de27d0d2692ed161e17300c6d169159a4eedbd3a7452e19f24ca5cf",
        "3bc1b990e1bcfabbaad9ffc646c2c3c838caaa55aa5dadc4d73c18b688315b18",
        33605,
        build_grow(),
    )
