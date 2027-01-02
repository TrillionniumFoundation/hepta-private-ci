"""Freeze exact integer expected values for the two HIA native entrypoints."""

import argparse
import hashlib
import json
import random
from pathlib import Path

Q = 1 << 16
MAX_D = 1 << 20
INVALID = 1 << 62
U64_MAX = (1 << 64) - 1


def capital_step(capital, x_offset, delta_offset, bet_index, inverse_alpha):
    if not (
        2 <= inverse_alpha <= MAX_D
        and 0 <= capital <= 4 * inverse_alpha * Q
        and 0 <= x_offset <= 2 * Q
        and 0 <= delta_offset <= 2 * Q
        and 0 <= bet_index <= 3
    ):
        return INVALID
    denominator = 1 << (17 + bet_index)
    numerator = denominator + x_offset - delta_offset
    return min(4 * inverse_alpha * Q, capital * numerator // denominator)


def crossing(c0, c1, c2, c3, inverse_alpha, already_crossed):
    if not (
        2 <= inverse_alpha <= MAX_D
        and already_crossed in (0, 1)
        and all(0 <= c <= 4 * inverse_alpha * Q for c in (c0, c1, c2, c3))
    ):
        return INVALID
    return int(bool(already_crossed) or c0 + c1 + c2 + c3 >= 4 * inverse_alpha * Q)


def freeze_cases(name, arguments, reference):
    return {
        "schema": "hepta.hia.agent.workload.v1",
        "warmup_iterations": 0,
        "repetitions": 1,
        "cases": [
            {"function": name, "arguments": list(values),
             "expected": {"status": "returned", "values": [reference(*values)]}}
            for values in arguments
        ],
    }


def workloads():
    step_args = []
    cross_args = []
    for inverse_alpha in (2, 3, 20, MAX_D):
        cap = 4 * inverse_alpha * Q
        for index in range(4):
            for x_offset, delta_offset in ((0, 2 * Q), (Q, Q), (2 * Q, 0)):
                for capital in (0, 1, Q, cap - 1, cap):
                    step_args.append((capital, x_offset, delta_offset, index, inverse_alpha))
        for state in ((0, 0, 0, 0), (Q, Q, Q, Q), (cap - 1, 0, 0, 0),
                      (cap, 0, 0, 0), (cap - 1, 1, 0, 0), (cap, cap, cap, cap)):
            for previous in (0, 1):
                cross_args.append((*state, inverse_alpha, previous))
    for index, bad_values in (
        (0, (4 * 20 * Q + 1, U64_MAX)),
        (1, (2 * Q + 1, U64_MAX)),
        (2, (2 * Q + 1, U64_MAX)),
        (3, (4, U64_MAX)),
        (4, (0, 1, MAX_D + 1, U64_MAX)),
    ):
        for bad in bad_values:
            arguments = [Q, Q, Q, 0, 20]
            arguments[index] = bad
            step_args.append(tuple(arguments))
    for index in range(6):
        bad_values = ((0, 1, MAX_D + 1, U64_MAX) if index == 4
                      else (2, U64_MAX) if index == 5 else (4 * 20 * Q + 1, U64_MAX))
        for bad in bad_values:
            arguments = [Q, Q, Q, Q, 20, 0]
            arguments[index] = bad
            cross_args.append(tuple(arguments))
    rng = random.Random(202701024768)
    while len(step_args) < 512:
        inverse_alpha = rng.choice((2, 3, 20, 100, MAX_D))
        step_args.append((rng.randrange(4 * inverse_alpha * Q + 1),
                          rng.randrange(2 * Q + 1), rng.randrange(2 * Q + 1),
                          rng.randrange(4), inverse_alpha))
    while len(cross_args) < 512:
        inverse_alpha = rng.choice((2, 3, 20, 100, MAX_D))
        cap = 4 * inverse_alpha * Q
        state = [rng.randrange(cap + 1) for _ in range(4)]
        cross_args.append((*state, inverse_alpha, rng.randrange(2)))
    return {
        "capital_step.workload.json": freeze_cases("rsi_capital_step", step_args, capital_step),
        "crossing.workload.json": freeze_cases("rsi_crossing", cross_args, crossing),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, data in workloads().items():
        encoded = (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()
        (args.output / name).write_bytes(encoded)
        manifest[name] = {"sha256": hashlib.sha256(encoded).hexdigest(),
                          "cases": len(data["cases"]), "bytes": len(encoded)}
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
