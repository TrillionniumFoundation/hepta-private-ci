"""Predeclared finite inputs and trajectories for actual HIA parity checks."""

from collections import Counter
from fractions import Fraction as F
import random
import struct

from reference import Q, encode_observation, encode_requirement, update


def qualify(native, require):
    counts = Counter()
    trajectories = []

    def step(label, words):
        status, raw = native.invoke(label, struct.pack("<8Q", *words), b"\x6d" * 32, b"")
        actual = list(struct.unpack("<4Q", raw))
        require(status == 32 and actual == update(words), "independent Fraction whole-frame equality")
        counts[label.split(":", 1)[0]] += 1
        return actual

    for k in (2, 16, 4096):
        for n in (0, 1, 4095):
            states = (Q,) if n == 0 else (0, 1, Q-1, Q, Q+1, k*Q-1)
            for wealth in states:
                for threshold in (-Q, -1, 0, 1, Q):
                    for observation in (-Q, -1, 0, 1, Q):
                        step(f"boundary:{k}:{n}:{wealth}:{threshold}:{observation}",
                             [1, n, wealth, k, threshold+Q, observation+Q, 0, 0])
    rng = random.Random(2026122317)
    for index in range(384):
        k = rng.randint(2, 4096)
        step(f"random:{index}", [1, rng.randint(1, 4095), rng.randrange(k*Q), k,
                                rng.randrange(2*Q+1), rng.randrange(2*Q+1), 0, 0])
    for case in range(12):
        state = [1, 0, Q, 0]
        for t in range(32):
            y = Q if (case * 13 + t * 7 + t // 3) % 11 < 6 else -Q
            state = step(f"trajectory:{case}:{t}", [1, state[1], state[2], 4096, Q, y+Q, 0, 0])
            require(state[3] == 0, "fixed 32-step paths remain below maximum threshold")
        trajectories.append(dict(case=case, steps=32, final_state=state))
    signals = (("bad-router", F(-1, 4)), ("good-router", F(7, 20)),
               ("cost-omitted", F(2, 5)), ("positive-unit", F(1)), ("zero", F(0)))
    signal_results = []
    stopped_input = None
    for label, signal in signals:
        state = [1, 0, Q, 0]
        for t in range(64):
            state = step(f"signal:{label}:{t}", [1, state[1], state[2], 16,
                                                encode_requirement(0), encode_observation(signal), 0, 0])
            if state[3]:
                stopped_input = [1, state[1], state[2], 16, Q, Q, 0, 0]
                break
        signal_results.append(dict(label=label, signal=[signal.numerator, signal.denominator],
                                   steps=state[1], reached=state[3], final_state=state))
    require(signal_results[0]["reached"] == 0 and signal_results[1]["reached"] == 1
            and signal_results[-1]["reached"] == 0, "declared finite joint examples")
    require(signal_results[2]["steps"] <= signal_results[1]["steps"], "omitted cost makes evidence look stronger")
    base = [1, 1, Q, 16, Q, Q, 0, 0]
    invalid = []
    for index, values in [(0, [0, 2, 2**64-1]), (1, [4096, 2**64-1]),
                          (2, [16*Q, 16*Q+1, 2**64-1]), (3, [0, 1, 4097, 2**64-1]),
                          (4, [2*Q+1, 2**64-1]), (5, [2*Q+1, 2**64-1]),
                          (6, [1, 2**64-1]), (7, [1, 2**64-1])]:
        for value in values:
            words = base.copy()
            words[index] = value
            invalid.append((struct.pack("<8Q", *words), b"\x6d"*32, b""))
    for wealth in (0, Q-1, Q+1):
        words = base.copy()
        words[1:3] = [0, wealth]
        invalid.append((struct.pack("<8Q", *words), b"\x6d"*32, b""))
    require(stopped_input is not None, "actual stopped frame available")
    invalid.append((struct.pack("<8Q", *stopped_input), b"\x6d"*32, b""))
    raw = struct.pack("<8Q", *base)
    invalid.extend((raw[:length], b"\x6d"*32, b"") for length in (0, 8, 56, 63))
    invalid.append((raw+b"x", b"\x6d"*32, b""))
    invalid.extend((raw, b"\x6d"*length, b"") for length in (0, 31, 33))
    invalid.append((raw, b"\x6d"*32, b"x"))
    for index, frame in enumerate(invalid):
        status, _ = native.invoke(f"reject:{index}", *frame)
        require(status == 0xFFFFFFFF, "invalid frame did not reject")
    counts["reject"] = len(invalid)
    require(counts["boundary"] == 975 and counts["random"] == 384 and counts["trajectory"] == 384,
            "fixed coverage counts")
    require(counts["reject"] == 33, "fixed rejection coverage")
    require(native.calls == sum(counts.values()) <= 2096, "all physical f0 calls accounted within frozen cap")
    return dict(case_counts=dict(counts), trajectories=trajectories, signal_results=signal_results,
                rational_parity_cases=native.calls-len(invalid),
                signal_scope="literal finite inputs, not independently observed Hepta performance")
