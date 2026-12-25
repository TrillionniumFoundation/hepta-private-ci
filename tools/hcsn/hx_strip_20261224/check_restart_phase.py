"""Recompute the normal form, tested amplitude controls, precise-zero and count-rate checks."""

from pathlib import Path
import json
import torch
import numpy as np
import restart_phase as p
import restart_phase_box as b
import restart_count as c
import restart_wire as w


def saved(k):
    return json.loads(Path(k + ".json").read_text())


def run():
    torch.set_num_threads(1)
    stats = b.run()
    assert stats == saved("restart_phase_box")
    assert stats["integer"]["radial"][1] < 0 and stats["integer"]["speed"][0] > 0
    g = stats["values"]["critical"][0]
    actual = p.tensors(g)
    for n in ("real", "imag", "radial", "angular"):
        assert abs(actual[n] - stats["values"][n][0]) < 1e-9
    ref = saved("restart_phase")
    drift = saved("restart_drift")
    assert ref["critical"] == g and list(p.OFFSETS) == [v["offset"] for v in ref["entries"]]
    old = ref["entries"][3]
    assert abs(old["ratio"] - stats["values"]["signed_peak_slope"][0]) < 0.002
    assert max(v["amplitude"] for v in ref["entries"][:3]) < 1e-7
    assert ref["steps"] == 180000 and ref["window"] == 12000
    assert drift["entries"][:3] == [0, 0, 0]
    assert all(q > 100 for q in drift["entries"][3:13])
    assert sum(drift["controls"].values()) == drift["controls"]["receiver"] == 226
    assert max(drift["adjusted"]) == 0 and drift["unadjusted"][2] > 0.5
    controls = ref["controls"]
    assert controls["clamped"]["amplitude"] < 1e-10 and controls["receiver"]["amplitude"] > 0.01
    assert controls["memory_low"]["mean"] < -0.3 and controls["memory_high"]["mean"] > 0.7
    s = torch.full((2, 4), 0.0, dtype=torch.double)
    f = w.aligned(s)
    for gain in (0.24, g + 0.001, 1.45):
        y, _ = w.recurrence(torch.zeros(2, 128, 4, dtype=torch.double), w.Regime(gain=gain), fn=f)
        assert w.normalize(y).abs().max() == 0
    t = torch.randn(2, 13, 4, dtype=torch.double) * 0.25
    y, _ = w.recurrence(t, fn=f)
    assert (w.inverse(y, fn=f) - t).abs().max() < 1e-10
    q = p.stats(np.array([1e-15, -2e-15, 1e-15, -0.1, -1e-15, 0.01, 0.02, -0.05]), 1e-6)
    assert q["crossings"] == 1

    recorded = saved("restart_count")
    for v, label in [(c.study(0.012), "old"), (c.study(0.028), "new")]:
        assert np.allclose(v["sample"], recorded[label]["sample"], atol=1e-11, rtol=1e-11)
        assert v["saturated"] == recorded[label]["saturated"]
    assert recorded["new"]["saturated"] == 0 and recorded["old"]["saturated"] == 2131
    for v in recorded["sampling"]:
        assert [r["size"] for r in v["results"]] == [16, 256, 4096]
        for r in v["results"]:
            assert 0 <= r["rejected"] <= r["samples"] == 10000
            se = (r["exact"] * (r["exact"] - 1) / (r["size"] * r["samples"])) ** 0.5
            assert abs(r["mean"] - r["exact"]) < 6 * se
    print("critical", g, "radial", actual["radial"], "first ratio", old["ratio"])
    print("controls", drift["controls"], "rest", drift["adjusted"])


if __name__ == "__main__":
    run()
