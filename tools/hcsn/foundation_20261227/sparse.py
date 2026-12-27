"""Directly assigned, bounded local rule residuals over a compact HCSN stem.

Rules are programmer declarations, not inferred facts or fitted examples. Their
numeric supports and fourteen-channel residuals are stored in V2 artifacts.
Compatible overlapping rules add; overlapping opposite signs are rejected.
Outside every declared support the original field array is returned unchanged.
"""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from .artifacts import CheckpointReader, TensorSpec, write_checkpoint
from .compact import CompactProgrammableStem
from .model import StructuredStem
from .program import CHANNELS, FAMILIES, coordinates, family_name


SPARSE_SCHEMA = "hepta.hcsn.sparse-rule-residual.v1"
MAX_RULES = 64
MAX_CHANNEL_RESIDUAL = 1.0
DOMAIN = np.array([[-1, 1], [-1, 1], [0, 1], [0, 1]], dtype=np.float64)
_RULE_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,47}\Z")


@dataclass(frozen=True)
class DeclaredRule:
    identifier: str
    role: str
    axes: tuple
    knots: tuple
    delta: tuple
    source: str
    statement: str


def _source_identity():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _rule_record(rule):
    return dict(identifier=rule.identifier, role=rule.role, axis_count=len(rule.axes),
                source=rule.source, source_kind="programmer_design_declaration",
                statement=rule.statement)


def _box(rule):
    result = DOMAIN.copy()
    for axis, (low, _, high) in zip(rule.axes, rule.knots):
        result[axis] = low, high
    return result


def _validate_rules(rules):
    rules = list(rules)
    if not 1 <= len(rules) <= MAX_RULES:
        raise ValueError("a sparse program requires 1 to 64 explicit rules")
    checked, names = [], set()
    for rule in rules:
        if not isinstance(rule, DeclaredRule):
            raise TypeError("DeclaredRule required")
        if (type(rule.identifier) is not str or not _RULE_ID.fullmatch(rule.identifier)
                or rule.identifier in names):
            raise ValueError("unique bounded rule identifier required")
        names.add(rule.identifier)
        role = family_name(rule.role)
        if (type(rule.axes) not in (tuple, list) or not 1 <= len(rule.axes) <= 4
                or any(type(axis) is not int or not 0 <= axis <= 3 for axis in rule.axes)
                or list(rule.axes) != sorted(set(rule.axes))):
            raise ValueError("rule axes must be sorted distinct coordinate indices")
        knots = np.asarray(rule.knots, dtype=np.float32)
        delta = np.asarray(rule.delta, dtype=np.float32)
        if (knots.shape != (len(rule.axes), 3) or delta.shape != (14,)
                or not np.all(np.isfinite(knots)) or not np.all(np.isfinite(delta))
                or not np.any(delta) or np.max(np.abs(delta)) > MAX_CHANNEL_RESIDUAL):
            raise ValueError("finite nonzero bounded rule coefficients required")
        local = False
        for axis, (low, peak, high) in zip(rule.axes, knots):
            if not DOMAIN[axis, 0] <= low <= peak <= high <= DOMAIN[axis, 1] or low >= high:
                raise ValueError("ordered nonempty support inside the typed domain required")
            if ((peak == low and low != DOMAIN[axis, 0])
                    or (peak == high and high != DOMAIN[axis, 1])):
                raise ValueError("shoulder peaks are allowed only at typed domain endpoints")
            local |= low > DOMAIN[axis, 0] or high < DOMAIN[axis, 1]
        if not local:
            raise ValueError("at least one declared axis must localize the rule support")
        if (type(rule.source) is not str or not rule.source.startswith("programmer:")
                or not 12 <= len(rule.source) <= 512
                or type(rule.statement) is not str or not 1 <= len(rule.statement) <= 1024):
            raise ValueError("bounded explicit programmer provenance and statement required")
        checked.append(DeclaredRule(rule.identifier, role, tuple(rule.axes),
                                    tuple(tuple(map(float, row)) for row in knots),
                                    tuple(map(float, delta)), rule.source, rule.statement))
    for index, first in enumerate(checked):
        for second in checked[index + 1:]:
            if first.role != second.role:
                continue
            a, b = _box(first), _box(second)
            overlap = np.all(np.maximum(a[:, 0], b[:, 0]) < np.minimum(a[:, 1], b[:, 1]))
            if overlap and np.any(np.asarray(first.delta) * np.asarray(second.delta) < 0):
                raise ValueError(f"opposing overlapping rules: {first.identifier}, {second.identifier}")
    for role in FAMILIES:
        deltas = [np.abs(rule.delta) for rule in checked if rule.role == role]
        if deltas and np.any(np.sum(deltas, axis=0) > MAX_CHANNEL_RESIDUAL):
            raise ValueError("sum of absolute role residuals exceeds the declared channel bound")
    return tuple(checked)


def _tensor_specs(rules):
    specs = []
    for index, rule in enumerate(rules):
        prefix = f"rule_{index:03d}"
        owner = FAMILIES.index(rule.role)
        specs.extend([
            TensorSpec(prefix + "_role", (1,), owner=owner, category="buffer",
                       assignment="explicit role routing tag; source is matching rule record"),
            TensorSpec(prefix + "_axes", (len(rule.axes),), owner=owner, category="buffer",
                       assignment="explicit sparse coordinate routing; source is matching rule record"),
            TensorSpec(prefix + "_knots", (len(rule.axes), 3), owner=owner,
                       assignment="direct lower/peak/upper support weights; source is matching rule record"),
            TensorSpec(prefix + "_delta", (14,), owner=owner,
                       assignment="direct fourteen-channel residual values; source is matching rule record")])
    return specs


def _metadata(base, rules, revision):
    if type(revision) is not int or not 1 <= revision <= (1 << 31) - 1:
        raise ValueError("positive bounded local research revision required")
    return dict(
        schema=SPARSE_SCHEMA, label="compact-plus-sparse",
        base_checkpoint_digest=base.base_digest, base_model_digest=base.model_digest,
        base_generation=base.generation, revision=revision,
        coordinate_order=["signal", "target", "uncertainty", "budget"],
        coordinate_bounds=DOMAIN.tolist(), channel_order=list(CHANNELS), families=list(FAMILIES),
        basis="product of localized triangular or domain-endpoint shoulder ReLU factors",
        outside_support_policy="exact zero residual; unchanged base field returned",
        overlap_policy="add compatible signs; reject overlapping opposite channel signs",
        maximum_rule_count=MAX_RULES, maximum_absolute_channel_residual=MAX_CHANNEL_RESIDUAL,
        rule_count=len(rules), rules=[_rule_record(rule) for rule in rules],
        stored_parameter_count=sum(3 * len(rule.axes) + 14 for rule in rules),
        stored_buffer_count=sum(len(rule.axes) + 1 for rule in rules),
        compiler_source_sha256=_source_identity(),
        gradient_steps=0, optimizer_steps=0, fitted_examples=0,
        semantic_generalization_measured=False,
        activation_scope="explicit local research activation and rollback; no production owner admission")


def write_sparse_program(directory, base, rules, *, revision=1, chunk_bytes=1 << 20):
    """Serialize explicit coefficients with an exact compact-model binding."""
    if not isinstance(base, CompactProgrammableStem):
        raise TypeError("a loaded CompactProgrammableStem is required")
    rules = _validate_rules(rules)
    arrays = {}
    for index, rule in enumerate(rules):
        prefix = f"rule_{index:03d}"
        arrays[prefix + "_role"] = np.array([FAMILIES.index(rule.role)], dtype=np.float32)
        arrays[prefix + "_axes"] = np.asarray(rule.axes, dtype=np.float32)
        arrays[prefix + "_knots"] = np.asarray(rule.knots, dtype=np.float32)
        arrays[prefix + "_delta"] = np.asarray(rule.delta, dtype=np.float32)

    def fill(spec, offset, count):
        return arrays[spec.name].reshape(-1)[offset:offset + count].copy()

    return write_checkpoint(directory, _tensor_specs(rules), fill,
                            metadata=_metadata(base, rules, revision), max_chunk_bytes=chunk_bytes)


def _load_program(directory, base):
    directory = Path(directory).resolve()
    reader = CheckpointReader(directory, cache_chunks=4)
    try:
        metadata = reader.manifest["metadata"]
        records = metadata.get("rules")
        if (metadata.get("schema") != SPARSE_SCHEMA or type(records) is not list
                or not 1 <= len(records) <= MAX_RULES):
            raise ValueError("bounded sparse rule metadata required")
        rules = []
        fields = {"identifier", "role", "axis_count", "source", "source_kind", "statement"}
        for index, record in enumerate(records):
            if (type(record) is not dict or set(record) != fields
                    or type(record["axis_count"]) is not int or not 1 <= record["axis_count"] <= 4
                    or type(record["role"]) is not str or record["role"] not in FAMILIES):
                raise ValueError("exact sparse rule record required")
            count, prefix = record["axis_count"], f"rule_{index:03d}"
            tag = reader.read_slice(prefix + "_role", 0, 1)
            axes = reader.read_slice(prefix + "_axes", 0, count)
            if (tag[0] != FAMILIES.index(record["role"])
                    or np.any(axes != np.floor(axes)) or np.any(axes < 0) or np.any(axes > 3)):
                raise ValueError("invalid stored role or coordinate routing")
            knots = reader.read_slice(prefix + "_knots", 0, 3 * count).reshape(count, 3)
            delta = reader.read_slice(prefix + "_delta", 0, 14)
            rules.append(DeclaredRule(record["identifier"], record["role"],
                                      tuple(map(int, axes)), tuple(map(tuple, knots)), tuple(delta),
                                      record["source"], record["statement"]))
        rules = _validate_rules(rules)
        expected = _metadata(base, rules, metadata.get("revision"))
        if json.dumps(metadata, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True, allow_nan=False):
            raise ValueError("sparse metadata, source identity, or exact base binding mismatch")
        specs = {spec.name: spec for spec in _tensor_specs(rules)}
        if set(reader.tensors) != set(specs):
            raise ValueError("missing or unconsumed sparse tensors")
        for name, spec in specs.items():
            tensor = reader.tensors[name]
            if (tuple(tensor["shape"]) != tuple(spec.shape) or tensor["owner"] != spec.owner
                    or tensor["category"] != spec.category or tensor["assignment"] != spec.assignment):
                raise ValueError("sparse tensor layout or ownership mismatch")
        counts = reader.manifest["counts"]
        if (counts["parameter_scalars"] != expected["stored_parameter_count"]
                or counts["buffer_scalars"] != expected["stored_buffer_count"]):
            raise ValueError("sparse stored scalar count mismatch")
        digest = hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest()
        return reader, rules, digest, metadata["revision"]
    except Exception:
        reader.close()
        raise


def _activation(rule, values):
    activation = 1.0
    for axis, (low, peak, high) in zip(rule.axes, rule.knots):
        value = float(values[axis])
        if value < low or value > high:
            return 0.0
        if peak == low:
            factor = max(0.0, (high - value) / (high - low))
        elif peak == high:
            factor = max(0.0, (value - low) / (high - low))
        else:
            factor = max(0.0, min((value - low) / (peak - low),
                                  (high - value) / (high - peak)))
        activation *= min(1.0, factor)
        if activation == 0.0:
            return 0.0
    return activation


class SparseResidualStem:
    """Exact base plus explicit local residuals, using the original HCSN solver.

    This wrapper freezes its compact identity. Editing the underlying base
    requires constructing and binding a new residual program explicitly.
    """

    step = StructuredStem.step
    project_cell_v1 = StructuredStem.project_cell_v1
    snapshot = StructuredStem.snapshot
    restore = StructuredStem.restore

    def __init__(self, base_directory, program_directory=None, *, base_head_patch=None):
        self.base = CompactProgrammableStem(base_directory)
        self.residual_reader = None
        try:
            if base_head_patch is not None:
                self.base.load_heads(base_head_patch)
            self._base_identity = self.base.model_digest
            self._base_generation = self.base.generation
            self._rules, self._program_digest, self._revision = (), None, 0
            self.cell = self.base.cell
            if program_directory is not None:
                self.activate_program(program_directory)
        except Exception:
            self.close()
            raise

    def _check_base(self):
        if self.base.model_digest != self._base_identity or self.base.generation != self._base_generation:
            raise ValueError("base changed; an explicitly rebound sparse program is required")

    @property
    def model_digest(self):
        self._check_base()
        if self._program_digest is None:
            return self._base_identity
        identity = (b"hepta.hcsn.compact-plus-sparse.v1\0" + bytes.fromhex(self._base_identity)
                    + bytes.fromhex(self._program_digest))
        return hashlib.sha256(identity).hexdigest()

    @property
    def generation(self):
        self._check_base()
        return self._base_generation + self._revision

    @property
    def rules(self):
        return self._rules

    @property
    def parameter_count(self):
        extra = 0 if self.residual_reader is None else self.residual_reader.manifest["counts"]["parameter_scalars"]
        return self.base.reader.manifest["counts"]["parameter_scalars"] + extra

    def initial_state(self):
        self._check_base()
        return self.base.initial_state()

    def activate_program(self, directory):
        """Validate completely before replacing the current local rule version."""
        self._check_base()
        reader, rules, digest, revision = _load_program(directory, self.base)
        previous, old_reader = self.model_digest, self.residual_reader
        self.residual_reader, self._rules = reader, rules
        self._program_digest, self._revision = digest, revision
        if old_reader is not None:
            old_reader.close()
        return dict(previous_model_digest=previous, model_digest=self.model_digest,
                    revision=revision, rules=len(rules), operation="local research activation")

    def deactivate_program(self):
        """Explicit rollback to exactly the bound compact model identity."""
        previous, old_reader = self.model_digest, self.residual_reader
        self.residual_reader, self._rules = None, ()
        self._program_digest, self._revision = None, 0
        if old_reader is not None:
            old_reader.close()
        return dict(previous_model_digest=previous, model_digest=self.model_digest,
                    operation="explicit local rollback to bound compact base")

    def rule_activations(self, role, values):
        self._check_base()
        role, values = family_name(role), coordinates(values)
        if values.shape != (4,):
            raise ValueError("one typed event required")
        result = []
        for rule in self._rules:
            if rule.role == role:
                weight = _activation(rule, values)
                if weight > 0:
                    result.append((rule, weight))
        return result

    def field(self, role, values):
        self._check_base()
        output = self.base.field(role, values)
        activations = self.rule_activations(role, values)
        if not activations:
            return output
        residual = np.zeros(14, dtype=np.float64)
        for rule, weight in activations:
            residual += weight * np.asarray(rule.delta, dtype=np.float64)
        indices = np.flatnonzero(residual)
        output[indices] += residual[indices]
        if not np.all(np.isfinite(output)):
            raise ArithmeticError("nonfinite sparse residual output")
        return output

    def close(self):
        if self.residual_reader is not None:
            self.residual_reader.close()
            self.residual_reader = None
        self.base.reader.close()


def example_rules():
    """Three explicit design decisions, sourced to the accompanying report."""
    def delta(values):
        result = np.zeros(14, dtype=np.float32)
        for channel, value in values.items():
            result[channel] = value
        return tuple(map(float, result))

    source = "programmer:research/hcsn_foundation_20261227/SPARSE_RESIDUAL_CANDIDATE.md"
    return (
        DeclaredRule("cautious_action", "ACT", (2, 3),
                     ((.625, 1, 1), (0, 0, .375)), delta({0: -.125, 11: -.25, 13: .5}),
                     source + "#r1", "Under high uncertainty and low budget, reduce action drive and score; increase abstention."),
        DeclaredRule("verification_request", "VERIFY", (2, 3),
                     ((.75, 1, 1), (0, 0, .5)), delta({9: .125, 12: .125, 13: .25}),
                     source + "#r2", "Under high uncertainty and limited budget, increase verification and communication indicators."),
        DeclaredRule("opposed_goal", "ACT", (0, 1),
                     ((-1, -1, -.25), (.25, 1, 1)), delta({0: -.0625, 11: -.125, 13: .25}),
                     source + "#r3", "For a strongly negative signal and positive target, add a bounded action caution residual."))


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    base = CompactProgrammableStem(args.base)
    try:
        manifest = write_sparse_program(args.output, base, example_rules())
        print(json.dumps(dict(output=str(Path(args.output).resolve()), counts=manifest["counts"],
                              base_parameter_count=base.reader.manifest["counts"]["parameter_scalars"],
                              semantic_generalization_measured=False), sort_keys=True))
    finally:
        base.reader.close()


if __name__ == "__main__":
    main()
