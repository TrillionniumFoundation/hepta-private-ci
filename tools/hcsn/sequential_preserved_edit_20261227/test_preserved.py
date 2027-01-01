"""Numerical admission tests on the existing MovingImplicit dynamics."""
from dataclasses import replace
import unittest
from unittest.mock import patch
import numpy as np
import preserved
from preserved import AtomicEditor, Evaluation, Gates, MovingImplicit, rollout

OBSERVATIONS = {}


class PreservedEditTests(unittest.TestCase):
    def setUp(self):
        self.op = MovingImplicit()
        lo, hi = self.op.phase.boundary_box
        b = lo + .3 * (hi - lo)
        self.before = np.array([[b + .2, .02, b]])
        self.prior = np.array([[.02, .03], [-.01, .01], [.01, -.01], [1.1, -.1]])
        self.features = np.array([[1., 0., 0.]])
        self.teacher = self.prior.copy()
        self.teacher[0] += [.1, .15]
        self.editor = AtomicEditor(self.op, self.prior, preserved_features=np.zeros((1, 3)),
                                   feature_version='inputs.v1', evaluator_version='replay-mse.v1')

    def candidate(self, editor=None, features=None, teacher=None, **kwargs):
        editor = self.editor if editor is None else editor
        features = self.features if features is None else features
        teacher = self.teacher if teacher is None else teacher
        pairs = rollout(self.op, teacher, features, self.before[0]).pairs
        with (patch.object(MovingImplicit, 'step', side_effect=AssertionError('edit forward')),
              patch.object(MovingImplicit, 'pullback', side_effect=AssertionError('edit VJP'))):
            return editor.propose(features, self.before, pairs, feature_version='inputs.v1', **kwargs)

    def evaluator(self, teacher=None, feature=None, retained=None):
        teacher = self.teacher if teacher is None else teacher
        feature = self.features if feature is None else feature
        retained = [np.zeros((1, 3))] if retained is None else retained
        sequence = np.repeat(feature, 8, axis=0)
        target = rollout(self.op, teacher, sequence, self.before[0]).pairs
        def evaluate(theta):
            task = rollout(self.op, theta, sequence, self.before[0])
            kept = [rollout(self.op, theta, np.repeat(f, 8, axis=0), self.before[0]) for f in retained]
            return Evaluation(float(np.mean((task.pairs - target) ** 2)),
                              np.concatenate([p.states.ravel() for p in kept]),
                              task.steps + sum(p.steps for p in kept))
        return evaluate

    def accept(self, candidate, evaluator=None, **kwargs):
        args = dict(features=candidate.features, before=candidate.plan.before,
                    feature_version='inputs.v1', evaluator_version='replay-mse.v1')
        args.update(kwargs)
        return self.editor.accept(candidate, self.evaluator() if evaluator is None else evaluator, **args)

    def test_sequential_history_and_full_rank_capacity(self):
        retained = [np.zeros((1, 3))]
        history, rows = [], []
        for axis in range(3):
            feature = np.eye(3)[axis:axis + 1]
            teacher = self.editor.state.theta.copy()
            teacher[axis] += [.1, .15]
            candidate = self.candidate(features=feature, teacher=teacher)
            state_before = self.editor.state
            result = self.accept(candidate, self.evaluator(teacher, feature, retained))
            self.assertTrue(result.accepted, result)
            self.assertEqual(result.version, axis + 1)
            self.assertLess(np.linalg.norm(state_before.retained_design @
                                           (self.editor.state.theta - state_before.theta)), 1e-12)
            for old in history:
                np.testing.assert_allclose(np.column_stack((old.features, np.ones(len(old.features)))) @
                                           self.editor.state.theta,
                                           np.column_stack((old.features, np.ones(len(old.features)))) @
                                           old.theta, atol=1e-12, rtol=0)
            retained.append(feature)
            history.append(candidate)
            rows.append(dict(result.metrics, version=result.version))
        with self.assertRaisesRegex(ValueError, 'full_rank_retention'):
            self.candidate()
        with self.assertRaises(ValueError):
            self.editor.state.theta[0, 0] = 0.
        OBSERVATIONS['sequential_edits'] = rows

    def test_conflicting_and_unreachable_targets_rejected(self):
        features = np.repeat(self.features, 2, axis=0)
        before = np.repeat(self.before, 2, axis=0)
        first = rollout(self.op, self.prior, self.features, self.before[0]).pairs[0]
        second = rollout(self.op, self.teacher, self.features, self.before[0]).pairs[0]
        with self.assertRaisesRegex(ValueError, 'incompatible_targets'):
            self.editor.propose(features, before, [first, second], feature_version='inputs.v1')
        with self.assertRaisesRegex(ValueError, 'unreachable'):
            self.editor.propose(self.features, self.before, [[.2, -1.]], feature_version='inputs.v1')
        with self.assertRaisesRegex(ValueError, 'trust-radius'):
            self.candidate(trust_radius=1e-6)
        self.assertEqual(self.editor.state.version, 0)

    def test_approximate_nullspace_reports_and_rejects_leakage(self):
        self.editor = AtomicEditor(self.op, self.prior,
            preserved_features=[[0., 0., 0.], [1e-6, 0., 0.]],
            feature_version='inputs.v1', evaluator_version='replay-mse.v1')
        with self.assertRaisesRegex(ValueError, 'incompatible_targets'):
            self.candidate()
        candidate = self.candidate(rank_rtol=1e-4)
        before = self.editor.state
        result = self.accept(candidate)
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, 'retained_action_leakage')
        self.assertIs(self.editor.state, before)
        self.assertGreater(candidate.diagnostics['retained_action_leakage'], 1e-9)
        OBSERVATIONS['approximate_nullspace'] = dict(candidate.diagnostics)

    def test_redundant_retained_rows_preserve_the_same_solution(self):
        reference = self.candidate()
        expanded = AtomicEditor(self.op, self.prior,
            preserved_features=np.zeros((64, 3)),
            feature_version='inputs.v1', evaluator_version='replay-mse.v1')
        candidate = self.candidate(editor=expanded)
        np.testing.assert_allclose(candidate.theta, reference.theta, atol=1e-13, rtol=0)
        self.assertEqual(candidate.diagnostics['retained_rank'], 1)
        self.assertLess(candidate.diagnostics['retained_action_leakage'], 1e-12)

    def test_real_replay_failure_is_atomic(self):
        candidate = self.candidate()
        before = self.editor.state
        result = self.accept(candidate, self.evaluator(retained=[self.features]))
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, 'retained_replay_drift')
        self.assertIs(self.editor.state, before)
        OBSERVATIONS['replay_rejection'] = dict(result.metrics)

    def test_stale_source_contract_and_anchor_rejected(self):
        candidate = self.candidate()
        state = self.editor.state
        for kwargs, reason in [({'feature_version': 'changed'}, 'changed_feature_or_evaluator_version'),
                               ({'evaluator_version': 'changed'}, 'changed_feature_or_evaluator_version'),
                               ({'features': self.features + .01}, 'changed_features_or_old_states'),
                               ({'before': self.before + [0.01, 0., 0.]}, 'changed_features_or_old_states')]:
            self.assertEqual(self.accept(candidate, **kwargs).reason, reason)
            self.assertIs(self.editor.state, state)
        with patch.object(preserved, 'source_manifest', return_value=()):
            self.assertEqual(self.accept(candidate).reason, 'stale_source_operator_or_version')
        self.assertIs(self.editor.state, state)
        self.assertTrue(self.accept(candidate).accepted)
        self.assertEqual(self.accept(candidate).reason, 'stale_source_operator_or_version')

    def test_rejected_task_invalid_evaluator_and_exception_do_not_commit(self):
        candidate = self.candidate()
        state = self.editor.state
        fail = self.evaluator(teacher=self.prior)
        self.assertEqual(self.accept(candidate, fail).reason, 'task_loss_did_not_improve')
        invalid = lambda theta: Evaluation(float('nan'), np.zeros(1), 1)
        self.assertEqual(self.accept(candidate, invalid).reason, 'invalid_evaluation')
        def error(theta):
            raise RuntimeError('evaluation interrupted')
        with self.assertRaisesRegex(RuntimeError, 'evaluation interrupted'):
            self.accept(candidate, error)
        self.assertIs(self.editor.state, state)

    def test_evaluator_buffer_reuse_cannot_hide_retained_drift(self):
        candidate = self.candidate()
        buffer = np.zeros(2)
        def evaluator(theta):
            buffer[:] = theta[0]
            return Evaluation(float(np.linalg.norm(theta - self.teacher) ** 2), buffer, 1)
        result = self.accept(candidate, evaluator)
        self.assertEqual(result.reason, 'retained_replay_drift')
        self.assertEqual(self.editor.state.version, 0)

    def test_rollout_recomputes_state_dependent_features(self):
        def recurrent(item, state):
            return item + [.3 * state[0], .2 * state[1], .1 * state[2]]
        inputs = np.repeat(self.features, 8, axis=0)
        actual = rollout(self.op, self.teacher, inputs, self.before[0], recurrent)
        expected = np.asarray([recurrent(u, s) for u, s in zip(inputs, actual.states[:-1])])
        np.testing.assert_array_equal(actual.designs[:, :-1], expected)
        frozen_features = np.repeat(expected[:1], 8, axis=0)
        wrong = rollout(self.op, self.teacher, frozen_features, self.before[0])
        drift = float(np.max(abs(wrong.states - actual.states)))
        self.assertGreater(drift, 1e-5)
        OBSERVATIONS['stale_recurrent_feature_drift'] = drift

    def test_replaced_candidate_cannot_bypass_the_issued_trust_radius(self):
        candidate = self.candidate()
        changed = candidate.theta.copy()
        changed[2] += [10., 10.]
        replacement = replace(candidate, theta=preserved.frozen(changed))
        self.assertGreater(np.linalg.norm(changed - candidate.base.theta),
                           candidate.diagnostics['trust_radius'])
        state = self.editor.state
        def forbidden(theta):
            raise AssertionError('unissued candidate reached replay')
        result = self.accept(replacement, forbidden)
        self.assertEqual(result.reason, 'unissued_or_replaced_candidate')
        self.assertIs(self.editor.state, state)
        self.assertTrue(self.accept(candidate).accepted)

    def test_issued_weight_snapshot_is_independent_of_candidate_fields(self):
        candidate = self.candidate()
        changed = candidate.theta.copy()
        changed[2] += [10., 10.]
        object.__setattr__(candidate, 'theta', preserved.frozen(changed))
        state = self.editor.state
        result = self.accept(candidate)
        self.assertEqual(result.reason, 'issued_candidate_weights_changed')
        self.assertIs(self.editor.state, state)

    def test_pending_proposals_are_bounded_and_discardable(self):
        self.editor = AtomicEditor(self.op, self.prior, preserved_features=np.zeros((1, 3)),
            feature_version='inputs.v1', evaluator_version='replay-mse.v1', max_pending=1)
        candidate = self.candidate()
        state = self.editor.state
        with self.assertRaisesRegex(ValueError, 'pending proposal limit'):
            self.candidate()
        self.editor.discard(candidate)
        self.assertIs(self.editor.state, state)
        self.assertEqual(self.accept(candidate).reason, 'unissued_or_replaced_candidate')
        new_candidate = self.candidate()
        self.assertTrue(self.accept(new_candidate).accepted)

    def test_callback_weight_replacement_cannot_change_checked_or_committed_weights(self):
        records = []
        for at_call in (1, 2):
            with self.subTest(evaluator_call=at_call):
                self.editor = AtomicEditor(self.op, self.prior,
                    preserved_features=np.zeros((1, 3)), feature_version='inputs.v1',
                    evaluator_version='replay-mse.v1')
                candidate = self.candidate()
                state, checked_theta = self.editor.state, candidate.theta
                changed = checked_theta.copy()
                changed[2] += [10., 10.]
                changed = preserved.frozen(changed)
                evaluate = self.evaluator()
                evaluated = []
                def changing(theta):
                    evaluated.append(theta)
                    result = evaluate(theta)
                    if len(evaluated) == at_call:
                        object.__setattr__(candidate, 'theta', changed)
                    return result
                result = self.accept(candidate, changing)
                self.assertFalse(result.accepted)
                self.assertEqual(result.reason, 'issued_candidate_changed_during_evaluation')
                self.assertIs(self.editor.state, state)
                self.assertEqual(len(evaluated), at_call)
                if at_call == 2:
                    self.assertIs(evaluated[1], checked_theta)
                records.append(dict(evaluator_call=at_call, reason=result.reason,
                                    actual_replay_calls=len(evaluated), state_unchanged=True))
        OBSERVATIONS['callback_weight_replacement'] = records

    def test_callback_discard_or_contract_change_invalidates_pending_admission(self):
        records = []
        for change in ('discard', 'signature'):
            with self.subTest(change=change):
                self.editor = AtomicEditor(self.op, self.prior,
                    preserved_features=np.zeros((1, 3)), feature_version='inputs.v1',
                    evaluator_version='replay-mse.v1')
                candidate = self.candidate()
                state = self.editor.state
                evaluate, calls = self.evaluator(), []
                def changing(theta):
                    calls.append(theta)
                    result = evaluate(theta)
                    if len(calls) == 2:
                        if change == 'discard':
                            self.editor.discard(candidate)
                        else:
                            object.__setattr__(candidate, 'signature', 'changed-in-callback')
                    return result
                result = self.accept(candidate, changing)
                self.assertFalse(result.accepted)
                self.assertEqual(result.reason, 'issued_candidate_changed_during_evaluation')
                self.assertIs(self.editor.state, state)
                records.append(dict(change=change, reason=result.reason, state_unchanged=True))
        OBSERVATIONS['callback_issued_contract_change'] = records


if __name__ == '__main__':
    unittest.main()
