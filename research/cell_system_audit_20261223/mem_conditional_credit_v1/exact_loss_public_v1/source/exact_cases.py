"""Frozen 14 numerical-domain native cases. No host-refusal roster is added."""
import hashlib
from exact_wire import fixture_frame

ROSTER = (
    ("l1-sixty-four-loss-increase", 64, 0, 8388608, 16777216, 192, 211106232532992),
    ("l2-sixty-four-decrease", 64, 0, 1048576, 16777216, 192, -4398046511104),
    ("l3-sixty-four-equal", 64, 0, 2097152, 16777216, 192, 0),
    ("l4-eight-grid-small-increase", 8, 4, 0, 5, 192, 2),
    ("l5-eight-same-credit-decrease", 8, 4, 0, -2, 192, -12),
    ("l6-n256-positive-bound", 256, -16777216, 16777216, -1073741824, 192, 18014398509481984),
    ("l7-n256-negative-bound", 256, 16777216, -16777216, -1073741824, 192, -18014398509481984),
    ("l8-identical-head-equal", 1, 4, 4, 0, 192, 0),
    ("r1-zero-count", 0, 0, 0, 0, 0, None),
    ("r2-count257", 257, 0, 0, 0, 0, None),
    ("r3-old-off-grid", 1, 2, 0, 0, 0, None),
    ("r4-new-above-domain", 1, 0, 16777220, 0, 0, None),
    ("r5-target-sum-above-domain", 1, 0, 0, 4194305, 0, None),
    ("r6-target-sum-i64-min", 1, 0, 0, -9223372036854775808, 0, None),
)


def native_cases():
    if len(ROSTER) != 14 or len({row[0] for row in ROSTER}) != 14:
        raise RuntimeError("fixed 14-case denominator changed")
    rows = []
    for name, n, old, new, targets, status, delta in ROSTER:
        context = hashlib.sha256(("hepta.exact-loss.artificial-case:" + name).encode()).digest()
        rows.append({
            "case_id": name, "raw": fixture_frame(n, old, new, targets, context),
            "expected_status": status, "expected_delta": delta,
            "output_capacity": 192, "workspace_length": 0,
            "origin": "ABI_SYNTHETIC_NUMERICAL_DOMAIN_ONLY",
        })
    return rows
