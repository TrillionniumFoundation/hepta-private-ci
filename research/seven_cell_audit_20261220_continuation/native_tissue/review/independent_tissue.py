"""Exact retained-trajectory reconstruction; no production imports or native calls."""

import hashlib
import json
import struct
from fractions import Fraction

S = 2**24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def round_integer(value):
    shifted = value + Fraction(1, 2)
    return shifted.numerator // shifted.denominator


def fraction(value):
    require(set(value) == {"numerator", "denominator"}, "retained fraction fields")
    denominator = int(value["denominator"])
    require(denominator > 0, "positive retained denominator")
    return Fraction(int(value["numerator"]), denominator)


def initial(protocol):
    pattern = protocol["initial_axis_pattern"]
    first = [[S * x for x in pattern[i % len(pattern)]] for i in range(7)]
    require(all(sum(x * x for x in h) == S * S for h in first), "unit initial states")
    return {"positive": first, "negative": [[-x for x in h] for h in first]}


def source_word(protocol, role, step, node=0, coordinate=0):
    raw = json.dumps(
        {
            "namespace": protocol["namespace"],
            "role": role,
            "step": step,
            "node": node,
            "coordinate": coordinate,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "little")


def check_retained_inputs(protocol, inputs):
    require(inputs["schema"] == "hepta.native-tissue-inputs.v1", "input schema")
    require(len(inputs["frames"]) == 64, "64 retained frames")
    for step, frame in enumerate(inputs["frames"]):
        require(
            frame["step"] == step and frame["hop"] == (1 if step < 32 else 2),
            "predeclared graph schedule",
        )
        require(
            frame["ticks"] == 64 + source_word(protocol, "ticks", step) % 449,
            "retained time matches fixed namespace",
        )
        expected = [
            [
                source_word(protocol, "external", step, i, j) % 257 - 128
                for j in range(2)
            ]
            for i in range(7)
        ]
        require(frame["external_q12"] == expected, "retained forcing matches namespace")


def local_reference(old, frame, protocol):
    """Physical-Fraction coupling and explicit inverse differ from row elimination."""
    dt = Fraction(frame["ticks"], 256)
    parameters, output = [], []
    for i in range(7):
        previous, following = old[(i - frame["hop"]) % 7], old[(i + frame["hop"]) % 7]
        ex, ey = frame["external_q12"][i]
        ux = (
            Fraction(ex, 4096)
            + Fraction(previous[0], 8 * S)
            + Fraction(following[1], 16 * S)
        )
        uy = (
            Fraction(ey, 4096)
            + Fraction(previous[1], 8 * S)
            - Fraction(following[0], 16 * S)
        )
        drive = [round_integer(x * 4096) for x in (ux, uy)]
        lam, omega = protocol["damping_q8"][i], protocol["rotation_q8"][i]
        parameters.append([lam, omega, *drive])
        a, b = 1 + dt * Fraction(lam, 256), dt * Fraction(omega, 256)
        rx = Fraction(old[i][0], S) + dt * Fraction(drive[0], 4096)
        ry = Fraction(old[i][1], S) + dt * Fraction(drive[1], 4096)
        exact = [
            (a * rx - b * ry) / (a * a + b * b),
            (b * rx + a * ry) / (a * a + b * b),
        ]
        output.append([round_integer(x * S) for x in exact])
    return parameters, output


def native_pair(before, after, number, label, old, parameters, expected, ticks):
    require(
        before["event"] == "before"
        and after["event"] == "after"
        and before["call"] == after["call"] == number
        and before["label"] == label
        and before["rejection"] is False,
        "native journal event identity",
    )
    source = b"".join(struct.pack("<ii", *h) for h in old)
    workspace = struct.pack("<QQ", ticks, 7) + b"".join(
        struct.pack("<Hhhh", *p) for p in parameters
    )
    output = b"".join(struct.pack("<ii", *h) for h in expected)
    require(
        before["buffers_hex"] == [source.hex(), (b"\x6d" * 56).hex(), workspace.hex()],
        "actual submitted source and coupling parameters",
    )
    require(
        after["buffers_hex"] == [source.hex(), output.hex(), workspace.hex()]
        and after["status"] == 56
        and after["guards_intact"] is True,
        "exact Fraction output and unchanged input/workspace",
    )
    require(
        type(after["elapsed_ns"]) is int and after["elapsed_ns"] >= 0,
        "retained native nanosecond counter",
    )
    return after["elapsed_ns"]


def replay_half(stage, records, calls, frames, protocol, states, allowance, clock):
    require(len(records) == 32 and len(calls) == 128, "half record counts")
    native_ns, maximum_radius, maximum_gap = 0, 0, 0
    for position, (record, frame) in enumerate(zip(records, frames, strict=True)):
        require(
            record["frame"] == frame and record["before"] == states, "old-state chain"
        )
        updated = {}
        for offset, name in enumerate(("positive", "negative")):
            parameters, expected = local_reference(states[name], frame, protocol)
            number = 2 * position + offset + 1
            before, after = calls[2 * number - 2 : 2 * number]
            native_ns += native_pair(
                before,
                after,
                number,
                f"{stage}:{frame['step']}:{name}",
                states[name],
                parameters,
                expected,
                frame["ticks"],
            )
            drive = record["drives"][name]
            require(
                drive["parameters"] == parameters and drive["denominator"] == 65536,
                "retained drive values and scale",
            )
            require(len(drive["numerators"]) == 7, "seven retained numerator pairs")
            for i, pair in enumerate(drive["numerators"]):
                previous = states[name][(i - frame["hop"]) % 7]
                following = states[name][(i + frame["hop"]) % 7]
                ex, ey = frame["external_q12"][i]
                require(
                    pair
                    == [
                        65536 * ex + 2 * previous[0] + following[1],
                        65536 * ey + 2 * previous[1] - following[0],
                    ],
                    "retained integer coupling derivation",
                )
            radius = max(sum(x * x for x in h) for h in expected)
            require(radius <= (2 * S) ** 2, "every node remains inside radius two")
            maximum_radius = max(maximum_radius, radius)
            updated[name] = expected
        states = updated
        require(record["after"] == states, "frame states equal independent reference")
        ticks = frame["ticks"]
        allowance = (
            Fraction(4096 + 3 * ticks, 4096 + 8 * ticks) * allowance
            + Fraction(2 * ticks, 512 + ticks) * Fraction(3, 8192)
            + Fraction(3, 2 * S)
        )
        gap = max(
            sum((x - y) ** 2 for x, y in zip(a, b, strict=True))
            for a, b in zip(states["positive"], states["negative"], strict=True)
        )
        require(Fraction(gap, S * S) <= allowance**2, "exact paired-error allowance")
        require(
            int(record["paired_gap_squared_q48"]) == gap
            and fraction(record["paired_allowance"]) == allowance,
            "retained exact bound",
        )
        clock += ticks
        require(record["clock_ticks"] == clock, "absolute Q8 clock")
        maximum_gap = max(maximum_gap, gap)
    return (
        states,
        allowance,
        clock,
        {
            "native_calls": 64,
            "cell_updates": 448,
            "output_coordinates": 896,
            "paired_bound_checks": 32,
            "native_ns": native_ns,
            "maximum_radius_squared_q48": str(maximum_radius),
            "maximum_paired_gap_squared_q48": str(maximum_gap),
            "final_paired_gap_squared_q48": str(gap),
        },
    )
