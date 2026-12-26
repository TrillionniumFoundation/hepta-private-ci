"""Interval-rounded transient table on all attainable half-grid history endpoints."""

from pathlib import Path
import json
from hashlib import sha256
import numpy as np
from count_native_table import I, MU, peak, rounded

N = 1023
D = 2 * N
Q = 1 << 24
OFF = (N + 1) * 4
LENGTH = OFF + 3 * D + 1


def table():
    rows = []
    for k in range(N + 1):
        lower = 0 if k <= 1 else 2 * k - 1
        upper = min(D, 2 * k + 1) if k else 0
        lo = 0 if lower == 0 else (lower * Q) // D - 1
        hi = 0 if upper == 0 else min(Q, (upper * Q + D - 1) // D + 1)
        rows.extend([lower, upper, lo, hi])
    for j in range(3 * D + 1):
        z = (peak(I(j) / 2) - MU * I(j) / D) * 10 / (3 * MU)
        rows.append(rounded(z * Q))
    t = np.array(rows, dtype="<i8")
    assert (
        t.shape == (LENGTH,)
        and t[OFF] == 0
        and np.diff(t[OFF:]).min() >= 0
        and t[OFF + D] * 3 + 4 < 2 * Q
    )
    return t


if __name__ == "__main__":
    t = table()
    src = {
        p: sha256(Path(p).read_bytes()).hexdigest()
        for p in ("guard_table.py", "count_native_table.py", "INTEGER_GUARD_PLAN.md")
    }
    print(
        json.dumps(
            dict(source=src, digest=sha256(t.tobytes()).hexdigest(), table=t.tolist()),
            separators=(",", ":"),
        )
    )
