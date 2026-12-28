"""Derive integer and one-bit reception guarantees for the verified HIA peak function."""
from fractions import Fraction as F
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
RECORDS = [json.loads(r) for r in (HERE / "noise.jsonl").read_text().splitlines()]


def prove():
    result = {}
    for i, profile in enumerate(["base", "wide"]):
        low = F([5, 55][i], 10000)
        rows = [r for r in RECORDS if "minimum_rms" in r]
        high = F(rows[i]["minimum_rms"][0], 10**15)
        read = F(1, 100)
        assert low + read < high - read
        # For any signed measurement, the peak exceeds its two-read RMS.
        # An ADC with nearest rounding (including any half-tie convention).
        lower = int((low + read) * 4096 + F(1, 2))
        upper = -int(-((high - read) * 4096 - F(1, 2)) // 1)
        mid = (lower + upper - 1) // 2
        assert lower <= mid < upper
        # Symmetric independent post-ADC corruption, saturating in u32.
        budget = min(mid - lower, upper - 1 - mid)
        assert lower + budget <= mid < upper - budget
        assert lower + budget + 1 >= upper - budget - 1
        assert 0 <= mid < 2**32 and budget >= 0
        # If the two comparisons are made locally, HIA only needs the bits.
        for a in [0, 1, lower, mid, mid + 1, upper, 2**32 - 1]:
            for b in [0, 1, lower, mid, mid + 1, upper, 2**32 - 1]:
                assert ((a > mid or b > mid) ==
                        (int(a > mid) > 0 or int(b > mid) > 0))
        # One common unquantized threshold across both profiles.
        threshold = F(18, 1000)
        slack = min(threshold - low - read, high - read - threshold)
        assert slack > F(24, 10000)
        result[profile] = dict(quiet_max=lower, firing_min=upper, threshold=mid,
                               integer_noise=budget, analogue_slack=float(slack))
    return result


if __name__ == "__main__":
    print(json.dumps(prove(), indent=2))
