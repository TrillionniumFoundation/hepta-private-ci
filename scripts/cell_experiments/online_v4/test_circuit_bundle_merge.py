"""Pinned bundle exchange with scripted providers; no learning-quality evidence.

Retained original model files exercise the real manifest and cold-loader paths.
All generation answers below are explicit engineering fixtures, not neural runs.
"""

from contextlib import closing
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .. import coding_sft, data, runtime_artifacts
from . import circuit_bundle as circuit, circuit_bundle_online as online, circuit_router
from .circuit_bundle_merge import merge_bundle_states
from .test_circuit_bundle import training_task
from .test_circuit_bundle_online import fixture_materials, scripted_provider


class BundleMergeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.materials = self.root / "materials"
        self.models, self.graphs, self.budget = fixture_materials(self.materials)
        self.plan = circuit_router.RouterPlan(
            circuit.execution_binding(), 8, 0.375, 0.125, 0.25
        )
        self.records = [
            training_task(3101, "train"),
            training_task(3102, "keep"),
            training_task(3103, "later"),
        ]
        self.provider = self.enterContext(
            scripted_provider(self.models, self.materials)
        )

    def fit(self, records, name, **options):
        settings = {
            "models": self.models,
            "graphs": self.graphs,
            "budget": self.budget,
            "router_plan": self.plan,
            "router_update": "append",
        }
        settings.update(options)
        return circuit.fit_bundle(
            records, materials=self.materials, out=self.root / name, **settings
        )

    def retained(self, name):
        resume = json.loads((self.root / name / "RESUME.json").read_bytes())
        return self.root / name / resume["state_path"], resume["state_digest"]

    def shards(self):
        self.fit(self.records[:1], "first")
        self.fit(self.records[1:2], "second")
        return [self.retained("first"), self.retained("second")]

    def merge(self, sources, name, **options):
        with patch.object(
            circuit, "LocalCells", side_effect=AssertionError("merge constructed Cells")
        ):
            return merge_bundle_states(
                [path for path, _ in sources],
                [pin for _, pin in sources],
                self.materials,
                self.root / name,
                **options,
            )

    def write_state(self, state, name):
        path = self.root / (name + ".json")
        coding_sft.write_new(path, state)
        return path, data.digest(state)

    def seal_bundle(self, state):
        state["bundle"]["router_sha256"] = data.digest(state["bundle"]["router"])
        state["bundle_digest"] = data.digest(state["bundle"])

    def test_original_predictor_and_append_consume_merged_bundle_without_replay(self):
        sources = self.shards()
        prior_bytes = [path.read_bytes() for path, _ in sources]
        source_states = [json.loads(raw) for raw in prior_bytes]
        calls, loads = len(self.provider.calls), len(self.provider.loads)
        bundle = self.merge(sources, "merged")
        self.assertEqual(
            (len(self.provider.calls), len(self.provider.loads)), (calls, loads)
        )
        self.assertEqual([path.read_bytes() for path, _ in sources], prior_bytes)
        self.assertIsNone(bundle["parent"])
        self.assertEqual(
            bundle["merge_parent_bundle_digests"],
            sorted(s["bundle_digest"] for s in source_states),
        )
        self.assertEqual(
            bundle["merge_parent_bundle_state_digests"],
            sorted(pin for _, pin in sources),
        )
        state_path, state_pin = self.retained("merged")
        state = online._read_pinned_state(state_path, state_pin)
        self.assertIsNone(state["parent_state_digest"])
        tokens = {
            row["record_sha256"]: row
            for source in source_states
            for row in source["bundle"]["router_training_inputs"]
        }
        self.assertEqual(
            bundle["router_training_inputs"],
            [tokens[row["record_digest"]] for row in state["router_state"]["rows"]],
        )
        report = json.loads((self.root / "merged/BUNDLE_MERGE.json").read_bytes())
        self.assertEqual(report["marginal_search_cost"]["search_model_calls"], 0)
        self.assertEqual(report["cumulative_search_cost"]["search_model_calls"], 8)
        self.assertFalse(report["source_authority_reverified"])
        self.assertFalse(report["scientific_qualification"])
        loaded = json.loads((self.root / "merged/BUNDLE.json").read_bytes())
        with closing(circuit.load_predictor(loaded, self.materials)) as predictor:
            for record, graph in zip(self.records, ("connected", "disconnected")):
                prediction = predictor.predict(record)
                circuit.check_prediction(
                    loaded, prediction, record, self.provider.tokenizer
                )
                self.assertEqual(
                    prediction["circuit_trace"]["route"]["graph_id"], graph
                )
        calls = len(self.provider.calls)
        appended = self.fit(
            self.records[2:],
            "continued",
            previous_state_path=state_path,
            expected_state_digest=state_pin,
        )
        self.assertEqual(len(self.provider.calls) - calls, 4)
        self.assertEqual(appended["parent"], data.digest(bundle))
        self.assertTrue(
            all(
                row["request"]["input"] == "later"
                for row in self.provider.calls[calls:]
            )
        )
        centralized = self.fit(self.records, "centralized", router_update="batch")
        np.testing.assert_allclose(
            appended["router"]["weights"],
            centralized["router"]["weights"],
            rtol=1e-11,
            atol=1e-12,
        )

    def test_arrival_order_and_training_token_alignment_are_canonical(self):
        sources = self.shards()
        first = self.merge(sources, "ab")
        second = self.merge(list(reversed(sources)), "ba")
        self.assertEqual(first, second)
        self.assertEqual(self.retained("ab")[1], self.retained("ba")[1])
        self.assertEqual(
            [row["record_sha256"] for row in first["router_training_inputs"]],
            first["router"]["training_record_digests"],
        )

    def test_rehashed_three_way_identity_mismatches_fail_before_publication(self):
        sources = self.shards()
        original = json.loads(sources[1][0].read_bytes())
        for kind in (
            "bundle_digest",
            "weights",
            "task_ids",
            "record_ids",
            "inner_digest",
            "missing_incremental",
        ):
            changed = deepcopy(original)
            router = changed["bundle"]["router"]
            if kind == "bundle_digest":
                changed["bundle_digest"] = "f" * 64
            elif kind == "weights":
                router["weights"][0][0] += 0.25
                self.seal_bundle(changed)
            elif kind == "task_ids":
                router["training_task_ids"][0] = "different-task"
                self.seal_bundle(changed)
            elif kind == "record_ids":
                router["training_record_digests"][0] = "f" * 64
                changed["bundle"]["router_training_inputs"][0]["record_sha256"] = (
                    "f" * 64
                )
                self.seal_bundle(changed)
            elif kind == "inner_digest":
                changed["router_state_digest"] = "f" * 64
            else:
                del router["incremental_state_digest"]
                self.seal_bundle(changed)
            source = self.write_state(changed, kind)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.merge([sources[0], source], "refused-" + kind)
            self.assertFalse((self.root / ("refused-" + kind)).exists())

    def test_different_valid_epochs_and_models_cannot_be_pooled(self):
        sources = self.shards()
        cases = (
            {"router_plan": replace(self.plan, ridge=0.75)},
            {"graphs": list(reversed(self.graphs))},
            {"budget": replace(self.budget, max_relay_bytes=512)},
        )
        for index, options in enumerate(cases):
            name = "epoch-" + str(index)
            self.fit(self.records[1:2], name, **options)
            with (
                self.subTest(index=index),
                self.assertRaisesRegex(
                    ValueError, "source models, runtime, plan, graphs or budget differ"
                ),
            ):
                self.merge([sources[0], self.retained(name)], "refused-" + name)
            self.assertFalse((self.root / ("refused-" + name)).exists())
        models = deepcopy(self.models)
        models["source"]["parent"] = "f" * 64
        with scripted_provider(models, self.materials):
            self.fit(self.records[1:2], "different-model", models=models)
        with self.assertRaisesRegex(
            ValueError, "source models, runtime, plan, graphs or budget differ"
        ):
            self.merge([sources[0], self.retained("different-model")], "refused-model")
        self.assertFalse((self.root / "refused-model").exists())

    def test_pin_file_custody_and_existing_output_are_enforced(self):
        sources = self.shards()
        cases = (
            [(sources[0][0], "f" * 64), sources[1]],
            [sources[0], sources[0]],
            [(Path("relative-state.json"), sources[0][1]), sources[1]],
            sources[:1],
            sources * 17,
        )
        for index, invalid in enumerate(cases):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.merge(invalid, "invalid-" + str(index))
            self.assertFalse((self.root / ("invalid-" + str(index))).exists())
        link = self.root / "state-link.json"
        link.symlink_to(sources[0][0])
        with self.assertRaises(OSError):
            self.merge([(link, sources[0][1]), sources[1]], "symlink")
        self.merge(sources, "merged")
        before = (self.root / "merged/ROUTER_STATE.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.merge(sources, "merged")
        self.assertEqual((self.root / "merged/ROUTER_STATE.json").read_bytes(), before)

    def test_bundle_ancestors_and_incomplete_multi_parent_lineage_are_rejected(self):
        sources = self.shards()
        self.merge(sources, "merged")
        merged = self.retained("merged")
        with self.assertRaisesRegex(ValueError, "already includes"):
            self.merge([sources[0], merged], "ancestor")
        changed = json.loads(merged[0].read_bytes())
        del changed["bundle"]["merge_parent_bundle_state_digests"]
        self.seal_bundle(changed)
        with self.assertRaisesRegex(ValueError, "incomplete bundle merge lineage"):
            self.merge(
                [sources[0], self.write_state(changed, "incomplete")], "bad-lineage"
            )
        changed = json.loads(sources[1][0].read_bytes())
        first = json.loads(sources[0][0].read_bytes())
        changed["bundle"]["parent"] = first["bundle_digest"]
        self.seal_bundle(changed)
        with self.assertRaisesRegex(ValueError, "already includes"):
            self.merge(
                [sources[0], self.write_state(changed, "parent")], "declared-parent"
            )

    def test_declared_runtime_bytes_survive_merge_and_drift_blocks_reuse(self):
        root = self.root / "runtime"
        package, metadata = (
            root / "runtime_fixture",
            root / "runtime_fixture-1.0.dist-info",
        )
        package.mkdir(parents=True)
        metadata.mkdir()
        source = package / "__init__.py"
        source.write_bytes(b"value = 1\n")
        (metadata / "METADATA").write_text("Name: runtime-fixture\nVersion: 1.0\n")
        (metadata / "RECORD").write_text(
            "runtime_fixture/__init__.py,,\nruntime_fixture-1.0.dist-info/METADATA,,\nruntime_fixture-1.0.dist-info/RECORD,,\n"
        )
        manifest = runtime_artifacts.snapshot(
            root, sorted([package.name, metadata.name])
        )
        with (
            patch.object(sys, "path", [str(root), *sys.path]),
            patch.object(circuit, "RUNTIME_PACKAGES", ("runtime-fixture",)),
        ):
            binding = circuit.bind_runtime(manifest, root, data.digest(manifest))
            options = {
                "runtime_artifacts_manifest": manifest,
                "runtime_artifacts_root": root,
                "expected_runtime_artifacts": data.digest(manifest),
                "router_plan": replace(
                    self.plan,
                    execution_binding_digest=circuit.execution_binding(binding),
                ),
                "router_update": "append_runtime_bound",
            }
            self.fit(self.records[:1], "bound-a", **options)
            self.fit(self.records[1:2], "bound-b", **options)
            sources = [self.retained("bound-a"), self.retained("bound-b")]
            bundle = self.merge(sources, "bound-merge", runtime_artifacts_root=root)
            self.assertEqual(bundle["runtime_binding"], binding)
            with closing(
                circuit.load_predictor(
                    bundle, self.materials, runtime_artifacts_root=root
                )
            ) as predictor:
                prediction = predictor.predict(self.records[0])
            circuit.check_prediction(
                bundle, prediction, self.records[0], self.provider.tokenizer
            )
            state_path, state_pin = self.retained("bound-merge")
            appended = self.fit(
                self.records[2:],
                "bound-append",
                previous_state_path=state_path,
                expected_state_digest=state_pin,
                **options,
            )
            self.assertEqual(appended["parent"], data.digest(bundle))
            with self.assertRaises(ValueError):
                self.merge(sources, "missing-runtime")
            calls, loads = len(self.provider.calls), len(self.provider.loads)
            source.write_bytes(b"value = 2\n")
            with self.assertRaisesRegex(ValueError, "bytes or inventory differ"):
                self.merge(sources, "runtime-drift", runtime_artifacts_root=root)
            self.assertEqual(
                (len(self.provider.calls), len(self.provider.loads)), (calls, loads)
            )
            self.assertFalse((self.root / "runtime-drift").exists())


if __name__ == "__main__":
    unittest.main()
