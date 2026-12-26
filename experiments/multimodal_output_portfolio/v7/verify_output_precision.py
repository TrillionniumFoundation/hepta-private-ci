"""High precision differential for the native output Bellman test driver."""

from decimal import Decimal, localcontext
import itertools
import json
from pathlib import Path
import subprocess
import sys


def reference(x0, x1, w0, w1, gamma):
    """Independent shifted exponential reference with extra cancellation digits."""
    lo, hi, g = map(Decimal.from_float, (x0, x1, gamma))
    with localcontext() as ctx:
        if not g:
            ctx.prec = 130
            return float((lo * w0 + hi * w1) / (w0 + w1))
        span = g * (hi - lo)
        ctx.prec = max(100, 100 - 2 * span.adjusted())
        span = g * (hi - lo)
        # Beyond this threshold the omitted relative contribution is below
        # 2^32 exp(-1000), much smaller than the requested output precision.
        term = (-span).exp() if span < 1000 else Decimal(0)
        moment = (w0 + w1 * term) / (w0 + w1)
        return float(lo - moment.ln() / g)


def query(x0, x1, w0, w1, gamma):
    return (
        f"P 3 0 2 1 1 {gamma!r} 1\nN 1\nR 1 1 0 2 1 {w0} 2 {w1}\n"
        f"N 1\nE 1 1 {x0!r}\nN 1\nE 1 1 {x1!r}\n"
    )


def check(binary):
    scales = [1e-100, 1.0, 1e100]
    weights = [(1, 1), (1, 2**32 - 1), (2**32 - 1, 1), (3, 7)]
    gammas = [0.0, 1e-300, 1e-20, 1e-10, 1e-3, 0.1, 1.0, 16.0, 16.00001, 32.0, 1e3, 1e100]
    cases = [
        (x0, x1, w0, w1, gamma)
        for a, (w0, w1), gamma in itertools.product(scales, weights, gammas)
        for (x0, x1) in [(-a, a), (-a, 0.0), (0.0, a), (-a, -0.99 * a)]
    ]
    output = subprocess.run(
        [Path(binary).resolve()],
        input="".join(query(*case) for case in cases),
        text=True, capture_output=True, check=True,
    )
    lines = output.stdout.splitlines()
    if len(lines) != 3 * len(cases):
        raise ValueError("unexpected number of results")
    max_error = 0.0
    for i, case in enumerate(cases):
        v, q, end = lines[3*i:3*i+3]
        value = float(v.split()[1])
        if v.split() != ["V", q.split()[3], "R", "1", "1"] or end != "END":
            raise ValueError("malformed decision")
        expected = reference(*case)
        norm = max(abs(case[0]), abs(case[1]))
        error = abs(value - expected) / norm
        if not error <= 2e-14:
            raise ArithmeticError((case, value, expected, error))
        if case[0] == -1 and case[1] == 1 and case[2:4] == (1, 1) and 0 < case[4] < 1e-10:
            if value != expected:
                raise ArithmeticError("tiny risk premium lost")
        max_error = max(max_error, error)
    return {"cases": len(cases), "max_abs_error_over_max_abs_outcome": max_error}


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1]), indent=2))
