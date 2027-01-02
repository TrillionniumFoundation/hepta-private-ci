"""Independent proposal-contract tests, with answers fixed by construction.

The generator never calls select/relation_holds to produce expected answers.
These are tests of supplied semantic objects, not measured device task success.
"""
from dataclasses import FrozenInstanceError, replace
import json
import random
import unittest
from unittest.mock import patch

import numpy as np

from ..compiler import compile_program
from .objects import Frame, Goal, Node, select
from .policy import Model
from .session import Outcome, Proposal, Session


def frame(nodes, revision=7, observed_ns=1000, size=4096):
    return Frame(revision, observed_ns, size, size, tuple(nodes))


def held_out_scene(kind, seed):
    """Assign the correct target geometrically without querying the SUT."""
    rng = random.Random(0xB61D + seed)
    names = ("雾港♦", "Quásar 𐐷", "未登録タイル", "Zubehör Ω", "ფოთოლი")
    label = names[seed % len(names)] + f"/{seed:04d}"
    role, anchor_label = f"custom-control-{seed}", f"anchor-雪-{seed:04d}"
    good = {"any": (30, 40, 90, 80), "left_of": (300, 420, 390, 460),
            "right_of": (610, 420, 700, 460), "above": (420, 300, 460, 390),
            "below": (420, 610, 460, 700), "inside": (420, 420, 480, 480)}
    bad = {"any": (800, 800, 900, 900), "left_of": good["right_of"],
           "right_of": good["left_of"], "above": good["below"],
           "below": good["above"], "inside": good["right_of"]}
    scale, dx, dy = rng.choice((1, 2, 4)), rng.randrange(100), rng.randrange(100)

    def transform(box):
        return tuple(v * scale + (dx if i % 2 == 0 else dy) for i, v in enumerate(box))

    target = Node(f"target-{seed}", role, label, transform(good[kind]))
    anchor = Node(f"anchor-{seed}", "reference", anchor_label, transform((400, 400, 600, 600)))
    distractor = Node(f"decoy-{seed}", "other-role" if kind == "any" else role,
                      label, transform(bad[kind]))
    nodes = [target, anchor, distractor, replace(target, uid=f"hidden-{seed}", visible=False),
             replace(target, uid=f"disabled-{seed}", enabled=False)]
    rng.shuffle(nodes)
    goal = Goal(role, label) if kind == "any" else Goal(role, label, kind, "reference", anchor_label)
    return tuple(nodes), goal, target


class SelectionContractTests(unittest.TestCase):
    def test_held_out_names_relations_coordinates_and_permutations(self):
        # 96 constructed scenes x 3 orderings = 288 assertions, not 288 tasks.
        for seed in range(16):
            for kind in ("any", "left_of", "right_of", "above", "below", "inside"):
                nodes, goal, expected = held_out_scene(kind, seed)
                for order in (nodes, nodes[::-1], nodes[2:] + nodes[:2]):
                    with self.subTest(seed=seed, relation=kind, first=order[0].uid):
                        self.assertEqual(select(frame(order), goal), ((expected,), "candidate"))

    def test_inclusive_geometric_boundaries_and_adjacent_nonmatches(self):
        anchor = Node("ref", "panel", "珊瑚", (200, 200, 400, 400))
        cases = (("left_of", (100, 220, 200, 250), (100, 220, 201, 250)),
                 ("right_of", (400, 220, 450, 250), (399, 220, 450, 250)),
                 ("above", (220, 100, 250, 200), (220, 100, 250, 201)),
                 ("below", (220, 400, 250, 450), (220, 399, 250, 450)),
                 ("inside", (200, 200, 400, 400), (199, 200, 400, 400)))
        for kind, positive, negative in cases:
            goal = Goal("tile", "unknown-λ", kind, "panel", "珊瑚")
            for bounds, event in ((positive, "candidate"), (negative, "missing")):
                target = Node("target", "tile", "unknown-λ", bounds)
                with self.subTest(kind=kind, bounds=bounds):
                    self.assertEqual(select(frame((target, anchor)), goal),
                                     ((target,) if event == "candidate" else (), event))

    def test_normalized_unicode_case_and_spacing(self):
        target = Node("n", "BuTTon", "CAFÉ  Δ", (10, 20, 30, 40))
        self.assertEqual(select(frame((target,)), Goal(" button ", "  cafe\u0301\tδ ")),
                         ((target,), "candidate"))

    def test_each_actionability_requirement_can_veto_a_match(self):
        target = Node("n", "button", "unused-name", (10, 20, 30, 40))
        changes = ({"role": "slider"}, {"label": "other-name"}, {"enabled": False},
                   {"visible": False}, {"bounds": (-1, 20, 30, 40)},
                   {"bounds": (4000, 20, 4097, 40)})
        for change in changes:
            with self.subTest(change=change):
                self.assertEqual(select(frame((replace(target, **change),)), Goal("button", "unused-name")),
                                 ((), "missing"))

    def test_no_arbitrary_tie_break_between_equivalent_candidates(self):
        a = Node("a", "button", "清雪", (10, 20, 30, 40))
        b = replace(a, uid="b", bounds=(100, 200, 300, 400))
        for nodes in ((a, b), (b, a)):
            self.assertEqual(select(frame(nodes), Goal("button", "清雪")), (nodes, "ambiguous"))

    def test_missing_duplicate_and_hidden_reference(self):
        target = Node("target", "tile", "aster", (20, 20, 40, 40))
        anchor = Node("ref", "panel", "foreign-anchor", (100, 20, 200, 50))
        goal = Goal("tile", "aster", "left_of", "panel", "foreign-anchor")
        cases = (((target,), "missing"),
                 ((target, anchor, replace(anchor, uid="ref-2")), "ambiguous"),
                 ((target, replace(anchor, visible=False)), "missing"))
        for nodes, event in cases:
            with self.subTest(event=event, count=len(nodes)):
                self.assertEqual(select(frame(nodes), goal), ((), event))

    def test_reference_object_cannot_be_its_own_action_target(self):
        anchor = Node("ref", "panel", "same", (100, 100, 200, 200))
        self.assertEqual(select(frame((anchor,)), Goal("panel", "same", "inside", "panel", "same")),
                         ((), "missing"))

    def test_whitespace_only_semantic_identifiers_are_rejected(self):
        for text in (" ", "\t\n", "\u2003\u00a0"):
            constructors = (lambda s: Goal("button", s), lambda s: Goal(s, "label"),
                            lambda s: Node(s, "button", "label", (0, 0, 1, 1)),
                            lambda s: Node("id", "button", s, (0, 0, 1, 1)))
            for index, construct in enumerate(constructors):
                with self.subTest(text=repr(text), constructor=index), self.assertRaises(ValueError):
                    construct(text)

    def test_invalid_or_mutable_observation_domains_are_rejected(self):
        node = Node("n", "button", "海", (0, 0, 10, 10))
        invalid_nodes = ({"bounds": [0, 0, 10, 10]}, {"bounds": (0, 0, 0, 10)},
                         {"bounds": (False, 0, 10, 10)}, {"enabled": 1}, {"visible": None})
        for change in invalid_nodes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(node, **change)
        for changes in ({"nodes": [node]}, {"nodes": (node, node)}, {"width": True},
                        {"observed_ns": -1}, {"revision": False}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(frame((node,)), **changes)
        with self.assertRaises(FrozenInstanceError):
            node.uid = "changed"


class ModelContractTests(unittest.TestCase):
    def test_model_rejects_incompatible_program_and_noninterior_head(self):
        model, _ = Model.authored()
        incompatible = {"schema": "hepta.program-cell.source.v1", "state": ["on"],
                        "events": ["tick"], "outputs": ["act"], "initial": [0],
                        "rules": [{"id": "fire", "event": "tick", "when": {}, "set": {}, "emit": ["act"]}]}
        with self.assertRaises(ValueError):
            Model(compile_program(incompatible).weights, model.point_bytes)
        head = model.point_matrix.copy()
        head[0, 0], head[0, 1] = 1, 0
        with self.assertRaises(ValueError):
            Model(model.program, head.astype("<f4").tobytes())

    def test_written_point_head_generalizes_to_unseen_boxes(self):
        model, receipt = Model.authored(x_fraction=.25, y_fraction=.75)
        rng = random.Random(34071)
        for _ in range(64):
            x, y = rng.randrange(2000), rng.randrange(2000)
            w, h = rng.randrange(1, 2000), rng.randrange(1, 2000)
            self.assertEqual(model.point((x, y, x+w, y+h)), (x+w/4, y+3*h/4))
        self.assertEqual(receipt["target_residual"], 0)
        self.assertEqual(receipt["retention_residual"], 0)
        self.assertEqual(receipt["gradient_steps"], 0)
        self.assertEqual(receipt["optimizer_steps"], 0)
        with self.assertRaises(ValueError):
            model.point_matrix[0, 0] = 0

    def test_nondyadic_authored_fractions_remain_interior(self):
        model, _ = Model.authored(x_fraction=.1, y_fraction=.3)
        point = model.point((20, 40, 120, 240))
        np.testing.assert_allclose(point, (30, 100), atol=1e-4, rtol=0)
        self.assertTrue(20 < point[0] < 120 and 40 < point[1] < 240)

    def test_extreme_valid_fractions_stay_inside_the_full_coordinate_domain(self):
        for x_fraction, y_fraction in ((1e-20, 1-1e-12), (.1, .3), (.9999999, .0000001)):
            model, _ = Model.authored(x_fraction=x_fraction, y_fraction=y_fraction)
            for box in ((0, 0, 16384, 16384), (-16384, -16384, 0, 0), (16383, 16383, 16384, 16384)):
                with self.subTest(fractions=(x_fraction, y_fraction), box=box):
                    x0, y0, x1, y1 = box
                    x, y = model.point(box)
                    self.assertTrue(x0 < x < x1 and y0 < y < y1)
                    self.assertLessEqual(abs(x-(x0+(x1-x0)*x_fraction)), (x1-x0)*np.finfo(np.float32).eps)
                    self.assertLessEqual(abs(y-(y0+(y1-y0)*y_fraction)), (y1-y0)*np.finfo(np.float32).eps)

    def test_serialization_roundtrip_and_changed_bytes_rejected(self):
        model, _ = Model.authored(recover=True, x_fraction=.75, y_fraction=.25)
        raw = model.dumps()
        self.assertEqual(Model.loads(raw).dumps(), raw)
        self.assertEqual(Model.loads(raw).point((17, 31, 125, 99)), (98, 48))
        obj = json.loads(raw)
        obj["identity"] = "0" * 64
        modified = (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()
        for candidate in (modified, b" " + raw, raw.replace(b'"schema":', b'"schema":"duplicate","schema":', 1)):
            with self.subTest(length=len(candidate)), self.assertRaises(ValueError):
                Model.loads(candidate)


class SessionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent, _ = Model.authored(recover=False)
        cls.child, _ = Model.authored(recover=True)

    def setUp(self):
        self.node = Node("unseen-id", "novel-widget", "霜舟 Ω", (20, 30, 80, 90))
        self.goal, self.frame = Goal("novel-widget", "霜舟 Ω"), frame((self.node,))

    def begin(self, model=None, **limits):
        session = Session(model or self.child, self.goal, **limits)
        proposal = session.observe(self.frame, now_ns=1000)
        self.assertIsNotNone(proposal)
        return session, proposal

    def test_exact_proposal_contract_and_fresh_revalidation(self):
        session, proposal = self.begin()
        self.assertEqual(proposal, Proposal(session_id=session.session_id, model_id=self.child.identity,
                                           ordinal=1, frame=self.frame, node=self.node, point=(50, 60)))
        self.assertEqual(session.output, ("act",))
        self.assertEqual(session.revalidate(proposal, self.frame, now_ns=1001), proposal)

    def test_pending_observations_do_not_duplicate_actions(self):
        session, proposal = self.begin()
        for tick in range(1, 12):
            updated = replace(self.frame, revision=7+tick, observed_ns=1000+tick)
            self.assertIsNone(session.observe(updated, now_ns=1000+tick))
            self.assertEqual((session.output, session.attempts, session.pending), (("verify",), 1, proposal))

    def test_pending_observations_advance_feedback_revision_watermark(self):
        session, proposal = self.begin()
        session.observe(replace(self.frame, revision=100, observed_ns=1001), now_ns=1001)
        with self.assertRaises(ValueError):
            session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED, observed_revision=8, now_ns=1002)
        self.assertEqual(session.pending, proposal)

    def test_current_observed_revision_can_confirm_the_pending_proposal(self):
        session, proposal = self.begin()
        session.observe(replace(self.frame, revision=8, observed_ns=1001), now_ns=1001)
        self.assertEqual(session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED,
                                          observed_revision=8, now_ns=1002), ("complete",))

    def test_feedback_revision_can_bind_its_first_complete_frame_after_retry(self):
        session, proposal = self.begin()
        session.feedback(proposal, Outcome.NO_EFFECT_CONFIRMED, observed_revision=8, now_ns=1001)
        observation = replace(self.frame, revision=8, observed_ns=1001)
        retry = session.observe(observation, now_ns=1001)
        self.assertEqual((retry.frame, retry.ordinal), (observation, 2))

    def test_delay_expiry_blocks_dispatch_but_allows_later_evidence(self):
        session, proposal = self.begin(max_age_ns=10)
        with self.assertRaises(ValueError):
            session.revalidate(proposal, self.frame, now_ns=1011)
        self.assertEqual(session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED,
                                          observed_revision=8, now_ns=100_000), ("complete",))

    def test_duplicate_feedback_is_rejected_and_completion_is_terminal(self):
        session, proposal = self.begin()
        session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED, observed_revision=8, now_ns=1001)
        before = session.__dict__.copy()
        with self.assertRaises(ValueError):
            session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED, observed_revision=9, now_ns=1002)
        self.assertEqual(session.__dict__, before)
        self.assertIsNone(session.observe(replace(self.frame, revision=9, observed_ns=1003), now_ns=1003))
        self.assertEqual(session.attempts, 1)

    def test_feedback_binds_proposal_payload_and_later_revision(self):
        session, proposal = self.begin()
        foreign = (replace(proposal, ordinal=2), replace(proposal, model_id=self.parent.identity),
                   replace(proposal, point=(49, 60)), replace(proposal, node=replace(self.node, uid="other")))
        for candidate in foreign:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                session.feedback(candidate, Outcome.POSTCONDITION_OBSERVED, observed_revision=8, now_ns=1001)
        for revision in (0, 7, -1, True):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED, observed_revision=revision, now_ns=1001)
        with self.assertRaises(ValueError):
            session.feedback(proposal, "verified", observed_revision=8, now_ns=1001)
        self.assertEqual((session.pending, session.attempts), (proposal, 1))

    def test_cross_session_feedback_and_revalidation_are_rejected(self):
        first, proposal_a = self.begin()
        second, proposal_b = self.begin()
        self.assertNotEqual(first.session_id, second.session_id)
        before = second.__dict__.copy()
        with self.assertRaises(ValueError):
            second.feedback(proposal_a, Outcome.POSTCONDITION_OBSERVED, observed_revision=8, now_ns=1001)
        with self.assertRaises(ValueError):
            second.revalidate(proposal_a, self.frame, now_ns=1001)
        self.assertEqual(second.__dict__, before)
        self.assertEqual(second.pending, proposal_b)

    def test_invalid_revalidation_types_fail_atomically(self):
        session, proposal = self.begin()
        before = session.__dict__.copy()
        for candidate, observation in ((None, self.frame), (proposal, None), ("proposal", self.frame)):
            with self.subTest(candidate=candidate, observation=observation), self.assertRaises(ValueError):
                session.revalidate(candidate, observation, now_ns=1001)
            self.assertEqual(session.__dict__, before)

    def test_point_readout_failure_does_not_partially_commit_an_action(self):
        session = Session(self.child, self.goal)
        before = session.__dict__.copy()
        with patch.object(Model, "point", side_effect=ValueError("injected readout failure")):
            with self.assertRaises(ValueError):
                session.observe(self.frame, now_ns=1000)
        self.assertEqual(session.__dict__, before)
        self.assertEqual(session.observe(self.frame, now_ns=1000).ordinal, 1)

    def test_same_revision_changed_payload_and_obsolete_proposal_rejected(self):
        session, proposal = self.begin()
        before = session.__dict__.copy()
        changed = replace(self.frame, nodes=(replace(self.node, bounds=(21, 30, 80, 90)),))
        with self.assertRaises(ValueError):
            session.observe(changed, now_ns=1001)
        self.assertEqual(session.__dict__, before)
        session.observe(replace(changed, revision=8, observed_ns=1001), now_ns=1001)
        with self.assertRaises(ValueError):
            session.revalidate(proposal, self.frame, now_ns=1002)

    def test_stale_future_or_changed_frame_cannot_dispatch(self):
        session = Session(self.child, self.goal, max_age_ns=10)
        self.assertIsNone(session.observe(self.frame, now_ns=1011))
        self.assertEqual(session.attempts, 0)
        with self.assertRaises(ValueError):
            session.observe(replace(self.frame, revision=8, observed_ns=1013), now_ns=1012)
        proposal = session.observe(replace(self.frame, revision=8, observed_ns=1012), now_ns=1012)
        for changes in ({"revision": 9}, {"nodes": (replace(self.node, bounds=(21, 30, 80, 90)),)}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                session.revalidate(proposal, replace(proposal.frame, **changes), now_ns=1013)

    def test_clock_regression_and_stale_revision_are_rejected(self):
        session, proposal = self.begin()
        before = session.__dict__.copy()
        for invalid_frame, now in ((self.frame, 999), (replace(self.frame, revision=6), 1001)):
            with self.subTest(now=now), self.assertRaises(ValueError):
                session.observe(invalid_frame, now_ns=now)
            self.assertEqual(session.__dict__, before)
        with self.assertRaises(ValueError):
            session.feedback(proposal, Outcome.POSTCONDITION_OBSERVED, observed_revision=8, now_ns=999)
        self.assertEqual(session.__dict__, before)

    def test_missing_or_ambiguous_target_waits_until_unique_observation(self):
        session = Session(self.child, self.goal)
        self.assertIsNone(session.observe(frame((), revision=1), now_ns=1000))
        self.assertEqual(session.output, ("observe",))
        duplicate = replace(self.node, uid="duplicate", bounds=(120, 30, 180, 90))
        self.assertIsNone(session.observe(frame((duplicate, self.node), revision=2), now_ns=1001))
        self.assertEqual(session.output, ("wait",))
        proposal = session.observe(self.frame, now_ns=1002)
        self.assertEqual((proposal.node, proposal.ordinal), (self.node, 1))

    def test_parent_stops_while_edited_child_retries_explicit_no_effect(self):
        self.assertNotEqual(self.parent.identity, self.child.identity)
        self.assertEqual(self.parent.point_bytes, self.child.point_bytes)
        for model, expected in ((self.parent, ("stop",)), (self.child, ("observe",))):
            with self.subTest(model=model.identity):
                session, proposal = self.begin(model)
                self.assertEqual(session.feedback(proposal, Outcome.NO_EFFECT_CONFIRMED,
                                                  observed_revision=8, now_ns=1001), expected)
                next_proposal = session.observe(replace(self.frame, revision=9, observed_ns=1002), now_ns=1002)
                self.assertEqual(next_proposal is not None, model is self.child)

    def test_retry_budget_limits_proposals_across_repeated_no_effect(self):
        for limit in (1, 2, 8):
            with self.subTest(limit=limit):
                session = Session(self.child, self.goal, max_attempts=limit)
                for attempt in range(1, limit+1):
                    revision, clock = 10*attempt, 1000+10*attempt
                    proposal = session.observe(replace(self.frame, revision=revision, observed_ns=clock), now_ns=clock)
                    self.assertEqual(proposal.ordinal, attempt)
                    self.assertEqual(session.feedback(proposal, Outcome.NO_EFFECT_CONFIRMED,
                                                      observed_revision=revision+1, now_ns=clock+1), ("observe",))
                self.assertIsNone(session.observe(replace(self.frame, revision=1000, observed_ns=2000), now_ns=2000))
                self.assertEqual((session.attempts, session.pending, session.output), (limit, None, ("stop",)))

    def test_uncertain_effect_never_triggers_blind_retry(self):
        for model in (self.parent, self.child):
            with self.subTest(model=model.identity):
                session, proposal = self.begin(model)
                self.assertEqual(session.feedback(proposal, Outcome.EFFECT_UNCERTAIN,
                                                  observed_revision=8, now_ns=1001), ("stop",))
                self.assertIsNone(session.observe(replace(self.frame, revision=9, observed_ns=1002), now_ns=1002))
                self.assertEqual(session.attempts, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
