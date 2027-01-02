"""Freeze carry-state workloads using arbitrary-precision direct products."""

import argparse
import hashlib
import json
import random
from pathlib import Path

Q = 1 << 16
MAX_D = 1 << 20
INVALID = 1 << 62
U64_MAX = (1 << 64) - 1


def carry_step(state, x_offset, delta_offset, bet_index, inverse_alpha):
    if not (0 <= bet_index <= 3 and 2 <= inverse_alpha <= MAX_D
            and 0 <= x_offset <= 2 * Q and 0 <= delta_offset <= 2 * Q):
        return INVALID
    denominator = 1 << (17 + bet_index)
    bound = 4 * inverse_alpha * Q * denominator
    if not 0 <= state <= bound:
        return INVALID
    numerator = denominator + x_offset - delta_offset
    return min(bound, state * numerator // denominator)


def carry_crossing(s0, s1, s2, s3, inverse_alpha, already_crossed):
    if not (2 <= inverse_alpha <= MAX_D and already_crossed in (0, 1)):
        return INVALID
    states = (s0, s1, s2, s3)
    if any(not 0 <= state <= 4 * inverse_alpha * Q * (1 << (17 + k))
           for k, state in enumerate(states)):
        return INVALID
    total = sum(state * (1 << (3 - k)) for k, state in enumerate(states))
    threshold = 4 * inverse_alpha * Q * (1 << 20)
    return int(bool(already_crossed) or total >= threshold)


def freeze(name, arguments, oracle):
    return {
        "schema": "hepta.hia.agent.workload.v1",
        "warmup_iterations": 0,
        "repetitions": 1,
        "cases": [{"function": name, "arguments": list(values),
                   "expected": {"status": "returned", "values": [oracle(*values)]}}
                  for values in arguments],
    }


def workloads():
    step_args = []
    cross_args = []
    for inverse_alpha in (2, 20, MAX_D):
        for k in range(4):
            denominator = 1 << (17 + k)
            bound = 4 * inverse_alpha * Q * denominator
            for x_offset, delta_offset in ((0, 2 * Q), (Q, Q), (2 * Q, 0), (Q + 1, Q)):
                for state in (0, 1, denominator - 1, denominator, Q * denominator,
                              bound - 1, bound):
                    step_args.append((state, x_offset, delta_offset, k, inverse_alpha))
    for k in range(4):
        state = Q * (1 << (17 + k))
        for _ in range(16):
            arguments = (state, Q + 1, Q, k, 20)
            step_args.append(arguments)
            state = carry_step(*arguments)
    for inverse_alpha in (2, 3, 20, MAX_D):
        bounds = [4 * inverse_alpha * Q * (1 << (17 + k)) for k in range(4)]
        states = [(0, 0, 0, 0), tuple(Q * (1 << (17 + k)) for k in range(4)),
                  tuple(bounds), (bounds[0] - 1, 0, 0, 7), (bounds[0] - 1, 0, 0, 8)]
        for k in range(4):
            single = [0] * 4
            single[k] = bounds[k]
            states.append(tuple(single))
            single[k] -= 1
            states.append(tuple(single))
        for state in states:
            for previous in (0, 1):
                cross_args.append((*state, inverse_alpha, previous))
    state = tuple(Q * (1 << (17 + k)) for k in range(4))
    for _ in range(16):
        cross_args.append((*state, 20, 0))
        state = tuple(carry_step(s, Q + 1, Q, k, 20) for k, s in enumerate(state))
    # A known limitation: after a sufficiently negative prefix, tiny gains still stall.
    for k, state in enumerate((0, 0, 0, 4582)):
        step_args.append((state, Q + 1, Q, k, 20))
    cross_args.append((0, 0, 0, 4582, 20, 0))
    for index, bad_values in (
        (0, (4 * 20 * Q * (1 << 17) + 1, U64_MAX)),
        (1, (2 * Q + 1, U64_MAX)), (2, (2 * Q + 1, U64_MAX)),
        (3, (4, U64_MAX)), (4, (0, 1, MAX_D + 1, U64_MAX)),
    ):
        for bad in bad_values:
            args = [Q * (1 << 17), Q, Q, 0, 20]
            args[index] = bad
            step_args.append(tuple(args))
    for index in range(6):
        bad_values = ((0, 1, MAX_D + 1, U64_MAX) if index == 4
                      else (2, U64_MAX) if index == 5
                      else (4 * 20 * Q * (1 << (17 + index)) + 1, U64_MAX))
        for bad in bad_values:
            args = [Q * (1 << (17 + k)) for k in range(4)] + [20, 0]
            args[index] = bad
            cross_args.append(tuple(args))
    step_args = list(dict.fromkeys(step_args))
    cross_args = list(dict.fromkeys(cross_args))
    rng = random.Random(202701024769)
    while len(step_args) < 512:
        inverse_alpha = rng.choice((2, 3, 20, 100, MAX_D))
        k = rng.randrange(4)
        args = (rng.randrange(4 * inverse_alpha * Q * (1 << (17 + k)) + 1),
                rng.randrange(2 * Q + 1), rng.randrange(2 * Q + 1), k, inverse_alpha)
        if args not in step_args:
            step_args.append(args)
    while len(cross_args) < 384:
        inverse_alpha = rng.choice((2, 3, 20, 100, MAX_D))
        state = [rng.randrange(4 * inverse_alpha * Q * (1 << (17 + k)) + 1)
                 for k in range(4)]
        args = (*state, inverse_alpha, rng.randrange(2))
        if args not in cross_args:
            cross_args.append(args)
    assert len(step_args) == 512 and len(cross_args) == 384
    return {
        "carry_step.workload.json": freeze("rsi_carry_step", step_args, carry_step),
        "carry_crossing.workload.json": freeze("rsi_carry_crossing", cross_args, carry_crossing),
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
