"""Predeclared Q24-only numeric fixtures; no learning or task labels."""

from fractions import Fraction as F
import itertools
import random
import struct

from build import require
from check_support import (
    Q,
    S,
    half_up,
    integer_oracle,
    packed,
    reference_step,
    snapshot,
)


def boundary_cases(native):
    records = []
    for sign in [1, -1]:
        for offset in range(0, Q, 1024):
            state = [sign * (S - Q + x) for x in range(offset, offset + 1024)]
            native.step(
                f"i32_residues/{sign}/{offset}",
                [1] * 1024,
                [0] * 1024,
                state,
                [0] * 1024,
            )
    records.append({"case": "signed_high_i32_residues", "coordinates": 2 * Q})
    values = list(
        itertools.product(
            [-Q + 1, -Q // 2, -1, 0, 1, Q // 2, Q - 1],
            [-Q, -1, 0, 1, Q],
            [-S, -S // 2, -1, 0, 1, S // 2, S],
            [-S, -1, 0, 1, S],
        )
    )
    require(len(values) == 1225, "complete Cartesian fixture")
    for offset in range(0, len(values), 1024):
        a, b, state, inputs = map(
            list, zip(*values[offset : offset + 1024], strict=True)
        )
        native.step(f"cartesian/{offset}", a, b, state, inputs)
    records.append({"case": "cartesian_boundary", "coordinates": len(values)})
    rng = random.Random(2026121967)
    a = [rng.randint(-Q + 1, Q - 1) for _ in range(1024)]
    b = [rng.randint(-Q, Q) for _ in range(1024)]
    state = [rng.randint(-S, S) for _ in range(1024)]
    for step in range(2):
        inputs = [rng.randint(-S, S) for _ in range(1024)]
        state = native.step(f"seeded_width1024/{step}", a, b, state, inputs)
    records.append({"case": "seeded_width1024", "seed": 2026121967, "steps": 2})
    return records


def trajectory_parameters():
    return (
        [0, Q // 4, Q // 2, 3 * Q // 4, Q - 1, 1 - Q],
        [Q, -Q // 2, Q // 2, Q, Q, Q],
        [0, S // 2, -S, 1, Q // 2, -1],
    )


def input_at(step):
    return [
        ((79 * step + 31 * j) * (step + 7) * 4093) % (2 * S + 1) - S for j in range(6)
    ]


def main_trajectory(native):
    a, b, state = trajectory_parameters()
    reference, bounds = [F(x, S) for x in state], [F(0)] * 6
    snapshots, states, inputs_all, maximum = [], [], [], F(0)
    for step in range(1, 257):
        inputs = input_at(step)
        state = native.step(f"trajectory/{step}", a, b, state, inputs)
        reference, bounds, errors = reference_step(
            a, b, state, inputs, [F(x, S) for x in inputs], reference, bounds
        )
        maximum = max(maximum, *errors)
        states.append(state)
        inputs_all.append(inputs)
        if step in [1, 2, 8, 64, 256]:
            snapshots.append(snapshot(step, state, reference, errors, bounds))
    return (
        {
            "case": "six_coordinate_q24_trajectory",
            "steps": 256,
            "snapshots": snapshots,
            "maximum_error": str(maximum),
        },
        a,
        b,
        states,
        inputs_all,
    )


def counterexamples(native):
    records, snapshots = [], []
    a, b, state = [Q - 1], [0], [Q // 2]
    reference, bounds = [F(1, 2 * Q)], [F(0)]
    rho = F(Q - 1, Q)
    for step in range(1, 257):
        state = native.step(f"tight_bound/{step}", a, b, state, [0])
        reference, bounds, errors = reference_step(
            a, b, state, [0], [F(0)], reference, bounds
        )
        exact_error = F(1, 2 * Q) * (1 - rho**step)
        require(state == [Q // 2], "Q24 tight-bound native fixed state")
        require(errors == bounds == [exact_error], "Q24 tight geometric equality")
        if step in [1, 2, 8, 64, 256]:
            snapshots.append(snapshot(step, state, reference, errors, bounds))
    records.append({"case": "tight_bound", "steps": 256, "snapshots": snapshots})
    state = native.step("distinct_fixed_states/1", [Q - 1] * 2, [0] * 2, [0, 1], [0, 0])
    require(state == [0, 1], "two distinct native fixed states")
    records.append({"case": "distinct_fixed_states", "actual": state})
    a, b, state = [1 - Q] * 2, [0] * 2, [1, -1]
    reference, bounds = [F(1, S), F(-1, S)], [F(0)] * 2
    snapshots = []
    for step in range(1, 9):
        state = native.step(f"negative_cycle/{step}", a, b, state, [0, 0])
        require(state == [(-1) ** step, -((-1) ** step)], "native two-cycle")
        reference, bounds, errors = reference_step(
            a, b, state, [0, 0], [F(0), F(0)], reference, bounds
        )
        snapshots.append(snapshot(step, state, reference, errors, bounds))
    records.append({"case": "negative_cycle", "steps": 8, "snapshots": snapshots})
    for label, coefficient, initial, steps in [
        ("reset_reachable_positive", Q - 1, Q // 2, 16),
        ("reset_reachable_negative", 1 - Q, 1, 8),
    ]:
        a, b = [coefficient], [Q]
        state = native.step(label + "/reset", a, b, [S], [S], mode=1)
        state = native.step(label + "/initialize", a, b, state, [initial])
        require(state == [initial], "exact post-reset initialization")
        reference, bounds, snapshots = [F(initial, S)], [F(0)], []
        for step in range(1, steps + 1):
            state = native.step(f"{label}/{step}", a, b, state, [0])
            reference, bounds, errors = reference_step(
                a, b, state, [0], [F(0)], reference, bounds
            )
            expected = initial if coefficient > 0 else initial * (-1) ** step
            require(state == [expected], "reset-reachable counterexample")
            if coefficient > 0:
                require(errors == bounds, "reset-reachable tight bound")
            if step in [1, steps]:
                snapshots.append(snapshot(step, state, reference, errors, bounds))
        records.append(
            {"case": label, "zero_input_steps": steps, "snapshots": snapshots}
        )
    return records


def rational_inputs(native):
    a, b, state = trajectory_parameters()
    reference, bounds = [F(x, S) for x in state], [F(0)] * 6
    cycle = [
        F(-1),
        F(1),
        F(0),
        F(1, 3 * S),
        F(-1, 3 * S),
        F(1, 2 * S),
        F(-1, 2 * S),
        F(3, 2 * S),
        F(-3, 2 * S),
        F(1, 3),
        F(-2, 3),
    ]
    snapshots, exact_inputs, maximum = [], [], F(0)
    for step in range(1, 34):
        real = [cycle[(step - 1 + j) % len(cycle)] for j in range(6)]
        inputs = [half_up(u * S) for u in real]
        errors_in = [abs(F(q, S) - u) for q, u in zip(inputs, real, strict=True)]
        require(max(errors_in) <= F(1, 2 * S), "rational half-grid input bound")
        maximum = max(maximum, *errors_in)
        state = native.step(f"rational_inputs/{step}", a, b, state, inputs)
        reference, bounds, errors = reference_step(
            a, b, state, inputs, real, reference, bounds
        )
        exact_inputs.append(list(map(str, real)))
        if step in [1, 2, 8, 33]:
            snapshots.append(snapshot(step, state, reference, errors, bounds))
    return {
        "case": "rational_inputs",
        "steps": 33,
        "real_inputs": exact_inputs,
        "maximum_input_quantization_error": str(maximum),
        "snapshots": snapshots,
    }


def resets(native, a, b, final_state):
    for width in [1, 6, 1024]:
        state = [S if j % 2 == 0 else -S for j in range(width)]
        actual = native.step(
            f"reset_width/{width}",
            [Q - 1] * width,
            [Q] * width,
            state,
            [S] * width,
            mode=1,
        )
        require(actual == [0] * width, "exact reset at boundary width")
    state = native.step("trajectory_reset/1", a, b, final_state, input_at(257), mode=1)
    state = native.step("trajectory_reset/next_step", a, b, state, input_at(257))
    require(
        state == integer_oracle(a, b, [0] * 6, input_at(257)), "step after actual reset"
    )
    return {"case": "resets", "widths": [1, 6, 1024], "post_reset_state": state}


def invalid_cases():
    source = packed([-Q + 1, Q - 1, Q, -Q], "h")
    output = b"\x6d" * 8
    workspace = struct.pack("<QQ", 0, 2) + packed([-S, S, S, -S])
    for length in [0, 8, 15]:
        yield f"reject/header/{length}", source, output, workspace[:length]
    for mode in [2, 2**64 - 1]:
        yield (
            f"reject/mode/{mode}",
            source,
            output,
            struct.pack("<Q", mode) + workspace[8:],
        )
    for width in [0, 1025, 2**64 - 1]:
        if width <= 1025:
            changed = struct.pack("<QQ", 0, width) + bytes(8 * width)
            yield (
                f"reject/width/{width}",
                bytes(4 * width),
                b"\x6d" * (4 * width),
                changed,
            )
        else:
            changed = workspace[:8] + struct.pack("<Q", width) + workspace[16:]
            yield f"reject/width/{width}", source, output, changed
    for index, name in enumerate(["source", "output", "workspace"]):
        for delta in [-1, 1]:
            buffers = [source, output, workspace]
            buffers[index] = (
                buffers[index][:-1] if delta < 0 else buffers[index] + b"\0"
            )
            yield f"reject/length/{name}/{delta}", *buffers
    ranges = [
        ("a", 0, 0, "h", [-Q, Q, -32768, 32767]),
        ("b", 0, 4, "h", [-Q - 1, Q + 1]),
        ("state", 2, 16, "i", [-S - 1, S + 1, -(2**31), 2**31 - 1]),
        ("input", 2, 24, "i", [-S - 1, S + 1, -(2**31), 2**31 - 1]),
    ]
    for mode in [0, 1]:
        for name, buffer_index, offset, code, values in ranges:
            for coordinate in [0, 1]:
                for value in values:
                    buffers = [source, output, struct.pack("<Q", mode) + workspace[8:]]
                    raw = bytearray(buffers[buffer_index])
                    struct.pack_into(
                        "<" + code,
                        raw,
                        offset + struct.calcsize(code) * coordinate,
                        value,
                    )
                    buffers[buffer_index] = bytes(raw)
                    yield f"reject/{name}/{mode}/{coordinate}/{value}", *buffers
