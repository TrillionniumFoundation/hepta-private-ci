"""Qualification-only tests: analytic rules and current native bindings."""

import json
import re
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch
import implementation_contracts as c

BASE = Path(__file__).resolve().parent


class PendingSourceProfileTests(unittest.TestCase):
    def profiles(self):
        return c.read_json(BASE / "IMPLEMENTATION_PROFILES.json")

    def assert_profile_rejected(self, profiles, message):
        read = c.read_json

        def substituted(path):
            return (
                profiles
                if path == BASE / "IMPLEMENTATION_PROFILES.json"
                else read(path)
            )

        with patch.object(c, "read_json", side_effect=substituted):
            with self.assertRaisesRegex(c.Invalid, message):
                c.verify_bundle(c.ROOT)

    def test_current_pending_source_profiles_are_not_product_evidence(self):
        report = c.verify_bundle(c.ROOT)
        self.assertFalse(report["nativeProductTestsExecuted"])
        self.assertFalse(report["independentReview"])
        self.assertFalse(report["allGapsClosed"])

    def test_pending_state_cannot_be_borrowed_by_another_module(self):
        for owner in ("kernel.operations", "neuron.runtime"):
            profiles = self.profiles()
            source = next(row for row in profiles["modules"] if row["module"] == owner)
            other = next(
                row for row in profiles["modules"] if row["module"] == "platform.types"
            )
            other["implementationState"] = source["implementationState"]
            with self.subTest(owner=owner):
                self.assert_profile_rejected(
                    profiles, "platform.types: false source or deployment closure"
                )

    def test_pending_state_rejects_product_and_deployment_claims(self):
        for owner in ("kernel.operations", "neuron.runtime"):
            for field in ("productTestsExecuted", "deploymentQualified"):
                for value in (True, "false", 0):
                    profiles = self.profiles()
                    row = next(
                        row for row in profiles["modules"] if row["module"] == owner
                    )
                    row[field] = value
                    with self.subTest(owner=owner, field=field, value=value):
                        self.assert_profile_rejected(
                            profiles, "false source or deployment closure"
                        )
            profiles = self.profiles()
            row = next(row for row in profiles["modules"] if row["module"] == owner)
            row["productionImplementation"] = True
            with self.subTest(owner=owner, field="productionImplementation"):
                self.assert_profile_rejected(
                    profiles, "cannot claim execution authority"
                )

    def test_pending_state_rejects_activated_or_qualified_mapping(self):
        read = c.read_json
        mutations = [
            ("productionImplementation", None, True),
            ("claimBoundary", "productExecutionProved", True),
            ("claimBoundary", "activation", True),
            ("claimBoundary", "release", True),
            ("claimBoundary", "independentAcceptance", True),
            ("productCallerState", None, "activated"),
            ("productionWriterState", None, "activated"),
        ]
        for owner in ("kernel.operations", "neuron.runtime"):
            path = c.ROOT / "docs/modules" / owner / "IMPLEMENTATION_MAP.json"
            original = read(path)
            for field, nested, value in mutations:
                mapping = deepcopy(original)
                if nested is None:
                    mapping[field] = value
                else:
                    mapping[field][nested] = value

                def substituted(candidate):
                    return mapping if candidate == path else read(candidate)

                with self.subTest(owner=owner, field=field, nested=nested):
                    with patch.object(c, "read_json", side_effect=substituted):
                        with self.assertRaisesRegex(
                            c.Invalid, "cannot grant product/activation authority"
                        ):
                            c.verify_repository(c.ROOT)


class NumericTests(unittest.TestCase):
    def test_signed_half_ties(self):
        self.assertEqual([c.rescale(v, 2, 1) for v in (5, 7, -5, -7)], [2, 4, -2, -4])

    def test_toward_zero_is_not_nearest(self):
        self.assertEqual(c.rescale(-7, 2, 1, "toward_zero"), -3)

    def test_overflow_rejects(self):
        with self.assertRaises(c.Invalid):
            c.rescale((1 << 63) - 1, 1, 2)

    def test_unknown_rounding_rejects(self):
        with self.assertRaises(c.Invalid):
            c.rescale(1, 1, 1, "ambient")

    def test_boolean_is_not_counter(self):
        with self.assertRaises(c.Invalid):
            c.next_sequence(True)

    def test_exhaustion_before_mutation(self):
        state = {"sequence": 7, "record": "old"}
        with self.assertRaises(c.Invalid):
            state["sequence"] = c.next_sequence(state["sequence"], 7)
        self.assertEqual(state, {"sequence": 7, "record": "old"})

    def test_advance_sequence(self):
        self.assertEqual(c.next_sequence(8), 9)

    def test_correlated_covariance(self):
        self.assertEqual(c.covariance_2d((2, 1, 2), (5, 1)), (3, -1))

    def test_identity_covariance(self):
        self.assertEqual(c.covariance_2d((1, 0, 1), (3, -1)), (3, -1))

    def test_singular_covariance(self):
        with self.assertRaises(c.Invalid):
            c.covariance_2d((1, 1, 1), (2, 2))

    def test_indefinite_covariance(self):
        with self.assertRaises(c.Invalid):
            c.covariance_2d((1, 2, 1), (2, 2))

    def test_nonzero_mean_centered(self):
        self.assertEqual(c.centered_scalar([(1, 8), (2, 11), (3, 14)]), 3)

    def test_constant_driver_unsupported(self):
        with self.assertRaises(c.Invalid):
            c.centered_scalar([(1, 2), (1, 3)])

    def test_scaled_driver(self):
        self.assertEqual(c.covariance_2d((2, 0, 2), (6, 0)), (3, 0))

    def test_joint_ess_floor(self):
        self.assertEqual(c.ess_floor(5000, [200]), 500)

    def test_minimum_ess(self):
        self.assertEqual(c.ess_floor(1000, [200]), 400)

    def test_stricter_ess(self):
        self.assertEqual(c.ess_floor(1000, [900]), 900)

    def test_threshold_intersection(self):
        a = {
            "unit": "m",
            "estimand": "single",
            "scope": "pilot",
            "lower": 0,
            "upper": 2,
        }
        b = dict(a, lower=1, upper=3)
        self.assertEqual(c.threshold_intersection([a, b]), (1, 2))

    def test_threshold_unit_mismatch(self):
        a = {
            "unit": "m",
            "estimand": "single",
            "scope": "pilot",
            "lower": 0,
            "upper": 2,
        }
        with self.assertRaises(c.Invalid):
            c.threshold_intersection([a, dict(a, unit="seconds")])

    def test_threshold_empty_intersection(self):
        a = {
            "unit": "m",
            "estimand": "single",
            "scope": "pilot",
            "lower": 0,
            "upper": 1,
        }
        with self.assertRaises(c.Invalid):
            c.threshold_intersection([a, dict(a, lower=2, upper=3)])

    def test_sequential_dr(self):
        rows = [
            dict(
                v=F(1, 4),
                q=F(1, 4),
                reward=F(1, 5),
                behavior=F(1),
                evaluation=F(1, 2),
                discount=F(9, 10),
            ),
            dict(
                v=F(1, 2),
                q=F(1, 2),
                reward=F(1),
                behavior=F(1, 2),
                evaluation=F(1),
                discount=F(1),
            ),
        ]
        self.assertEqual(c.sequential_dr(rows), F(9, 10))

    def test_zero_propensity(self):
        with self.assertRaises(c.Invalid):
            c.sequential_dr(
                [dict(v=0, q=0, reward=1, behavior=0, evaluation=1, discount=1)]
            )

    def test_terminal_not_double_counted(self):
        self.assertEqual(
            c.sequential_dr(
                [dict(v=0, q=0, reward=1, behavior=1, evaluation=1, discount=1)], F(0)
            ),
            1,
        )

    def test_duplicate_json_keys(self):
        with self.assertRaises(c.Invalid):
            json.loads('{"x":1,"x":2}', object_pairs_hook=c.pairs)


class NativeBindingCoverageTests(unittest.TestCase):
    def merged_native_observations(self):
        native = c.read_json(BASE / "NATIVE_BINDINGS.json")
        lane_a = c.read_json(BASE / "NATIVE_BINDINGS_LANE_A.json")
        self.assertEqual(lane_a["moduleCoverage"], 7)
        override = {row["module"]: row for row in lane_a["observations"]}
        self.assertEqual(len(override), 7)
        self.assertEqual(set(override), set(lane_a["closedWorldModules"]))
        return native, [
            override.get(row["module"], row) for row in native["observations"]
        ]

    def test_native_binding_module_closed_world(self):
        profiles = c.read_json(BASE / "IMPLEMENTATION_PROFILES.json")
        native, observations = self.merged_native_observations()
        self.assertEqual(native["moduleCoverage"], 40)
        self.assertFalse(native["consumerCallsitesProved"])
        self.assertFalse(native["productExecutionProved"])
        self.assertEqual(
            [row["module"] for row in observations],
            [row["module"] for row in profiles["modules"]],
        )

    def test_native_binding_blobs_and_exports_bind_the_current_checkout(self):
        _, historical = self.merged_native_observations()
        actual = c.current_native_bindings(c.ROOT)
        self.assertEqual(
            actual["sourceSha"], c.git(c.ROOT, "rev-parse", "HEAD").decode().strip()
        )
        self.assertEqual(
            actual["sourceTree"],
            c.git(c.ROOT, "rev-parse", "HEAD^{tree}").decode().strip(),
        )
        for observed, registered in zip(
            actual["observations"], historical, strict=True
        ):
            data = (c.ROOT / registered["path"]).read_bytes()
            self.assertEqual(
                observed,
                dict(
                    registered,
                    blobSha=c.blob(data),
                    historicalBlobSha=registered["blobSha"],
                ),
            )
        self.assertFalse(actual["consumerCallsitesProved"])
        self.assertFalse(actual["productExecutionProved"])


class GraphAndEvolutionTests(unittest.TestCase):
    def test_stable_topology(self):
        self.assertEqual(
            c.topo(["b", "a", "c"], [("a", "c"), ("b", "c")]), ["a", "b", "c"]
        )

    def test_cycle_rejects(self):
        with self.assertRaises(c.Invalid):
            c.topo(["a", "b"], [("a", "b"), ("b", "a")])

    def test_unknown_edge(self):
        with self.assertRaises(c.Invalid):
            c.topo(["a"], [("a", "x")])

    def test_duplicate_edge(self):
        with self.assertRaises(c.Invalid):
            c.topo(["a", "b"], [("a", "b"), ("a", "b")])

    def test_total_disjoint_split(self):
        c.partition(["a", "b", "c"], {"left": ["a"], "right": ["b", "c"]})

    def test_duplicate_writer_partition(self):
        with self.assertRaises(c.Invalid):
            c.partition(["a", "b"], {"left": ["a"], "right": ["a", "b"]})

    def test_omitted_fact_partition(self):
        with self.assertRaises(c.Invalid):
            c.partition(["a", "b"], {"left": ["a"]})

    def test_all_handoff_phases(self):
        for i, phase in enumerate(c.PHASES):
            c.handoff(phase, i < 3, i >= 7, i == 0, i >= 8, 4, 5)

    def test_two_valid_writers(self):
        with self.assertRaises(c.Invalid):
            c.handoff("new_writer_fenced", True, True, False, False, 4, 5)

    def test_new_admission_before_route(self):
        with self.assertRaises(c.Invalid):
            c.handoff("new_writer_fenced", False, True, False, True, 4, 5)

    def test_stale_fence(self):
        with self.assertRaises(c.Invalid):
            c.handoff("prepared", True, False, True, False, 4, 4)

    def test_unknown_effect_blocks_cutover(self):
        with self.assertRaises(c.Invalid):
            c.handoff("old_writer_fenced", False, False, False, False, 4, 5, 1)

    def test_rollback_preserves_delta(self):
        c.rollback_required_delta(3, 3, True, False)

    def test_rollback_old_snapshot_loses_delta(self):
        with self.assertRaises(c.Invalid):
            c.rollback_required_delta(3, 0, True, False)

    def test_revoked_rollback_rejects(self):
        with self.assertRaises(c.Invalid):
            c.rollback_required_delta(0, 0, True, True)

    def test_current_epoch_admission(self):
        c.admit(4, 4, "a" * 64, "a" * 64)

    def test_revoke_blocks_later_admission(self):
        with self.assertRaises(c.Invalid):
            c.admit(4, 5, "a" * 64, "a" * 64)

    def test_clamp_requires_new_binding(self):
        with self.assertRaises(c.Invalid):
            c.admit(4, 4, "a" * 64, "b" * 64)

    def test_path_escape_rejects(self):
        with self.assertRaises(c.Invalid):
            c.inside(BASE, "../../escape")
