"""Visible-history routing controls; scripted Cells are not neural quality evidence."""

from contextlib import closing
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest

import numpy as np

from .. import data
from . import circuit_bundle as bundles, circuit_bundle_merge, circuit_router as routers
from . import circuit_router_merge, circuit_router_online as online
from .circuit_contract import Budget, Graph, digest
from .circuit_runtime import run_graph
from .test_circuit_bundle import training_task
from .test_circuit_bundle_online import fixture_materials, scripted_provider
from .test_circuit_runtime import STRONG, WRONG, cells, task


def history_task(number, newest):
    row = task(number, "Use the most recent observed color.")
    older = "red" if newest == "blue" else "blue"
    row["task"]["messages"] = [
        {"role": "user", "content": row["task"]["input"]},
        {"role": "tool", "content": older},
        {"role": "tool", "content": newest},
    ]
    return row


class VisibleCells:
    def __init__(self, registry):
        self.registry, self.requests = registry, []

    def __call__(self, cell_id, request, directory):
        started = time.perf_counter()
        self.requests.append((cell_id, deepcopy(request)))
        visible = request["task"]
        correct = (cell_id == "first") == (visible["messages"][-1]["content"] == "blue")
        answer = STRONG if correct else WRONG
        return {
            "answer": answer,
            "loaded_model_digest": self.registry[cell_id].model_digest,
            "input_tokens": len(data.canonical(visible["messages"])),
            "output_tokens": len(answer),
            "elapsed_seconds": time.perf_counter() - started,
            "input_sha256": hashlib.sha256(visible["input"].encode()).hexdigest(),
            "messages_sha256": digest(visible["messages"]),
            "provider_kind": "scripted_visible_history_control",
            "token_unit": "UTF8 bytes for CPU protocol test only",
        }


class CircuitRouterHistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.cells = cells()
        self.budget = Budget(max_output_tokens_per_call=1024)
        self.graphs = [
            Graph("blue-route", ("first", "first"), ()),
            Graph("red-route", ("second", "second"), ()),
        ]
        self.records = [history_task(8201, "blue"), history_task(8202, "red")]
        self.plan = routers.VisibleHistoryRouterPlan("e" * 64, 16, 0.1)
        self.legacy = routers.RouterPlan("e" * 64, 16, 0.1)
        self.provider = VisibleCells(self.cells)

    def fit(self, records, name, plan=None, **kwargs):
        return online.fit_incremental_router(
            records,
            self.graphs,
            self.cells,
            self.budget,
            self.provider,
            data.verify_answer,
            self.root / name,
            plan=plan or self.plan,
            **kwargs,
        )

    def test_same_prompt_counterexample_and_equal_call_history_control(self):
        summaries = {}
        for label, plan in (
            ("prompt_only", self.legacy),
            ("visible_history", self.plan),
        ):
            before = len(self.provider.requests)
            fitted, training, _ = self.fit(self.records, label, plan)
            cold = routers.FrozenRouter(
                json.loads(json.dumps(fitted.record)), fitted.expected_digest
            )
            results = []
            for index, newest in enumerate(("blue", "red")):
                row = history_task(8301 + index, newest)
                row["split"] = "selection"
                graph, routed = cold.route(row)
                result = run_graph(
                    row,
                    graph,
                    self.cells,
                    self.budget,
                    self.provider,
                    data.verify_answer,
                    self.root / f"{label}-eval-{index}",
                )
                results.append(
                    {
                        "graph": graph.graph_id,
                        "success": result["success"],
                        "model_calls": result["cost"]["model_calls"],
                        "features_digest": routed["features_digest"],
                    }
                )
            summaries[label] = {
                "results": results,
                "successes": sum(row["success"] for row in results),
                "training_model_calls": training["marginal_search_cost"][
                    "search_model_calls"
                ],
                "total_model_calls": len(self.provider.requests) - before,
                "router_parameters": len(fitted.record["weights"])
                * len(fitted.record["weights"][0]),
            }
        self.assertEqual([summaries[k]["successes"] for k in summaries], [1, 2])
        self.assertEqual(
            [summaries[k]["total_model_calls"] for k in summaries], [12, 12]
        )
        self.assertEqual(
            [summaries[k]["training_model_calls"] for k in summaries], [8, 8]
        )
        self.assertEqual(
            [summaries[k]["router_parameters"] for k in summaries], [34, 34]
        )
        self.assertEqual(
            summaries["visible_history"]["results"][0]["graph"], "blue-route"
        )
        self.assertEqual(
            summaries["visible_history"]["results"][1]["graph"], "red-route"
        )
        summaries["scope"] = (
            "authored counterexample; same known visible history semantics; no neural generalization or independent-user claim"
        )
        print("VISIBLE_HISTORY_CONTROL=" + json.dumps(summaries, sort_keys=True))

    def test_history_uses_order_and_roles_without_hidden_labels_or_legacy_drift(self):
        first, _ = routers.router_features(self.records[0], self.plan)
        second, _ = routers.router_features(self.records[1], self.plan)
        self.assertFalse(np.array_equal(first, second))
        altered = deepcopy(self.records[0])
        altered.update(
            final_answer="hidden",
            trajectory=[{"hidden": True}],
            verified_outcome={"success": False},
            source_id="other-source",
        )
        altered["task"]["verifier"] = {"hidden": "must not be read"}
        np.testing.assert_array_equal(
            first, routers.router_features(altered, self.plan)[0]
        )
        role_changed = deepcopy(self.records[0])
        role_changed["task"]["messages"][-1]["role"] = "user"
        self.assertFalse(
            np.array_equal(first, routers.router_features(role_changed, self.plan)[0])
        )
        legacy_first = routers.router_features(self.records[0], self.legacy)[0]
        np.testing.assert_array_equal(
            legacy_first, routers.prompt_features(self.records[0], 16)[0]
        )
        np.testing.assert_array_equal(
            legacy_first, routers.router_features(self.records[1], self.legacy)[0]
        )
        fitted, _, _ = self.fit(self.records, "schemas")
        for change in ("schema", "profile"):
            wrong = deepcopy(fitted.record)
            if change == "schema":
                wrong["schema"] = routers.PROMPT_SCHEMA
            else:
                wrong["plan"]["feature_profile"] = "unregistered"
            with self.assertRaisesRegex(ValueError, "profile"):
                routers.FrozenRouter(wrong, digest(wrong))

    def test_history_append_and_merge_match_central_fit_and_refuse_coordinate_drift(
        self,
    ):
        first, _, left = self.fit(self.records[:1], "left")
        _, _, right = self.fit(self.records[1:], "right")
        before = len(self.provider.requests)
        merged, _, state = circuit_router_merge.merge_router_states(
            [left, right],
            [digest(left), digest(right)],
            self.graphs,
            self.cells,
            self.budget,
            self.root / "merge",
            plan=self.plan,
        )
        self.assertEqual(len(self.provider.requests), before)
        central, _, _ = self.fit(self.records, "central")
        np.testing.assert_allclose(
            merged.record["weights"], central.record["weights"], rtol=0, atol=1e-12
        )
        self.assertEqual(state["schema"], online.HISTORY_SCHEMA)
        added = [history_task(8203, "blue")]
        appended, _, _ = self.fit(
            added, "append", previous_state=state, expected_state_digest=digest(state)
        )
        reference, _, _ = self.fit(self.records + added, "reference")
        np.testing.assert_allclose(
            appended.record["weights"], reference.record["weights"], rtol=0, atol=1e-12
        )
        before = len(self.provider.requests)
        with self.assertRaisesRegex(ValueError, "binding changed"):
            self.fit(
                added,
                "wrong-profile",
                self.legacy,
                previous_state=state,
                expected_state_digest=digest(state),
            )
        self.assertEqual(len(self.provider.requests), before)
        legacy, _, old_state = self.fit(self.records[:1], "legacy", self.legacy)
        self.assertNotIn("feature_profile", legacy.record["plan"])
        self.assertEqual(old_state["schema"], online.SCHEMA)
        self.assertEqual(first.record["schema"], routers.HISTORY_SCHEMA)
        with self.assertRaisesRegex(ValueError, "binding changed"):
            circuit_router_merge.merge_router_states(
                [old_state, right],
                [digest(old_state), digest(right)],
                self.graphs,
                self.cells,
                self.budget,
                self.root / "mixed-merge",
                plan=self.plan,
            )
        self.assertFalse((self.root / "mixed-merge").exists())
        wrong_schema = deepcopy(state)
        wrong_schema["schema"] = online.SCHEMA
        with self.assertRaisesRegex(ValueError, "binding changed"):
            self.fit(
                added,
                "wrong-state-schema",
                previous_state=wrong_schema,
                expected_state_digest=digest(wrong_schema),
            )

    def test_bundle_cold_prediction_append_merge_and_history_trace_checks(self):
        materials = self.root / "materials"
        models, graphs, budget = fixture_materials(materials)
        plan = routers.VisibleHistoryRouterPlan(bundles.execution_binding(), 8, 0.375)
        records = [training_task(8501, "train"), training_task(8502, "keep")]
        for row in records:
            row["task"]["messages"] = [
                {"role": "user", "content": row["task"]["input"]},
                {"role": "user", "content": "observed history"},
            ]
        with scripted_provider(models, materials) as provider:
            paths, pins = [], []
            for index, row in enumerate(records):
                location = self.root / f"bundle-{index}"
                bundles.fit_bundle(
                    [row],
                    models,
                    graphs,
                    budget,
                    materials,
                    location,
                    router_plan=plan,
                    router_update="append",
                )
                paths.append(location / "ROUTER_STATE.json")
                pins.append(
                    json.loads((location / "RESUME.json").read_bytes())["state_digest"]
                )
            before = len(provider.calls)
            merged = circuit_bundle_merge.merge_bundle_states(
                paths, pins, materials, self.root / "bundle-merge"
            )
            self.assertEqual(len(provider.calls), before)
            with closing(bundles.load_predictor(merged, materials)) as cold:
                prediction = cold.predict(records[0])
                bundles.check_prediction(merged, prediction, records[0])
                changed = deepcopy(prediction)
                changed["circuit_trace"]["route"]["cost"]["history_messages"] += 1
                with self.assertRaisesRegex(ValueError, "router cost differs"):
                    bundles.check_prediction(merged, changed, records[0])
            resume = json.loads((self.root / "bundle-merge/RESUME.json").read_bytes())
            appended = bundles.fit_bundle(
                [training_task(8503, "train")],
                models,
                graphs,
                budget,
                materials,
                self.root / "bundle-append",
                router_plan=plan,
                router_update="append",
                previous_state_path=self.root / "bundle-merge/ROUTER_STATE.json",
                expected_state_digest=resume["state_digest"],
            )
            self.assertEqual(appended["router"]["schema"], routers.HISTORY_SCHEMA)
            self.assertEqual(appended["router"]["plan"], asdict(plan))
            legacy_plan = routers.RouterPlan(bundles.execution_binding(), 8, 0.375)
            legacy_dir = self.root / "legacy-bundle"
            bundles.fit_bundle(
                [records[0]],
                models,
                graphs,
                budget,
                materials,
                legacy_dir,
                router_plan=legacy_plan,
                router_update="append",
            )
            old_pin = json.loads((legacy_dir / "RESUME.json").read_bytes())[
                "state_digest"
            ]
            before_calls, before_loads = len(provider.calls), len(provider.loads)
            with self.assertRaisesRegex(ValueError, "plan, graphs or budget differ"):
                circuit_bundle_merge.merge_bundle_states(
                    [legacy_dir / "ROUTER_STATE.json", paths[1]],
                    [old_pin, pins[1]],
                    materials,
                    self.root / "mixed-bundle",
                )
            with self.assertRaisesRegex(ValueError, "binding changed"):
                bundles.fit_bundle(
                    [training_task(8504, "train")],
                    models,
                    graphs,
                    budget,
                    materials,
                    self.root / "mixed-append",
                    router_plan=legacy_plan,
                    router_update="append",
                    previous_state_path=self.root / "bundle-merge/ROUTER_STATE.json",
                    expected_state_digest=resume["state_digest"],
                )
            self.assertEqual(
                (len(provider.calls), len(provider.loads)), (before_calls, before_loads)
            )


if __name__ == "__main__":
    unittest.main()
