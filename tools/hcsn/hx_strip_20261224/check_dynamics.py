"""Recompute reachability and decoding bounds. Check saved paths and reverse products."""

import json
from pathlib import Path

import numpy as np
from scipy.linalg import hadamard

import decode_bounds
import decode_source
from inverse import Inverse
import invert_proof


def read(stem):
    return json.loads(Path(stem + ".json").read_text())


def verify():
    bound = invert_proof.verify()
    fixed = read("invert_bounds")
    if bound["table"] == fixed["table"]:
        assert bound == fixed
    else:
        print("Different local floating point grid. Checking its recomputed slope floor.")
    for value in [bound, fixed]:
        assert len(value["rows"]) == 8
        assert min(r["slope_floor_1e6"] for r in value["rows"]) >= 113000
    answer, ok = Inverse().decode(np.zeros((1, 8)))
    assert not ok.any() and np.isnan(answer).all()
    inv = read("inverse")
    assert inv["table"] == fixed["table"]
    assert [r["limit"] for r in inv["rows"]] == [1, 2, 4, 6]
    for r in inv["rows"]:
        assert r["fp64"]["valid"] == r["fp64"]["total"] == 1024
        assert r["fp64"]["roundtrip"] < 3e-16
    models = read("restored")
    assert [m["seed"] for m in models] == [11, 37, 83, 127, 211]
    records = {v["seed"]: v["pred"] for v in read("fast_cpu")["results"] if v["mode"] == "fast"}
    assert len(records) == 5
    for model in models:
        assert records[model["seed"]] == model["teacher"]
        cases = {(t["mode"], t["kind"]): t for t in model["tests"]}
        assert len(cases) == len(model["tests"]) == 8
        for case in cases.values():
            assert len(case["layers"]) == 2
            assert all(v["paths"] == 1536 for v in case["layers"])
            assert (not case["changed"]) == (case["pred"] == model["teacher"])
            assert abs(case["correct"] - model["correct"]) <= case["changed"]
        case = cases["real", "probes"]
        assert case["pred"] == model["teacher"] and not case["score_delta"]
        for v in case["layers"]:
            assert not v["invalid"] and not v["deficient"] and v["weight_max"] < 1.35e-12
    adj = read("long_grad")
    assert {159, 160, 161}.issubset({v["n"] for v in adj["near"]})
    assert max(x["error"] for x in adj["near"]) < 1e-12
    assert {v["n"] for v in adj["near"]} == {8, 159, 160, 161, 162, 192, 320, 512}
    assert max(x["versus_full"] for x in adj["near"]) < 1e-12
    long = adj["long"]
    assert long["length"] == 4096 and len(long["tests"]) == 5
    for item in long["tests"]:
        err = abs(item["computed"] - item["observed"]) / abs(item["observed"])
        assert err < 1e-10 and abs(item["relative"] - err) < 1e-15
    assert decode_source.program() == Path("walsh.hepta").read_text()
    assert decode_bounds.run() == read("decode_bounds")
    s = read("remote_memory")
    assert s["rows"]["last"]["stable_rank"] < 1.00001 and s["rows"]["last"]["above"]["0.01"] == 1
    amp = read("carriers")
    np.testing.assert_allclose(amp["singular"][:8], 4 * np.sort(amp["norms"])[::-1], rtol=1e-10)
    masks = hadamard(16)[:, 1:9]
    assert np.array_equal(masks.T @ masks, 16 * np.eye(8))
    words = 2 * ((np.arange(256)[:, None] >> np.arange(7, -1, -1)) & 1) - 1
    idx = (words[:, None] * masks > 0) @ (1 << np.arange(7, -1, -1))
    for panel, rows in read("decode")["panels"].items():
        y = np.array(read(panel)["outputs"])[idx]
        assert y.shape == (256, 16) and read(panel)["mass_error"] < 1e-10
        y = y - y.mean(1, keepdims=True)
        for v in rows:
            if v["mode"] != "reject_common":
                continue
            n = 2 ** (v["bits"] - 1) - 1
            a = np.clip(np.rint(y * n / read("decode")["cap"]), -n, n)
            z = np.sign(-a @ masks)
            assert int((z == words).all(1).sum()) == v["exact"]
            assert v["bits"] < 3 or v["exact"] == 256
    print("Eight-step inverse, five teachers, 4096-step adjoint and Walsh bounds checked.")


if __name__ == "__main__":
    verify()
