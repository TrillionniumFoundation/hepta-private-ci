"""Strict dyadic gate byte codec; Gaussian/TV declarations are not verified."""
import hashlib
import json
from fractions import Fraction

from .heat_contract_types import ParsedUpdateTask, ContractRefusal, MAX_DOCUMENT_BYTES
from .heat_contract_decode import (
    _load, _keys, _array, _sha, _int_text, _integer, _rat, _literal,
)
from .heat_pipeline_interfaces import GateTable, GateTableBinding

GATE_SCHEMA = "hepta.heat-dyadic-gate-reference.v1"
BINDING_FIELDS = (
    "basis_sha256", "encoder_sha256", "query_manifest_sha256",
    "gate_source_sha256", "gate_reader_sha256", "precision_plan_sha256",
    "gate_bits", "training_time",
)


def _need(ok, code, field):
    if not ok:
        raise ContractRefusal(code, field, "independent gate reference layout")


def validate_gate_reference(task, gates):
    _need(type(task) is ParsedUpdateTask and type(gates) is GateTable,
          "type_mismatch", "task/gates")
    _need(type(gates.binding) is GateTableBinding, "type_mismatch", "binding")
    binding = gates.binding
    for name in BINDING_FIELDS[:6] + ("gate_table_sha256",):
        _sha(getattr(binding, name), "gate.binding." + name)
    _need(binding.basis_sha256 == task.model.basis_sha256 and
          binding.encoder_sha256 == task.model.encoder_sha256 and
          binding.query_manifest_sha256 == task.dataset.artifact_sha256,
          "gate_binding", "basis/encoder/full_dataset")
    _need(type(binding.gate_bits) is int and binding.gate_bits == task.grids.gate_bits,
          "gate_binding", "grid")
    _need(type(binding.training_time) is Fraction, "gate_binding", "time_type")
    _need(max(abs(binding.training_time.numerator).bit_length(),
              binding.training_time.denominator.bit_length()) <= task.limits.input_bits,
          "input_bit_budget", "training_time")
    _need(binding.training_time == task.training_time, "gate_binding", "time")
    ids = tuple(row.example_id for row in task.dataset.rows)
    _need(type(gates.example_ids) is tuple and gates.example_ids == ids,
          "gate_coverage", "example_ids")
    n, components, rows = len(ids), len(task.model.components), task.model.rows
    _need(type(gates.mixture_numerators) is tuple and len(gates.mixture_numerators) == n and
          type(gates.local_numerators) is tuple and len(gates.local_numerators) == n,
          "gate_shape", "rows")
    qg = 1 << task.grids.gate_bits
    factors = {}
    for position, (s, g, k) in enumerate(task.model.row_order):
        factors.setdefault((s, g), []).append(position)
    for mixture, local in zip(gates.mixture_numerators, gates.local_numerators):
        _need(type(mixture) is tuple and len(mixture) == components and
              type(local) is tuple and len(local) == rows, "gate_shape", "row")
        for value in mixture + local:
            _need(type(value) is int and 0 <= value <= qg, "gate_numerator", "row")
        _need(sum(mixture) == qg, "gate_simplex", "mixture")
        for positions in factors.values():
            _need(sum(local[j] for j in positions) == qg, "gate_simplex", "local")
    _need(type(gates.ideal_gate_tv_upper) is tuple and len(gates.ideal_gate_tv_upper) == n,
          "gate_shape", "declared_tv")
    for value in gates.ideal_gate_tv_upper:
        _need(type(value) is Fraction, "gate_tv_declaration", "type")
        _need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <=
              task.limits.input_bits, "input_bit_budget", "declared_tv")
        _need(0 <= value <= 1, "gate_tv_declaration", "range")
    return {
        "scope": "conditional_on_supplied_dyadic_gate_rows",
        "reference_layout_verified": True, "ideal_gaussian_source_verified": False,
        "numeric_precision_plan_verified": False,
        "declared_tv_used_as_trusted_error": False,
        "source_digest_is_authenticity_proof": False,
    }


def decode_gate_reference(raw, task):
    _need(type(task) is ParsedUpdateTask, "type_mismatch", "task")
    obj, digest = _load(raw, task.limits.document_bytes)
    _keys(obj, ("schema", "binding", "example_ids", "mixture_numerators",
                "local_numerators", "ideal_gate_tv_upper"), "gate_reference")
    _literal(obj["schema"], GATE_SCHEMA, "gate_reference.schema")
    raw_binding = _keys(obj["binding"], BINDING_FIELDS, "gate_reference.binding")
    digests = tuple(_sha(raw_binding[name], "binding." + name)
                    for name in BINDING_FIELDS[:6])
    pg = _integer(raw_binding["gate_bits"], "binding.gate_bits", 0, 256)
    time = _rat(raw_binding["training_time"], "binding.training_time", task.limits.input_bits)
    binding = GateTableBinding(digests[0], digests[1], digests[2], digests[3],
                               digests[4], digest, digests[5], pg, time)
    n = len(task.dataset.rows)
    ids = tuple(_array(obj["example_ids"], "example_ids", n, n))
    qg = 1 << pg
    def matrix(name, width):
        result = []
        for row in _array(obj[name], name, n, n):
            values = _array(row, name + ".row", width, width)
            result.append(tuple(_integer(_int_text(x, name, pg + 1), name, 0, qg)
                                for x in values))
        return tuple(result)
    mixture = matrix("mixture_numerators", len(task.model.components))
    local = matrix("local_numerators", task.model.rows)
    tv = tuple(_rat(x, "declared_tv", task.limits.input_bits)
               for x in _array(obj["ideal_gate_tv_upper"], "ideal_gate_tv_upper", n, n))
    gates = GateTable(binding, ids, mixture, local, tv)
    validate_gate_reference(task, gates)
    return gates


def encode_gate_reference(task, gates):
    """Return canonical bytes, omitting the self digest. Does not authenticate TV."""
    validate_gate_reference(task, gates)
    binding = gates.binding
    value = {name: getattr(binding, name) for name in BINDING_FIELDS[:6]}
    value["gate_bits"] = binding.gate_bits
    value["training_time"] = {"n": str(binding.training_time.numerator),
                              "d": str(binding.training_time.denominator)}
    obj = {
        "schema": GATE_SCHEMA, "binding": value, "example_ids": list(gates.example_ids),
        "mixture_numerators": [[str(x) for x in row] for row in gates.mixture_numerators],
        "local_numerators": [[str(x) for x in row] for row in gates.local_numerators],
        "ideal_gate_tv_upper": [{"n": str(x.numerator), "d": str(x.denominator)}
                                for x in gates.ideal_gate_tv_upper],
    }
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                     allow_nan=False).encode("utf-8")
    _need(len(raw) <= task.limits.document_bytes, "document_byte_budget", "gate_reference")
    return raw


def gate_byte_identity(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_DOCUMENT_BYTES:
        raise ContractRefusal("document_byte_budget", "gate_bytes", "bounded nonempty bytes required")
    return hashlib.sha256(raw).hexdigest()
