"""Finite-policy properties and real MEM/GRU/SQLite adoption, not efficacy tests."""

from collections import defaultdict
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .joint_continual_selection_v2 import POLICIES, StudyOwnerV2, decide
from .joint_continual_support import initial_pair, panel, propose


class SelectionV2Tests(unittest.TestCase):
    def setUp(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
        )
        self.p = json.loads(path.read_text())

    def test_finite_set_inclusion_for_both_orders_and_guard_patterns(self):
        count = 0
        for gate in itertools.product((0.4, 0.8, 1.2), repeat=4):
            for alternatives in itertools.product((0.6, 1.2), repeat=3):
                for order in ([0, 1], [1, 0]):
                    record = decide(
                        gate, (0.5, *alternatives), 0.5, "enumeration", order, self.p
                    )
                    masks = record["counterfactual_masks"]
                    self.assertTrue(
                        set(masks.values()) <= set(record["acceptable_masks"])
                    )
                    self.assertLessEqual(
                        gate[record["mask"]], min(gate[masks[k]] for k in POLICIES)
                    )
                    count += 1
        self.assertEqual(count, 1296)

    def test_both_analytic_examples_and_no_heldout_ordering(self):
        risk = lambda z, q: float(np.logaddexp(0, z) - q * z)
        for u, v, expected in ((3, -2, (0, 3, 3)), (1, -2, (1, 0, 1))):
            gate = [risk(z, 2 / 3) for z in (0, u, v, u + v)]
            decision = decide(gate, gate, gate[0], "enumeration", [0, 1], self.p)
            masks = decision["counterfactual_masks"]
            self.assertEqual(
                tuple(masks[k] for k in ("sequential", "joint", "enumeration")),
                expected,
            )
            self.assertGreater(risk(1, 0.1), risk(0, 0.1))

    def test_tie_source_guard_and_explicit_modes(self):
        gate = [2.0, 1.0, 1.0, 1.0]
        result = decide(gate, [0.0] * 4, 0.0, "enumeration", [1, 0], self.p)
        self.assertEqual((result["mask"], result["adoption_mode"]), (1, "single"))
        for policy, mode in (
            ("sequential", "ordered_single"),
            ("joint", "atomic_group"),
            ("enumeration", "atomic_group"),
        ):
            result = decide(
                [3.0, 2.0, 2.0, 1.0], [0.0] * 4, 0.0, policy, [1, 0], self.p
            )
            self.assertEqual((result["mask"], result["adoption_mode"]), (3, mode))
        with self.assertRaisesRegex(ValueError, "HOLD"):
            decide(gate, [1.0] * 4, 0.0, "enumeration", [0, 1], self.p)
        with self.assertRaises(ValueError):
            decide([float("nan"), 1, 1, 1], [0] * 4, 0, "enumeration", [0, 1], self.p)

    @staticmethod
    def evaluation(bridge, source, candidate, gate, policy="enumeration"):
        old, anchor, order = [0.0] * 4, 0.0, [0, 1]
        return dict(
            purpose="mechanism-only owner test; scores are not scientific data",
            gate=gate,
            old=dict(nll=old),
            anchor=anchor,
            order=order,
            selection_policy=policy,
            selection=decide(gate, old, anchor, policy, order, bridge.p),
            source_identities=[c.identity.digest for c in source],
            candidate_identities=[c.identity.digest for c in candidate],
            source_population_digest=bridge.owner.population_snapshot()["digest"],
        )

    def test_real_partial_then_atomic_adoption_consumes_original_observations(self):
        p = dict(
            self.p,
            train_rows=2,
            episode_length=2,
            hidden_dim=2,
            mem_steps=1,
            pred_steps=1,
        )
        current = initial_pair(p, 101)
        with tempfile.TemporaryDirectory() as directory:
            bridge = StudyOwnerV2(Path(directory) / "owner.sqlite", current, p)
            try:
                for batch, gate, consumed, mode in (
                    (0, [3, 1, 4, 2], 1, "single"),
                    (1, [3, 2, 2, 1], 9, "atomic_group"),
                ):
                    data = panel(p, 101, 1, 0, batch, "train", 2, clock=batch + 2)
                    source, parts = bridge.observe(current, data)
                    candidate, _ = propose(
                        source, data, p, "v2-test:" + str(batch), bridge.meter
                    )
                    evaluation = self.evaluation(bridge, source, candidate, gate)
                    current, receipt = bridge.adopt_selected(
                        source, candidate, parts, evaluation
                    )
                    self.assertEqual(
                        (receipt["consumed"], receipt["mode"]), (consumed, mode)
                    )
                    self.assertEqual(len(receipt["consumed_keys"]), consumed)
                self.assertEqual(
                    bridge.owner.db.execute(
                        "SELECT count(*) FROM group_adoptions"
                    ).fetchone()[0],
                    1,
                )
                self.assertEqual(
                    bridge.owner.db.execute(
                        "SELECT count(*) FROM population_consumed"
                    ).fetchone()[0],
                    10,
                )
                self.assertEqual(
                    receipt["receipts"][0]["schema"], "hepta.cell.group-adoption.v1"
                )
            finally:
                bridge.owner.close()

    def test_atomic_second_member_failure_rolls_back_first_member_and_consumption(self):
        p = dict(
            self.p,
            train_rows=2,
            episode_length=2,
            hidden_dim=2,
            mem_steps=1,
            pred_steps=1,
        )
        initial = initial_pair(p, 102)
        with tempfile.TemporaryDirectory() as directory:
            bridge = StudyOwnerV2(Path(directory) / "owner.sqlite", initial, p)
            try:
                data = panel(p, 102, 1, 0, 0, "train", 2, clock=2)
                source, parts = bridge.observe(initial, data)
                candidate, _ = propose(
                    source, data, p, "atomic-failure", defaultdict(int)
                )
                evaluation = self.evaluation(bridge, source, candidate, [3, 2, 2, 1])
                original, snapshot = (
                    bridge.owner._transition,
                    bridge.owner.population_snapshot(),
                )

                def fail_second(partition, *args, **kwargs):
                    if partition.cell_id == "pred":
                        raise RuntimeError("injected second-member failure")
                    return original(partition, *args, **kwargs)

                with patch.object(bridge.owner, "_transition", side_effect=fail_second):
                    with self.assertRaisesRegex(RuntimeError, "second-member"):
                        bridge.adopt_selected(source, candidate, parts, evaluation)
                self.assertEqual(bridge.owner.population_snapshot(), snapshot)
                for table in ("population_consumed", "group_adoptions"):
                    self.assertEqual(
                        bridge.owner.db.execute(
                            f"SELECT count(*) FROM {table}"
                        ).fetchone()[0],
                        0,
                    )
                _, receipt = bridge.adopt_selected(source, candidate, parts, evaluation)
                self.assertEqual(
                    (receipt["mode"], receipt["consumed"]), ("atomic_group", 5)
                )
            finally:
                bridge.owner.close()


if __name__ == "__main__":
    unittest.main()
