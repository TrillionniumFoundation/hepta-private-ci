"""Execute a six-stage continuous-boundary relay using only a Q26 gain specialization."""

import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from native import compile_op, S, STRIDE, q
from latch import LOW, HIGH, H, run
from quantization import validate


def check():
    boxes = run()
    upper = validate()["one_step_with_rounded_input"]
    assert upper < 0.01 * 3 / 16
    source = Path(__file__).with_name("erlang.hepta").read_text()
    old = 'gain:u64 = const() {"value":23488102}'
    new = 'gain:u64 = const() {"value":201326592}'
    assert source.count(old) == 1 and 3 * S == 201326592
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "relay.hepta"
        path.write_text(source.replace(old, new))
        step, meta = compile_op(Path(tmp), path)
        rng = random.Random(722)
        depth = 6
        calls = 0
        checks = 0
        holds = 0
        smallest = 1.0
        for index in range(128):
            state = [(rng.randrange(S + 1), rng.randrange(S + 1)) for _ in range(depth)]
            for bit in (0, 1, 0, 1):
                target = HIGH if bit else LOW
                # Five frames from the source. The following stages read the old continuous b.
                for i in range(5 * depth + 96):
                    previous = state
                    state = []
                    for j, (b, a) in enumerate(previous):
                        if j == 0:
                            pulse = (
                                (1 if bit else -1) * rng.uniform(3, 6) if i < 5 else 0.0
                            )
                        elif i < 5 * depth:
                            pulse = 20 * (previous[j - 1][0] / S - 0.425)
                        else:
                            pulse = 0.0
                        noise = (
                            rng.choice((-0.02, 0.02))
                            if index < 64
                            else rng.uniform(-0.02, 0.02)
                        )
                        r = q(16 + float(H) - pulse - noise)
                        assert 0 <= r <= 32 * S
                        bp, ap = divmod(step(b, a, r), STRIDE)
                        assert 0 <= bp <= S and 0 <= ap <= S
                        state.append((bp, ap))
                        calls += 1
                        if i + 1 >= 5 * (j + 1):
                            checks += 1
                            holds += int(i >= 5 * depth)
                            assert (
                                target[0] <= bp / S <= target[1]
                                and target[2] <= ap / S <= target[3]
                            )
                            smallest = min(smallest, abs(bp / S - 0.425))
        return dict(
            native=meta,
            stages=depth,
            initializations=128,
            bits_per_start=4,
            calls=calls,
            post_lock_checks=checks,
            hold_checks=holds,
            smallest_distance=smallest,
            interval_checks=all(
                row["invariant"] and row["reachable"] for row in boxes.values()
            ),
        )


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, allow_nan=False))
