"""Autonomous alternation from a continuous inhibitory boundary feedback."""

import json
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
import random
import torch
from cell import BIAS, advance
from latch import B, H, K, LOW, NOISE, advance_box, inside
from native import S, STRIDE, compile_op, q

QUIET = (F(255, 1000), F(33, 100), F(54, 100), F(66, 100))
PULSE = (F(58, 100), F(64, 100), F(16, 100), F(25, 100))


def enclosure(box):
    lo, hi, a0, a1 = box

    def signal(b):
        return 32 * (F(9, 20) - b)

    pieces = []
    for i in range(64):
        l = lo + (hi - lo) * i / 64
        r = lo + (hi - lo) * (i + 1) / 64
        pieces.append(advance_box((l, r, a0, a1), (signal(r), signal(l)), 1, F(1, 100)))
    return tuple((min if j % 2 == 0 else max)(x) for j, x in enumerate(zip(*pieces)))


def proof():
    import math

    assert sum(F(3**i, math.factorial(i)) for i in range(12)) > 20
    assert sum(F(4**i, math.factorial(i)) for i in range(13)) > 54
    assert H + NOISE - 32 * F(9, 20) + 29 * QUIET[1] < -3
    assert H - NOISE - 32 * F(9, 20) + 29 * PULSE[0] > 4
    derivatives = []
    for amin, dc, dp, df, f in [
        (QUIET[3], 0, 0, F(3, 1600), F(1)),
        (PULSE[3], K / (4 * B * 54), F(36, 54**3), F(19, 4 * 54**2), F(21, 8 * 54**2)),
    ]:
        mb = (3 * dc + 9 * dp + 4 * amin * df) / 16
        bound = max(
            F(1, 4) + F(3, 4) * 29 * mb + F(3, 16) * f, F(1, 2) + 29 * amin * df
        )
        assert bound < F(54, 100)
        derivatives.append(float(bound))
    first, second = enclosure(QUIET), enclosure(PULSE)
    assert inside(first, PULSE) and inside(second, QUIET)
    box = LOW
    onset = []
    for _ in range(4):
        box = enclosure(box)
        onset.append(list(map(float, box)))
    if not inside(box, QUIET):
        raise ValueError(onset)
    return dict(
        from_quiet=list(map(float, first)),
        from_pulse=list(map(float, second)),
        lipschitz=derivatives,
        startup=onset,
    )


def dynamics():
    a, b = torch.tensor(0.6, dtype=torch.double), torch.tensor(0.3, dtype=torch.double)
    events = []
    for _ in range(62):
        drive = BIAS - float(H) + 32 * (0.45 - b)
        b, a, j = advance(b, a, drive, gain=3.0)
        events.append([float(b), float(a), float(j)])
    assert events[-1] == events[-3] and events[-2] == events[-4]
    return events[-2:]


def relay():
    src = Path(__file__).with_name("erlang.hepta").read_text()
    text = src.replace(
        'gain:u64 = const() {"value":23488102}',
        'gain:u64 = const() {"value":201326592}',
    )
    with TemporaryDirectory() as d:
        p = Path(d) / "relay.hepta"
        p.write_text(text)
        step, meta = compile_op(Path(d), p)
        rng = random.Random(827)
        calls = 0
        for k in range(64):
            b, a = [
                rng.randint(-(-lo * S // 1), hi * S // 1)
                for lo, hi in (LOW[:2], LOW[2:])
            ]
            for i in range(2052):
                err = rng.choice([-0.02, 0.02]) if k < 32 else rng.uniform(-0.02, 0.02)
                # The drive does not depend on i.
                signal = 32 * (0.45 - b / S)
                r = q(16 + float(H) - signal - err)
                assert 0 <= r <= 32 * S
                b, a = divmod(step(b, a, r), STRIDE)
                calls += 1
                if i >= 3:
                    dest = QUIET if i % 2 else PULSE
                    assert dest[0] <= b / S <= dest[1] and dest[2] <= a / S <= dest[3]
    return dict(
        object_sha256=meta["object_sha256"],
        calls=calls,
        initializations=64,
        half_cycles_after_start=2048,
        violations=0,
    )


if __name__ == "__main__":
    print(json.dumps(dict(boxes=proof(), cycle=dynamics(), native=relay()), indent=2))
