"""Exactly the predeclared small-grid, boundary, LCG and rejection frames."""

from itertools import product
import json
from pathlib import Path
import struct

from reference import B, K


def frame(scale, moments, actual, payload, cost):
    mass, vf, mf, sf, vl, ml, sl = moments
    first, latest, valid = actual
    return struct.pack("<15Q", 1, scale, mass, vf, B + mf, sf, vl, B + ml, sl,
                       *cost, K + first, K + latest, valid, K + payload)


def moments(atoms):
    result = [0] * 7
    for weight, (first, latest, valid) in atoms:
        for index, value in enumerate((1, valid, first, first * first, valid, latest, latest * latest)):
            result[index] += weight * value
    return tuple(result)


def small(group):
    actuals = [(0, 0, 0)] + [(a, b, 1) for a, b in product((-1, 0, 1), repeat=2)]
    for mass in group["W"]:
        for valid in range(mass + 1):
            slots = [(m, s) for m in range(-valid, valid + 1) for s in range(abs(m), valid + 1)]
            for (mf, sf), (ml, sl), actual, payload, cost in product(
                    slots, slots, actuals, group["payload"], group["cost_pairs"]):
                yield frame(1, (mass, valid, mf, sf, valid, ml, sl), actual, payload, cost)


def boundary(group):
    for scale in group["L"]:
        choices = [(0, 0, 0)] + [(a, b, 1) for a, b in product((-scale, scale), repeat=2)]
        for mass, ideal, actual, payload, cost in product(
                group["W"], choices, choices, (-scale, scale), group["cost_pairs"]):
            yield frame(scale, moments(((mass, ideal),)), actual, payload, cost)


def fixed_lcg(group):
    state = group["seed"]

    def draw():
        nonlocal state
        state = (1664525 * state + 1013904223) % (1 << 32)
        return state >> 16

    for _ in range(group["count"]):
        scale, mass = group["L_choices"][draw() % 4], group["W_choices"][draw() % 4]
        weights, remaining = [], mass
        for _ in range(3):
            weight = draw() % (remaining + 1)
            weights.append(weight)
            remaining -= weight
        weights.append(remaining)
        states = [(0, 0, 0)]
        for _ in range(3):
            states.append((draw() % (2 * scale + 1) - scale,
                           draw() % (2 * scale + 1) - scale, 1))
        valid = draw() % 2
        first, latest = draw() % (2 * scale + 1) - scale, draw() % (2 * scale + 1) - scale
        actual = (first, latest, valid) if valid else (0, 0, 0)
        payload = draw() % (2 * scale + 1) - scale
        cost = group["cost_pairs"][draw() % 6]
        yield frame(scale, moments(zip(weights, states, strict=True)), actual, payload, cost)


def hull_endpoints(group):
    for scale, valid, sign, endpoint in product(group["L"], group["V"], group["sign"], (0, 1)):
        mean = sign * (valid + 1)
        second = valid + 3 if endpoint == 0 else scale * scale * valid
        values = (valid + 1, valid, mean, second, valid, -mean, second)
        yield frame(scale, values, (-sign * scale, sign * scale, 1), sign * scale, group["cost_pair"])


def qualify(native, require):
    protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())
    counts = {}
    factories = (small, boundary, fixed_lcg, hull_endpoints)
    for group, factory in zip(protocol["legal_groups"], factories, strict=True):
        count = 0
        for count, source in enumerate(factory(group), 1):
            native.invoke(f"{group['label']}.{count}", source, bytes([0xA5]) * 64, b"", legal=True)
        require(count == group["count"], "predeclared legal group count")
        counts[group["label"]] = count
    for case in protocol["reject_cases"]:
        words = dict(protocol["reject_base_words"])
        words.update(case["changes"])
        source = struct.pack("<15Q", *(words[name] for name in protocol["wire"]["input_fields"]))
        size = case.get("input_bytes", 120)
        source = (source + bytes(max(0, size - len(source))))[:size]
        output = bytes([0xA5]) * case.get("output_bytes", 64)
        workspace = bytes([0xB3]) * case.get("workspace_bytes", 0)
        native.invoke("reject." + case["label"], source, output, workspace, legal=False)
    counts["reject"] = len(protocol["reject_cases"])
    require(sum(counts.values()) == protocol["planned_counts"]["native_calls"], "predeclared total")
    return dict(case_groups=counts, predeclared_counts=protocol["planned_counts"])
