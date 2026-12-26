"""Interval verification of the finite integer tables linked into the HIA receiver."""

import hashlib
import json
from pathlib import Path
from fractions import Fraction
import numpy as np
from mpmath import iv
from rate_bounds import Jet, I, barrier
from compact_src import Q, N, F, ORIGIN, SIN, SIZE, INTERP, TOL, SPAN


def propose():
    import torch
    from pair_clock import price_decode

    torch.set_num_threads(1)
    target = (ORIGIN + (torch.arange(SIN) << INTERP)).double() / 2**F
    nodes = (Q * price_decode(target)).round().long()
    k = torch.arange(4 * N + 1, dtype=torch.double)
    wave = (
        (Q * 0.85 / (12 * torch.pi) * torch.sin(torch.pi * k / (4 * N))).round().long()
    )
    return torch.cat([nodes, wave]).numpy().astype("<i8")


def check(table):
    assert table.shape == (SIZE,) and table.dtype == np.dtype("<i8")
    assert (np.abs(table.astype(object)) < Q).all()
    for i, z in enumerate(table[:SIN]):
        target = I(ORIGIN + i * (1 << INTERP)) / 2**F

        def val(k):
            return barrier(Jet(I(".09") + I(".009") * k / Q)).x

        assert val(int(z) - 1) < target < val(int(z) + 1)
    for i, v in enumerate(table[SIN:]):
        true = I(".85") / (12 * iv.pi) * iv.sin(iv.pi * i / (4 * N)) * Q
        assert abs(true - int(v)) < I(".5")
    data = json.loads(Path("pair_sharp.json").read_text())
    assert data["bound"]["gain"] < 34 and data["bound"]["checked"] == 49
    slope = barrier(Jet(".09", 1))
    p0 = I(".009") * slope.dx
    m = Fraction("0.03365493")
    assert p0 * iv.exp(I("-.027")) > I(m.numerator) / m.denominator
    swing = 7 * I(".85") / (12 * iv.pi)
    bottom = slope.x - p0 * iv.exp(I(".027")) * (I(2) / 3 + swing)
    top = slope.x - p0 * iv.exp(I("-.027")) * (I(5) / 12 - swing)
    assert bottom * 2**F > ORIGIN + 1 and top * 2**F < ORIGIN + SPAN - 1
    interp = Fraction(".027") / (8 * (m**2) * 2**28)
    # One Q36 unit of table error, one for interpolation rounding, and seven sine half-units.
    quote = Fraction(1, 2 ** (F + 1)) / m
    budget = quote + interp + Fraction(6, Q)
    assert budget < Fraction(TOL, Q) < Fraction(1, 4 * N * 34)
    assert 8 * N * budget < Fraction(1, 16)
    return dict(
        table=hashlib.sha256(table.tobytes()).hexdigest(),
        nodes=SIN,
        sine=SIZE - SIN,
        max_quote_contribution=str(quote),
        max_interpolation=str(interp),
        total=str(budget),
        tolerance=str(Fraction(TOL, Q)),
        half_separation=str(Fraction(1, 4 * N * 34)),
        sum_error=str(8 * N * budget),
        sum_limit="1/16",
        origin=ORIGIN,
        span=SPAN,
        bits=F,
    )


if __name__ == "__main__":
    result = check(propose())
    result["sources"] = {
        s: hashlib.sha256(Path(s).read_bytes()).hexdigest()
        for s in [
            "compact_src.py",
            "compact_table.py",
            "pair_clock.py",
            "pair_sharp.json",
            "../rate_bounds.py",
            "quotepair.hepta",
        ]
    }
    print(json.dumps(result, indent=1))
