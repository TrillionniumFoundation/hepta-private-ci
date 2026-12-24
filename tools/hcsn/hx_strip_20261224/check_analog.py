"""Recompute the held-out predictions from archived boundaries and fixed seeds."""

from pathlib import Path
import numpy as np
import analog_eval
import gain_eval
from check_carriers import read, compare


def verify():
    root = Path.cwd()
    before = analog_eval.evaluate(root)
    compare(before, read("analog_metrics"))
    result = gain_eval.evaluate(root)
    compare(result, read("gain_metrics"))
    for k, models in result.items():
        for model, cases in models.items():
            for bits, table in cases.items():
                if k == "original":
                    ref = before[model][int(bits == "12")]["methods"]
                    for name in ("direct", "product"):
                        compare(ref[name], table[name])
                r = table["direct"]
                assert r["correct"] + r["tied"] == 512
                assert int(bits) or r["correct"] == 512
                for key in ("quadratic", "extended"):
                    assert table[key]["correct"] == r["correct"] and table[key]["tied"] == r["tied"]
                if model == "hcsn":
                    print(
                        k,
                        bits,
                        *[(tag, round(v["rmse"], 7), v["correct"]) for tag, v in table.items()]
                    )
    # A positive gain cannot reconstruct a missing sign. Collapse every flip to a tie.
    x, _, _, y, g = analog_eval.collect(root)
    for bits in (0, 12):
        out = gain_eval.decode(np.repeat(y[:, :1], 9, axis=1), g, x[:64], bits)
        for k in ("quadratic", "extended"):
            assert np.array_equal(out[k], np.zeros_like(x[64:]))


if __name__ == "__main__":
    verify()
