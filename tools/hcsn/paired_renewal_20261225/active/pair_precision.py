"""Certify order on the uniform grid by bounding the clipped inverse off the image."""

from pathlib import Path
import json
import hashlib
from mpmath import iv
from rate_bounds import I, Jet, barrier
from phase_stability import outward


def bound(n):
    rho = I(85) / 100
    lam = iv.sin(iv.pi / 24) + iv.sin(iv.pi / 12)
    slope = barrier(Jet(".09", 1)).dx
    assert slope > 0
    min_deriv = I(".009") * slope * iv.exp(I("-.027"))
    x_gain = 12 / (rho * lam)
    y_gain = 20 / lam
    assert x_gain > 4 and y_gain > 4 and 5 * rho > 3
    spacing = I(1) / (2 * (n - 1))
    rel = (x_gain + y_gain) / min_deriv / spacing
    bits = 1
    while not rel < 2 ** (bits + 1):
        bits += 1
    # Two exact grid outputs cannot share a rounded pair by the same argument.
    same = 1
    while not y_gain / min_deriv / spacing < 2**same:
        same += 1
    return dict(
        gain=[outward(x_gain), outward(y_gain)],
        lower_lambda=outward(lam)[0],
        central_bprime=outward(slope),
        min_abs_price_deriv=outward(min_deriv)[0],
        grid=n,
        spacing=outward(spacing),
        bits_for_order=bits,
        bits_for_distinct=same,
        order_budget_used=outward(rel / 2 ** (bits + 1))[1],
        distance_budget_used=outward(y_gain / min_deriv / spacing / 2**same)[1],
    )


def run():
    p = Path("pair_clock.json")
    book = json.loads(p.read_text())
    n = book["grid"]["n"]
    result = bound(n)
    for item in book["grid"]["quantized"]:
        if item["bits"] >= result["bits_for_order"]:
            assert not item["reversal"]
        if item["bits"] >= result["bits_for_distinct"]:
            assert item["distinct"] == n * n
    return dict(
        sources={
            s: hashlib.sha256(Path(s).read_bytes()).hexdigest()
            for s in [
                "pair_precision.py",
                "pair_clock.json",
                "../rate_bounds.py",
                "phase_stability.py",
            ]
        },
        bound=result,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
