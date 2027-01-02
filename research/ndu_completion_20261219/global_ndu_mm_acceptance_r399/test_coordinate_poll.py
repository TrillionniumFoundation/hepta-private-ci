"""SOURCE_ONLY definitions: real adapter calls with explicit synthetic ports."""
from dataclasses import replace
from fractions import Fraction as F
import unittest

from coordinate_poll import CoordinatePoll
from poll_fixture_support import (MemoryOwner, MemorySink, SyntheticBoundary,
                                  entered, fixture, observation, return_menu, start)
from poll_protocol import Boundary, PollBlocked


class CoordinatePollTests(unittest.TestCase):
    def test_complete_two_coordinate_menu_and_projected_bound(self):
        poll, journal, shape = start(fixture(dimension=2))
        return_menu(poll, shape)
        self.assertEqual(poll.state, "MENU_RETURNED")
        answer = poll.complete_unsuccessful()
        self.assertEqual([(r["intent"]["axis"], r["intent"]["sign"]) for r in poll.done],
                         [(0, 1), (0, -1), (1, 1), (1, -1)])
        self.assertEqual((answer["status"], answer["next_alpha"], entered(journal)),
                         ("COMPLETE_UNSUCCESSFUL", F(1, 8), 4))
        self.assertEqual(answer["projected_bound"]["projected_gradient_bound"], F(1))
        self.assertEqual(poll.current_checkpoint, poll.request.checkpoint)

    def test_strict_equality_is_not_acceptance(self):
        poll, journal, shape = start(fixture(shape="linear", alpha=F(1, 2), tau=F(2)))
        return_menu(poll, shape)
        answer = poll.complete_unsuccessful()
        self.assertEqual(poll.done[0]["joined"]["adjusted_lower"], F(1, 2))
        self.assertEqual((answer["status"], entered(journal)), ("COMPLETE_UNSUCCESSFUL", 2))
        self.assertEqual(answer["projected_bound"]["projected_gradient_bound"], F(1))

    def test_positive_ready_requires_owner_port_cas_before_accepted(self):
        poll, journal, shape = start(fixture(shape="linear"))
        poll.observe(observation(poll, shape))
        self.assertEqual((poll.state, poll.current_checkpoint, entered(journal)),
                         ("ACCEPT_READY", poll.request.checkpoint, 1))
        with self.assertRaises(ValueError):
            poll.commit(None)
        self.assertFalse(poll.snapshot()["owner_port_supplied"])
        self.assertFalse(poll.snapshot()["physical_owner_verified"])
        owner = MemoryOwner(poll.request.checkpoint)
        answer = poll.commit(owner)
        self.assertTrue(answer["owner_port_supplied"])
        self.assertFalse(answer["physical_owner_verified"])
        self.assertNotIn("physical_owner_implementation_supplied", answer)
        self.assertEqual((answer["status"], answer["next_alpha"], owner.commits), ("ACCEPTED", F(1, 4), 1))
        self.assertEqual(poll.current_checkpoint, poll.observation.checkpoint)
        with self.assertRaises(ValueError):
            poll.commit(owner)
        self.assertEqual(owner.commits, 1)

    def test_missing_accuracy_does_not_turn_soundness_into_failure_precision(self):
        poll, journal, shape = start(fixture(accuracy=False))
        return_menu(poll, shape)
        self.assertEqual(poll.complete_unsuccessful()["status"], "INCOMPLETE")
        self.assertEqual((entered(journal), poll.snapshot()["next_alpha"]), (2, None))
        positive, other, shape = start(fixture(shape="linear", accuracy=False))
        positive.observe(observation(positive, shape))
        self.assertEqual((positive.state, entered(other)), ("ACCEPT_READY", 1))

    def test_unknown_budget_infeasible_stale_and_cancel_do_not_shrink(self):
        for state in ("UNKNOWN", "BUDGET_LIMIT", "INFEASIBLE", "STALE", "CANCELLED"):
            with self.subTest(state=state):
                poll, journal, _ = start()
                poll.next_intent()
                poll.begin_attempt(b"original unresolved synthetic attempt")
                answer = poll.report_blocked(PollBlocked(state, "original typed outcome", b"raw-prefix"))
                self.assertEqual((answer["status"], answer["next_alpha"], entered(journal)), (state, None, 0))
                with self.assertRaises(ValueError):
                    poll.next_intent()

    def test_rounded_or_unbound_actual_edit_never_enters_adapter(self):
        poll, journal, shape = start()
        row = observation(poll, shape, coordinates=poll.request.coordinates,
                          checkpoint=poll.request.checkpoint)
        self.assertEqual(poll.observe(row)["status"], "NUMERIC_LIMIT")
        self.assertEqual((entered(journal), poll.snapshot()["next_alpha"]), (0, None))

    def test_other_attempt_bytes_cannot_be_attached_to_the_direction(self):
        poll, journal, shape = start()
        row = observation(poll, shape, original_attempt=b"another task or attempt")
        with self.assertRaisesRegex(ValueError, "exact original attempt bytes"):
            poll.observe(row)
        self.assertEqual((poll.state, entered(journal)), ("REFUSED", 0))

    def test_unknown_fee_uses_original_adapter_hold(self):
        poll, journal, shape = start()
        row = observation(poll, shape)
        atom = replace(row.candidate.atoms[0], fees=(None,))
        row = replace(row, candidate=replace(row.candidate, atoms=(atom,)))
        self.assertEqual(poll.observe(row)["status"], "UNKNOWN")
        step = journal["steps"][0]
        self.assertEqual(step["adapter_return"]["reason"], "UNKNOWN_COST_IN_NET_TERMINAL_LAW")
        self.assertEqual((entered(journal), step["adapter_journal"]["core_entered"]), (1, False))

    def test_real_adapter_refusal_is_retained_and_rethrown(self):
        poll, journal, shape = start()
        row = observation(poll, shape)
        row = replace(row, candidate=replace(row.candidate,
                      atoms=(replace(row.candidate.atoms[0], terminal=0.0),)))
        with self.assertRaisesRegex(ValueError, "exact Fraction required"):
            poll.observe(row)
        step = journal["steps"][0]
        self.assertEqual((poll.state, entered(journal), step["adapter_returned"]), ("REFUSED", 1, False))
        self.assertEqual(step["adapter_journal"]["first_error"]["message"], "exact Fraction required")
        self.assertIsNone(poll.snapshot()["next_alpha"])

    def test_missing_new_gap_cannot_complete_unsuccessful(self):
        poll, journal, shape = start()
        return_menu(poll, shape, lambda row: replace(row, new_gap_upper=None))
        self.assertEqual((poll.complete_unsuccessful()["status"], entered(journal)), ("INCOMPLETE", 2))

    def test_fixed_noncontact_anchor_counterexample_stops_without_shrinking(self):
        request, proof, shape = fixture(shape="linear", alpha=F(1, 32))
        request = replace(request, parameters=replace(request.parameters, beta=F(1, 4), eta=F(-1, 4)))
        poll, journal, _ = start((request, proof, shape))
        return_menu(poll, shape)
        self.assertEqual(poll.done[0]["joined"]["second_order"]["old_gap"], F(9, 128))
        self.assertEqual((poll.complete_unsuccessful()["status"], entered(journal)), ("NUMERIC_LIMIT", 2))
        self.assertIsNone(poll.snapshot()["next_alpha"])

    def test_difference_error_width_is_twice_the_point_error_sum(self):
        request, proof, shape = fixture()
        error = replace(request.baseline.evaluation_error, bound=F(1, 100))
        request = replace(request, baseline=replace(request.baseline, evaluation_error=error))
        poll, journal, _ = start((request, proof, shape))
        return_menu(poll, shape)
        self.assertEqual(poll.done[0]["joined"]["second_order"]["difference_width_plus_debit"], F(1, 50))
        self.assertEqual((poll.complete_unsuccessful()["status"], entered(journal)), ("NUMERIC_LIMIT", 2))

    def test_valid_but_loose_new_gap_upper_is_not_second_order_accuracy(self):
        poll, journal, shape = start()
        return_menu(poll, shape, lambda row: replace(row, new_gap_upper=F(1)))
        self.assertEqual((poll.complete_unsuccessful()["status"], entered(journal)), ("NUMERIC_LIMIT", 2))

    def test_currentness_is_rechecked_after_all_directions(self):
        boundary = SyntheticBoundary(stale_close=True)
        poll, journal, shape = start(boundary=boundary)
        return_menu(poll, shape)
        self.assertEqual((poll.complete_unsuccessful()["status"], entered(journal)), ("STALE", 2))
        self.assertIsNone(journal["failure_plan"])

    def test_partial_menu_and_duplicate_observation_are_not_completion(self):
        poll, journal, shape = start(fixture(dimension=2))
        row = observation(poll, shape)
        poll.observe(row)
        with self.assertRaises(ValueError):
            poll.observe(row)
        self.assertEqual((poll.complete_unsuccessful()["status"], entered(journal)), ("INCOMPLETE", 1))
        self.assertIsNone(poll.snapshot()["next_alpha"])

    def test_finite_alpha_floor_keeps_the_completed_point_bound(self):
        poll, journal, shape = start(fixture(alpha_min=F(1, 4)))
        return_menu(poll, shape)
        answer = poll.complete_unsuccessful()
        self.assertEqual((answer["status"], answer["next_alpha"], entered(journal)),
                         ("COMPLETE_UNSUCCESSFUL", None, 2))
        self.assertEqual(answer["projected_bound"]["continuation"], "NUMERIC_LIMIT")
        self.assertEqual(answer["projected_bound"]["point"], answer["checkpoint"])

    def test_unknown_after_cas_only_observes_original_operation(self):
        poll, journal, shape = start(fixture(shape="linear"))
        poll.observe(observation(poll, shape))
        owner = MemoryOwner(poll.request.checkpoint, unknown_after_cas=True)
        self.assertEqual(poll.commit(owner)["status"], "COMMIT_UNKNOWN")
        self.assertEqual(poll.current_checkpoint, poll.request.checkpoint)
        with self.assertRaises(ValueError):
            poll.commit(owner)
        self.assertEqual(poll.reconcile_commit()["status"], "ACCEPTED")
        self.assertEqual((owner.commits, owner.reads, entered(journal)), (1, 1, 1))

    def test_stale_or_mismatched_owner_receipt_cannot_accept(self):
        for wrong in (False, True):
            with self.subTest(wrong_receipt=wrong):
                poll, journal, shape = start(fixture(shape="linear"))
                poll.observe(observation(poll, shape))
                owner = MemoryOwner(poll.request.checkpoint if wrong else b"changed current",
                                    wrong_receipt=wrong)
                if wrong:
                    with self.assertRaises(ValueError):
                        poll.commit(owner)
                    self.assertEqual(poll.state, "COMMIT_UNKNOWN")
                else:
                    self.assertEqual(poll.commit(owner)["status"], "STALE")
                self.assertEqual((owner.commits, entered(journal)), (1, 1))
                self.assertEqual(poll.current_checkpoint, poll.request.checkpoint)

    def test_retention_latch_blocks_side_effects_and_keeps_returned_objects(self):
        for stage, expected_calls, expected_commits in (
                ("DIRECTION_INPUT", 0, 0), ("ADAPTER_RETURN", 1, 0),
                ("OWNER_CAS_INTENT", 1, 0), ("OWNER_RETURN", 1, 1)):
            with self.subTest(stage=stage):
                poll, journal, shape = start(fixture(shape="linear"), sink=MemorySink(stage))
                owner = MemoryOwner(poll.request.checkpoint)
                with self.assertRaises(OSError):
                    poll.observe(observation(poll, shape))
                    poll.commit(owner)
                self.assertEqual((entered(journal), owner.commits), (expected_calls, expected_commits))
                self.assertIsNotNone(journal["trace"]["first_retention_error"])
                self.assertEqual(poll.current_checkpoint, poll.request.checkpoint)
                if expected_calls:
                    self.assertTrue(journal["steps"][0]["adapter_returned"])
                if expected_commits:
                    self.assertEqual((poll.state, len(journal["commit_returns"])), ("COMMIT_UNKNOWN", 1))

    def test_first_adapter_error_survives_secondary_error_record_failure(self):
        poll, journal, shape = start(sink=MemorySink("ERROR"))
        row = observation(poll, shape)
        row = replace(row, candidate=replace(row.candidate,
                      contract=replace(row.candidate.contract, unit_manifest=b"changed units")))
        with self.assertRaisesRegex(ValueError, "same complete input/terminal/cost/units contract required"):
            poll.observe(row)
        self.assertEqual(journal["first_error"]["type"], "ValueError")
        self.assertEqual(journal["secondary_errors"][0]["type"], "OSError")
        self.assertEqual((entered(journal), poll.snapshot()["next_alpha"]), (1, None))

    def test_unbound_boundary_never_grants_a_completed_poll(self):
        poll, journal, _ = start(boundary=Boundary())
        self.assertEqual((poll.state, entered(journal)), ("INCOMPLETE", 0))
        with self.assertRaises(ValueError):
            poll.next_intent()

    def test_fraction_limit_and_missing_proof_roles_preserve_rejection(self):
        request, proof, _ = fixture()
        tiny = F(1, 1 << 256)
        for bad in (replace(request, alpha=tiny, alpha_min=tiny),
                    replace(request, sources=request.sources[:-1])):
            with self.subTest(kind="bit" if bad.alpha == tiny else "proof"):
                journal = {}
                with self.assertRaises(ValueError):
                    CoordinatePoll(bad, proof, SyntheticBoundary(), MemorySink(), journal)
                self.assertEqual(journal["first_error"]["type"], "ValueError")
                self.assertEqual(entered(journal), 0)

    def test_maximum_profile_returns_all_sixteen_directions_within_trace_cap(self):
        sink = MemorySink()
        poll, journal, shape = start(fixture(dimension=8), sink=sink)
        return_menu(poll, shape)
        self.assertEqual(poll.complete_unsuccessful()["status"], "COMPLETE_UNSUCCESSFUL")
        self.assertEqual((entered(journal), len(sink.rows)), (16, 135))
        self.assertEqual(len({row["intent"]["identity"] for row in poll.done}), 16)
        self.assertEqual(poll.journal["failure_plan"]["projected_gradient_bound"], F(4))
