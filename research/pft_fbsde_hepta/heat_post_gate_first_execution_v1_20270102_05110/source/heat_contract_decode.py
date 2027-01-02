"""Strict structural decoding; returns PARSED_ONLY, never a scientific pass.

No exp, posterior, fit, objective, or stopping calculation occurs here.
Declared execution work limits are passed to the future engine, not certified
by this parser. JSON and exact validation arithmetic have explicit size guards.
"""
import hashlib
import json
import math
import re
from fractions import Fraction

from .heat_contract_types import (
    MODEL_SCHEMA, DATA_SCHEMA, TASK_SCHEMA, FAMILY, TOKEN_MAP,
    MAX_DOCUMENT_BYTES, MAX_INPUT_BITS, MAX_COMPONENTS, MAX_GROUPS,
    MAX_LOCAL_BASIS, MAX_TOTAL_ROWS, MAX_STATE_DIM, MAX_EXAMPLES,
    MAX_GRID_BITS, MAX_READOUT_BITS, MAX_CORE_BITS, MAX_GATE_BITS,
    MAX_WORK_UNITS, MAX_AUDIT_EVENTS, ContractRefusal, PosteriorBackend,
    LocalBasis, Component, Model, Example, Dataset, Grids, Limits,
    BackendDeclaration, ParsedUpdateTask, CandidateBytes, CandidateLayout,
    CountBlock, CountLayout,
)

_SHA = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_DECIMAL = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")


def _fail(code, field, detail):
    raise ContractRefusal(code, field, detail)


def _integer(value, field, low, high):
    if type(value) is not int or not low <= value <= high:
        _fail("invalid_integer", field, "outside the declared integer range")
    return value


def _keys(value, expected, field):
    if type(value) is not dict or set(value) != set(expected):
        _fail("object_keys", field, "missing or unknown keys")
    return value


def _array(value, field, low, high):
    if type(value) is not list or not low <= len(value) <= high:
        _fail("array_shape", field, "invalid array length")
    return value


def _identifier(value, field):
    if type(value) is not str or _ID.fullmatch(value) is None:
        _fail("invalid_identifier", field, "expected bounded public identifier")
    return value


def _sha(value, field):
    if type(value) is not str or _SHA.fullmatch(value) is None:
        _fail("invalid_digest", field, "expected lowercase SHA256 text")
    return value


def _literal(value, expected, field):
    if value != expected or type(value) is not type(expected):
        _fail("unsupported_schema", field, "unexpected literal")
    return value


def _int_text(value, field, bits):
    if type(value) is not str or len(value) > bits // 3 + 4:
        _fail("input_bit_budget", field, "decimal text too long")
    if _DECIMAL.fullmatch(value) is None:
        _fail("rational_encoding", field, "noncanonical integer string")
    number = int(value)
    if abs(number).bit_length() > bits:
        _fail("input_bit_budget", field, "integer exceeds input bit cap")
    return number


def _rat(value, field, bits):
    _keys(value, ("n", "d"), field)
    n = _int_text(value["n"], field + ".n", bits)
    d = _int_text(value["d"], field + ".d", bits)
    if d <= 0 or math.gcd(abs(n), d) != 1:
        _fail("rational_encoding", field, "positive reduced denominator required")
    return Fraction(n, d)


def _positive(value, field):
    if value <= 0:
        _fail("sign_condition", field, "strictly positive value required")
    return value


def _guarded_add(a, b, bits, field):
    nb = max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
             abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1
    db = a.denominator.bit_length() + b.denominator.bit_length()
    if max(nb, db) > bits:
        _fail("validation_bit_budget", field, "rational sum temporary bound")
    return a + b


def _unit_mass(values, bits, field):
    total = Fraction(0)
    for value in values:
        _positive(value, field)
        total = _guarded_add(total, value, bits, field)
    if total != 1:
        _fail("normalization", field, "exact probability mass must equal one")


def _pairs(items):
    result = {}
    for key, value in items:
        if type(key) is not str or len(key) > 128:
            _fail("json_key_budget", "$", "object key exceeds 128 characters")
        if key in result:
            _fail("duplicate_json_key", key, "duplicate object member")
        result[key] = value
    return result


def _json_int(text):
    if len(text.lstrip("-")) > MAX_INPUT_BITS // 3 + 4:
        _fail("json_integer_budget", "$", "oversized JSON integer")
    return int(text)


def _no_float(value):
    _fail("noninteger_json_number", "$", "use exact rational records")


def _load(raw, maximum=MAX_DOCUMENT_BYTES):
    if type(raw) is not bytes or not 0 < len(raw) <= maximum:
        _fail("document_byte_budget", "$", "expected bounded nonempty bytes")
    depth = 0
    quoted = escaped = False
    for byte in raw:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            if depth > 24:
                _fail("json_depth_budget", "$", "nesting exceeds 24")
        elif byte in (93, 125):
            depth -= 1
            if depth < 0:
                _fail("json_syntax", "$", "unbalanced closing container")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                         parse_int=_json_int, parse_float=_no_float,
                         parse_constant=_no_float)
    except ContractRefusal:
        raise
    except (ValueError, UnicodeError, RecursionError) as exc:
        _fail("json_syntax", "$", type(exc).__name__)
    if type(obj) is not dict:
        _fail("object_keys", "$", "top-level object required")
    return obj, hashlib.sha256(raw).hexdigest()


def _canonical_digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(raw) > MAX_DOCUMENT_BYTES:
        _fail("document_byte_budget", "basis", "canonical basis exceeds cap")
    return hashlib.sha256(raw).hexdigest()


def decode_model(raw, input_bits=MAX_INPUT_BITS, temporary_bits=MAX_GATE_BITS):
    _integer(input_bits, "input_bits", 1, MAX_INPUT_BITS)
    _integer(temporary_bits, "temporary_bits", 2 * input_bits + 1, MAX_GATE_BITS)
    obj, digest = _load(raw)
    names = ("schema", "family", "token_map", "encoder_sha256", "state_dim",
             "vocabulary_size", "scopes", "ell", "sigma", "T", "components",
             "readout_bits", "floor_numerators", "readout")
    _keys(obj, names, "model")
    _literal(obj["schema"], MODEL_SCHEMA, "model.schema")
    _literal(obj["family"], FAMILY, "model.family")
    _literal(obj["token_map"], TOKEN_MAP, "model.token_map")
    encoder = _sha(obj["encoder_sha256"], "model.encoder_sha256")
    dim = _integer(obj["state_dim"], "model.state_dim", 1, MAX_STATE_DIM)
    vocab = _integer(obj["vocabulary_size"], "model.vocabulary_size", 2, 1 << MAX_GROUPS)
    groups = (vocab - 1).bit_length()
    scopes_raw = _array(obj["scopes"], "model.scopes", groups, groups)
    scopes = tuple(tuple(_integer(i, "scope.index", 0, dim - 1)
                         for i in _array(row, "scope", 1, dim))
                   for row in scopes_raw)
    if sorted(i for scope in scopes for i in scope) != list(range(dim)):
        _fail("scope_partition", "model.scopes", "must partition every coordinate once")
    physical = tuple(_positive(_rat(obj[k], "model." + k, input_bits), "model." + k)
                     for k in ("ell", "sigma", "T"))
    comps_raw = _array(obj["components"], "model.components", 1, MAX_COMPONENTS)
    components, order = [], []
    for s, component in enumerate(comps_raw):
        _keys(component, ("mass", "factors"), "component")
        mass = _rat(component["mass"], "component.mass", input_bits)
        factors_raw = _array(component["factors"], "component.factors", groups, groups)
        factors = []
        for g, factor in enumerate(factors_raw):
            _keys(factor, ("centers", "masses"), "factor")
            centers_raw = _array(factor["centers"], "factor.centers", 1, MAX_LOCAL_BASIS)
            k = len(centers_raw)
            centers = tuple(tuple(_rat(x, "center.coordinate", input_bits)
                                  for x in _array(row, "center", len(scopes[g]), len(scopes[g])))
                            for row in centers_raw)
            masses = tuple(_rat(x, "factor.mass", input_bits)
                           for x in _array(factor["masses"], "factor.masses", k, k))
            _unit_mass(masses, temporary_bits, "factor.masses")
            factors.append(LocalBasis(centers, masses))
            order.extend((s, g, j) for j in range(k))
            if len(order) > MAX_TOTAL_ROWS:
                _fail("shape_budget", "model", "total latent rows exceeds cap")
        components.append(Component(mass, tuple(factors)))
    _unit_mass(tuple(x.mass for x in components), temporary_bits, "component.masses")
    p_b = _integer(obj["readout_bits"], "model.readout_bits", 2, MAX_READOUT_BITS)
    q_b = 1 << p_b
    floors = tuple(_integer(_int_text(x, "floor_numerator", p_b + 1),
                            "floor_numerator", 1, q_b // 2 - 1)
                   for x in _array(obj["floor_numerators"], "floor_numerators", groups, groups))
    rows = _array(obj["readout"], "model.readout", len(order), len(order))
    readout = []
    for position, row in enumerate(rows):
        pair = tuple(_integer(_int_text(x, "readout.numerator", p_b + 1),
                              "readout.numerator", 0, q_b)
                     for x in _array(row, "readout.row", 2, 2))
        floor = floors[order[position][1]]
        if sum(pair) != q_b or min(pair) < floor:
            _fail("readout_simplex", "model.readout", "exact simplex and floor required")
        readout.append(pair)
    basis_names = names[:11]
    basis_digest = _canonical_digest({key: obj[key] for key in basis_names})
    return Model(digest, basis_digest, encoder, dim, vocab, scopes, *physical,
                 tuple(components), p_b, floors, tuple(readout), tuple(order))


def decode_dataset(raw, model, input_bits=MAX_INPUT_BITS, core_bits=MAX_CORE_BITS):
    if type(model) is not Model:
        _fail("type_mismatch", "model", "decoded model required")
    _integer(input_bits, "input_bits", 1, MAX_INPUT_BITS)
    _integer(core_bits, "core_bits", input_bits + 1, MAX_CORE_BITS)
    obj, digest = _load(raw)
    _keys(obj, ("schema", "partition_id", "encoder_sha256", "weight_bits", "examples"), "data")
    _literal(obj["schema"], DATA_SCHEMA, "data.schema")
    partition = _identifier(obj["partition_id"], "data.partition_id")
    encoder = _sha(obj["encoder_sha256"], "data.encoder_sha256")
    if encoder != model.encoder_sha256:
        _fail("encoder_binding", "data.encoder_sha256", "model/data mismatch")
    p_w = _integer(obj["weight_bits"], "data.weight_bits", 0, MAX_GRID_BITS)
    items = _array(obj["examples"], "data.examples", 1, MAX_EXAMPLES)
    examples, seen = [], set()
    weight, positive = 0, 0
    for row in items:
        _keys(row, ("id", "x", "token", "weight_num"), "example")
        name = _identifier(row["id"], "example.id")
        if name in seen:
            _fail("duplicate_example", "example.id", "repeated sample identifier")
        seen.add(name)
        inputs = tuple(_rat(x, "example.x", input_bits)
                       for x in _array(row["x"], "example.x", model.state_dim, model.state_dim))
        token = _integer(row["token"], "example.token", 0, model.vocabulary_size - 1)
        a = _integer(_int_text(row["weight_num"], "example.weight_num", input_bits),
                     "example.weight_num", 0, (1 << input_bits) - 1)
        if max(weight.bit_length(), a.bit_length()) + 1 > core_bits:
            _fail("validation_bit_budget", "total_weight", "integer sum temporary bound")
        weight += a
        positive += a > 0
        examples.append(Example(name, inputs, token, a))
    if weight == 0:
        _fail("zero_total_weight", "data", "mean NLL and stopping gap are undefined")
    return Dataset(digest, partition, encoder, p_w, tuple(examples), weight, positive)


def _limits(raw):
    names = ("input_bits", "core_temporary_bits", "gate_temporary_bits", "core_work_units",
             "gate_work_units", "audit_events", "document_bytes")
    _keys(raw, names, "limits")
    bits = _integer(raw["input_bits"], "limits.input_bits", 1, MAX_INPUT_BITS)
    return Limits(
        bits,
        _integer(raw["core_temporary_bits"], "limits.core_temporary_bits", bits + 1, MAX_CORE_BITS),
        _integer(raw["gate_temporary_bits"], "limits.gate_temporary_bits", 2 * bits + 1, MAX_GATE_BITS),
        _integer(raw["core_work_units"], "limits.core_work_units", 1, MAX_WORK_UNITS),
        _integer(raw["gate_work_units"], "limits.gate_work_units", 1, MAX_WORK_UNITS),
        _integer(raw["audit_events"], "limits.audit_events", 1, MAX_AUDIT_EVENTS),
        _integer(raw["document_bytes"], "limits.document_bytes", 1, MAX_DOCUMENT_BYTES),
    )


def _backend(raw):
    _keys(raw, ("name", "parameters", "producer_source_sha256", "reader_source_sha256"), "backend")
    try:
        name = PosteriorBackend(raw["name"])
    except (TypeError, ValueError):
        _fail("unknown_backend", "backend.name", "backend not declared")
    parameters = raw["parameters"]
    if name is PosteriorBackend.EXACT_COMMON_DENOMINATOR:
        _keys(parameters, (), "backend.parameters")
    else:
        _keys(parameters, ("mantissa_bits", "sum_bits", "exponent_bits"), "backend.parameters")
        for key, value in parameters.items():
            _integer(value, "backend." + key, 1, MAX_GRID_BITS)
    return BackendDeclaration(name, tuple(sorted(parameters.items())),
                              _sha(raw["producer_source_sha256"], "backend.producer_source_sha256"),
                              _sha(raw["reader_source_sha256"], "backend.reader_source_sha256"))


def decode_update_task(task_bytes, model_bytes, dataset_bytes):
    obj, digest = _load(task_bytes)
    names = ("schema", "kind", "family", "operation_id", "model_sha256", "basis_sha256",
             "dataset_sha256", "training_time", "grids", "limits", "backend",
             "retention", "prox_weight", "epsilon", "exponential_width")
    _keys(obj, names, "task")
    _literal(obj["schema"], TASK_SCHEMA, "task.schema")
    _literal(obj["kind"], "FieldUpdate", "task.kind")
    _literal(obj["family"], FAMILY, "task.family")
    operation = _identifier(obj["operation_id"], "task.operation_id")
    limits = _limits(obj["limits"])
    if any(type(raw) is not bytes for raw in (task_bytes, model_bytes, dataset_bytes)):
        _fail("document_byte_budget", "task", "all artifacts must be bytes")
    if any(len(raw) > limits.document_bytes for raw in (task_bytes, model_bytes, dataset_bytes)):
        _fail("document_byte_budget", "task", "declared document cap exceeded")
    model = decode_model(model_bytes, limits.input_bits, limits.gate_temporary_bits)
    data = decode_dataset(dataset_bytes, model, limits.input_bits, limits.core_temporary_bits)
    for key, actual in (("model_sha256", model.artifact_sha256),
                        ("basis_sha256", model.basis_sha256),
                        ("dataset_sha256", data.artifact_sha256)):
        if _sha(obj[key], "task." + key) != actual:
            _fail("artifact_binding", key, "exact bytes/canonical basis mismatch")
    names = ("gate_bits", "posterior_bits", "readout_bits", "gap_bits", "weight_bits")
    _keys(obj["grids"], names, "grids")
    grids = Grids(*(_integer(obj["grids"][key], "grids." + key, 0, MAX_GRID_BITS)
                    for key in names))
    if grids.readout_bits != model.readout_bits or grids.weight_bits != data.weight_bits:
        _fail("grid_binding", "grids", "no implicit parent or weight rescaling")
    time = _rat(obj["training_time"], "training_time", limits.input_bits)
    if not 0 <= time <= model.terminal_time:
        _fail("time_domain", "training_time", "outside [0,T]")
    c, kappa, epsilon, zeta = tuple(_rat(obj[key], key, limits.input_bits)
                                  for key in ("retention", "prox_weight", "epsilon", "exponential_width"))
    if not 0 < c < 1 or kappa < 0 or epsilon <= 0 or not 0 < zeta <= Fraction(1, 2):
        _fail("parameter_domain", "task", "invalid c/kappa/epsilon/zeta")
    return ParsedUpdateTask(digest, operation, model, data, time, grids, limits,
                            _backend(obj["backend"]), c, kappa, epsilon, zeta)


def decode_candidate_layout(task, candidate):
    """Validate bytes, fixed model fields and cP only; no gain/solver pass."""
    if type(task) is not ParsedUpdateTask or type(candidate) is not CandidateBytes:
        _fail("type_mismatch", "candidate", "typed parsed task and bytes required")
    if candidate.task_sha256 != task.artifact_sha256:
        _fail("task_binding", "candidate", "different task bytes")
    if candidate.parent_sha256 != task.model.artifact_sha256:
        _fail("parent_binding", "candidate", "different parent bytes")
    if type(candidate.payload) is not bytes or len(candidate.payload) > task.limits.document_bytes:
        _fail("document_byte_budget", "candidate", "candidate byte cap")
    model = decode_model(candidate.payload, task.limits.input_bits, task.limits.gate_temporary_bits)
    if _sha(candidate.candidate_sha256, "candidate.sha256") != model.artifact_sha256:
        _fail("artifact_binding", "candidate", "candidate bytes/digest mismatch")
    if model.basis_sha256 != task.model.basis_sha256:
        _fail("basis_changed", "candidate", "physical basis/encoder/token map changed")
    if (model.readout_bits != task.model.readout_bits or
            model.floor_numerators != task.model.floor_numerators):
        _fail("layout_changed", "candidate", "grid and floor must remain fixed")
    cn, cd = task.retention.numerator, task.retention.denominator
    for before, after in zip(task.model.readout, model.readout):
        for old, new in zip(before, after):
            needed = max(new.bit_length() + cd.bit_length(),
                         old.bit_length() + cn.bit_length())
            if needed > task.limits.core_temporary_bits:
                _fail("validation_bit_budget", "candidate", "retention product bound")
            if new * cd < old * cn:
                _fail("retention_violation", "candidate", "coordinate below c times parent")
    return CandidateLayout(model, task.artifact_sha256, task.model.artifact_sha256,
                           True, True, True)


def check_complete_count_layout(task, counts, gate_table_sha256):
    """Identity/coverage/mass only. Never validates posterior origin or error."""
    if type(task) is not ParsedUpdateTask or type(counts) is not CountBlock:
        _fail("type_mismatch", "counts", "typed task and count block required")
    expected = (
        ("task_sha256", task.artifact_sha256),
        ("parent_sha256", task.model.artifact_sha256),
        ("basis_sha256", task.model.basis_sha256),
        ("dataset_sha256", task.dataset.artifact_sha256),
        ("gate_table_sha256", _sha(gate_table_sha256, "verified_gate_table_sha256")),
        ("partition_id", task.dataset.partition_id),
    )
    for key, value in expected:
        if getattr(counts, key) != value:
            _fail("count_binding", key, "count identity mismatch")
    ids = tuple(row.example_id for row in task.dataset.rows)
    if type(counts.covered_example_ids) is not tuple or counts.covered_example_ids != ids:
        _fail("dataset_coverage", "counts", "complete canonical ordered coverage required")
    if (type(counts.grids) is not Grids or type(counts.backend) is not PosteriorBackend or
            counts.grids != task.grids or counts.backend != task.backend.name):
        _fail("profile_binding", "counts", "different grids or posterior backend")
    if (type(counts.total_weight_numerator) is not int or
            counts.total_weight_numerator != task.dataset.total_weight_numerator):
        _fail("weight_binding", "counts", "different total raw weight")
    rows = counts.count_numerators
    if type(rows) is not tuple or len(rows) != task.model.rows:
        _fail("array_shape", "counts", "one pair per model row required")
    bits = task.limits.core_temporary_bits
    required = task.grids.posterior_bits + task.dataset.total_weight_numerator.bit_length() + 1
    if required > bits:
        _fail("validation_bit_budget", "counts", "common-count integer bound")
    maximum = (1 << task.grids.posterior_bits) * task.dataset.total_weight_numerator
    totals = [0] * task.model.groups
    for order, row in zip(task.model.row_order, rows):
        if type(row) is not tuple or len(row) != 2:
            _fail("array_shape", "counts.row", "integer pair required")
        for value in row:
            _integer(value, "count_numerator", 0, maximum)
            current = totals[order[1]]
            if max(current.bit_length(), value.bit_length()) + 1 > bits:
                _fail("validation_bit_budget", "counts", "factor sum temporary bound")
            totals[order[1]] += value
            if totals[order[1]] > maximum:
                _fail("factor_mass", "counts", "factor total exceeds Qc times Wnum")
    if any(value != maximum for value in totals):
        _fail("factor_mass", "counts", "every factor must total Qc times Wnum")
    return CountLayout(task.artifact_sha256, task.model.artifact_sha256, True, True)
