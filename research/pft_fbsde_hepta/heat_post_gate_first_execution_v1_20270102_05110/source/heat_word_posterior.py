"""Conditional post-gate posterior producer; no ideal-Gaussian or native claim."""
from dataclasses import dataclass

from .heat_contract_types import Model, ParsedUpdateTask, PosteriorBackend
from .heat_pipeline_interfaces import GateTable
from .heat_word_arithmetic import (
    Word, WordProfile, WordBudget, WordRefusal, normalize, multiply, add,
    quantize_words,
)


@dataclass(frozen=True)
class RawCountResult:
    backend: str
    task_sha256: str
    parent_sha256: str
    basis_sha256: str
    dataset_sha256: str
    gate_table_sha256: str
    covered_example_ids: tuple
    count_numerators: tuple
    total_weight_numerator: int
    posterior_bits: int
    weight_bits: int
    saved_posteriors: tuple
    accounting: dict
    scope: str = "conditional_on_supplied_dyadic_gate_rows"
    ideal_gaussian_source_verified: bool = False
    numeric_precision_plan_verified: bool = False
    native_execution: bool = False


def word_profile_for_task(task):
    if type(task) is not ParsedUpdateTask:
        raise WordRefusal("word_input", "decoded update task required")
    if task.backend.name is not PosteriorBackend.DOWNWARD_DYADIC:
        raise WordRefusal("backend_mismatch", "downward_dyadic required")
    parameters = dict(task.backend.parameters)
    if set(parameters) != {"mantissa_bits", "sum_bits", "exponent_bits"}:
        raise WordRefusal("word_input", "incomplete word parameters")
    dimensions = [2 * sum(len(component.factors[g].masses)
                          for component in task.model.components)
                  for g in range(task.model.groups)]
    return WordProfile(parameters["mantissa_bits"], parameters["exponent_bits"],
                       task.grids.gate_bits, task.grids.readout_bits,
                       task.model.groups, parameters["sum_bits"],
                       task.grids.posterior_bits, max(dimensions),
                       task.limits.core_temporary_bits)


def _prepare_model(model, budget):
    if type(model) is not Model:
        raise WordRefusal("word_input", "decoded Model required")
    g, s = model.groups, len(model.components)
    if not 1 <= g <= 16 or not 1 <= s <= 8 or not 1 <= model.rows <= 512:
        raise WordRefusal("shape_budget", "model layout")
    if budget.profile.groups != g or budget.profile.readout_bits != model.readout_bits:
        raise WordRefusal("profile_mismatch", "model G or readout grid")
    if type(model.vocabulary_size) is not int or (model.vocabulary_size - 1).bit_length() != g:
        raise WordRefusal("token_map", "G must be ceil(log2 V)")
    if len(model.floor_numerators) != g:
        raise WordRefusal("readout_floor", "one floor per factor")
    blocks = [[[] for _ in range(g)] for _ in range(s)]
    order = []
    for cs, component in enumerate(model.components):
        if len(component.factors) != g:
            raise WordRefusal("shape_budget", "component factors")
        for cg, factor in enumerate(component.factors):
            if not 1 <= len(factor.masses) <= 32:
                raise WordRefusal("shape_budget", "local latent count")
            for k in range(len(factor.masses)):
                budget.charge("layout_row")
                blocks[cs][cg].append(len(order))
                order.append((cs, cg, k))
                if len(order) > 512:
                    raise WordRefusal("shape_budget", "total latent rows")
    if tuple(order) != model.row_order or len(model.readout) != len(order):
        raise WordRefusal("row_order", "canonical (s,g,k) layout required")
    grid, readout = 1 << model.readout_bits, []
    for position, pair in enumerate(model.readout):
        if type(pair) is not tuple or len(pair) != 2:
            raise WordRefusal("readout_shape", "integer pair")
        floor = model.floor_numerators[order[position][1]]
        if type(floor) is not int or not 0 < floor < grid // 2:
            raise WordRefusal("readout_floor", "invalid positive binary floor")
        total = 0
        for value in pair:
            budget.checked_integer(value, "readout")
            if not floor <= value <= grid:
                raise WordRefusal("readout_floor", "coordinate outside floor simplex")
            total = budget.add(total, value)
        if total != grid:
            raise WordRefusal("readout_mass", "integer pair must sum to QB")
        readout.append(tuple(normalize(x, -model.readout_bits, budget) for x in pair))
    return tuple(tuple(tuple(block) for block in row) for row in blocks), tuple(readout)


def _check_gate_row(model, blocks, mixture, local, budget):
    if type(mixture) is not tuple or len(mixture) != len(model.components):
        raise WordRefusal("gate_shape", "mixture row")
    if type(local) is not tuple or len(local) != model.rows:
        raise WordRefusal("gate_shape", "local flattened row")
    grid, total = 1 << budget.profile.gate_bits, 0
    for value in mixture:
        budget.checked_integer(value, "mixture_numerator")
        if value > grid:
            raise WordRefusal("gate_mass", "mixture coordinate exceeds Qg")
        total = budget.add(total, value)
    if total != grid:
        raise WordRefusal("gate_mass", "mixture row must sum to Qg")
    for component in blocks:
        for block in component:
            total = 0
            for index in block:
                value = local[index]
                budget.checked_integer(value, "local_numerator")
                if value > grid:
                    raise WordRefusal("gate_mass", "local coordinate exceeds Qg")
                total = budget.add(total, value)
            if total != grid:
                raise WordRefusal("gate_mass", "local latent row must sum to Qg")


def _point(model, blocks, readout, mixture, local, token, budget):
    _check_gate_row(model, blocks, mixture, local, budget)
    if type(token) is not int or not 0 <= token < model.vocabulary_size:
        raise WordRefusal("label", "true token outside vocabulary")
    pg, pb, g = budget.profile.gate_bits, model.readout_bits, model.groups
    pi_words = tuple(normalize(x, -pg, budget) for x in mixture)
    p_words = tuple(normalize(x, -pg, budget) for x in local)
    r_words = []
    for component in blocks:
        factors = []
        for block in component:
            pair = []
            for u in range(2):
                total = 0
                for index in block:
                    product = budget.product(local[index], model.readout[index][u])
                    total = budget.add(total, product)
                if total == 0:
                    raise WordRefusal("local_readout_mass", "positive floor requires positive R")
                pair.append(normalize(total, -pg - pb, budget))
            factors.append(tuple(pair))
        r_words.append(tuple(factors))
    budget.charge("alias_mapping")
    aliases = [token]
    if token + model.vocabulary_size < 1 << g:
        aliases.append(token + model.vocabulary_size)
    weights = [[Word(0, 0), Word(0, 0)] for _ in model.row_order]
    for code in aliases:
        budget.charge("code_bits", g)
        bits = tuple((code >> h) & 1 for h in range(g))
        for s, component in enumerate(blocks):
            if mixture[s] == 0:
                budget.charge("zero_mixture_component")
                continue
            chain = tuple(r_words[s][h][bits[h]] for h in range(g))
            prefix = [chain[0]]
            for h in range(1, g):
                prefix.append(multiply(prefix[-1], chain[h], budget))
            suffix = [None] * g
            suffix[-1] = chain[-1]
            for h in range(g - 2, -1, -1):
                suffix[h] = multiply(chain[h], suffix[h + 1], budget)
            for h, block in enumerate(component):
                u = bits[h]
                for index in block:
                    if local[index] == 0:
                        budget.charge("zero_local_component")
                        continue
                    factors = [pi_words[s], p_words[index], readout[index][u]]
                    if h:
                        factors.append(prefix[h - 1])
                    if h + 1 < g:
                        factors.append(suffix[h + 1])
                    value = factors[0]
                    for factor in factors[1:]:
                        value = multiply(value, factor, budget)
                    previous = weights[index][u]
                    weights[index][u] = (value if previous.mantissa == 0
                                         else add(previous, value, budget))
    rows = []
    for h in range(g):
        vector = tuple(value for component in blocks for index in component[h]
                       for value in weights[index])
        rows.append(quantize_words(vector, budget))
    return tuple(rows)


def posterior_for_example(model, mixture, local, token, budget):
    """Complete factor posterior rows, each in (s,k,u) order and summing to Qc."""
    budget.charge("posterior_example")
    blocks, readout = _prepare_model(model, budget)
    return _point(model, blocks, readout, mixture, local, token, budget)


def produce_raw_counts(task, gates, work_limit=None):
    """Actual bounded conditional counts; no independent or physical verification."""
    profile = word_profile_for_task(task)
    allowed = task.limits.core_work_units if work_limit is None else work_limit
    if type(allowed) is not int or not 1 <= allowed <= task.limits.core_work_units:
        raise WordRefusal("word_input", "work cap must not exceed task limit")
    budget = WordBudget(profile, allowed)
    try:
        if type(gates) is not GateTable:
            raise WordRefusal("gate_shape", "GateTable required")
        binding = gates.binding
        expected = (
            (binding.basis_sha256, task.model.basis_sha256),
            (binding.encoder_sha256, task.model.encoder_sha256),
            (binding.query_manifest_sha256, task.dataset.artifact_sha256),
            (binding.gate_bits, task.grids.gate_bits),
            (binding.training_time, task.training_time),
        )
        for left, right in expected:
            budget.charge("gate_binding")
            if left != right:
                raise WordRefusal("gate_binding", "basis/data/time/grid mismatch")
        ids = tuple(x.example_id for x in task.dataset.rows)
        n = len(ids)
        if gates.example_ids != ids or not 1 <= n <= 256:
            raise WordRefusal("gate_coverage", "complete canonical example order required")
        if (type(gates.mixture_numerators) is not tuple or
                type(gates.local_numerators) is not tuple or
                len(gates.mixture_numerators) != n or len(gates.local_numerators) != n):
            raise WordRefusal("gate_shape", "one pair of gate rows per example")
        required = task.grids.posterior_bits + task.dataset.total_weight_numerator.bit_length() + 1
        if required > task.limits.core_temporary_bits:
            raise WordRefusal("count_width_admission", "raw weighted count bound")
        digits = (task.grids.posterior_bits + 2) // 3 + 2
        count_digits = (required + 2) // 3 + 2
        estimated_bytes = (73728 + 136 * n + 8 * n * task.model.groups
                           + 2 * task.model.rows * (count_digits + 4)
                           + 2 * task.model.rows * task.dataset.positive_weight_rows * (digits + 4))
        if estimated_bytes > task.limits.document_bytes:
            raise WordRefusal("result_byte_admission", "conservative complete posterior record bound")
        blocks, readout = _prepare_model(task.model, budget)
        group_rows = tuple(tuple(index for component in blocks for index in component[g])
                           for g in range(task.model.groups))
        counts = [[0, 0] for _ in task.model.row_order]
        saved = []
        for i, example in enumerate(task.dataset.rows):
            mixture, local = gates.mixture_numerators[i], gates.local_numerators[i]
            if example.weight_numerator == 0:
                _check_gate_row(task.model, blocks, mixture, local, budget)
                budget.charge("zero_weight_row")
                saved.append(None)
                continue
            budget.charge("posterior_example")
            rows = _point(task.model, blocks, readout, mixture, local, example.token, budget)
            saved.append(rows)
            for g, indices in enumerate(group_rows):
                position = 0
                for index in indices:
                    for u in range(2):
                        contribution = budget.product(example.weight_numerator, rows[g][position])
                        counts[index][u] = budget.add(counts[index][u], contribution)
                        position += 1
        mass = budget.product(1 << task.grids.posterior_bits,
                              task.dataset.total_weight_numerator)
        for indices in group_rows:
            total = 0
            for index in indices:
                for value in counts[index]:
                    total = budget.add(total, value)
            if total != mass:
                raise WordRefusal("raw_count_mass", "per-factor mass must equal Qc Wnum")
        return RawCountResult(
            PosteriorBackend.DOWNWARD_DYADIC.value, task.artifact_sha256,
            task.model.artifact_sha256, task.model.basis_sha256,
            task.dataset.artifact_sha256, binding.gate_table_sha256, ids,
            tuple(tuple(pair) for pair in counts), task.dataset.total_weight_numerator,
            task.grids.posterior_bits, task.grids.weight_bits, tuple(saved), budget.record())
    except Exception as exc:
        exc.word_accounting = budget.record()
        raise


def to_record(result):
    """Lossless conversion only; does not re-evaluate or verify the statistics."""
    if type(result) is not RawCountResult:
        raise WordRefusal("count_record", "RawCountResult required")
    if (result.scope != "conditional_on_supplied_dyadic_gate_rows" or
            result.ideal_gaussian_source_verified is not False or
            result.numeric_precision_plan_verified is not False or
            result.native_execution is not False):
        raise WordRefusal("scope_claim", "post-gate producer cannot upgrade claims")
    return {
        "schema": "hepta.heat-post-gate-counts.v1", "backend": result.backend,
        "task_sha256": result.task_sha256, "parent_sha256": result.parent_sha256,
        "basis_sha256": result.basis_sha256, "dataset_sha256": result.dataset_sha256,
        "gate_table_sha256": result.gate_table_sha256,
        "covered_example_ids": list(result.covered_example_ids),
        "posterior_bits": result.posterior_bits, "weight_bits": result.weight_bits,
        "total_weight_numerator": str(result.total_weight_numerator),
        "count_numerators": [[str(v) for v in pair] for pair in result.count_numerators],
        "saved_posteriors": [
            None if row is None else [[str(v) for v in factor] for factor in row]
            for row in result.saved_posteriors
        ],
        "accounting": result.accounting, "scope": result.scope,
        "ideal_gaussian_source_verified": False,
        "numeric_precision_plan_verified": False, "native_execution": False,
    }


def serialize_counts(result, maximum_bytes):
    import json
    try:
        if type(maximum_bytes) is not int or not 1 <= maximum_bytes <= 2 * 1024 * 1024:
            raise WordRefusal("result_byte_budget", "invalid output cap")
        raw = json.dumps(to_record(result), sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(raw) > maximum_bytes:
            raise WordRefusal("result_byte_budget", "complete result exceeds output cap")
        return raw
    except Exception as exc:
        exc.word_accounting = getattr(result, "accounting", None)
        exc.completed_count_result = result
        raise
