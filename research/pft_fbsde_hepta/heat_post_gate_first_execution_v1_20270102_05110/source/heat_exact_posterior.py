"""Exact common-denominator posteriors, conditional on supplied dyadic gates."""
from .heat_contract_types import Model, ParsedUpdateTask, PosteriorBackend
from .heat_pipeline_interfaces import GateTable, GateTableBinding
from .heat_integer_budget import IntegerBudget, ArithmeticRefusal, largest_remainder
from .heat_word_posterior import RawCountResult


def _layout(model, budget):
    if type(model) is not Model or not 1 <= model.groups <= 16:
        raise ArithmeticRefusal("exact_input", "decoded model required")
    if not 1 <= len(model.components) <= 8 or not 1 <= model.rows <= 512:
        raise ArithmeticRefusal("exact_input", "model shape")
    if model.groups != (model.vocabulary_size - 1).bit_length():
        raise ArithmeticRefusal("exact_input", "alias map dimension")
    if type(model.readout_bits) is not int or not 2 <= model.readout_bits <= 128:
        raise ArithmeticRefusal("exact_input", "readout grid")
    qb = budget.shift(1, model.readout_bits)
    blocks, order = {}, []
    for s, component in enumerate(model.components):
        if len(component.factors) != model.groups:
            raise ArithmeticRefusal("exact_input", "component factors")
        for g, factor in enumerate(component.factors):
            if not 1 <= len(factor.centers) <= 32:
                raise ArithmeticRefusal("exact_input", "local basis shape")
            positions = []
            for k in range(len(factor.centers)):
                budget.charge("layout_row")
                positions.append(len(order))
                order.append((s, g, k))
                if len(order) > 512:
                    raise ArithmeticRefusal("exact_shape_budget", "latent rows")
            blocks[s, g] = tuple(positions)
    if tuple(order) != model.row_order or len(model.readout) != len(order):
        raise ArithmeticRefusal("exact_input", "canonical row order")
    if len(model.floor_numerators) != model.groups:
        raise ArithmeticRefusal("exact_input", "floor shape")
    for g, floor in enumerate(model.floor_numerators):
        budget.integer(floor, "floor", True)
        if not 0 < floor < qb // 2:
            raise ArithmeticRefusal("exact_input", "positive nondegenerate floor")
    for j, pair in enumerate(model.readout):
        if type(pair) is not tuple or len(pair) != 2:
            raise ArithmeticRefusal("exact_input", "readout pair")
        for value in pair:
            budget.integer(value, "readout", True)
        if budget.total(pair) != qb or min(pair) < model.floor_numerators[order[j][1]]:
            raise ArithmeticRefusal("exact_input", "readout simplex/floor")
    return blocks


def _gate_row(model, blocks, mixture, local, pg, budget):
    if type(mixture) is not tuple or len(mixture) != len(model.components):
        raise ArithmeticRefusal("exact_input", "mixture gate row")
    if type(local) is not tuple or len(local) != model.rows:
        raise ArithmeticRefusal("exact_input", "local gate row")
    qg = budget.shift(1, pg)
    for value in mixture + local:
        budget.integer(value, "gate numerator", True)
        if value > qg:
            raise ArithmeticRefusal("exact_input", "gate numerator range")
    if budget.total(mixture) != qg:
        raise ArithmeticRefusal("gate_simplex", "mixture")
    for positions in blocks.values():
        if budget.total(local[j] for j in positions) != qg:
            raise ArithmeticRefusal("gate_simplex", "local")


def _point(model, blocks, mixture, local, token, pg, pc, budget):
    _gate_row(model, blocks, mixture, local, pg, budget)
    if type(token) is not int or not 0 <= token < model.vocabulary_size:
        raise ArithmeticRefusal("exact_input", "token")
    terms = {}
    for (s, g), positions in blocks.items():
        terms[s, g] = tuple(budget.total(
            budget.mul(local[j], model.readout[j][u]) for j in positions)
            for u in (0, 1))
    aliases = [token]
    if token + model.vocabulary_size < 1 << model.groups:
        aliases.append(token + model.vocabulary_size)
    numerators = [[0, 0] for _ in range(model.rows)]
    denominator = 0
    for code in aliases:
        bits = tuple((code >> g) & 1 for g in range(model.groups))
        for s, mass in enumerate(mixture):
            budget.charge("alias_component")
            if mass == 0:
                continue
            chain = [terms[s, g][bits[g]] for g in range(model.groups)]
            prefix = [1]
            for value in chain:
                prefix.append(budget.mul(prefix[-1], value))
            suffix = [1] * (model.groups + 1)
            for g in range(model.groups - 1, -1, -1):
                suffix[g] = budget.mul(chain[g], suffix[g + 1])
            denominator = budget.add(denominator, budget.mul(mass, prefix[-1]))
            for g, u in enumerate(bits):
                for j in blocks[s, g]:
                    budget.charge("posterior_coordinate")
                    term = budget.mul(mass, local[j])
                    term = budget.mul(term, model.readout[j][u])
                    if g:
                        term = budget.mul(term, prefix[g])
                    if g + 1 < model.groups:
                        term = budget.mul(term, suffix[g + 1])
                    numerators[j][u] = budget.add(numerators[j][u], term)
    if denominator <= 0:
        raise ArithmeticRefusal("positive_token_probability", "zero alias denominator")
    saved = []
    for g in range(model.groups):
        weights = tuple(numerators[j][u]
                        for s in range(len(model.components))
                        for j in blocks[s, g] for u in (0, 1))
        saved.append(largest_remainder(weights, denominator, pc, budget))
    return tuple(saved)


def posterior_for_example(model, mixture, local, token, gate_bits,
                          posterior_bits, budget):
    budget.charge("posterior_api")
    for value in (gate_bits, posterior_bits):
        if type(value) is not int or not 0 <= value <= 256:
            raise ArithmeticRefusal("exact_input", "grid")
    return _point(model, _layout(model, budget), mixture, local, token,
                  gate_bits, posterior_bits, budget)


def _bind(task, gates, budget):
    if type(gates) is not GateTable or type(gates.binding) is not GateTableBinding:
        raise ArithmeticRefusal("exact_input", "gate table")
    binding = gates.binding
    if (binding.basis_sha256 != task.model.basis_sha256 or
            binding.encoder_sha256 != task.model.encoder_sha256 or
            binding.query_manifest_sha256 != task.dataset.artifact_sha256 or
            binding.training_time != task.training_time or
            binding.gate_bits != task.grids.gate_bits):
        raise ArithmeticRefusal("gate_binding", "basis/encoder/data/time/grid")
    ids = tuple(row.example_id for row in task.dataset.rows)
    if not 1 <= len(ids) <= 256 or gates.example_ids != ids:
        raise ArithmeticRefusal("gate_coverage", "complete ordered dataset")
    if (type(gates.mixture_numerators) is not tuple or
            type(gates.local_numerators) is not tuple or
            len(gates.mixture_numerators) != len(ids) or
            len(gates.local_numerators) != len(ids)):
        raise ArithmeticRefusal("gate_coverage", "gate row count")
    weight = budget.total(row.weight_numerator for row in task.dataset.rows)
    if weight <= 0 or weight != task.dataset.total_weight_numerator:
        raise ArithmeticRefusal("weight_binding", "positive complete raw weight")
    return ids


def produce_raw_counts(task, gates, work_limit=None):
    if type(task) is not ParsedUpdateTask:
        raise ArithmeticRefusal("exact_input", "decoded task")
    if task.backend.name is not PosteriorBackend.EXACT_COMMON_DENOMINATOR:
        raise ArithmeticRefusal("backend_binding", "exact_common_denominator required")
    if task.backend.parameters:
        raise ArithmeticRefusal("backend_binding", "exact backend has no parameters")
    allowed = task.limits.core_work_units if work_limit is None else work_limit
    if type(allowed) is not int or not 1 <= allowed <= task.limits.core_work_units:
        raise ArithmeticRefusal("exact_input", "work cap must not exceed task limit")
    budget = IntegerBudget(task.limits.core_temporary_bits, allowed)
    try:
        budget.charge("count_api")
        pg, pc = task.grids.gate_bits, task.grids.posterior_bits
        groups = task.model.groups
        exponent = (groups + 1) * pg + groups * task.model.readout_bits
        budget.bound(exponent + pc + 2, "exact posterior common denominator admission")
        weight_bits = task.dataset.total_weight_numerator.bit_length()
        budget.bound(pc + weight_bits + 1, "saved raw count admission")
        ids = _bind(task, gates, budget)
        # Conservative full record cap, before allocating the posterior tensor.
        digits = (pc + weight_bits + 2) // 3 + 2
        pdigits = (pc + 1) // 3 + 2
        positive = sum(row.weight_numerator > 0 for row in task.dataset.rows)
        estimate = (73728 + 136 * len(ids) + 8 * len(ids) * groups +
                    2 * task.model.rows * (digits + 4) +
                    2 * task.model.rows * positive * (pdigits + 4))
        if estimate > task.limits.document_bytes:
            raise ArithmeticRefusal("result_byte_budget", "saved-posterior admission")
        blocks = _layout(task.model, budget)
        counts = [[0, 0] for _ in range(task.model.rows)]
        saved = []
        for i, row in enumerate(task.dataset.rows):
            budget.integer(row.weight_numerator, "raw weight", True)
            if row.weight_numerator == 0:
                _gate_row(task.model, blocks, gates.mixture_numerators[i],
                          gates.local_numerators[i], pg, budget)
                saved.append(None)
                budget.charge("zero_weight_row")
                continue
            point = _point(task.model, blocks, gates.mixture_numerators[i],
                           gates.local_numerators[i], row.token, pg, pc, budget)
            saved.append(point)
            for g, vector in enumerate(point):
                at = 0
                for s in range(len(task.model.components)):
                    for j in blocks[s, g]:
                        for u in (0, 1):
                            contribution = budget.mul(row.weight_numerator, vector[at])
                            counts[j][u] = budget.add(counts[j][u], contribution)
                            at += 1
                if at != len(vector):
                    raise ArithmeticRefusal("posterior_shape", "factor vector coverage")
        maximum = budget.shift(task.dataset.total_weight_numerator, pc)
        for g in range(groups):
            actual = budget.total(value for j, pair in enumerate(counts)
                                  if task.model.row_order[j][1] == g for value in pair)
            if actual != maximum:
                raise ArithmeticRefusal("factor_mass", "Qc times raw Wnum")
        return RawCountResult(
            task.backend.name.value, task.artifact_sha256, task.model.artifact_sha256,
            task.model.basis_sha256, task.dataset.artifact_sha256,
            gates.binding.gate_table_sha256, ids, tuple(map(tuple, counts)),
            task.dataset.total_weight_numerator, pc, task.grids.weight_bits,
            tuple(saved), budget.record())
    except Exception as exc:
        exc.integer_accounting = budget.record()
        raise

