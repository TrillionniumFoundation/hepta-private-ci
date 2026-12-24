"""Check the score edits, coverage of stored predictions and optional native dispatch."""

from base64 import b64decode
from copy import deepcopy
from hashlib import sha256
import argparse
import json
from pathlib import Path
from statistics import median
import numpy as np
import torch
from score_adapter import encode, patch, weights
from adapter_replay import change
from hia_score import OBJECT, build, limits
from route_bench import stress
from score_route import ScoreRouter

HASHES = {
    "score_dot.c": "21760677c2217118d3f02060a7a2577b34a6a60b3ec056e0221170cd8410a745",
    "hia_score.json": "b500395d6a7cd3efd5d2f0fa40679584d27dcbfdb214be7c13301b57ba6ddb3c",
    "hia_score.py": "4559a7f50e5e6cd521a088e6efe74a94e6290e963f2b9c03b877037a16fe3e44",
    "score_adapter.json": "d164ba57177188e72cfda07564a92b77fe970fcfce81ed6e3359a94fabcc66a2",
    "score_adapter.py": "90e1f33c6c9c110b29abdf492fe17f33e8fdb3ecf1c776fbc0fa112eaa7fda17",
    "adapter_replay.json": "338200ff28f6a61d9e3bfd8cad2bf9314e33ceb92768a201d2c03bfb0873816b",
    "adapter_replay.py": "c0241f04db6e743a886504e5c17142a3e93f5ee0636c2f86a833c91a869d3440",
    "route_bench.json": "35b26b8d01e31b080031bc30c4d6cfcab307c20f80f8811f16252e5a608194b4",
    "route_bench.py": "7003ecf327cc05cc76990b4856319f61107ceb71092968c4f8be3c60a85450bb",
    "score_route.py": "2b86471257a276fc7e27db9b3275833ad6c812a12fcde30ed85b1b82ee06d206",
}


def data(name):
    return json.loads(Path(name + ".json").read_bytes())


def check_patch():
    recipe = patch()
    source = b64decode(recipe["source"])
    new = change(source, recipe)
    assert (source, new) == tuple(map(encode, weights()))
    assert source == change(new, recipe, True)
    assert len(recipe["edits"]) == 420
    for name, value in (
        ("index", 1),
        ("expected_hex", "00000000"),
        ("replacement_hex", "0000807f"),
    ):
        bad = deepcopy(recipe)
        bad["edits"][0][name] = value
        try:
            change(source, bad)
        except ValueError:
            pass
        else:
            raise AssertionError("unstable patch accepted")
    adapter = data("score_adapter")
    assert adapter["ref"] == adapter["new"]["pred"] and len(adapter["parts"]) == 36
    assert sum(t["count"] for t in adapter["parts"]) == adapter["n"] == 2264
    files = data("adapter_replay")["files"]
    assert (
        files["base"] == files["restore"] and files["base"]["sha256"] == recipe["expected_sha256"]
    )
    assert files["edit"]["sha256"] == recipe["target"]
    for label, mode in (("base", "old"), ("edit", "new")):
        assert {k: files[label][k] for k in adapter[mode]} == adapter[mode]
    print("FP32 reloaded", files["base"]["correct"], files["edit"]["correct"])


def review():
    for name, pin in HASHES.items():
        assert sha256(Path(name).read_bytes()).hexdigest() == pin
    check_patch()
    full = data("score_results")
    a, b = data("hia_score"), data("route_bench")
    assert a["hia"] == b["hia"] == OBJECT and a["stress"] == 18640 and b["stress"] == 32640
    prior = [
        (f["seed"], r, f[key]["predictions"]["f32"])
        for f in full
        for (key, r) in (("standard", 0.005), ("changed", 0.0005))
    ]
    schemes = [[8], [12], [16], [8, 16], [8, 12, 16]]
    for (seed, r, ref), x, y in zip(prior, a["rows"], b["rows"], strict=True):
        assert x["seed"] == y["seed"] == seed and x["r"] == y["r"] == r
        assert x["reference"] == y["pred"] == ref["pred"]
        for bits, t in zip([8, 12, 16], x["runs"], strict=True):
            assert (
                t["bits"] == bits and t["target"] == ref["pred"] and t["correct"] == ref["correct"]
            )
            assert 0 <= t["changed"] <= t["fallback"] <= t["rows"] == 2264
            assert t["calls"] == 400 * 2264 and 0 < t["max_error"] <= t["max_bound"]
        for bits, t in zip(schemes, y["paths"], strict=True):
            assert bits == t["bits"] and len(t["rows"]) == len(bits) + 1 and t["rows"][0] == 2264
            assert t["rows"] == sorted(t["rows"], reverse=True)
            assert t["calls"] == sum(
                n * (200 if k == 8 else 400) for n, k in zip(t["rows"][:-1], bits, strict=True)
            )
            assert min(t["cpu_C"], t["cpu_HIA"], y["baseline"]) > 0
    print("dense ms", 1000 * median(y["baseline"] for y in b["rows"]))
    for i, scheme in enumerate(schemes):
        v = [y["paths"][i] for y in b["rows"]]
        print(
            scheme,
            [sum(x) for x in zip(*(t["rows"] for t in v), strict=True)],
            sum(t["calls"] for t in v),
            *(1000 * median(t[q] for t in v) for q in ("cpu_C", "cpu_HIA"))
        )
    for i in range(3):
        v = [x["runs"][i] for x in a["rows"]]
        print(v[0]["bits"], sum(t["changed"] for t in v), sum(t["fallback"] for t in v))


def test_native(obj):
    lib = build(obj)
    assert limits(lib) + stress(lib) == 32640
    rng = np.random.default_rng(88)
    a = rng.random((601, 20)) * rng.choice([0.00001, 0.5, 1, 7], size=(601, 1))
    for M in (weights()[1], np.zeros((20, 21)), rng.standard_normal((20, 21))):
        route = ScoreRouter(lib, M)
        ref = (a @ route.W.T + route.b).argmax(1)
        for layout in ((8,), (8, 16), (8, 12, 16), (16,)):
            for via_hia in (True, False):
                y, counts = route.classify(a, layout, via_hia)
                assert np.array_equal(y, ref)
                if not M.any():
                    assert counts[-1] == len(a)
    print("stress OK")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--native", action="store_true")
    p.add_argument("--object", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    review()
    if args.native or args.object is not None:
        test_native(args.object)
