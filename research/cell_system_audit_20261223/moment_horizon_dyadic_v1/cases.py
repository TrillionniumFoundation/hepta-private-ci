"""Fixed finite cases, constructed without calling any numeric oracle or HIA."""

from dataclasses import dataclass, replace
from itertools import product
import struct

from reference import B, K, VMAX, Frame, encode, index

ZERO = (0, 0, 0, 0, 0, 0, 0)
COSTS = ((0, 1), (41943, VMAX), (1, 1))
DISCOUNTS = ((0, 1), (1, 2), (1, 1))


@dataclass(frozen=True)
class Case:
    label: str
    group: str
    source: bytes
    output: bytes
    workspace: bytes
    kind: str
    equivalence_key: str | None = None


def kernel(model, q=None, amplitude=1):
    q = (1 if model in (0, 1) else 4) if q is None else q
    weights = [0] * 24

    def edge(source, target, event, z, value):
        weights[index(source, target, event, z)] = value

    if model == 0:
        edge(0, 0, 0, 0, q)
        edge(1, 1, 0, 0, q)
        visible = ((0, 0), (1, amplitude))
    elif model == 1:
        edge(0, 0, 2, 0, q)
        edge(1, 1, 0, 0, q)
        visible = ((0, 0), (1, amplitude))
    elif model == 2:
        if q != 4:
            raise ValueError("the declared merged-event kernel has denominator four")
        for source in range(2):
            edge(source, source, 0, 0, 2)
            edge(source, 1 - source, 1, 1, 1)
            edge(source, 1 - source, 2, 1, 1)
        visible = ((0, -amplitude), (1, amplitude))
    elif model == 3:
        if q != 4:
            raise ValueError("the declared cross-merge kernel has denominator four")
        edge(0, 1, 1, 0, 1)
        edge(0, 1, 2, 0, 1)
        edge(0, 0, 0, 1, 2)
        edge(1, 1, 0, 0, 2)
        edge(1, 0, 1, 1, 1)
        edge(1, 0, 2, 1, 1)
        visible = ((0, -amplitude), (0, amplitude))
    else:
        raise ValueError("four literal kernels")
    return q, visible, tuple(weights)


def roots():
    tag_a = ((1, 1, 1, 1, 1, 1, 1), (1, 0, 0, 0, 0, 0, 0))
    return (
        ("invalid", 1, ((1, 0, 0, 0, 0, 0, 0), ZERO), (0, 0, 0), 1),
        ("opposite", 1, ((1, 1, -1, 1, 1, 1, 1), ZERO), (1, -1, 1), 0),
        ("spread", 1, ((1, 1, 0, 1, 1, 0, 1), ZERO), (0, 0, 0), -1),
        ("presence", 1, ((2, 1, -1, 1, 1, 1, 1), ZERO), (-1, 1, 1), 1),
        ("tag_association_a", 2, tag_a, (1, 1, 1), 1),
        ("tag_association_b", 2, tuple(reversed(tag_a)), (1, 1, 1), 1),
        ("fractional", 1, ((3, 2, 1, 1, 2, -1, 1), (1, 1, -1, 1, 1, 0, 1)), (0, 1, 1), 0),
        ("mass16", 1, ((8, 4, 0, 4, 4, 0, 4), (8, 8, 8, 8, 8, -8, 8)), (1, -1, 1), -1),
    )


def frame_for(model, root, horizon, cost, discount, *, q=None, amplitude=1):
    _, scale, rows, actual, payload = root
    q, visible, weights = kernel(model, q, amplitude)
    return Frame(scale, horizon, q, *discount, *cost, actual, payload, visible, rows, weights)


def legal_case(label, group, frame, equivalence_key=None):
    return Case(label, group, encode(frame), b"\xa5" * 96, b"", "legal", equivalence_key)


def legal_cases():
    root_list = roots()
    for model, root_number, horizon, ci, gi in product(range(4), range(8), range(3), range(3), range(3)):
        frame = frame_for(model, root_list[root_number], horizon, COSTS[ci], DISCOUNTS[gi])
        yield legal_case(f"main/{model}/{root_number}/{horizon}/{ci}/{gi}", "main", frame)
    for model, ri, horizon, gamma, q, r in product((0, 1), (0, 4, 5, 7), range(3), (0, 1), (1, 2, 4), (1, 2)):
        frame = frame_for(model, root_list[ri], horizon, COSTS[1], (gamma * r, r), q=q)
        key = f"equivalent/{model}/{ri}/{horizon}/{gamma}"
        yield legal_case(f"{key}/{q}/{r}", "equivalent_representation", frame, key)
    l = K
    maximum = (
        ("points", l, ((8, 8, 8*l, 8*l*l, 8, -8*l, 8*l*l),
                        (8, 8, -8*l, 8*l*l, 8, 8*l, 8*l*l)), (l, -l, 1), l),
        ("spread", l, ((16, 16, 0, 16*l*l, 16, 0, 16*l*l), ZERO), (0, 0, 1), -l),
        ("fraction", l, ((16, 15, 1, 1, 15, -1, 1), ZERO), (l, l, 1), -l),
        ("sparse_valid", l, ((16, 1, l-1, (l-1)**2, 1, 1-l, (l-1)**2), ZERO), (-l, l, 1), l),
    )
    for ri, horizon, p, gi in product(range(4), range(3), (0, 41943, VMAX), range(3)):
        frame = frame_for(3, maximum[ri], horizon, (p, VMAX), DISCOUNTS[gi], amplitude=l)
        yield legal_case(f"maximum/{ri}/{horizon}/{p}/{gi}", "maximum_domain", frame)
    for sign, w, sf, sl, horizon in product((-1, 1), (3, 4), (1, 12), (1, 12), range(3)):
        root = ("hull", 2, ((w, 3, sign, sf, 3, -sign, sl), ZERO), (0, 0, 1), -sign)
        frame = frame_for(2, root, horizon, COSTS[1], (1, 1))
        yield legal_case(f"hull/{sign}/{w}/{sf}/{sl}/{horizon}", "fractional_hull", frame)
    for model, horizon, ci, gi in product(range(4), range(3), range(3), range(3)):
        root = ("zero", 1, (ZERO, ZERO), (0, 0, 1), 1)
        frame = frame_for(model, root, horizon, COSTS[ci], DISCOUNTS[gi])
        yield legal_case(f"zero/{model}/{horizon}/{ci}/{gi}", "zero_mass", frame)


def word_case(label, group, original, changes, *, gamma=None):
    words = list(struct.unpack("<54Q", original))
    if gamma is not None:
        words[4] = gamma
    for position, value in changes.items():
        words[position] = value
    return Case(label, group, struct.pack("<54Q", *words), b"\xa5" * 96, b"", "core_reject")


def rejection_cases():
    original = encode(frame_for(2, roots()[6], 2, COSTS[1], (1, 1)))
    raw = struct.unpack("<54Q", original)
    changes = (
        ("schema0", {0: 0}), ("schema2", {0: 2}), ("scale0", {1: 0}), ("scale2049", {1: K+1}),
        ("horizon3", {2: 3}), ("q0", {3: 0}), ("q3", {3: 3}), ("q8", {3: 8}),
        ("r0", {5: 0}), ("r3", {5: 3}), ("g_above_r", {4: 2}),
        ("cost_denominator0", {7: 0}), ("cost_denominator_large", {7: VMAX+1}),
        ("cost_numerator_large", {6: VMAX+1}),
        ("actual_first_low", {8: K-2}), ("actual_first_high", {8: K+2}),
        ("actual_latest_low", {9: K-2}), ("actual_latest_high", {9: K+2}),
        ("actual_valid2", {10: 2}), ("actual_invalid_nonzero", {10: 0}),
        ("current_payload_low", {11: K-2}), ("current_payload_high", {11: K+2}),
        ("observation0_16", {12: 16}), ("observation1_16", {14: 16}),
        ("duplicate_visible", {14: raw[12], 15: raw[13]}),
        ("reverse_visible", {12: raw[14], 13: raw[15], 14: raw[12], 15: raw[13]}),
        ("future_payload0_low", {13: K-2}), ("future_payload1_high", {15: K+2}),
        ("total_mass17", {16: 16}), ("tag_mass17", {16: 17}),
        ("valid_mass_above_tag", {17: 4, 20: 4}), ("paired_validity0", {20: 1}),
        ("invalid_nonzero_mean", {17: 0, 18: B+1, 19: 0, 20: 0, 21: B, 22: 0}),
        ("first_mean_low", {18: B-3}), ("first_mean_high", {18: B+3}),
        ("second_above_upper", {19: 3}), ("first_hull_below", {19: 0}), ("latest_hull_below", {22: 0}),
        ("zero_tag_nonzero_mean", {23: 0, 24: 0, 25: B+1, 26: 0, 27: 0, 28: B, 29: 0}),
        ("kernel_weight_above_q", {30: 5}), ("kernel_row0_zero", {i: 0 for i in range(30, 42)}),
        ("kernel_row0_below_q", {30: 1}), ("kernel_row1_above_q", {48: 3}),
        ("u64_max_mean", {18: (1 << 64)-1}), ("u64_max_kernel", {30: (1 << 64)-1}),
        ("paired_validity1", {27: 0}), ("second_tag_hull_below", {26: 0}),
    )
    for gamma in (1, 0):
        prefix = f"reject/gamma_base_{gamma}"
        shaped = bytearray(original)
        struct.pack_into("<Q", shaped, 32, gamma)
        source = bytes(shaped)
        for name, inp, out, workspace in (
            ("source431", source[:-1], b"\xa5"*96, b""),
            ("source433", source+b"\0", b"\xa5"*96, b""),
            ("output95", source, b"\xa5"*95, b""),
            ("output97", source, b"\xa5"*97, b""),
            ("workspace1", source, b"\xa5"*96, b"w"),
        ):
            yield Case(prefix+"/"+name, "reject_gamma_pairs", inp, out, workspace, "core_reject")
        for name, mutation in changes:
            yield word_case(prefix+"/"+name, "reject_gamma_pairs", original, mutation, gamma=gamma)
    zero = replace(frame_for(2, roots()[6], 2, COSTS[1], (0, 1)), rows=(ZERO, ZERO), actual=(0, 0, 1))
    source = encode(zero)
    for name, mutation in (
        ("q3", {3: 3}), ("r0", {5: 0}), ("observation16", {12: 16}),
        ("duplicate_visible", {14: raw[12], 15: raw[13]}),
        ("kernel_row_zero", {i: 0 for i in range(30, 42)}), ("future_payload_low", {13: K-2}),
        ("actual_invalid_nonzero", {8: K+1, 10: 0}), ("valid_above_zero_mass", {17: 1, 20: 1}),
    ):
        yield word_case("reject/zero_mass/"+name, "reject_zero_mass", source, mutation)
    for name, inp, out, workspace in (
        ("source513", original+b"\0"*(513-len(original)), b"\xa5"*96, b""),
        ("output513", original, b"\xa5"*513, b""),
        ("workspace513", original, b"\xa5"*96, b"w"*513),
    ):
        yield Case("wrapper/"+name, "wrapper_extent", inp, out, workspace, "abi_extent")


def all_cases():
    yield from legal_cases()
    yield from rejection_cases()
