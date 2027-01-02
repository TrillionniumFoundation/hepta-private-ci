"""Independent wide-integer posterior oracle on supplied exact dyadic gates.

No Cartesian latent expansion and no producer/word-kernel imports. This is a
reference-objective oracle, not a proof that the gates enclose ideal Gaussians.
"""
from functools import cmp_to_key

from .heat_independent_budget import require_budget
from .heat_gate_reference_codec import validate_gate_reference


def factor_coordinates(model):
    groups = [[] for unused in range(model.groups)]
    for j, order in enumerate(model.row_order):
        groups[order[1]].extend(((j, 0), (j, 1)))
    return tuple(tuple(group) for group in groups)


def _row(task, gates, index, budget):
    b = require_budget(budget)
    model = task.model
    b.require(type(index) is int and 0 <= index < len(task.dataset.rows),
              "oracle_row_index", "index", "complete dataset index required")
    qg, qb = b.power_two(task.grids.gate_bits), b.power_two(model.readout_bits)
    product_grid = b.mul(qg, qb)
    mixture, local = gates.mixture_numerators[index], gates.local_numerators[index]
    positions = {(s, g): [] for s in range(len(model.components)) for g in range(model.groups)}
    for j, (s, g, unused_k) in enumerate(model.row_order):
        positions[s, g].append(j)
    totals = {}
    for key, row_ids in positions.items():
        totals[key] = tuple(b.total(b.mul(local[j], model.readout[j][u])
                                   for j in row_ids) for u in (0, 1))
        b.require(b.add(*totals[key]) == product_grid,
                  "oracle_factor_mass", "T", "local probability must normalize")
    label = task.dataset.rows[index].token
    aliases = tuple(code for code in (label, label + model.vocabulary_size)
                    if code < 1 << model.groups)
    b.require(1 <= len(aliases) <= 2, "oracle_aliases", "label", "binary-mod alias count")
    numerator, marginal = 0, [[0, 0] for _ in model.row_order]
    for code in aliases:
        bits = tuple((code >> g) & 1 for g in range(model.groups))
        for s in range(len(model.components)):
            chosen = tuple(totals[s, g][bits[g]] for g in range(model.groups))
            path = mixture[s]
            for value in chosen:
                path = b.mul(path, value)
            numerator = b.add(numerator, path)
            for g in range(model.groups):
                others = mixture[s]
                for h, value in enumerate(chosen):
                    if h != g:
                        others = b.mul(others, value)
                u = bits[g]
                for j in positions[s, g]:
                    term = b.mul(b.mul(others, local[j]), model.readout[j][u])
                    marginal[j][u] = b.add(marginal[j][u], term)
    exponent = (model.groups + 1) * task.grids.gate_bits + model.groups * model.readout_bits
    denominator = b.power_two(exponent)
    b.require(0 < numerator <= denominator, "oracle_token_probability", "N", "positive token mass")
    coordinates = factor_coordinates(model)
    for group in coordinates:
        b.require(b.total(marginal[j][u] for j, u in group) == numerator,
                  "oracle_posterior_mass", "M", "each full factor posterior sums to N")
    return {
        "example_id": task.dataset.rows[index].example_id,
        "token": label, "aliases": aliases,
        "token_numerator": numerator, "token_denominator_power": exponent,
        "posterior_numerators": tuple(tuple(row) for row in marginal),
        "posterior_denominator": numerator,
        "factor_coordinates": coordinates,
        "ideal_gaussian_source_verified": False,
        "scope": "conditional_on_supplied_dyadic_gate_rows",
    }


def exact_posterior_row(task, gates, index, budget):
    b = require_budget(budget)
    validate_gate_reference(task, gates)
    value = _row(task, gates, index, b)
    number_bits = sum(abs(x).bit_length() for row in value["posterior_numerators"] for x in row)
    b.reserve_evidence(4096 + number_bits // 3 + 32 * task.model.rows)
    return value


def exact_largest_remainder(numerators, denominator, grid_bits, budget):
    b = require_budget(budget)
    b.require(type(numerators) is tuple and 2 <= len(numerators) <= 1024,
              "oracle_factor_shape", "posterior", "bounded complete coordinate vector")
    b.integer(denominator)
    b.require(denominator > 0, "oracle_denominator", "posterior", "positive N")
    for x in numerators:
        b.integer(x)
        b.require(x >= 0, "oracle_probability", "M", "nonnegative numerator")
    b.require(b.total(numerators) == denominator,
              "oracle_posterior_mass", "M", "complete vector required")
    b.require(type(grid_bits) is int and 0 <= grid_bits <= 256,
              "oracle_grid", "posterior_bits", "profile grid")
    grid = b.power_two(grid_bits)
    pairs = tuple(b.divmod(b.mul(grid, x), denominator) for x in numerators)
    result = [row[0] for row in pairs]
    missing = b.sub(grid, b.total(result))
    b.require(0 <= missing < len(result), "oracle_remainder", "missing", "LR invariant")
    def order(a, c):
        compare = b.compare(pairs[c][1], pairs[a][1])
        return compare if compare else b.compare(a, c)
    if missing:
        b.start("remainder_sort")
        ranked = sorted(range(len(result)), key=cmp_to_key(order))
        b.finish("remainder_sort", None)
        for j in ranked[:missing]:
            result[j] = b.add(result[j], 1)
    b.require(b.total(result) == grid, "oracle_quantized_mass", "posterior", "exact Qc")
    return tuple(result)


def posterior_error_numerator(saved, numerators, denominator, grid_bits, budget):
    b = require_budget(budget)
    b.require(type(saved) is tuple and len(saved) == len(numerators),
              "oracle_factor_shape", "saved", "complete vector")
    grid = b.power_two(grid_bits)
    errors = []
    for z, exact in zip(saved, numerators):
        b.integer(z)
        b.require(0 <= z <= grid, "oracle_saved_probability", "z", "range")
        difference = b.sub(b.mul(z, denominator), b.mul(grid, exact))
        b.start("absolute")
        errors.append(b.finish("absolute", abs(difference)))
    b.require(b.total(saved) == grid, "oracle_saved_mass", "z", "exact Qc")
    return b.total(errors), b.mul(grid, denominator)


def backend_error_bound(task, factor_size, budget):
    """The declared output-error formula, independently checked against each row."""
    b = require_budget(budget)
    pc = task.grids.posterior_bits
    if task.backend.name.value == "exact_common_denominator":
        return b.ratio(factor_size, b.power_two(pc))
    parameters = dict(task.backend.parameters)
    b.require(set(parameters) == {"mantissa_bits", "sum_bits", "exponent_bits"},
              "oracle_backend_profile", "parameters", "closed downward profile")
    p, ps, eb = (parameters[k] for k in ("mantissa_bits", "sum_bits", "exponent_bits"))
    b.require(type(p) is int and 2 <= p <= 256 and type(ps) is int and 1 <= ps <= 256 and
              type(eb) is int and 2 <= eb <= 32,
              "oracle_backend_profile", "parameters", "proved mantissa/exponent ranges")
    exponent = max(p - 1, ps, pc)
    first = b.mul(2 * (2 * task.model.groups + 4), b.power_two(exponent - p + 1))
    second = b.mul(4 * factor_size, b.power_two(exponent - ps))
    third = b.mul(factor_size, b.power_two(exponent - pc))
    return b.ratio(b.add(b.add(first, second), third), b.power_two(exponent))
