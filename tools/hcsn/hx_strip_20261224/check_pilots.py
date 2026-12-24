"""Check the separate per-record calibration and the elementary analytic inverse."""

from pathlib import Path
import numpy as np
from check_carriers import read, compare
from pilot_eval import evaluate, decode


def verify():
    out = evaluate(Path.cwd())
    compare(out, read("pilot_metrics"))
    ref = read("gain_metrics")
    for name, models in out.items():
        for model, rows in models.items():
            for bits, info in rows.items():
                stats = info["stats"]
                a = info["results"]
                if name in ref:
                    compare(a["direct"], ref[name][model][bits]["direct"])
                assert stats["floor"] == 0 and stats["low"] > 0.05
                for v in ("pilot", "saturation", "trained"):
                    assert a[v]["correct"] == a["direct"]["correct"]
                    assert a[v]["tied"] == a["direct"]["tied"]
                if bits == "0":
                    assert stats["s_clip"] == stats["v_clip"] == 0
                    assert stats["scale_error"] <= 2 / 4095
                    assert a["direct"]["correct"] == 512
                    if model != "hcsn":
                        assert a["saturation"]["worst"] < 1e-12
                    else:
                        print(name, [(k, round(v["rmse"], 7), v["correct"]) for k, v in a.items()])
    # Known common gain and additive offset. Simulate an exactly linear delay response.
    rng = np.random.default_rng(3309)
    x = rng.uniform(-0.2, 0.2, (128, 8))
    b = rng.uniform(-0.05, 0.05, (128, 1))
    scale = rng.uniform(0.5, 2, (128, 1))
    g = -np.arange(1, 9) * 0.001
    y0 = b + scale * (x @ g)[:, None]
    y = np.hstack(
        [y0, y0 - 2 * scale * x * g, b + 0.1 * scale * g.sum(), b - 0.1 * scale * g.sum()]
    )
    est, _ = decode(y, g, x[:64], 0)
    np.testing.assert_allclose(est["pilot"], x[64:], atol=1e-12, rtol=0)
    print("common affine calibration OK")


if __name__ == "__main__":
    verify()
