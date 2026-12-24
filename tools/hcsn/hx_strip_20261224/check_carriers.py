"""No training data, repeated integration, user storage or GPU is required."""

import json
from pathlib import Path
import numpy as np
from carrier_eval import H, load, analyze
from flip_eval import FLIPS, BALANCED, evaluate


def compare(a, b):
    if isinstance(a, dict):
        assert set(a) == set(b)
        for k in a:
            compare(a[k], b[k])
    elif isinstance(a, list):
        for x, y in zip(a, b, strict=True):
            compare(x, y)
    elif isinstance(a, float):
        assert np.isclose(a, b, atol=1e-14, rtol=1e-8)
    else:
        assert a == b, (a, b)


def read(name):
    return json.loads(Path(name + ".json").read_bytes())


def verify():
    assert np.array_equal(H.T @ H, 8 * np.eye(8))
    assert np.array_equal(BALANCED.T @ BALANCED, 16 * np.eye(8))
    assert np.array_equal(FLIPS[0] - FLIPS[1:], 2 * np.eye(8))
    assert np.linalg.matrix_rank(np.column_stack([np.ones(9), FLIPS])) == 9
    table, jac = load()
    for r in table:
        assert r["last"][-1] == r["spread"][-1]
        assert max(map(abs, r["last"] + r["spread"])) <= 0.135
    ref = read("carriers")
    slope = np.array(jac["last"][-1])
    np.testing.assert_allclose(slope, ref["response"], atol=1e-12, rtol=0)
    for amp, archive in zip((0.2, 0.7), read("carrier_eval"), strict=True):
        new = analyze(table, jac, amp)
        print(amp, "rank / unique / analytic / held at 8 bits")
        for name, values in new.items():
            # Pseudoinversion of the almost singular no-mask controls may vary at ties.
            before = archive[name]
            if name in ("last", "spread"):
                for current, fixed in zip(values["rows"], before["rows"], strict=True):
                    assert current["unique"] == fixed["unique"] and current["bits"] == fixed["bits"]
                    assert current["held"] == fixed["held"]
                compare(values["jacobian"], before["jacobian"])
            else:
                compare(values, before)
            row = values["rows"][1]
            print(
                name,
                values["jacobian"]["effective"],
                row["unique"],
                row["inverse"][0],
                row["held"][0],
            )
    rows = evaluate()
    saved = read("flip_metrics")
    for item, previous in zip(rows, saved, strict=True):
        for tag in ("hcsn", "sum", "slow"):
            compare(item[tag], previous[tag])
        q = item["hcsn"]
        f = q["flip"]
        assert f["worst"] > 0
        for k in range(3):
            assert f["grid"][k]["words"] == 256
        for m in f["grid"]:
            assert m["ties"] == m["errors"]
        print(item["kind"], item["a"], f["worst"], [m["words"] for m in f["grid"]])
    print(
        "worst-case independent readout perturbation radius",
        min(v["hcsn"]["flip"]["worst"] for v in rows) / 2,
    )


if __name__ == "__main__":
    verify()
