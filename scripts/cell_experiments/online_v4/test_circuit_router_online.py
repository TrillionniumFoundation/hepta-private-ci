"""Original graph/verifier execution and independent augmented-system oracle.

Cells in these controls are explicitly scripted; the repository verifier and
NumPy optimization execute. No user or neural-model benefit is inferred.
"""

import copy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .. import data
from .circuit_contract import Budget, Graph, digest
from .circuit_router import RouterPlan, fit_router, prompt_features
from .circuit_router_online import fit_incremental_router
from .test_circuit_runtime import ScriptedCells, cells, task


class IncrementalRouterTests(unittest.TestCase):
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
        self.plan = RouterPlan(
            execution_binding_digest="e" * 64,
            feature_dimensions=8,
            ridge=0.375,
            output_token_penalty=0.125,
            model_call_penalty=0.25,
        )
        self.records = [
            task(1, "blue " * 10 + "Check counter."),
            task(2, "red " * 10 + "Check counter."),
            task(3, "blue " * 8 + "Verify zero and seven calls."),
            task(4, "red " * 8 + "Verify zero and seven calls."),
        ]

    def append(self, records, name, state=None, **kwargs):
        generated = ScriptedCells(self.cells, mode="context")
        router, report, new_state = fit_incremental_router(
            records,
            self.graphs,
            self.cells,
            self.budget,
            generated,
            data.verify_answer,
            self.root / name,
            plan=self.plan,
            previous_state=state,
            expected_state_digest=None if state is None else digest(state),
            **kwargs,
        )
        return generated, router, report, new_state

    def test_streamed_fit_matches_full_prefix_refits_and_independent_lstsq(self):
        state, streamed_calls, repeated_calls = None, 0, 0
        all_utilities = []
        for index, record in enumerate(self.records):
            old_digest = digest(state)
            generated, router, report, new_state = self.append(
                [record], f"append-{index}", state
            )
            self.assertEqual(digest(state), old_digest)
            state = json.loads(
                (self.root / f"append-{index}" / "STATE.json").read_text()
            )
            self.assertEqual(digest(state), digest(new_state))
            streamed_calls += len(generated.requests)
            self.assertEqual(len(generated.requests), 4)
            self.assertTrue(
                all(
                    r[1]["record_id"] == record["record_id"] for r in generated.requests
                )
            )
            self.assertFalse(report["direct_solve_fallback"])
            self.assertEqual(
                report["cumulative_search_cost"]["search_model_calls"], streamed_calls
            )
            self.assertEqual(report["prior_rows_regenerated"], 0)
            prefix = self.records[: index + 1]
            baseline = ScriptedCells(self.cells, mode="context")
            batch_router, batch_search = fit_router(
                prefix,
                self.graphs,
                self.cells,
                self.budget,
                baseline,
                data.verify_answer,
                self.root / f"refit-{index}",
                plan=self.plan,
            )
            repeated_calls += len(baseline.requests)
            np.testing.assert_allclose(
                router.record["weights"],
                batch_router.record["weights"],
                rtol=1e-11,
                atol=1e-12,
            )
            utilities = [row["utility"] for row in batch_search["observations"][-2:]]
            all_utilities.append(utilities)
            x = np.asarray(
                [
                    prompt_features(row, self.plan.feature_dimensions)[0]
                    for row in prefix
                ]
            )
            y = np.asarray(all_utilities)
            # Augmented least squares uses an independent factorization, with
            # the original globally applied penalty including the unit bias.
            design = np.vstack((x, np.sqrt(self.plan.ridge) * np.eye(x.shape[1])))
            targets = np.vstack((y, np.zeros((x.shape[1], len(self.graphs)))))
            independent = np.linalg.lstsq(design, targets, rcond=None)[0].T
            np.testing.assert_allclose(
                router.record["weights"], independent, rtol=1e-11, atol=1e-12
            )
            for unseen in (
                task(51, "blue check an unseen counter"),
                task(52, "red check an unseen counter"),
            ):
                actual_graph, actual = router.route(unseen)
                expected_graph, expected = batch_router.route(unseen)
                self.assertEqual(actual_graph, expected_graph)
                np.testing.assert_allclose(
                    actual["scores"], expected["scores"], rtol=1e-11, atol=1e-12
                )
            self.assertEqual(
                router.record["training_task_ids"], [row["task_id"] for row in prefix]
            )
            self.assertEqual(
                report["state_digest"], router.record["incremental_state_digest"]
            )
        self.assertEqual((streamed_calls, repeated_calls), (16, 40))

    def test_restart_requires_independent_pin_and_does_not_rerun_known_rows(self):
        _, _, _, state = self.append(self.records[:1], "first")
        for index, records in enumerate(
            (
                self.records[:1],
                [dict(self.records[1], record_id=self.records[0]["record_id"])],
            )
        ):
            generated = ScriptedCells(self.cells, mode="context")
            with self.assertRaisesRegex(ValueError, "duplicate or replaced"):
                fit_incremental_router(
                    records,
                    self.graphs,
                    self.cells,
                    self.budget,
                    generated,
                    data.verify_answer,
                    self.root / f"retry-{index}",
                    plan=self.plan,
                    previous_state=state,
                    expected_state_digest=digest(state),
                )
            self.assertEqual(generated.requests, [])
            self.assertFalse((self.root / f"retry-{index}").exists())
        self.assertTrue((self.root / "first/ONLINE_ROUTER.json").is_file())
        for pin in (None, "0" * 64):
            with self.assertRaises(ValueError):
                fit_incremental_router(
                    self.records[1:2],
                    self.graphs,
                    self.cells,
                    self.budget,
                    ScriptedCells(self.cells),
                    data.verify_answer,
                    self.root / "bad-pin",
                    plan=self.plan,
                    previous_state=state,
                    expected_state_digest=pin,
                )
        self.assertFalse((self.root / "bad-pin").exists())

    def test_new_feature_model_graph_budget_objective_or_runtime_requires_new_fit(self):
        _, _, _, state = self.append(self.records[:1], "first")
        changed_cells = dict(self.cells)
        changed_cells["first"] = replace(changed_cells["first"], model_digest="f" * 64)
        cases = [
            {"cells": changed_cells},
            {"graphs": list(reversed(self.graphs))},
            {"budget": replace(self.budget, max_relay_bytes=1024)},
            {"plan": replace(self.plan, ridge=0.5)},
            {"plan": replace(self.plan, feature_dimensions=16)},
            {"plan": replace(self.plan, model_call_penalty=0.0)},
            {"plan": replace(self.plan, execution_binding_digest="f" * 64)},
            {"execution_profile": "local_last_answer_v1"},
        ]
        for index, change in enumerate(cases):
            generated = ScriptedCells(self.cells, mode="context")
            arguments = dict(
                records=self.records[1:2],
                graphs=self.graphs,
                cells=self.cells,
                budget=self.budget,
                generate=generated,
                verify=data.verify_answer,
                output_dir=self.root / f"changed-{index}",
                plan=self.plan,
                previous_state=state,
                expected_state_digest=digest(state),
            )
            arguments.update(change)
            with (
                self.subTest(change=index),
                self.assertRaisesRegex(ValueError, "binding changed"),
            ):
                fit_incremental_router(**arguments)
            self.assertEqual(generated.requests, [])
            self.assertFalse(arguments["output_dir"].exists())

    def test_corrupt_statistics_and_nontraining_records_fail_before_generation(self):
        _, _, _, state = self.append(self.records[:1], "first")
        for key in ("gram", "rhs", "inverse", "weights"):
            changed = copy.deepcopy(state)
            changed[key][0][0] += 1
            generated = ScriptedCells(self.cells)
            with self.subTest(matrix=key), self.assertRaises(ValueError):
                fit_incremental_router(
                    self.records[1:2],
                    self.graphs,
                    self.cells,
                    self.budget,
                    generated,
                    data.verify_answer,
                    self.root / key,
                    plan=self.plan,
                    previous_state=changed,
                    expected_state_digest=digest(changed),
                )
            self.assertEqual(generated.requests, [])
        for index, change in enumerate(
            ({"split": "selection"}, {"authorization": {"training_allowed": False}})
        ):
            record = copy.deepcopy(self.records[1])
            record.update(change)
            generated = ScriptedCells(self.cells)
            with self.assertRaisesRegex(ValueError, "authorized A"):
                fit_incremental_router(
                    [record],
                    self.graphs,
                    self.cells,
                    self.budget,
                    generated,
                    data.verify_answer,
                    self.root / f"nontrain-{index}",
                    plan=self.plan,
                    previous_state=state,
                    expected_state_digest=digest(state),
                )
            self.assertEqual(generated.requests, [])

    def test_output_reuse_refuses_before_new_model_calls(self):
        _, _, _, state = self.append(self.records[:1], "first")
        generated = ScriptedCells(self.cells)
        with self.assertRaises(FileExistsError):
            fit_incremental_router(
                self.records[1:2],
                self.graphs,
                self.cells,
                self.budget,
                generated,
                data.verify_answer,
                self.root / "first",
                plan=self.plan,
                previous_state=state,
                expected_state_digest=digest(state),
            )
        self.assertEqual(generated.requests, [])


if __name__ == "__main__":
    unittest.main()
