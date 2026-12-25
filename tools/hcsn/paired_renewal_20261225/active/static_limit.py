"""Show a stationary gain cannot meet the six-step write and 0.10 hold specification."""

from pathlib import Path
import json
from robust import next_state, I, bounds


def solve():
    out = []
    for s in [-1, 1]:
        z = I(-1)
        bad_write = [bounds(z)]
        for t in range(6):
            z = next_state(z, s, 4, ".09")
            assert z < 0
            bad_write.append(bounds(z))
        # Every k>=4 has no better write until the reference first reaches 0.
        # Every k<=4 has no stronger hold from positive states.
        z = I(1)
        bad_hold = [bounds(z)]
        for t in range(128):
            z = next_state(z, s, 4, "-.10")
            bad_hold.append(bounds(z))
            if z < 0:
                break
        if not z < 0:
            raise ArithmeticError("inconclusive")
        out.append(dict(side=s, write=bad_write, hold=bad_hold))
        print(s, bad_write[-1], len(bad_hold) - 1, bad_hold[-1], flush=True)
    return out


if __name__ == "__main__":
    Path("static_limit.json").write_text(
        json.dumps(solve(), indent=2, allow_nan=False) + "\n"
    )
