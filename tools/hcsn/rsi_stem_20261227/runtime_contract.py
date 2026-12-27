"""Research bridge for HCSN event stems and the audited Hepta Cell interfaces.

This is a strict numerical/schema adapter, not the Rust owner runtime, an
authentication mechanism, a calibration result, or an artifact publisher.
Binding digests are carried and compared, never invented as proof of authority.
Raw model readouts fail on range errors: there is no silent clipping/truncation.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import math
import re
from types import MappingProxyType
from typing import Mapping, Sequence
import time

Q24 = 1 << 24
Q24_LIMIT = 8 * Q24
MAX_SHARED_WIDTH = 4096
MAX_LEGACY_RUNTIME_WIDTH = 512
MAX_REPRESENTATION_WIDTH = 256
MAX_ACTIONS = 16
MAX_SHARED_CELLS = 4096
MAX_HEAD_WEIGHTS = 262144
SOURCE_COMMIT = 'bf0c17bac93e3cabe991dc5b399316f579554117'
SOURCE_BLOBS = {
    'identity.rs': '5dd1c69efc956909c17662932ce08daf973c178c',
    'cell_role.rs': 'b199071fc551314263d1904c537c83bae3e5084b',
    'shared_encoder.rs': 'de693d7e60bbee25ce132f63c6c93d643e65f5a7',
    'cell_head.rs': '43e2259fd71a000c953cad69b85f024e506de1e3',
    'cell_types.rs': '712fe850d16abeea3dc859827e0082bf3343c780',
    'runtime_types.rs': '79eb64c6dbbcb8cf09f6178352fc73c626eae2f4',
}


class ContractError(ValueError):
    """An explicit unsupported or malformed contract; no fallback mutation."""


class CellRole(IntEnum):
    Representation = 0
    MemoryRead = 1
    Predictor = 2
    Value = 3
    Decision = 4
    Evaluator = 5
    Planner = 6
    Router = 7
    ActionProposal = 8
    Plasticity = 9
    Communication = 10


ROLE_NAMES = ('representation', 'memory-read', 'predictor', 'value',
              'decision', 'evaluator', 'planner', 'router',
              'action-proposal', 'plasticity', 'communication')


def _id(value: str, field: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', value):
        raise ContractError(field + ' must use the 1..128-byte StableId V1 ASCII grammar')
    return value


def _digest(value: str, field: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value) or not int(value, 16):
        raise ContractError(field + ' must be a nonzero lowercase 32-byte digest')
    return value


def _uint(value: int, field: str, maximum: int = (1 << 64) - 1) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= maximum:
        raise ContractError(field + ' must be an unsigned integer within its range')
    return value


def _real(value: float, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ContractError(field + ' must be finite')
    return float(value)


def q24_vector(values: Sequence[int], *, maximum_width=MAX_SHARED_WIDTH) -> tuple[int, ...]:
    """Validate existing runtime Q24 integers without rounding or truncating."""
    result = tuple(values)
    if not 1 <= len(result) <= maximum_width:
        raise ContractError('feature width outside declared interface')
    if any(not isinstance(x, int) or isinstance(x, bool) or abs(x) > Q24_LIMIT for x in result):
        raise ContractError('Q24 value outside [-8,8] or not an integer')
    return result


def quantize_q24(values: Sequence[float], *, maximum_width=MAX_SHARED_WIDTH) -> tuple[int, ...]:
    """Explicit nearest-even float export; rejects out-of-range pre-rounded values.

    This rule is part of this Python preprocessor contract. It is not the Rust
    affine head's integer division rule (which truncates toward zero).
    """
    values = tuple(_real(x, 'readout') for x in values)
    if any(abs(x) > 8 for x in values):
        raise ContractError('readout outside [-8,8]; an explicit trained projection is required')
    return q24_vector(tuple(round(x * Q24) for x in values), maximum_width=maximum_width)


@dataclass(frozen=True)
class FeatureBinding:
    encoder_digest: str
    weights_digest: str
    generation: int
    observation_schema_digest: str
    feature_schema_digest: str
    normalization_digest: str
    input_units_digest: str
    objective_digest: str
    input_width: int
    output_schema_digest: str
    output_width: int
    port: str = 'shared_encoder_v1'

    def __post_init__(self):
        for name in ('encoder_digest', 'weights_digest', 'observation_schema_digest',
                     'feature_schema_digest', 'normalization_digest', 'input_units_digest',
                     'objective_digest', 'output_schema_digest'):
            _digest(getattr(self, name), name)
        _uint(self.generation, 'generation')
        if self.generation == 0:
            raise ContractError('Generation V1 must be nonzero')
        if self.port not in ('shared_encoder_v1', 'legacy_neuron_runtime_v1'):
            raise ContractError('unknown port')
        maximum = MAX_SHARED_WIDTH if self.port == 'shared_encoder_v1' else MAX_LEGACY_RUNTIME_WIDTH
        if not isinstance(self.input_width, int) or isinstance(self.input_width, bool) or not 1 <= self.input_width <= maximum:
            raise ContractError(f'{self.port} width must be 1..{maximum}; no silent truncation')
        output_maximum = MAX_SHARED_WIDTH if self.port == 'shared_encoder_v1' else MAX_REPRESENTATION_WIDTH
        if not isinstance(self.output_width, int) or isinstance(self.output_width, bool) or not 1 <= self.output_width <= output_maximum:
            raise ContractError(f'{self.port} output width must be 1..{output_maximum}')


@dataclass(frozen=True)
class EventScope:
    agent_id: str
    run_id: str
    principal_digest: str
    stream_id: str

    def __post_init__(self):
        for name in ('agent_id', 'run_id', 'stream_id'):
            _id(getattr(self, name), name)
        _digest(self.principal_digest, 'principal_digest')


@dataclass(frozen=True)
class EventEnvelope:
    scope: EventScope
    binding: FeatureBinding
    logical_sequence: int
    monotonic_micros: int
    deadline_micros: int
    source_frontier: str
    input_digest: str
    ndu_snapshot_digest: str

    def __post_init__(self):
        if not isinstance(self.scope, EventScope) or not isinstance(self.binding, FeatureBinding):
            raise ContractError('scope and binding types required')
        for name in ('logical_sequence', 'monotonic_micros', 'deadline_micros'):
            _uint(getattr(self, name), name)
        if self.logical_sequence == 0:
            raise ContractError('logical sequence starts at one')
        if self.deadline_micros < self.monotonic_micros:
            raise ContractError('event deadline precedes its admission time')
        for name in ('source_frontier', 'input_digest', 'ndu_snapshot_digest'):
            _digest(getattr(self, name), name)


class EventClock:
    """Explicit scope/model/sequence isolation for stream state.

    Frontier changes are preserved in the envelope, not forbidden: a legitimate
    stream advances its sources. A changed generation or schema requires an
    explicit new session; there is no transfer of recurrent state by accident.
    """
    def __init__(self):
        self.previous: EventEnvelope | None = None

    def check(self, event: EventEnvelope) -> float | None:
        old = self.previous
        if old is None:
            return None
        if event.scope != old.scope or event.binding != old.binding:
            raise ContractError('stream scope/model/units/schema changed; create an explicit new session')
        if event.logical_sequence != old.logical_sequence + 1:
            raise ContractError('noncontiguous event sequence; replay or repair the missing interval')
        if event.monotonic_micros < old.monotonic_micros:
            raise ContractError('monotonic time regressed')
        return (event.monotonic_micros - old.monotonic_micros) / 1_000_000

    def commit(self, event: EventEnvelope) -> float | None:
        elapsed_seconds = self.check(event)
        self.previous = event
        return elapsed_seconds


def elapsed_time_features(elapsed_seconds: float | None,
                          timescales_seconds: Sequence[float]) -> tuple[float, ...]:
    """Bounded physical-time features, not the core's learned internal clock.

    First feature marks a first event; each remaining feature is dt/(dt+tau).
    Units are seconds. None is an unknown preceding interval, not observed zero.
    No trainable parameter and no hidden clipping are introduced.
    """
    scales = tuple(_real(x, 'timescale_seconds') for x in timescales_seconds)
    if not scales or any(x <= 0 for x in scales):
        raise ContractError('positive nonempty physical timescales required')
    if elapsed_seconds is None:
        return (1.,) + (0.,) * len(scales)
    elapsed_seconds = _real(elapsed_seconds, 'elapsed_seconds')
    if elapsed_seconds < 0:
        raise ContractError('elapsed time cannot be negative')
    return (0.,) + tuple(0. if elapsed_seconds == 0 else 1. / (1. + x / elapsed_seconds)
                        for x in scales)


def pack_projected_modalities(widths: Mapping[str, int],
                              observations: Mapping[str, Sequence[float] | None]) -> tuple[float, ...]:
    """Concatenate explicitly ordered projected modalities and missing flags.

    Inputs are already admitted/projected values, not raw image/audio encoders.
    None denotes absence. An observed all-zero vector has a different mask.
    The ordering and widths must be included in feature_schema_digest externally.
    """
    if not 1 <= len(widths) <= 32 or set(widths) != set(observations):
        raise ContractError('require 1..32 declared modalities and explicit presence/absence for each')
    output = []
    missing = []
    for name, width in widths.items():
        _id(name, 'modality')
        if not isinstance(width, int) or isinstance(width, bool) or not 1 <= width <= 1024:
            raise ContractError('projected modality width must be 1..1024')
        values = observations[name]
        if values is None:
            output.extend([0.] * width)
            missing.append(1.)
        else:
            values = tuple(_real(x, name) for x in values)
            if len(values) != width or any(abs(x) > 8 for x in values):
                raise ContractError('modality shape/range mismatch')
            output.extend(values)
            missing.append(0.)
    if len(output) + len(missing) > MAX_SHARED_WIDTH:
        raise ContractError('fused modality/missing-mask width exceeds shared port')
    return tuple(output + missing)


class PhysicalMemoryBank:
    """Optional causal fixed multi-timescale front end, separate from HCSN core.

    m'(t)=(x_hold-m)/tau with the LAST observed input held until the next event.
    First event starts zero memory and installs its current observation as hold.
    This avoids retroactively using a new event as the input over the preceding
    unobserved interval. Missing-data policy and units are supplied by the schema.
    It is not claimed to be a learned Foundation Model or calibrated world model.
    """
    def __init__(self, width: int, timescales_seconds: Sequence[float]):
        if not isinstance(width, int) or isinstance(width, bool) or not 1 <= width <= MAX_SHARED_WIDTH:
            raise ContractError('invalid bank width')
        self.width = width
        self.scales = tuple(_real(x, 'timescale_seconds') for x in timescales_seconds)
        if not self.scales or any(x <= 0 for x in self.scales):
            raise ContractError('positive nonempty timescales required')
        self.clock = EventClock()
        self.memory = tuple((0.,) * width for _ in self.scales)
        self.held_input: tuple[float, ...] | None = None

    def observe(self, event: EventEnvelope, values: Sequence[float]) -> tuple[tuple[float, ...], ...]:
        values = tuple(_real(x, 'bank observation') for x in values)
        if len(values) != self.width or any(abs(x) > 8 for x in values):
            raise ContractError('bank observation shape/range mismatch')
        delta = self.clock.check(event)
        next_memory = self.memory
        if delta is not None:
            if self.held_input is None:
                raise ContractError('incomplete memory checkpoint')
            # -expm1 retains tiny elapsed-time contributions accurately.
            next_memory = tuple(tuple(old + (-math.expm1(-delta / tau)) * (held - old)
                                      for old, held in zip(row, self.held_input))
                                for tau, row in zip(self.scales, self.memory))
        # Commit only after validation and all calculations have succeeded.
        self.clock.commit(event)
        self.memory, self.held_input = next_memory, values
        return self.memory


@dataclass(frozen=True)
class CellRepresentation:
    drive_q24: tuple[int, ...]
    prediction_q24: tuple[int, ...]

    def __post_init__(self):
        object.__setattr__(self, 'drive_q24', q24_vector(self.drive_q24, maximum_width=MAX_REPRESENTATION_WIDTH))
        object.__setattr__(self, 'prediction_q24', q24_vector(self.prediction_q24, maximum_width=MAX_REPRESENTATION_WIDTH))
        if len(self.drive_q24) != len(self.prediction_q24):
            raise ContractError('drive and prediction must have the same width')


def export_representation(drive, prediction) -> CellRepresentation:
    return CellRepresentation(quantize_q24(drive, maximum_width=MAX_REPRESENTATION_WIDTH),
                              quantize_q24(prediction, maximum_width=MAX_REPRESENTATION_WIDTH))


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    kind: str
    allowed: bool

    def __post_init__(self):
        _id(self.candidate_id, 'candidate_id')
        if self.kind not in ('action', 'abstain', 'slow_path') or type(self.allowed) is not bool:
            raise ContractError('invalid candidate kind or permission mask')


@dataclass(frozen=True)
class HeadBinding:
    cell_id: str
    role: CellRole
    features: FeatureBinding
    head_digest: str
    target_units_digest: str
    action_ids: tuple[str, ...]
    uncertainty_threshold_q24: int
    calibration_artifact_digest: str | None = None

    def __post_init__(self):
        _id(self.cell_id, 'cell_id')
        if not isinstance(self.role, CellRole) or not isinstance(self.features, FeatureBinding):
            raise ContractError('typed cell role/feature binding required')
        _digest(self.head_digest, 'head_digest')
        _digest(self.target_units_digest, 'target_units_digest')
        object.__setattr__(self, 'action_ids', tuple(self.action_ids))
        if not 1 <= len(self.action_ids) <= MAX_ACTIONS or len(set(self.action_ids)) != len(self.action_ids):
            raise ContractError('1..16 unique explicit action IDs required')
        for action in self.action_ids:
            _id(action, 'action_id')
        _uint(self.uncertainty_threshold_q24, 'uncertainty_threshold_q24', Q24_LIMIT)
        if (len(self.action_ids) + 2) * self.features.output_width > MAX_HEAD_WEIGHTS:
            raise ContractError('native affine head weight limit exceeded')
        if self.calibration_artifact_digest is not None:
            _digest(self.calibration_artifact_digest, 'calibration_artifact_digest')


@dataclass(frozen=True)
class AdvisoryHeadResult:
    action_logits_q24: tuple[int, ...]
    value_q24: int
    uncertainty_q24: int
    selected_candidate: str | None
    status: str
    reason: str
    policy_ppm: tuple[tuple[str, bool, int], ...]
    calibration_declared: bool
    authority: str = 'advisory_only'


def export_cell_head(binding: HeadBinding, event_binding: FeatureBinding,
                     action_logits, value: float, uncertainty: float,
                     candidates: Sequence[Candidate]) -> AdvisoryHeadResult:
    """Strict head readout and an explicitly deterministic advisory policy.

    Action tie-break is declared action order; it is not a claimed optimal NDU
    aggregation. No confidence probability is invented from uncertainty. A head
    without a declared calibration artifact abstains (or asks an allowed slow
    path). A supplied digest is NOT calibration verification: the native owner
    must validate the artifact, its measurements, and every effect separately.
    """
    if binding.features != event_binding:
        raise ContractError('encoder/generation/schema/normalization/units/objective mismatch')
    logits = quantize_q24(action_logits, maximum_width=MAX_ACTIONS)
    if len(logits) != len(binding.action_ids):
        raise ContractError('action order/width mismatch')
    value_q24, uncertainty_q24 = quantize_q24((value, uncertainty))
    if _real(uncertainty, 'uncertainty') < 0:
        raise ContractError('uncertainty must be nonnegative')
    candidates = tuple(candidates)
    if not candidates or len({c.candidate_id for c in candidates}) != len(candidates):
        raise ContractError('require unique candidates')
    actions = {c.candidate_id: c for c in candidates if c.kind == 'action'}
    if set(actions) != set(binding.action_ids):
        raise ContractError('complete action candidate set must match trained head order')
    calibration_declared = binding.calibration_artifact_digest is not None
    selected = None
    if not calibration_declared:
        reason = 'no_calibration_artifact'
    elif uncertainty_q24 > binding.uncertainty_threshold_q24:
        reason = 'uncertainty_exceeds_threshold'
    else:
        legal = [(logit, -i, action) for i, (action, logit) in
                 enumerate(zip(binding.action_ids, logits)) if actions[action].allowed]
        reason = 'no_legal_action' if not legal else 'highest_legal_logit'
        if legal:
            selected = max(legal)[2]
    if selected is not None:
        status = 'action_proposal'
    else:
        fallback = next((c for c in candidates if c.kind == 'abstain' and c.allowed), None)
        if fallback is None:
            fallback = next((c for c in candidates if c.kind == 'slow_path' and c.allowed), None)
        if fallback is None:
            status = 'rejected'
        else:
            selected, status = fallback.candidate_id, fallback.kind
    policy = tuple((c.candidate_id, c.allowed, 1_000_000 if c.candidate_id == selected else 0)
                   for c in candidates)
    return AdvisoryHeadResult(logits, value_q24, uncertainty_q24, selected,
                              status, reason, policy, calibration_declared)


@dataclass(frozen=True)
class SharedReadout:
    event: EventEnvelope
    features_q24: tuple[int, ...]
    cell_ids: tuple[str, ...]

    def __post_init__(self):
        object.__setattr__(self, 'features_q24', q24_vector(self.features_q24))
        object.__setattr__(self, 'cell_ids', tuple(self.cell_ids))
        if len(self.features_q24) != self.event.binding.output_width:
            raise ContractError('shared readout width differs from bound output schema')
        if not 1 <= len(self.cell_ids) <= MAX_SHARED_CELLS or len(set(self.cell_ids)) != len(self.cell_ids):
            raise ContractError('shared readout requires 1..4096 unique cells')
        for value in self.cell_ids:
            _id(value, 'cell_id')

    def for_cell(self, cell_id: str) -> tuple[int, ...]:
        if cell_id not in self.cell_ids:
            raise ContractError('cell not admitted to shared invocation')
        return self.features_q24


def export_shared_readout(event: EventEnvelope, features, cell_ids) -> SharedReadout:
    return SharedReadout(event, quantize_q24(features), tuple(cell_ids))


def declared_role_inventory(trained_heads: Mapping[CellRole, str] | None = None):
    """Registry coverage is not training coverage. Missing roles remain explicit."""
    trained_heads = {} if trained_heads is None else dict(trained_heads)
    if any(not isinstance(role, CellRole) for role in trained_heads):
        raise ContractError('unknown role')
    for digest in trained_heads.values():
        _digest(digest, 'trained head artifact')
    return tuple(MappingProxyType(dict(tag=int(role), role=ROLE_NAMES[int(role)],
                 artifact_digest=trained_heads.get(role),
                 status='artifact_declared_not_evaluated' if role in trained_heads else 'no_trained_artifact'))
                 for role in CellRole)


class SharedStemSession:
    """One HCSN call per event with an explicit trained readout projection.

    Caller must load/verify the actual checkpoint and preserve immutable weights.
    The version guard detects ordinary in-place Torch edits; it is not a secure
    integrity check and does not replace the artifact owner's byte verification.
    All returned readouts are tuples. No state/clock change is committed if a
    shape, range or binding check fails. Actual native owner journaling remains
    outside this research adapter.
    """
    def __init__(self, model, binding: FeatureBinding, *, projection_head: str):
        if model.config.input_dim != binding.input_width:
            raise ContractError('model input width does not match declared feature schema')
        if projection_head not in model.config.heads or model.config.heads[projection_head]['dim'] != binding.output_width:
            raise ContractError('a real model head with the exact shared output width is required')
        self.model, self.binding, self.projection_head = model, binding, projection_head
        self.clock = EventClock()
        self._state = None
        self._versions = tuple((id(p), p._version) for p in model.parameters())

    def forward(self, event: EventEnvelope, input_q24: Sequence[int], cell_ids: Sequence[str]):
        import torch
        if event.binding != self.binding:
            raise ContractError('event differs from frozen model binding')
        if tuple((id(p), p._version) for p in self.model.parameters()) != self._versions:
            raise ContractError('model weights changed inside an inference generation')
        elapsed = self.clock.check(event)
        maximum = MAX_SHARED_WIDTH if self.binding.port == 'shared_encoder_v1' else MAX_LEGACY_RUNTIME_WIDTH
        values = q24_vector(input_q24, maximum_width=maximum)
        if len(values) != self.binding.input_width:
            raise ContractError('input width mismatch')
        # Validate membership before invoking an expensive model.
        cell_ids = tuple(cell_ids)
        if not 1 <= len(cell_ids) <= MAX_SHARED_CELLS or len(set(cell_ids)) != len(cell_ids):
            raise ContractError('shared invocation requires 1..4096 unique cells')
        for cell in cell_ids:
            _id(cell, 'cell_id')
        parameter = next(self.model.parameters())
        tensor = torch.tensor(values, device=parameter.device, dtype=torch.float64).div(Q24)
        tensor = tensor.to(parameter.dtype).reshape(1, 1, -1)
        if parameter.device.type == 'cuda':
            torch.cuda.synchronize(parameter.device)
        start = time.perf_counter_ns()
        with torch.no_grad():
            output = self.model(tensor, state=self._state)
        if parameter.device.type == 'cuda':
            torch.cuda.synchronize(parameter.device)
        elapsed_micros = (time.perf_counter_ns() - start + 999) // 1000
        raw_heads = {name: tuple(value[0, 0].to(torch.float64).cpu().tolist())
                     for name, value in output['heads'].items()}
        shared = export_shared_readout(event, raw_heads[self.projection_head], cell_ids)
        next_state = tuple(tuple(value.detach().clone() for value in layer) for layer in output['state'])
        self.clock.commit(event)
        self._state = next_state
        return MappingProxyType(dict(shared=shared, heads=MappingProxyType(raw_heads),
            elapsed_seconds=elapsed, model_latency_micros=elapsed_micros,
            resident_bytes=None, transient_allocation_bytes=None,
            status='research_adapter_output', native_owner_receipt=None))

