"""Behavioral integration checks; the backend here is explicitly integer reference."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from fractions import Fraction
from itertools import product
from threading import Barrier
import unittest

from research.cell_federation.circuit_admission.affine_admission import admit_affine_edit
from .edit_admission import RenewalEditSession, prepared_version, profile_contract
from .native_renewal import Q, exact_integer_step


class IntegerReference:
    def __init__(self, failure=None):
        self.calls = []
        self.failure = failure

    def step(self, state, coefficients, *, location):
        self.calls.append((state, coefficients, location))
        if self.failure == "raise":
            raise OSError("injected backend failure")
        if self.failure == "half_down":
            b, a = state
            db, g, rb, da, ra = coefficients
            return ((db*b+g*a+rb*Q+Q//2-1)//Q, (da*a+ra*Q+Q//2-1)//Q)
        if self.failure == "bad_domain":
            return (Q+1, 0)
        if self.failure == "bad_rounding":
            return (0, 0)
        return exact_integer_step(state, coefficients)


class AdmissionIntegration(unittest.TestCase):
    def test_centered_map_is_the_real_physical_operator(self):
        contract = profile_contract()
        initial = prepared_version(contract, 0., 0.)
        points = list(product((0, Q), repeat=2))+[(Q//3, 2*Q//7)]
        for controls in ((.01, 0.), (.2, .1), (-.2, -.1)):
            version = prepared_version(contract, *controls, parent=initial)
            db, g, rb, da, ra = version.coefficients
            verdict = admit_affine_edit(contract, initial.affine, version.affine)
            self.assertEqual(verdict.gain_violations, ())
            self.assertTrue(all(row.physical_error_margin >= 0 for row in verdict.invariance_rows))
            vertex_drift = Fraction(0)
            for b, a in points:
                x = (Fraction(b, Q)-Fraction(1, 2), Fraction(a, Q)-Fraction(1, 2))
                applied = tuple(sum(version.affine.matrix[i][j]*x[j] for j in range(2))
                                + version.affine.bias[i]+Fraction(1, 2) for i in range(2))
                physical = (Fraction(db*b+g*a+rb*Q, Q*Q), Fraction(da*a+ra*Q, Q*Q))
                self.assertEqual(applied, physical)
                old = tuple(sum(initial.affine.matrix[i][j]*x[j] for j in range(2))
                            + initial.affine.bias[i]+Fraction(1, 2) for i in range(2))
                vertex_drift = max(vertex_drift, *(abs(applied[i]-old[i]) for i in range(2)))
            self.assertEqual(vertex_drift, verdict.nu_pair)

    def test_same_transition_checks_aggregate_and_retains_rejected_generation(self):
        backend = IntegerReference()
        owner = RenewalEditSession(backend)
        anchor = owner.snapshot()
        first = owner.stage(.01, 0., expected=anchor)
        self.assertTrue(first.accepted)
        staged = owner.snapshot()
        next_pair = prepared_version(owner.contract, .02, 0., parent=staged.staged)
        self.assertTrue(admit_affine_edit(owner.contract, staged.staged.affine,
                                         next_pair.affine).accepted)
        aggregate = owner.stage(.02, 0., expected=staged)
        self.assertEqual(aggregate.rejection_codes, ("drift_budget_exceeded",))
        self.assertEqual(owner.snapshot(), staged)
        self.assertEqual(staged.active, anchor.active)
        self.assertEqual(backend.calls, [])
        step = owner.advance(state_ages=(0, 0), parameter_age=0, expected=staged)
        self.assertEqual((step.logical, owner.snapshot().active), (staged.staged, staged.staged))
        self.assertEqual(step.logical.affine.generation, anchor.active.affine.generation+1)

    def test_old_parameters_and_mixed_old_states_share_transition_clock(self):
        backend = IntegerReference()
        initial = (Q//4, 3*Q//4)
        owner = RenewalEditSession(backend, initial)
        self.assertTrue(owner.stage(.005, 0., expected=owner.snapshot()).accepted)
        first = owner.advance(state_ages=(0, 0), parameter_age=0, expected=owner.snapshot())
        self.assertTrue(owner.stage(.01, 0., expected=owner.snapshot()).accepted)
        second = owner.advance(state_ages=(1, 0), parameter_age=1, expected=owner.snapshot())
        expected_reads = (initial[0], first.next_state[1])
        self.assertEqual((second.parameter_transition, second.state_indices, second.read_state),
                         (0, (0, 1), expected_reads))
        self.assertEqual(second.executed, first.logical)
        self.assertEqual(second.next_state, exact_integer_step(expected_reads, first.logical.coefficients))
        self.assertNotEqual(second.executed.coefficients, second.logical.coefficients)
        wrong_new_ready = exact_integer_step(
            (expected_reads[0], second.next_state[1]), second.executed.coefficients)
        self.assertNotEqual(second.next_state[0], wrong_new_ready[0])

    def test_ages_are_not_generation_distance_and_history_is_bounded(self):
        backend = IntegerReference()
        owner = RenewalEditSession(backend)
        for k in range(12):
            step = owner.advance(state_ages=(min(k, 2), min(k, 1)),
                                 parameter_age=min(k, 2), expected=owner.snapshot())
            self.assertEqual(step.logical.affine.generation, 0)
            self.assertEqual(step.parameter_transition, k-min(k, 2))
        before = owner.snapshot()
        calls = len(backend.calls)
        for ages, age in (((0, 0), 3), ((3, 0), 0), ((True, 0), 0), ((0, 0), True)):
            with self.assertRaises(ValueError):
                owner.advance(state_ages=ages, parameter_age=age, expected=before)
        self.assertEqual(owner.snapshot(), before)
        self.assertEqual(len(backend.calls), calls)
        self.assertLessEqual(len(owner._states), owner.contract.D+1)
        self.assertLessEqual(len(owner._maps), owner.contract.P)

    def test_concurrent_staging_has_one_snapshot_winner(self):
        owner = RenewalEditSession(IntegerReference())
        expected = owner.snapshot()
        barrier = Barrier(2)
        def proposal(drive):
            barrier.wait()
            try:
                return owner.stage(drive, 0., expected=expected).accepted
            except ValueError as error:
                return str(error)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(proposal, (.005, .01)))
        self.assertCountEqual(results, [True, "stale_session_snapshot"])
        self.assertEqual(owner.snapshot().active, expected.active)

    def test_actual_out_of_profile_gain_rejection_is_not_projected(self):
        owner = RenewalEditSession(IntegerReference())
        before = owner.snapshot()
        for controls in ((-5., 0.), (0., -20.)):
            verdict = owner.stage(*controls, expected=before)
            self.assertFalse(verdict.accepted)
            self.assertIn("candidate_gain_exceeds_common_upper", verdict.rejection_codes)
            self.assertTrue(verdict.gain_violations)
            self.assertEqual(owner.snapshot(), before)
        for controls in ((float("nan"), 0.), (True, 0.), (0., 33.)):
            with self.assertRaises(ValueError):
                owner.stage(*controls, expected=before)
            self.assertEqual(owner.snapshot(), before)
        with self.assertRaises(ValueError):
            RenewalEditSession(IntegerReference(), drive=-5.)

    def test_backend_failure_preserves_state_and_latches_without_retry(self):
        for mode, exception in (("raise", OSError), ("bad_rounding", ArithmeticError),
                                ("bad_domain", ArithmeticError)):
            backend = IntegerReference(mode)
            owner = RenewalEditSession(backend)
            owner.stage(.005, 0., expected=owner.snapshot())
            before = owner.snapshot()
            with self.assertRaises(exception):
                owner.advance(state_ages=(0, 0), parameter_age=0, expected=before)
            self.assertEqual(owner.snapshot(), replace(before, poisoned=True))
            with self.assertRaisesRegex(RuntimeError, "session_poisoned"):
                owner.advance(state_ages=(0, 0), parameter_age=0, expected=owner.snapshot())
            self.assertEqual(len(backend.calls), 1)

    def test_half_down_at_error_tolerance_boundary_is_rejected(self):
        backend = IntegerReference("half_down")
        owner = RenewalEditSession(backend, initial=(0, Q//2))
        before = owner.snapshot()
        db, g, rb, da, ra = before.active.coefficients
        self.assertEqual(((g*(Q//2)+rb*Q) % Q, (da*(Q//2)+ra*Q) % Q), (Q//2, Q//2))
        with self.assertRaisesRegex(ArithmeticError, "backend_rounding_rule"):
            owner.advance(state_ages=(0, 0), parameter_age=0, expected=before)
        self.assertEqual(owner.snapshot(), replace(before, poisoned=True))
        self.assertEqual(len(backend.calls), 1)

    def test_real_q24_halfway_rounding_uses_full_epsilon(self):
        owner = RenewalEditSession(IntegerReference(), initial=(0, Q//2))
        step = owner.advance(state_ages=(0, 0), parameter_age=0, expected=owner.snapshot())
        self.assertEqual(step.rounding_errors, (owner.contract.epsilon, owner.contract.epsilon))


if __name__ == "__main__":
    unittest.main()
