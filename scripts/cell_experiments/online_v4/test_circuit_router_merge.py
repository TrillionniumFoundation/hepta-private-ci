"""Real numerical merge and cold append with explicitly scripted graph Cells."""

import copy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .. import data
from .circuit_contract import Budget, Graph, digest
from .circuit_router import FrozenRouter, RouterPlan, prompt_features
from .circuit_router_merge import merge_router_states
from .circuit_router_online import _restore, fit_incremental_router
from .test_circuit_runtime import ScriptedCells, cells, task


class RouterMergeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.cells = cells()
        self.graphs = [
            Graph("blue-route", ("first", "first")),
            Graph("red-route", ("second", "second")),
        ]
        self.budget = Budget(max_output_tokens_per_call=1024)
        self.plan = RouterPlan("e" * 64, 8, 0.375, 0.125, 0.25)
        self.records = [
            task(1, "blue " * 10 + "Check counter."),
            task(2, "blue " * 8 + "Verify zero and seven calls."),
            task(3, "red " * 10 + "Check counter."),
            task(4, "red " * 8 + "Verify zero and seven calls."),
            task(5, "blue red verify a later counter"),
        ]

    def fit(self, records, name, previous=None):
        generator = ScriptedCells(self.cells, mode="context")
        result = fit_incremental_router(
            records,
            self.graphs,
            self.cells,
            self.budget,
            generator,
            data.verify_answer,
            self.root / name,
            plan=self.plan,
            previous_state=previous,
            expected_state_digest=None if previous is None else digest(previous),
        )
        return result, generator

    def merge(self, states, name, **changes):
        args = dict(
            states=states,
            expected_state_digests=[digest(s) for s in states],
            graphs=self.graphs,
            cells=self.cells,
            budget=self.budget,
            output_dir=self.root / name,
            plan=self.plan,
        )
        args.update(changes)
        return merge_router_states(**args)

    def shards(self):
        first, _ = self.fit(self.records[:2], "first")
        second, _ = self.fit(self.records[2:4], "second")
        return [first[2], second[2]]

    def test_non_iid_merge_matches_independent_augmented_solve_and_cold_append(self):
        states = self.shards()
        before = copy.deepcopy(states)
        router, report, merged = self.merge(states, "merged")
        self.assertEqual(states, before)
        utilities = {}
        for name, records in (
            ("first", self.records[:2]),
            ("second", self.records[2:4]),
        ):
            search = json.loads((self.root / name / "batch/SEARCH.json").read_bytes())
            observations = {
                (row["task_id"], row["graph_id"]): row["utility"]
                for row in search["observations"]
            }
            for record in records:
                utilities[record["task_id"]] = [
                    observations[(record["task_id"], graph.graph_id)]
                    for graph in self.graphs
                ]
        x = np.asarray([prompt_features(row, 8)[0] for row in self.records[:4]])
        y = np.asarray([utilities[row["task_id"]] for row in self.records[:4]])
        independent = np.linalg.lstsq(
            np.vstack((x, np.sqrt(self.plan.ridge) * np.eye(9))),
            np.vstack((y, np.zeros((9, 2)))),
            rcond=None,
        )[0].T
        np.testing.assert_allclose(
            router.record["weights"], independent, rtol=1e-11, atol=1e-12
        )
        np.testing.assert_allclose(merged["gram"], x.T @ x, rtol=0, atol=1e-14)
        np.testing.assert_allclose(merged["rhs"], x.T @ y, rtol=0, atol=1e-14)
        wrong_prior = np.linalg.solve(
            x.T @ x + 2 * self.plan.ridge * np.eye(9), x.T @ y
        ).T
        self.assertGreater(float(np.max(np.abs(independent - wrong_prior))), 1e-3)
        self.assertEqual(report["marginal_search_cost"]["search_model_calls"], 0)
        self.assertEqual(report["cumulative_search_cost"]["search_model_calls"], 16)
        self.assertEqual(report["prior_rows_regenerated"], 0)
        restored = json.loads((self.root / "merged/STATE.json").read_bytes())
        frozen = json.loads((self.root / "merged/ONLINE_ROUTER.json").read_bytes())
        loaded = FrozenRouter(frozen, report["router_digest"])
        self.assertEqual(
            loaded.route(task(50, "blue unseen counter"))[0],
            router.route(task(50, "blue unseen counter"))[0],
        )
        appended, generator = self.fit(self.records[4:], "continued", restored)
        self.assertEqual(len(generator.requests), 4)
        self.assertTrue(
            all(
                row[1]["record_id"] == self.records[4]["record_id"]
                for row in generator.requests
            )
        )
        centralized, _ = self.fit(self.records, "centralized")
        np.testing.assert_allclose(
            appended[0].record["weights"],
            centralized[0].record["weights"],
            rtol=1e-11,
            atol=1e-12,
        )
        self.assertEqual(appended[2]["parent_state_digest"], digest(merged))

    def test_parent_arrival_order_is_canonical_and_source_weights_are_not_averaged(
        self,
    ):
        states = self.shards()
        first = self.merge(states, "ab")
        second = self.merge(list(reversed(states)), "ba")
        self.assertEqual(first[2], second[2])
        self.assertEqual(first[0].record, second[0].record)
        average = (
            np.asarray(states[0]["weights"]) + np.asarray(states[1]["weights"])
        ) / 2
        self.assertGreater(float(np.max(np.abs(average - first[2]["weights"]))), 1e-3)
        self.assertEqual(
            first[2]["merge_parent_state_digests"], sorted(map(digest, states))
        )

    def test_overlap_alias_and_replayed_batches_are_rejected_before_publication(self):
        states = self.shards()
        for key in ("task_id", "record_id", "record_digest"):
            changed = copy.deepcopy(states)
            changed[1]["rows"][0][key] = changed[0]["rows"][0][key]
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "overlapping or aliased"),
            ):
                self.merge(changed, key)
            self.assertFalse((self.root / key).exists())
        for key in ("batch_plan_digest", "batch_search_digest"):
            changed = copy.deepcopy(states)
            changed[1]["batches"][0][key] = changed[0]["batches"][0][key]
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "replayed training batch"),
            ):
                self.merge(changed, key)
            self.assertFalse((self.root / key).exists())
        cumulative, _ = self.fit(self.records[2:4], "child", states[0])
        with self.assertRaisesRegex(ValueError, "already includes"):
            self.merge([states[0], cumulative[2]], "parent-child")

    def test_lineage_rejects_declared_ancestors_even_after_row_relabeling(self):
        states = self.shards()
        changed = copy.deepcopy(states)
        changed[1]["parent_state_digest"] = digest(changed[0])
        with self.assertRaisesRegex(ValueError, "already includes"):
            self.merge(changed, "declared-parent")
        _, _, merged = self.merge(states, "merged")
        with self.assertRaisesRegex(ValueError, "already includes"):
            self.merge([states[0], merged], "merged-parent")
        for value in ("not-a-list", ["not-a-sha"], ["a" * 64]):
            changed = copy.deepcopy(states)
            changed[1]["merge_parent_state_digests"] = value
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "invalid source state lineage"),
            ):
                self.merge(changed, "invalid-lineage")

    def test_alias_within_one_pinned_state_is_rejected(self):
        states = self.shards()
        states[0]["rows"][1]["record_digest"] = states[0]["rows"][0]["record_digest"]
        with self.assertRaisesRegex(ValueError, "overlapping or aliased"):
            self.merge(states, "internal-alias")

    def test_merge_lineage_fields_are_paired_and_cost_scope_is_explicit(self):
        states = self.shards()
        changed = copy.deepcopy(states)
        changed[1]["merge_plan_digest"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "invalid source state lineage"):
            self.merge(changed, "orphan-merge-plan")
        self.assertFalse((self.root / "orphan-merge-plan").exists())
        _, report, merged = self.merge(states, "merged")
        self.assertIs(report["full_system_cost_known"], False)
        self.assertIs(report["full_system_cost_complete"], False)
        self.assertIs(report["source_authority_reverified"], False)
        self.assertIs(report["scientific_qualification"], False)
        del merged["merge_plan_digest"]
        with self.assertRaisesRegex(ValueError, "invalid source state lineage"):
            self.merge([states[0], merged], "orphan-merge-parents")
        self.assertFalse((self.root / "orphan-merge-parents").exists())

    def test_source_pins_epoch_and_output_custody_are_enforced(self):
        states = self.shards()
        changed_cells = dict(self.cells)
        changed_cells["first"] = replace(changed_cells["first"], model_digest="f" * 64)
        changes = [
            {"expected_state_digests": ["f" * 64, digest(states[1])]},
            {"expected_state_digests": [digest(states[0])] * 2},
            {"expected_state_digests": []},
            {"graphs": list(reversed(self.graphs))},
            {"cells": changed_cells},
            {"plan": replace(self.plan, ridge=0.5)},
            {"plan": replace(self.plan, execution_binding_digest="f" * 64)},
            {"budget": replace(self.budget, max_relay_bytes=1024)},
            {"execution_profile": "local_last_answer_v1"},
        ]
        for index, change in enumerate(changes):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.merge(states, f"refused-{index}", **change)
            self.assertFalse((self.root / f"refused-{index}").exists())
        self.merge(states, "done")
        before = (self.root / "done/STATE.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.merge(states, "done")
        self.assertEqual((self.root / "done/STATE.json").read_bytes(), before)

    def test_inconsistent_statistics_and_input_bounds_fail_closed(self):
        states = self.shards()
        for key in ("gram", "rhs", "yty", "inverse", "weights"):
            changed = copy.deepcopy(states)
            changed[1][key][0][0] += 10
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.merge(changed, f"bad-{key}")
            self.assertFalse((self.root / f"bad-{key}").exists())
        with self.assertRaises(ValueError):
            self.merge(states[:1], "single")
        with self.assertRaises(ValueError):
            self.merge(states * 17, "too-many")

    def test_individually_valid_sources_cannot_publish_overflowed_sum(self):
        states = self.shards()
        x = prompt_features(self.records[0], 8)[0]
        gram = 2 * np.outer(x, x)
        inverse = np.linalg.solve(gram + self.plan.ridge * np.eye(9), np.eye(9))
        for state in states:
            state.update(
                gram=gram.tolist(),
                rhs=np.zeros((9, 2)).tolist(),
                yty=[[1e308, 0.0], [0.0, 0.0]],
                inverse=inverse.tolist(),
                weights=np.zeros((2, 9)).tolist(),
            )
            _restore(state, digest(state), state["binding"], 9, 2)
        with self.assertRaisesRegex(ValueError, "not finite"):
            self.merge(states, "overflow")
        self.assertFalse((self.root / "overflow").exists())


if __name__ == "__main__":
    unittest.main()
