"""Independent Fraction node reference and complete 320-history laws; no model imports."""
from dataclasses import dataclass
from fractions import Fraction
import math

Q = 1 << 52
DENOMINATOR = Q ** 4
SHAPES = {"physical_p0": (10,), "physical_pt": (10, 10), "physical_pit": (10, 10),
          "baseline_actor_0": (10, 3), "baseline_actor_1": (10, 10, 3), "baseline_actor_2": (10, 3),
          "edited_actor_0": (10, 3), "edited_actor_1": (10, 10, 3), "edited_actor_2": (10, 3)}
FEATURE_SHAPES = {"0": (10, 96), "1": (10, 10, 96), "2": (10, 96)}


def require(condition, code):
    if not condition:
        raise ValueError(code)


@dataclass(frozen=True)
class ReferenceNode:
    p: tuple
    counts: tuple


def ceil_fraction(value):
    return -((-value.numerator) // value.denominator)


def reference_node(values):
    require(type(values) in (list, tuple) and len(values) in (3, 10)
            and all(type(v) is float and math.isfinite(v) and 0 <= v <= 1 for v in values), "node_values")
    raw = tuple(Fraction.from_float(v) for v in values)
    total = sum(raw)
    require(total > 0 and abs(total - 1) <= Fraction(1, 5_000_000_000_000), "node_total")
    p = tuple(v / total for v in raw)
    positive, cumulative, previous, counts = sum(v > 0 for v in p), Fraction(0), 0, []
    require(positive <= Q, "node_support_size")
    remaining = Q - positive
    for value in p:
        cumulative += value
        boundary = min(remaining, max(0, ceil_fraction(remaining * cumulative - Fraction(1, 2))))
        counts.append(int(value > 0) + boundary - previous)
        previous = boundary
    require(sum(counts) == Q and all((v > 0) == (n > 0) for v, n in zip(p, counts)), "node_cells")
    return ReferenceNode(p, tuple(counts))


def registry_from_arrays(arrays, row=None):
    registry = {}
    for name, shape in SHAPES.items():
        probability = arrays[name + "_probability"]
        counts = arrays[name + "_counts"]
        if row is not None:
            probability, counts = probability[row], counts[row]
        require(tuple(probability.shape) == tuple(counts.shape) == shape, "saved_node_shape:" + name)
        registry[name] = []
        for pv, cv in zip(probability.reshape(-1, shape[-1]), counts.reshape(-1, shape[-1])):
            ref = reference_node(tuple(float(v) for v in pv))
            require(tuple(int(v) for v in cv) == ref.counts, "saved_independent_cells:" + name)
            registry[name].append(ref)
    return registry


def history_law(registry, arm):
    require(arm in ("baseline", "edited") and set(registry) == set(SHAPES), "law_registry")
    for name, shape in SHAPES.items():
        require(len(registry[name]) == math.prod(shape[:-1]), "law_node_count:" + name)
        require(all(len(n.p) == len(n.counts) == shape[-1] for n in registry[name]), "law_node_width")
    initial = registry["physical_p0"][0]
    first, after_t, after_i = (registry[arm + "_actor_" + str(k)] for k in range(3))
    require(all(n.p[1] == n.counts[1] == 0 for n in after_t)
            and all(n.p[2] == n.counts[2] == 0 for n in after_i), "used_action_zero")
    probabilities, numerators = [None] * 320, [None] * 320

    def emit(index, steps):
        require(probabilities[index] is None and 2 <= len(steps) <= 4, "leaf_assignment")
        probability, numerator = Fraction(1), Q ** (4 - len(steps))
        for node, choice in steps:
            probability *= node.p[choice]
            numerator *= node.counts[choice]
        probabilities[index], numerators[index] = probability, numerator

    for i in range(10):
        root = ((initial, i),)
        for action in range(3):
            prefix = root + ((first[i], action),)
            if action == 0:
                emit(i, prefix)
            elif action == 1:
                for j in range(10):
                    text = prefix + ((registry["physical_pt"][i], j),)
                    for final_action, offset in ((0, 10), (2, 110)):
                        emit(offset + 10 * i + j, text + ((after_t[10 * i + j], final_action),))
            else:
                image = prefix + ((after_i[i], 0),)
                emit(210 + i, image)
                for j in range(10):
                    emit(220 + 10 * i + j, prefix + ((after_i[i], 1), (registry["physical_pit"][i], j)))
    require(all(v is not None and v >= 0 for v in probabilities) and sum(probabilities) == 1, "pstar_law_total")
    require(all(type(v) is int and 0 <= v <= DENOMINATOR for v in numerators)
            and sum(numerators) == DENOMINATOR, "qplus_law_total")
    require(all((p > 0) == (n > 0) for p, n in zip(probabilities, numerators)), "history_support")
    return tuple(probabilities), tuple(numerators)


def compare_laws(old, new):
    p, n = old
    q, m = new
    require(len(p) == len(n) == len(q) == len(m) == 320, "comparison_leaf_count")
    return {"pstar_tv": sum(abs(a - b) for a, b in zip(p, q)) / 2,
            "qplus_tv": Fraction(sum(abs(a - b) for a, b in zip(n, m)), 2 * DENOMINATOR),
            "changed_qplus_leaves": sum(a != b for a, b in zip(n, m)),
            "changed_pstar_leaves": sum(a != b for a, b in zip(p, q))}


def limbs(value):
    require(type(value) is int and 0 <= value <= DENOMINATOR, "law_integer_range")
    return tuple((value >> (64 * k)) & ((1 << 64) - 1) for k in range(4))


def fraction_hex(value):
    require(type(value) is Fraction, "fraction_output_type")
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}

