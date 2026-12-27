"""Fixed training-replay retention gates for HCSN weight editing.

This gate participates in optimization. Its anchors are training data, never
an untouched development/test claim. Source identifiers are caller-provided
provenance, not authentication. Publication still belongs to the Hepta owner.
"""
from __future__ import annotations

import dataclasses
import copy
import hashlib
import math
from collections.abc import Iterable, Mapping
from typing import Any

import torch
from torch import Tensor, nn

try:
    from .weight_edit_train import HeadTarget, _head_modules, _head_signal
except ImportError:
    from weight_edit_train import HeadTarget, _head_modules, _head_signal


@dataclasses.dataclass(frozen=True)
class HeadContract:
    role: str
    kind: str
    units: str
    objective_id: str
    target_schema_id: str
    normalization_id: str

    def __post_init__(self):
        if self.kind not in ('mse', 'ce'):
            raise ValueError('head kind must be mse or ce')
        for field in dataclasses.fields(self):
            if not isinstance(getattr(self, field.name), str) or not getattr(self, field.name):
                raise ValueError(f'{field.name} must be a nonempty explicit contract identifier')


@dataclasses.dataclass
class ReplayBatch:
    inputs: Tensor
    targets: Mapping[str, HeadTarget]
    contracts: Mapping[str, HeadContract]
    source_id: str
    partition: str = 'training_replay'


@dataclasses.dataclass(frozen=True)
class RetentionRule:
    """Per-head limits in that contract's normalized loss units.

    The increase limit is always relative to the fixed reference checkpoint,
    not the previously accepted step. ``max_loss`` is an optional hard cap.
    For MSE, drift is mean squared normalized prediction displacement. For
    CE, drift is mean squared displacement of the class probabilities.
    """
    max_loss_increase: float = 0.0
    relative_loss_increase: float = 0.0
    max_loss: float | None = None
    max_prediction_drift: float | None = None

    def __post_init__(self):
        for field in dataclasses.fields(self):
            value = getattr(self, field.name)
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f'{field.name} must be finite and nonnegative')


def _tensor_digest(value: Tensor) -> str:
    tensor = value.detach().cpu().contiguous()
    # The byte view supports BF16 without a NumPy BF16 conversion.
    raw = tensor.reshape(-1).view(torch.uint8).numpy().tobytes()
    return hashlib.sha256(str(tensor.dtype).encode() + repr(tuple(tensor.shape)).encode() + raw).hexdigest()


def _clone_target(target: HeadTarget) -> HeadTarget:
    return dataclasses.replace(target, values=target.values.detach().cpu().clone(),
        mask=None if target.mask is None else target.mask.detach().cpu().clone(),
        scale=target.scale.detach().cpu().clone() if isinstance(target.scale, Tensor) else target.scale)


class ReplayAcceptanceGuard:
    """Pure candidate evaluator with immutable, source-bound replay anchors.

    Example::

        guard = ReplayAcceptanceGuard(model, batches, rules, reference_id=sha)
        trainer.step(x, labels, acceptance_guard=guard)

    The stored baseline and optional teacher outputs remain fixed across
    calls. Rebuilding the gate every step would permit accumulated forgetting.
    The reference identifier must be bound by the caller to its model artifact.
    """

    def __init__(self, reference_model: nn.Module, batches: Iterable[ReplayBatch],
                 rules: Mapping[str, RetentionRule], *, reference_id: str,
                 scan_mode: str | None = None):
        if not reference_id:
            raise ValueError('reference_id is required')
        if not rules:
            raise ValueError('at least one per-head retention rule is required')
        self.reference_id = reference_id
        self.scan_mode = scan_mode
        self.rules = dict(rules)
        self.contracts: dict[str, HeadContract] = {}
        self.batches: list[ReplayBatch] = []
        self.anchor_manifest: list[dict[str, Any]] = []
        self.teacher_outputs: dict[tuple[int, str], Tensor] = {}
        heads = _head_modules(reference_model)
        self.output_widths = {name: heads[name].out_features for name in self.rules if name in heads}
        for name, rule in self.rules.items():
            if name not in heads or not isinstance(rule, RetentionRule):
                raise ValueError(f'unknown head or invalid rule: {name}')
        for batch in batches:
            if batch.partition != 'training_replay':
                raise ValueError('acceptance anchors participate in training; dev/test partitions are forbidden')
            if not batch.source_id:
                raise ValueError('each replay batch requires a source_id')
            targets, contracts, hashes = {}, {}, {}
            for name in self.rules:
                if name not in batch.targets:
                    continue
                target = batch.targets[name]
                contract = batch.contracts.get(name)
                if not isinstance(target, HeadTarget) or not isinstance(contract, HeadContract):
                    raise TypeError('each protected target needs HeadTarget and HeadContract')
                if target.kind != contract.kind:
                    raise ValueError(f'target kind disagrees with head contract: {name}')
                previous = self.contracts.setdefault(name, contract)
                if previous != contract:
                    raise ValueError(f'role, unit, objective, schema or normalization mismatch: {name}')
                copied = _clone_target(target)
                targets[name], contracts[name] = copied, contract
                hashes[name] = {'values': _tensor_digest(copied.values),
                    'mask': None if copied.mask is None else _tensor_digest(copied.mask),
                    'scale': _tensor_digest(torch.as_tensor(copied.scale)),
                    'provenance': copied.provenance}
            if not targets:
                continue
            inputs = batch.inputs.detach().cpu().clone()
            self.batches.append(ReplayBatch(inputs, targets, contracts, batch.source_id))
            self.anchor_manifest.append({'source_id': batch.source_id, 'partition': batch.partition,
                'inputs_sha256': _tensor_digest(inputs), 'heads': hashes})
        if not self.batches or set(self.contracts) != set(self.rules):
            raise ValueError('every protected head needs at least one replay batch')
        self.reference_metrics = self._measure(reference_model, capture_teacher=True)
        for name, metrics in self.reference_metrics.items():
            if not metrics['active_components'] or not math.isfinite(metrics['loss']):
                raise ValueError(f'protected head needs finite, observed training replay: {name}')

    @torch.no_grad()
    def _measure(self, model: nn.Module, *, capture_teacher=False) -> dict[str, dict[str, Any]]:
        heads = _head_modules(model)
        if any(name not in heads for name in self.rules):
            raise ValueError('candidate is missing a protected head')
        if any(heads[name].out_features != self.output_widths[name] for name in self.rules):
            raise ValueError('candidate changed a protected output width')
        device = next(model.parameters()).device
        sums = {name: 0.0 for name in self.rules}
        counts = {name: 0 for name in self.rules}
        drift_sums = {name: 0.0 for name in self.rules}
        drift_counts = {name: 0 for name in self.rules}
        for index, batch in enumerate(self.batches):
            kwargs = {'scan_mode': self.scan_mode} if self.scan_mode is not None else {}
            if hasattr(model, 'input_projection'):
                inputs = batch.inputs.to(device=device, dtype=model.input_projection.weight.dtype)
            else:
                inputs = batch.inputs.to(device)
                if hasattr(model, 'lm_head'):
                    kwargs['return_logits'] = False
            output = model(inputs, **kwargs)
            hidden = output['hidden']
            for name, target in batch.targets.items():
                head = heads[name]
                prediction = torch.nn.functional.linear(hidden.to(head.weight.dtype), head.weight, head.bias).float()
                loss, _, valid, count = _head_signal(prediction, target)
                if count:
                    sums[name] += float(loss) * count
                    counts[name] += count
                rule = self.rules[name]
                if rule.max_prediction_drift is None:
                    continue
                view = prediction.softmax(-1) if target.kind == 'ce' else prediction
                if capture_teacher:
                    self.teacher_outputs[index, name] = view.detach().cpu().clone()
                teacher = self.teacher_outputs[index, name].to(device=view.device, dtype=view.dtype)
                if teacher.shape != view.shape:
                    raise ValueError(f'candidate changed protected output schema: {name}')
                if target.kind == 'ce':
                    difference = (view - teacher).square().mean(-1)
                    drift_count = int(valid.sum())
                    drift_sum = float(difference[valid].sum())
                else:
                    mask = torch.ones_like(view, dtype=torch.bool)
                    if target.mask is not None:
                        supplied = target.mask.to(view.device).bool()
                        if supplied.shape == view.shape[:-1]:
                            supplied = supplied.unsqueeze(-1)
                        mask &= torch.broadcast_to(supplied, view.shape)
                    scale = torch.as_tensor(target.scale, device=view.device, dtype=view.dtype)
                    difference = ((view - teacher) / scale).square()
                    drift_count = int(mask.sum())
                    drift_sum = float(difference[mask].sum())
                drift_sums[name] += drift_sum
                drift_counts[name] += drift_count
        return {name: {'loss': sums[name] / counts[name] if counts[name] else float('nan'),
            'active_components': counts[name],
            'prediction_drift': drift_sums[name] / drift_counts[name] if drift_counts[name] else None,
            'drift_components': drift_counts[name]}
            for name in self.rules}

    @torch.no_grad()
    def __call__(self, model: nn.Module) -> tuple[bool, Mapping[str, Any]]:
        current = self._measure(model)
        accepted, details = True, {}
        for name, rule in self.rules.items():
            reference = self.reference_metrics[name]['loss']
            ceiling = reference + rule.max_loss_increase + rule.relative_loss_increase * abs(reference)
            if rule.max_loss is not None:
                ceiling = min(ceiling, rule.max_loss)
            measured = current[name]
            loss = measured['loss']
            drift = measured['prediction_drift']
            okay = math.isfinite(loss) and loss <= ceiling
            if rule.max_prediction_drift is not None:
                okay = okay and drift is not None and math.isfinite(drift) and drift <= rule.max_prediction_drift
            accepted = accepted and okay
            details[name] = {**dataclasses.asdict(self.contracts[name]), **measured,
                'loss': loss if math.isfinite(loss) else None,
                'prediction_drift': drift if drift is None or math.isfinite(drift) else None,
                'reference_loss': reference, 'loss_ceiling': ceiling,
                'prediction_drift_ceiling': rule.max_prediction_drift, 'accepted': bool(okay)}
        return bool(accepted), {'reference_id': self.reference_id, 'partition': 'training_replay',
            'heads': details, 'held_out_claim': False}

    def manifest(self) -> dict[str, Any]:
        return copy.deepcopy({'reference_id': self.reference_id, 'partition': 'training_replay',
            'anchor_batches': self.anchor_manifest,
            'output_widths': self.output_widths,
            'contracts': {name: dataclasses.asdict(value) for name, value in self.contracts.items()},
            'rules': {name: dataclasses.asdict(value) for name, value in self.rules.items()},
            'reference_metrics': self.reference_metrics,
            'teacher_metrics': 'CE probability MSE; MSE scaled prediction displacement squared',
            'holdout_status': 'optimization anchors; never an independent evaluation claim'})

    def state_dict(self) -> dict[str, Any]:
        """Return a Torch-checkpoint-safe full snapshot, including fixed teachers.

        This is intentionally larger than manifest(). It contains training
        replay tensors and must be stored with the same data access controls.
        Every tensor is copied, so later calls cannot mutate the snapshot.
        """
        batches = []
        for batch in self.batches:
            targets = {}
            for name, target in batch.targets.items():
                copied = _clone_target(target)
                targets[name] = {field.name: getattr(copied, field.name) for field in dataclasses.fields(copied)}
            batches.append({'inputs': batch.inputs.detach().cpu().clone(), 'targets': targets,
                'source_id': batch.source_id, 'partition': batch.partition,
                'contracts': {name: dataclasses.asdict(value) for name, value in batch.contracts.items()}})
        return {'state_version': 1, 'reference_id': self.reference_id, 'scan_mode': self.scan_mode,
            'rules': {name: dataclasses.asdict(value) for name, value in self.rules.items()},
            'contracts': {name: dataclasses.asdict(value) for name, value in self.contracts.items()},
            'output_widths': self.output_widths.copy(), 'batches': batches,
            'anchor_manifest': copy.deepcopy(self.anchor_manifest),
            'reference_metrics': copy.deepcopy(self.reference_metrics),
            'teacher_outputs': {key: value.detach().cpu().clone() for key, value in self.teacher_outputs.items()}}

    @classmethod
    def from_state_dict(cls, state: Mapping[str, Any]) -> 'ReplayAcceptanceGuard':
        """Restore the fixed gate without evaluating or adopting a new teacher.

        The enclosing checkpoint's integrity and owner authorization remain
        the caller's responsibility. Stored tensor hashes and target contracts
        are rechecked here to detect accidental anchor substitution.
        """
        if state.get('state_version') != 1 or not state.get('reference_id'):
            raise ValueError('invalid replay guard checkpoint version/reference')
        guard = cls.__new__(cls)
        guard.reference_id, guard.scan_mode = state['reference_id'], state['scan_mode']
        guard.rules = {name: RetentionRule(**value) for name, value in state['rules'].items()}
        guard.contracts = {name: HeadContract(**value) for name, value in state['contracts'].items()}
        guard.output_widths = {name: int(value) for name, value in state['output_widths'].items()}
        if (not guard.rules or set(guard.rules) != set(guard.contracts)
                or set(guard.rules) != set(guard.output_widths)
                or min(guard.output_widths.values()) < 1):
            raise ValueError('inconsistent restored head contract')
        guard.batches, guard.anchor_manifest = [], []
        counts = {name: 0 for name in guard.rules}
        expected_teacher_shapes = {}
        for index, saved in enumerate(state['batches']):
            if saved['partition'] != 'training_replay' or not saved['source_id']:
                raise ValueError('restored anchors must be source-bound training replay')
            inputs = saved['inputs'].detach().cpu().clone()
            targets, contracts, hashes = {}, {}, {}
            for name, values in saved['targets'].items():
                if name not in guard.rules:
                    raise ValueError('restored target is not a protected head')
                target = _clone_target(HeadTarget(**values))
                contract = HeadContract(**saved['contracts'][name])
                if contract != guard.contracts[name] or contract.kind != target.kind:
                    raise ValueError('restored target unit/schema contract mismatch')
                shape = tuple(target.values.shape) + (guard.output_widths[name],) if target.kind == 'ce' else tuple(target.values.shape)
                if not shape or shape[-1] != guard.output_widths[name]:
                    raise ValueError('restored target width mismatch')
                _, _, _, count = _head_signal(torch.zeros(shape), target)
                counts[name] += count
                if guard.rules[name].max_prediction_drift is not None:
                    expected_teacher_shapes[index, name] = shape
                targets[name], contracts[name] = target, contract
                hashes[name] = {'values': _tensor_digest(target.values),
                    'mask': None if target.mask is None else _tensor_digest(target.mask),
                    'scale': _tensor_digest(torch.as_tensor(target.scale)), 'provenance': target.provenance}
            if not targets:
                raise ValueError('empty restored replay batch')
            guard.batches.append(ReplayBatch(inputs, targets, contracts, saved['source_id']))
            guard.anchor_manifest.append({'source_id': saved['source_id'], 'partition': 'training_replay',
                'inputs_sha256': _tensor_digest(inputs), 'heads': hashes})
        if guard.anchor_manifest != state['anchor_manifest']:
            raise ValueError('restored training anchor hash mismatch')
        guard.reference_metrics = copy.deepcopy(state['reference_metrics'])
        if set(guard.reference_metrics) != set(guard.rules):
            raise ValueError('restored reference metrics are incomplete')
        for name, metrics in guard.reference_metrics.items():
            if (not counts[name] or metrics['active_components'] != counts[name]
                    or not math.isfinite(metrics['loss']) or metrics['loss'] < 0):
                raise ValueError('invalid restored reference loss/count')
        guard.teacher_outputs = {key: value.detach().cpu().clone() for key, value in state['teacher_outputs'].items()}
        if set(guard.teacher_outputs) != set(expected_teacher_shapes):
            raise ValueError('restored teacher outputs are incomplete')
        for key, value in guard.teacher_outputs.items():
            if tuple(value.shape) != expected_teacher_shapes[key] or not torch.isfinite(value).all():
                raise ValueError('invalid restored teacher tensor')
        return guard
