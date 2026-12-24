"""Check the probe protocol, coordinate errors, replay identity and intervention archive."""

import json
from pathlib import Path
from statistics import median
import sys
import tempfile

import numpy as np

from check_chart import digest, load
from transfer_package import build_chart, build_transfer


def probes():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "chart_device.py"
        path.write_text(build_chart())
        sys.path.insert(0, folder)
        try:
            from identify import transform
            from pair_codec import limit, SCALES

            table = transform()
        finally:
            sys.path.pop(0)
    report = load("identify")
    for a, b in zip(table, report["transform"], strict=True):
        np.testing.assert_allclose(a, b, rtol=1e-7, atol=1e-11)
    codec = load("pair_codec")
    for panel, n in (("learned", 240), ("controls", 1028), ("mesh", 1369)):
        if panel != "mesh":
            measures = report["results"][panel]
            assert measures["double"]["recovered"] == n and max(measures["double"]["worst"]) < 2e-13
            print(panel, "raw valid", {k: r["recovered"] for k, r in measures.items()})
        for dtype, r in codec[panel].items():
            assert r["n"] == n
            assert [x["bits"] for x in r["rows"]] == [8, 10, 12, 16, 20, 24]
            for row in r["rows"]:
                rounding = SCALES / (2 * (2 ** (row["bits"] - 1) - 1))
                actual = limit(*(rounding + np.array(r["source"])))
                np.testing.assert_allclose(actual, row["bound"], rtol=1e-10)
                np.testing.assert_allclose(limit(*rounding), row["ideal_bound"], rtol=1e-10)
                assert (np.array(row["max_error"]) <= actual + 1e-13).all()
                assert 0 <= row["clipped"] <= n and 0 <= row["max_wire"] < 1
            print(panel, dtype, "16 bits", r["rows"][3])


def replay():
    assert (
        digest(build_transfer().encode())
        == "367d119758a1dfed87857d4f782b6e05d09f38228971eb6d566b8453cce49a5d"
    )
    result = load("transfer_t4")
    raw = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
    assert (
        len(raw) == 23799
        and digest(raw) == "4bff408b5b9bd86d6a203c16424794e4912ebe71aa97038261303a6d9bb04cb1"
    )
    old = load("chart_t4")
    for k in ("dataset", "n", "v", "test", "device", "torch", "cuda", "checks", "chart_vjp"):
        assert result[k] == old[k], k
    trained = [r for r in old["results"] if r["mode"] == "learn"]
    assert len(trained) == 5
    keys = [
        k + str(b)
        for k in ("reference", "native", "parameter")
        for b in (0, 8, 12, 16)
        if b or k != "parameter"
    ] + ["permuted", "nominal"]
    transfers = []
    for a, b in zip(trained, result["results"], strict=True):
        assert [v for v, t in a["history"]] == [v for v, t in b["history"]]
        for k in ("seed", "mode", "device", "parameters", "correct", "marks", "pred"):
            assert a[k] == b[k], (a["seed"], k)
        for k in ("logits", "reset", "changed"):
            assert a["edit"][k] == b["edit"][k]
        p = b["edit"]["transfer"]
        assert p["restored"] is True and p["probe_and_candidates"] > 0
        transfers.append(p)
        r = p["results"]
        assert list(r) == keys
        assert r["nominal"]["changed"] == a["edit"]["changed"]
        assert r["nominal"]["correct"] == a["edit"]["reset"]
        for k, v in r.items():
            assert 0 <= v["changed"] <= 10000 and 0 <= v["correct"] <= 10000
            assert abs(v["correct"] - a["correct"]) <= v["changed"]
            assert (v["changed"] == 0) == (a["pred"] == v["pred"])
            assert 0 <= v["clipped"] <= 48 and 0 <= v["max_score"] < 1e4
        assert not r["reference0"]["max_score"]
    print(
        "five identical replays, median generation ms",
        1000 * median(t["probe_and_candidates"] for t in transfers),
    )
    for key in keys:
        rows = [t["results"][key] for t in transfers]
        print(
            key,
            *(sum(v[field] for v in rows) for field in ("changed", "correct", "clipped")),
            max(v["max_score"] for v in rows),
        )


if __name__ == "__main__":
    probes()
    replay()
