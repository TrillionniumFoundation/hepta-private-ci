"""Conditional HCSN edits with retained affine actions and atomic admission.

Targets are supplied margin/Risk pairs. The evaluator owns the task loss and
must replay the real recurrence, including its feature map, from fixed inputs.
"""
from dataclasses import dataclass
import hashlib
import inspect
import math
from pathlib import Path
import sys
from threading import RLock
from types import MappingProxyType
import numpy as np

BASE = Path(__file__).resolve().parents[1]
LEGACY = BASE / 'fixed_upper_moving_implicit_edit_20261222'
sys.path.insert(0, str(LEGACY))
from edit import prepare_targets
from implicit import MovingImplicit, frozen

if Path(inspect.getfile(prepare_targets)).resolve() != LEGACY / 'edit.py':
    raise ImportError('conflicting legacy edit module; use an isolated process')
if Path(inspect.getfile(MovingImplicit)).resolve() != LEGACY / 'implicit.py':
    raise ImportError('conflicting legacy implicit module; use an isolated process')


def source_manifest():
    paths = [Path(__file__).resolve(), LEGACY / 'edit.py', LEGACY / 'implicit.py',
             LEGACY / 'bounds.py', BASE / 'fixed_upper_moving_phase_20261222/moving.py',
             BASE / 'fixed_upper_geometry_20261222/geometry.py',
             BASE / 'fixed_upper_cost_20261222/fixed_upper.py']
    return tuple((str(p.relative_to(BASE)), hashlib.sha256(p.read_bytes()).hexdigest())
                 for p in paths)


LOADED_SOURCES = source_manifest()


def design(features, width):
    a = np.asarray(features, dtype=float)
    if a.ndim != 2 or a.shape[1] != width - 1 or not np.isfinite(a).all():
        raise ValueError('finite row features of the declared width required')
    return frozen(np.column_stack((a, np.ones(len(a)))))


@dataclass(frozen=True)
class State:
    version: int
    theta: np.ndarray
    retained_design: np.ndarray


@dataclass(frozen=True)
class Candidate:
    base: State
    sources: tuple
    signature: str
    feature_version: str
    evaluator_version: str
    features: np.ndarray
    plan: object
    theta: np.ndarray
    diagnostics: object


@dataclass(frozen=True)
class Evaluation:
    loss: float
    retained: np.ndarray
    steps: int


@dataclass(frozen=True)
class Gates:
    pair_tolerance: float = 1e-7
    preserve_tolerance: float = 1e-10
    rollout_tolerance: float = 1e-8
    min_improvement: float = 1e-12


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str
    version: int
    metrics: object


@dataclass(frozen=True)
class Rollout:
    states: np.ndarray
    pairs: np.ndarray
    designs: np.ndarray
    steps: int
    root_equation_evaluations: int


def rollout(operator, theta, inputs, initial, feature_fn=None):
    """Replay every state; optional feature_fn(input_row, current_state)."""
    theta = np.asarray(theta, dtype=float)
    inputs = np.asarray(inputs, dtype=float)
    if theta.ndim != 2 or theta.shape[1] != 2 or not np.isfinite(theta).all():
        raise ValueError('finite two-channel affine weights required')
    if inputs.ndim != 2 or len(inputs) == 0 or not np.isfinite(inputs).all():
        raise ValueError('finite nonempty input sequence required')
    state = operator.state(initial)
    states, pairs, rows, evaluations = [state], [], [], 0
    for item in inputs:
        features = item if feature_fn is None else feature_fn(frozen(item), state)
        row = design(np.asarray(features)[None, :], len(theta))[0]
        step = operator.step(state, operator.raw_control(row @ theta))
        if step.energy_after > step.energy_upper + 1e-10:
            raise ArithmeticError('replay violates the numerical energy check')
        state = step.after
        states.append(state)
        pairs.append(step.observation.value[[2, 1]])
        rows.append(row)
        evaluations += step.function_evaluations
    return Rollout(frozen(states), frozen(pairs), frozen(rows), len(inputs), evaluations)


class AtomicEditor:
    """Admit one immutable candidate or leave the complete state unchanged.

Atomicity is in-process and guarded by a lock. It is not a persistent model
store. Retention is conditional on fixed features/operator; admission replays
the caller's task and retained trajectories before replacing the state.
"""

    def __init__(self, operator, prior_theta, *, preserved_features=None,
                 feature_version, evaluator_version, max_pending=32):
        theta = np.asarray(prior_theta, dtype=float)
        if type(max_pending) is not int or max_pending < 1:
            raise ValueError('positive integer pending proposal limit required')
        if not isinstance(operator, MovingImplicit):
            raise ValueError('MovingImplicit operator required')
        if theta.ndim != 2 or theta.shape[1] != 2 or len(theta) < 1 or not np.isfinite(theta).all():
            raise ValueError('finite (features plus intercept, 2) weights required')
        if not all(isinstance(v, str) and v for v in (feature_version, evaluator_version)):
            raise ValueError('feature and evaluator version identities required')
        if source_manifest() != LOADED_SOURCES:
            raise ValueError('loaded implementation source changed')
        retained = np.empty((0, len(theta) - 1)) if preserved_features is None else preserved_features
        self.operator = operator
        self.feature_version, self.evaluator_version = feature_version, evaluator_version
        self.sources, self.signature = LOADED_SOURCES, operator.signature()
        self._state = State(0, frozen(theta), design(retained, len(theta)))
        self._lock = RLock()
        self._max_pending = max_pending
        self._issued = {}

    @property
    def state(self):
        with self._lock:
            return self._state

    def propose(self, features, before, desired_pairs, *, feature_version,
                ridge=1e-10, trust_radius=1., control_tolerance=1e-7, rank_rtol=None):
        with self._lock:
            base = self._state
            if (feature_version != self.feature_version or source_manifest() != self.sources
                    or self.operator.signature() != self.signature):
                raise ValueError('source, operator or feature contract changed')
        if not all(math.isfinite(v) and v > 0 for v in (ridge, trust_radius, control_tolerance)):
            raise ValueError('positive finite ridge, trust radius and control tolerance required')
        x = design(features, len(base.theta))
        if len(x) == 0:
            raise ValueError('nonempty edit anchors required')
        plan = prepare_targets(self.operator, before, desired_pairs)
        if len(plan.before) != len(x):
            raise ValueError('anchor row counts differ')
        k = base.retained_design
        rtol = np.finfo(float).eps * max(k.shape) if rank_rtol is None else rank_rtol
        if not math.isfinite(rtol) or rtol <= 0:
            raise ValueError('positive finite relative rank threshold required')
        if len(k):
            _, singular, vt = np.linalg.svd(k, full_matrices=len(k) < k.shape[1])
            rank = int(np.count_nonzero(singular > rtol * singular[0]))
            q = vt[rank:].T
        else:
            singular, rank, q = np.empty(0), 0, np.eye(len(base.theta))
        if q.shape[1] == 0:
            raise ValueError('full_rank_retention: no nonzero preserved update exists')
        a, residual = x @ q, plan.raw_targets - x @ base.theta
        possible = np.linalg.lstsq(a, residual, rcond=None)[0]
        floor = float(np.linalg.norm(residual - a @ possible))
        if floor > control_tolerance:
            raise ValueError('incompatible_targets: projected control residual exceeds tolerance')
        augmented = np.vstack((a, math.sqrt(ridge) * np.eye(q.shape[1])))
        rhs = np.vstack((residual, np.zeros((q.shape[1], 2))))
        solution = np.linalg.lstsq(augmented, rhs, rcond=None)[0]
        delta = q @ solution
        theta = base.theta + delta
        error = float(np.linalg.norm(x @ theta - plan.raw_targets))
        norm = float(np.linalg.norm(delta))
        leakage = float(np.linalg.norm(k @ delta))
        if not np.isfinite(theta).all() or norm > trust_radius or error > control_tolerance:
            raise ValueError('candidate exceeds finite, trust-radius or control-residual gate')
        diagnostics = MappingProxyType(dict(retained_rank=rank, nullity=q.shape[1],
            relative_rank_threshold=float(rtol), approximate_rank_requested=rank_rtol is not None,
            singular_values=singular.tolist(), irreducible_control_residual=floor,
            control_residual=error, update_norm=norm, retained_action_leakage=leakage,
            ridge=float(ridge), trust_radius=float(trust_radius),
            edit_forward_steps=0, edit_vjps=0))
        candidate = Candidate(base, self.sources, self.signature, self.feature_version,
                              self.evaluator_version, frozen(features), plan, frozen(theta), diagnostics)
        with self._lock:
            if self._state is not base:
                raise ValueError('state changed during proposal')
            if len(self._issued) >= self._max_pending:
                raise ValueError('pending proposal limit reached; discard a candidate')
            self._issued[id(candidate)] = (candidate, candidate.theta, float(trust_radius),
                                            tuple(vars(candidate).items()))
        return candidate

    def discard(self, candidate):
        """Release a pending proposal without changing the model state."""
        with self._lock:
            issued = self._issued.get(id(candidate))
            if issued is not None and issued[0] is candidate:
                del self._issued[id(candidate)]

    def accept(self, candidate, evaluator, *, features, before, feature_version,
               evaluator_version, gates=Gates()):
        """Evaluate old/new weights and atomically admit only a complete pass.

evaluator(theta) returns Evaluation(task_loss, retained_replay, actual_steps).
Version stamps are caller-owned contracts, not proof of evaluator correctness.
Exceptions and rejected decisions preserve the original state object.
"""
        if not isinstance(candidate, Candidate) or not isinstance(gates, Gates):
            raise ValueError('Candidate and Gates required')
        if not all(math.isfinite(v) and v >= 0 for v in vars(gates).values()):
            raise ValueError('finite nonnegative admission tolerances required')
        with self._lock:
            metrics = {}
            def decision(accepted, reason):
                return Decision(accepted, reason, self._state.version, MappingProxyType(metrics))
            if (candidate.base is not self._state or candidate.sources != self.sources
                    or candidate.signature != self.signature or source_manifest() != self.sources
                    or self.operator.signature() != self.signature):
                return decision(False, 'stale_source_operator_or_version')
            if (feature_version != self.feature_version or feature_version != candidate.feature_version
                    or evaluator_version != self.evaluator_version
                    or evaluator_version != candidate.evaluator_version):
                return decision(False, 'changed_feature_or_evaluator_version')
            if not (np.array_equal(features, candidate.features)
                    and np.array_equal(before, candidate.plan.before)):
                return decision(False, 'changed_features_or_old_states')
            issued = self._issued.get(id(candidate))
            if issued is None or issued[0] is not candidate:
                return decision(False, 'unissued_or_replaced_candidate')
            _, checked_theta, trust_radius, issued_fields = issued
            def issued_contract_unchanged():
                return (self._issued.get(id(candidate)) is issued
                        and all(getattr(candidate, name) is value
                                for name, value in issued_fields))
            if (not isinstance(candidate.theta, np.ndarray)
                    or candidate.theta.shape != checked_theta.shape
                    or not np.isfinite(candidate.theta).all()
                    or not np.array_equal(candidate.theta, checked_theta)):
                return decision(False, 'issued_candidate_weights_changed')
            if not issued_contract_unchanged():
                return decision(False, 'issued_candidate_contract_changed')
            x = design(features, len(checked_theta))
            delta = checked_theta - self._state.theta
            metrics['actual_update_norm'] = float(np.linalg.norm(delta))
            metrics['issued_trust_radius'] = trust_radius
            if not math.isfinite(metrics['actual_update_norm']) or metrics['actual_update_norm'] > trust_radius:
                return decision(False, 'issued_trust_radius_exceeded')
            metrics['retained_action_leakage'] = float(np.linalg.norm(self._state.retained_design @ delta))
            if metrics['retained_action_leakage'] > gates.preserve_tolerance:
                return decision(False, 'retained_action_leakage')
            controls = self.operator.raw_control(x @ checked_theta)
            steps = [self.operator.step(s, c) for s, c in zip(before, controls)]
            pairs = np.asarray([s.observation.value[[2, 1]] for s in steps])
            metrics['anchor_pair_error'] = float(np.max(abs(pairs - candidate.plan.desired_pairs)))
            metrics['anchor_forward_steps'] = len(steps)
            if metrics['anchor_pair_error'] > gates.pair_tolerance:
                return decision(False, 'anchor_pair_error')
            old = evaluator(self._state.theta)
            if not isinstance(old, Evaluation):
                raise ValueError('evaluator must return Evaluation')
            if not issued_contract_unchanged():
                return decision(False, 'issued_candidate_changed_during_evaluation')
            retained_old = frozen(old.retained)
            new = evaluator(checked_theta)
            if not isinstance(new, Evaluation):
                raise ValueError('evaluator must return Evaluation')
            if not issued_contract_unchanged():
                return decision(False, 'issued_candidate_changed_during_evaluation')
            retained_new = frozen(new.retained)
            valid = (math.isfinite(old.loss) and math.isfinite(new.loss)
                     and retained_old.shape == retained_new.shape and retained_old.size > 0
                     and np.isfinite(retained_old).all() and np.isfinite(retained_new).all()
                     and all(isinstance(v, int) and not isinstance(v, bool) and v > 0
                             for v in (old.steps, new.steps)))
            if not valid:
                return decision(False, 'invalid_evaluation')
            metrics.update(loss_before=float(old.loss), loss_after=float(new.loss),
                replay_steps=old.steps + new.steps,
                retained_replay_drift=float(np.max(abs(retained_new - retained_old))))
            if old.loss - new.loss <= gates.min_improvement:
                return decision(False, 'task_loss_did_not_improve')
            if metrics['retained_replay_drift'] > gates.rollout_tolerance:
                return decision(False, 'retained_replay_drift')
            if (candidate.base is not self._state or source_manifest() != self.sources
                    or self.operator.signature() != self.signature
                    or candidate.feature_version != self.feature_version
                    or candidate.evaluator_version != self.evaluator_version):
                return decision(False, 'changed_during_evaluation')
            self._state = State(self._state.version + 1, checked_theta,
                                frozen(np.vstack((self._state.retained_design, x))))
            self._issued.clear()
            return decision(True, 'accepted')
