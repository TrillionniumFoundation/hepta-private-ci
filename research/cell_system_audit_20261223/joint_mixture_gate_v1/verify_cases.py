"""Frozen finite mixture frames and paired public mathematical paths."""

from collections import Counter
from fractions import Fraction as F
import random
import struct

from reference import COMPONENTS, MAX_K, Q, observation, old_single_update, update


def qualify(native, require):
    counts = Counter()

    def step(kind, label, words):
        out_length = 96 if kind == "mixture" else 32
        status, raw = native.invoke(kind, label, struct.pack("<" + "Q" * len(words), *words),
                                    b"\x6d" * out_length, b"")
        state = list(struct.unpack("<" + "Q" * (out_length // 8), raw))
        oracle = update if kind == "mixture" else old_single_update
        require(status == out_length and state == oracle(words), "whole-frame Fraction parity")
        counts[kind + ":" + label.split(":", 1)[0]] += 1
        return state

    for k in (2, 16, MAX_K):
        cap = COMPONENTS * k * Q
        balanced = [(cap - 1) // 8 + int(i < (cap - 1) % 8) for i in range(8)]
        spikes = [[cap - 1 if i == j else 0 for i in range(8)] for j in range(8)]
        later_states = [[0] * 8, [1] * 8, [Q] * 8, *spikes, balanced,
                        [Q - 1, Q, Q + 1, 1, 2, 3, 4, 5]]
        for n in (0, 1, 4095):
            states = [[Q] * 8] if n == 0 else later_states
            for index, wealth in enumerate(states):
                for threshold in (-Q, -1, 0, 1, Q):
                    for value in (-Q, -1, 0, 1, Q):
                        step("mixture", f"boundary:{k}:{n}:{index}:{threshold}:{value}",
                             [1, n, k, threshold + Q, value + Q, 0, 0, 0, *wealth])
    rng = random.Random(2026122318)
    for index in range(256):
        k = rng.randint(2, MAX_K)
        total = rng.randrange(COMPONENTS * k * Q)
        cuts = [0, *sorted(rng.randrange(total + 1) for _ in range(7)), total]
        wealth = [right - left for left, right in zip(cuts[:-1], cuts[1:], strict=True)]
        step("mixture", f"random:{index}", [1, rng.randint(1, 4095), k,
             rng.randrange(2 * Q + 1), rng.randrange(2 * Q + 1), 0, 0, 0, *wealth])
    rows, stopped = paired_paths(step, require)
    return finish_rejections(native, require, counts, rows, stopped)


def paired_paths(step, require):
    period = [F(1), F(-1)] * 9 + [F(1), F(1)]
    roster = [("positive-volatile", period, 1280),
              ("negative-volatile", [-x for x in period], 256),
              ("zero-alternating", [F(1), F(-1)], 256),
              ("positive-constant", [F(1, 10)], 256)]
    stopped_input, rows = None, []
    for label, values, horizon in roster:
        results = {}
        for kind in ("single", "mixture"):
            state = [1, 0, 8 * Q, 0, *([Q] * 8)] if kind == "mixture" else [1, 0, Q, 0]
            for index in range(horizon):
                y = observation(values[index % len(values)])
                words = ([1, state[1], 16, Q, y, 0, 0, 0, *state[4:]] if kind == "mixture"
                         else [1, state[1], state[2], 16, Q, y, 0, 0])
                state = step(kind, f"path:{label}:{index}", words)
                if state[3]:
                    if kind == "mixture":
                        stopped_input = [1, state[1], 16, Q, Q, 0, 0, 0, *state[4:]]
                    break
            results[kind] = dict(steps=state[1], reached=state[3], final_state=state)
        rows.append(dict(label=label, horizon=horizon,
                         original_period=[[x.numerator, x.denominator] for x in values], results=results))
    require(rows[0]["results"]["single"]["reached"] == 0
            and rows[0]["results"]["mixture"]["reached"] == 1, "proved volatile path contrast")
    require(all(row["results"][kind]["reached"] == 0 for row in rows[1:3]
                for kind in ("single", "mixture")), "fixed nonpositive paths")
    constant = rows[3]["results"]
    require(constant["single"]["reached"] == constant["mixture"]["reached"] == 1
            and constant["single"]["steps"] < constant["mixture"]["steps"], "retained mixture power cost")
    require(stopped_input is not None, "actual mixture stopped state")
    return rows, stopped_input


def finish_rejections(native, require, counts, path_rows, stopped_input):
    base = [1, 1, 16, Q, Q, 0, 0, 0, *([Q] * 8)]
    invalid = []
    fields = [(0, [0, 2, 2**64 - 1]), (1, [4096, 2**64 - 1]),
              (2, [0, 1, 2049, 2**64 - 1]), (3, [2*Q + 1, 2**64 - 1]),
              (4, [2*Q + 1, 2**64 - 1])]
    fields += [(i, [1, 2**64 - 1]) for i in range(5, 8)]
    fields += [(i, [8*MAX_K*Q + 1, 2**64 - 1]) for i in range(8, 16)]
    for index, values in fields:
        for value in values:
            words = base.copy()
            words[index] = value
            invalid.append((struct.pack("<16Q", *words), b"\x6d"*96, b""))
    for index in range(8, 16):
        for value in (Q - 1, Q + 1):
            words = base.copy()
            words[1], words[index] = 0, value
            invalid.append((struct.pack("<16Q", *words), b"\x6d"*96, b""))
    for wealth in ([0]*8, [Q+1]*8):
        words = [1, 0, 16, Q, Q, 0, 0, 0, *wealth]
        invalid.append((struct.pack("<16Q", *words), b"\x6d"*96, b""))
    for wealth in ([128*Q, *([0]*7)], [16*Q]*8, [8*MAX_K*Q]*8):
        words = [1, 1, 16, Q, Q, 0, 0, 0, *wealth]
        invalid.append((struct.pack("<16Q", *words), b"\x6d"*96, b""))
    invalid.append((struct.pack("<16Q", *stopped_input), b"\x6d"*96, b""))
    raw = struct.pack("<16Q", *base)
    invalid.extend((raw[:n], b"\x6d"*96, b"") for n in (0, 8, 120, 127))
    invalid.append((raw+b"x", b"\x6d"*96, b""))
    invalid.extend((raw, b"\x6d"*n, b"") for n in (0, 95, 97))
    invalid.append((raw, b"\x6d"*96, b"x"))
    for index, frame in enumerate(invalid):
        status, _ = native.invoke("mixture", f"reject:{index}", *frame)
        require(status == 0xFFFFFFFF, "invalid mixture frame must reject")
    counts["mixture:reject"] = len(invalid)
    require(counts["mixture:boundary"] == 2025 and counts["mixture:random"] == 256
            and len(invalid) == 66, "frozen finite case counts")
    require(native.calls == sum(counts.values()) <= 8192, "complete physical call accounting")
    return dict(case_counts=dict(counts), paths=path_rows,
                path_scope="fixed constructive mathematics, not Hepta benefit or independent E")
