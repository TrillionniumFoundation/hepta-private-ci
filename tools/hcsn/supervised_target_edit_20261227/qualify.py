"""Synthetic task-target, retention and physical realization checks."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

from targets import BASE, MovingImplicit, plan_targets

sys.path.insert(0, str(BASE / 'sequential_preserved_edit_20261227'))
from preserved import AtomicEditor, Evaluation, Gates, rollout, source_manifest


def qualify():
    start = time.perf_counter()
    operator = MovingImplicit()
    initial = np.array([-.2, -.2, -.5])
    before = np.tile(initial, (2, 1))
    features = np.eye(2)
    theta = np.array([[0., 0.], [0., 0.], [.86, 0.]])
    head = np.array([[1., .5], [-.3, 2.], [0., 0.]])
    goals = np.array([[.25, .32], [.29, .34]])
    step_count = 0
    current = []
    for old, row in zip(before, features):
        step = operator.step(old, operator.raw_control(np.r_[row, 1.] @ theta))
        current.append(step.observation.value[[2, 1]])
        step_count += 1
    current = np.asarray(current)
    # No adjoint is permitted anywhere in the task planner/editor path.
    original_pullback = MovingImplicit.pullback

    def forbidden(*args, **kwargs):
        raise AssertionError('cell VJP was called during no-BP target editing')

    MovingImplicit.pullback = forbidden
    checks = {}
    try:
        target = plan_targets(operator, before, current, head, goals,
                              reachability='exact', pair_radius=.05)
        checks['positive_projection_decrease'] = target.squared_loss_target < target.squared_loss_before
        checks['loss_identity'] = abs(target.squared_loss_before - target.squared_loss_target
                                      - target.projection_decrease) < 1e-12
        checks['trust_radius'] = np.max(np.linalg.norm(target.plan.desired_pairs - current, axis=1)) <= .05
        actual = []
        for old, raw in zip(before, target.plan.raw_targets):
            actual.append(operator.step(old, operator.raw_control(raw)).observation.value[[2, 1]])
            step_count += 1
        realization_error = float(np.max(np.abs(actual - target.plan.desired_pairs)))
        checks['independent_physical_realization'] = realization_error < 1e-10

        editor = AtomicEditor(operator, theta, preserved_features=np.zeros((1, 2)),
                              feature_version='fixed-input-v1', evaluator_version='fixed-output-goals-v1')
        candidate = editor.propose(features, before, target.plan.desired_pairs,
            feature_version='fixed-input-v1', trust_radius=8., control_tolerance=1e-7)
        retained_inputs = np.zeros((12, 2))

        def evaluator(weights):
            task_pairs = []
            for old, row in zip(before, features):
                task_pairs.append(operator.step(old, operator.raw_control(np.r_[row, 1.] @ weights))
                                  .observation.value[[2, 1]])
            prediction = np.asarray(task_pairs) @ head[:2] + head[2]
            retained = rollout(operator, weights, retained_inputs, initial)
            return Evaluation(float(np.sum((prediction - goals)**2)),
                              retained.states, len(features) + retained.steps)

        decision = editor.accept(candidate, evaluator, features=features, before=before,
            feature_version='fixed-input-v1', evaluator_version='fixed-output-goals-v1',
            gates=Gates(pair_tolerance=1e-8, preserve_tolerance=1e-12,
                        rollout_tolerance=1e-12, min_improvement=1e-8))
        checks['real_task_decrease_and_atomic_accept'] = decision.accepted and editor.state.version == 1
        checks['retained_full_trajectory_unchanged'] = decision.metrics['retained_replay_drift'] == 0.
        checks['no_bp_calls'] = True

        low_rank = np.array([[1., 2.], [0., 0.], [0., 0.]])
        rank_goals = current @ low_rank[:2] + np.array([.003, .001])
        try:
            plan_targets(operator, before, current, low_rank, rank_goals, reachability='exact')
            checks['incompatible_external_target_rejected'] = False
        except ValueError as error:
            checks['incompatible_external_target_rejected'] = 'outside' in str(error)
        partial = plan_targets(operator, before, current, low_rank, rank_goals)
        checks['projected_residual_explicit'] = (partial.numerical_rank == 1 and
            np.linalg.norm(partial.irreducible_output_residual) > .001 and
            partial.squared_loss_target < partial.squared_loss_before)
        try:
            plan_targets(operator, before, current, np.zeros((3, 2)), goals)
            checks['constant_head_rejected'] = False
        except ValueError as error:
            checks['constant_head_rejected'] = 'no resolved' in str(error)
        try:
            plan_targets(operator, before, current, head, np.full((2, 2), np.nan))
            checks['nonfinite_goal_rejected'] = False
        except ValueError:
            checks['nonfinite_goal_rejected'] = True
        saturated_state = editor.state
        try:
            editor.propose(features, before, target.plan.desired_pairs,
                           feature_version='fixed-input-v1', trust_radius=8.)
            checks['full_rank_history_rejected_without_mutation'] = False
        except ValueError as error:
            checks['full_rank_history_rejected_without_mutation'] = (
                'full_rank' in str(error) and editor.state is saturated_state)
    finally:
        MovingImplicit.pullback = original_pullback
    sources = dict(source_manifest())
    for name in ('targets.py', 'qualify.py'):
        path = Path(__file__).resolve().parent / name
        sources[str(path.relative_to(BASE))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(schema='hepta.hcsn.supervised-target-edit.qualification.v1',
        recorded_at_utc=datetime.now(timezone.utc).isoformat(), passed=all(checks.values()),
        checks={k: bool(v) for k, v in checks.items()}, source_hashes=sources,
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        target=dict(scale=target.scale, reachability_attempts=target.reachability_attempts,
                    rank=target.numerical_rank, loss_before=target.squared_loss_before,
                    ideal_loss_after=target.squared_loss_target, physical_pair_error=realization_error,
                    max_pair_step=float(np.max(np.linalg.norm(target.plan.desired_pairs-current, axis=1)))),
        admission=dict(accepted=decision.accepted, reason=decision.reason, metrics=dict(decision.metrics)),
        work=dict(setup_and_independent_realization_steps=step_count,
                  anchor_steps=decision.metrics.get('anchor_forward_steps', 0),
                  gate_replay_steps=decision.metrics.get('replay_steps', 0), cell_vjps=0,
                  coverage='partial work ledger: actual cell steps and VJPs',
                  unmetered=['inverse geometry', 'SVD and least squares',
                             'failed target trials', 'source validation and I/O']),
        elapsed_seconds=time.perf_counter()-start,
        scope=dict(real_dataset_examples=0, task='two fixed synthetic regression targets',
                   body_steps=1, cell_count=1, fixed_head=True,
                   result='local supervised target discovery and accepted control edit',
                   excludes=['deep temporal credit assignment','classification accuracy guarantee',
                             'multimodal pretraining','training time superiority']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = qualify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(passed=result['passed'], checks=len(result['checks']),
                         target=result['target'], admission=result['admission'])))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
