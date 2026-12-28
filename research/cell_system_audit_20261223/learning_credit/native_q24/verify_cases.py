"""Fixed qualification cases and independent rational matrix oracle."""

from collections import Counter
from fractions import Fraction as F
import itertools
import random
import struct


def fraction_output(values):
    """Real rational matrix operations followed by one floor per output scalar."""
    a, c, d, t0, t1, u0, u1, x0, x1, e00, e01, e10, e11, z0, z1 = (
        F(value, 16777216) for value in values)
    matrix = ((a, F(0)), (c, d))
    state, theta, inputs = (x0, x1), (t0, t1), (u0, u1)
    full = ((e00, e01), (e10, e11))
    forward = tuple(sum(matrix[i][k] * state[k] for k in range(2))
                    + inputs[i] * theta[i] for i in range(2))
    trace = tuple(sum(matrix[i][k] * full[k][j] for k in range(2))
                  + (inputs[i] if i == j else 0) for i in range(2) for j in range(2))
    diagonal = tuple(matrix[i][i] * old + inputs[i] for i, old in enumerate((z0, z1)))
    scaled = [value * 16777216 for value in forward + trace + diagonal]
    return tuple(value.numerator // value.denominator for value in scaled)


def qualify(native, require):
    q, b = 16777216, 67108864
    limits = (q // 2, q // 4, q // 2, q, q, q, q) + (b,) * 8
    counts = Counter()
    max_abs = 0

    def step(label, values):
        nonlocal max_abs
        source = struct.pack("<16Q", 1, *(value + b for value in values))
        status, raw = native.invoke(label, source, b"\x6d" * 64, b"")
        result = tuple(value - b for value in struct.unpack("<8Q", raw))
        require(status == 64 and result == fraction_output(values), "rational whole-frame parity")
        require(all(abs(value) <= b for value in result), "output invariant")
        max_abs = max(max_abs, *map(abs, result))
        counts[label.split(":", 1)[0]] += 1
        return result

    fixed = [
        (0,) * 15,
        (q // 2, q // 4, q // 2, q, q, q, q) + (b,) * 8,
        (q // 2, q // 4, q // 2, q, q, -q, -q) + (-b,) * 8,
        (1, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 0, 0, -1, 0),
        (q // 2, 0, 0, q // 2, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0),
    ]
    results = [step(f"fixed:{index}", values) for index, values in enumerate(fixed)]
    require(results[1][1] == b and results[2][1] == -b, "closed-domain extrema")
    require(results[3][0] == -1 and results[4][0] == 1, "signed floor and dot rounding")
    base = [limit // 3 + 1 for limit in limits]
    for field, limit in enumerate(limits):
        for index, point in enumerate((-limit, -limit + 1, -1, 0, 1, limit - 1, limit)):
            values = base.copy()
            values[field] = point
            step(f"boundary:{field}:{index}", values)
    rng = random.Random(2026122309)
    for index in range(32):
        step(f"corners:{index}", tuple(rng.choice((-limit, limit)) for limit in limits))
    for index in range(256):
        step(f"random:{index}", tuple(rng.randint(-limit, limit) for limit in limits))
    sequences = (
        tuple((q if t == 0 else 0, 0) for t in range(8)),
        tuple((0, q if t == 0 else 0) for t in range(8)),
        ((q, q),) * 8,
        tuple(((-1) ** t * q, (-1) ** (t // 2) * q) for t in range(8)),
    )
    for case, (a, c, d, inputs) in enumerate(itertools.product(
            (-q // 2, 0, q // 2), (-q // 4, 0, q // 4), (-q // 2, 0, q // 2), sequences)):
        state = (0,) * 8
        for t, u in enumerate(inputs):
            state = step(f"multistep:{case}:{t}", (a, c, d, q // 2, -q // 2, *u, *state))
            if c == 0:
                require((state[2], state[5]) == state[6:] and state[3:5] == (0, 0),
                        "zero-cross full and diagonal equality")
    state = (0,) * 8
    for t, u in enumerate(((q, 0), (0, 0))):
        state = step(f"omitted-path:{t}", (q // 2, q // 4, q // 2, 0, 0, *u, *state))
    require(state[4] == q // 4 and state[7] == 0, "represented cross-path omitted by diagonal")
    valid = struct.pack("<16Q", 1, *(value + b for value in base))
    invalid = [(valid[:n], b"\x6d" * 64, b"") for n in (0, 8, 120, 127)]
    invalid += [(valid + b"x", b"\x6d" * 64, b"")]
    invalid += [(valid, b"\x6d" * n, b"") for n in (0, 63, 65)]
    invalid += [(valid, b"\x6d" * 64, b"x")]
    words = list(struct.unpack("<16Q", valid))
    for version in (0, 2, 2**64 - 1):
        invalid.append((struct.pack("<16Q", version, *words[1:]), b"\x6d" * 64, b""))
    for field, limit in enumerate(limits, 1):
        for code in ((b - limit - 1) % 2**64, b + limit + 1):
            changed = words.copy()
            changed[field] = code
            invalid.append((struct.pack("<16Q", *changed), b"\x6d" * 64, b""))
    for index, frame in enumerate(invalid):
        status, _ = native.invoke(f"reject:{index}", *frame)
        require(status == 4294967295, "illegal input accepted")
    counts["reject"] = len(invalid)
    require(dict(counts) == {"fixed": 5, "boundary": 105, "corners": 32, "random": 256,
                            "multistep": 864, "omitted-path": 2, "reject": 42}, "planned case coverage")
    return dict(case_counts=dict(counts), rational_parity_cases=sum(counts.values()) - len(invalid),
                multistep_sequences=108, max_abs_output_q24=max_abs,
                omitted_path_final_state_q24=state)
