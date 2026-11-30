"""Installed-file drift controls for the explicit runtime-bound append profile.

Temporary distribution metadata and the original scripted Cell provider exercise
binding and dispatch only. These are not model forwards or learning evidence.
"""

from contextlib import closing
from copy import deepcopy
from dataclasses import replace
import importlib.metadata
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from .. import coding_sft, data, runtime_artifacts
from . import circuit_bundle as circuit, circuit_router
from .test_circuit_bundle import training_task
from .test_circuit_bundle_online import fixture_materials, scripted_provider


class RuntimeBoundBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.materials = self.root / "materials"
        self.models, self.graphs, self.budget = fixture_materials(self.materials)
        self.provider = self.enterContext(
            scripted_provider(self.models, self.materials)
        )
        self.runtime = self.root / "runtime"
        package = self.runtime / "runtime_fixture"
        metadata = self.runtime / "runtime_fixture-1.0.dist-info"
        package.mkdir(parents=True)
        metadata.mkdir()
        self.source = package / "__init__.py"
        self.source.write_bytes(b"value = 1\n")
        (metadata / "METADATA").write_text("Name: runtime-fixture\nVersion: 1.0\n")
        (metadata / "RECORD").write_text(
            "runtime_fixture/__init__.py,,\n"
            "runtime_fixture-1.0.dist-info/METADATA,,\n"
            "runtime_fixture-1.0.dist-info/RECORD,,\n"
        )
        self.manifest = runtime_artifacts.snapshot(
            self.runtime, sorted([package.name, metadata.name])
        )
        self.enterContext(patch.object(sys, "path", [str(self.runtime), *sys.path]))
        self.enterContext(
            patch.object(circuit, "RUNTIME_PACKAGES", ("runtime-fixture",))
        )
        self.options = {
            "runtime_artifacts_manifest": self.manifest,
            "runtime_artifacts_root": self.runtime,
            "expected_runtime_artifacts": data.digest(self.manifest),
        }
        self.binding = circuit.bind_runtime(
            self.manifest, self.runtime, data.digest(self.manifest)
        )
        self.plan = circuit_router.RouterPlan(
            circuit.execution_binding(self.binding), 8, 0.375, 0.125, 0.25
        )
        self.records = [training_task(2101, "train"), training_task(2102, "keep")]

    def fit(self, records, name, **options):
        return circuit.fit_bundle(
            records,
            self.models,
            self.graphs,
            self.budget,
            self.materials,
            self.root / name,
            router_update="append_runtime_bound",
            router_plan=self.plan,
            **{**self.options, **options},
        )

    def first(self):
        bundle = self.fit(self.records[:1], "first")
        resume = json.loads((self.root / "first/RESUME.json").read_bytes())
        return bundle, {
            "previous_state_path": self.root / "first" / resume["state_path"],
            "expected_state_digest": resume["state_digest"],
        }

    def test_bound_append_resume_and_blind_predictor(self):
        first, retained = self.first()
        prior = retained["previous_state_path"].read_bytes()
        second = self.fit(self.records[1:], "second", **retained)
        self.assertEqual(second["runtime_binding"], self.binding)
        self.assertEqual(second["parent"], data.digest(first))
        self.assertEqual(retained["previous_state_path"].read_bytes(), prior)
        self.assertEqual(len(self.provider.calls), 8)
        with closing(
            circuit.load_predictor(
                second, self.materials, runtime_artifacts_root=self.runtime
            )
        ) as predictor:
            prediction = predictor.predict(self.records[0])
        circuit.check_prediction(
            second, prediction, self.records[0], self.provider.tokenizer
        )
        self.assertFalse(second["runtime_binding"]["runtime_closure_complete"])

    def test_missing_or_wrong_manifest_pin_fails_before_dispatch(self):
        cases = [{key: None} for key in self.options]
        cases.append({"expected_runtime_artifacts": "f" * 64})
        for index, overrides in enumerate(cases):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.fit(self.records[:1], f"missing-{index}", **overrides)
            self.assertEqual(self.provider.loads, [])
            self.assertFalse((self.root / f"missing-{index}").exists())

    def test_same_version_dependency_drift_is_rejected_on_resume(self):
        _, retained = self.first()
        version = importlib.metadata.version("runtime-fixture")
        self.source.write_bytes(b"value = 2\n")
        self.assertEqual(importlib.metadata.version("runtime-fixture"), version)
        loads = list(self.provider.loads)
        with self.assertRaisesRegex(ValueError, "bytes or inventory differ"):
            self.fit(self.records[1:], "drift", **retained)
        self.assertEqual(self.provider.loads, loads)
        self.assertFalse((self.root / "drift").exists())

    def test_repin_cannot_silently_change_the_resumed_runtime(self):
        _, retained = self.first()
        self.source.write_bytes(b"value = 2\n")
        changed = runtime_artifacts.snapshot(self.runtime, self.manifest["roots"])
        loads = list(self.provider.loads)
        with self.assertRaisesRegex(
            ValueError, "retained declared runtime binding differs"
        ):
            circuit.fit_bundle(
                self.records[1:],
                self.models,
                self.graphs,
                self.budget,
                self.materials,
                self.root / "repin",
                router_update="append_runtime_bound",
                runtime_artifacts_manifest=changed,
                runtime_artifacts_root=self.runtime,
                expected_runtime_artifacts=data.digest(changed),
                **retained,
            )
        self.assertEqual(self.provider.loads, loads)
        self.assertFalse((self.root / "repin").exists())

    def test_bound_bundle_cannot_omit_root_or_drop_binding(self):
        bundle, _ = self.first()
        loads = list(self.provider.loads)
        with self.assertRaisesRegex(ValueError, "required together"):
            circuit.load_predictor(bundle, self.materials)
        altered = deepcopy(bundle)
        del altered["runtime_binding"]
        with self.assertRaisesRegex(
            ValueError, "execution or registry binding differs"
        ):
            circuit.load_predictor(altered, self.materials)
        self.assertEqual(self.provider.loads, loads)

    def test_partial_installed_inventory_is_rejected_before_dispatch(self):
        subset = runtime_artifacts.snapshot(self.runtime, ["runtime_fixture"])
        with self.assertRaisesRegex(ValueError, "absent from runtime inventory"):
            self.fit(
                self.records[:1],
                "subset",
                runtime_artifacts_manifest=subset,
                expected_runtime_artifacts=data.digest(subset),
            )
        self.assertEqual(self.provider.loads, [])
        self.assertFalse((self.root / "subset").exists())

    def test_changed_interpreter_identity_is_rejected_before_model_load(self):
        bundle, _ = self.first()
        loads = list(self.provider.loads)
        with patch.object(sys, "version", sys.version + " altered"):
            with self.assertRaisesRegex(
                ValueError, "runtime or interpreter binding differs"
            ):
                circuit.load_predictor(
                    bundle, self.materials, runtime_artifacts_root=self.runtime
                )
        self.assertEqual(self.provider.loads, loads)

    def test_legacy_append_cannot_resume_bound_state_or_accept_binding_options(self):
        _, retained = self.first()
        loads = list(self.provider.loads)
        with self.assertRaisesRegex(ValueError, "no profile upgrade or downgrade"):
            circuit.fit_bundle(
                self.records[1:],
                self.models,
                self.graphs,
                self.budget,
                self.materials,
                self.root / "downgrade",
                router_update="append",
                **retained,
            )
        for profile in ("append", "batch"):
            with (
                self.subTest(profile=profile),
                self.assertRaisesRegex(ValueError, "explicit append_runtime_bound"),
            ):
                circuit.fit_bundle(
                    self.records[1:],
                    self.models,
                    self.graphs,
                    self.budget,
                    self.materials,
                    self.root / profile,
                    router_update=profile,
                    **self.options,
                )
        self.assertEqual(self.provider.loads, loads)

    def test_byte_change_during_search_retains_attempt_without_publishing_bundle(self):
        original_verify = data.verify_answer

        def mutate(record, answer):
            outcome = original_verify(record, answer)
            self.source.write_bytes(b"value = 2\n")
            return outcome

        with patch.object(data, "verify_answer", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "bytes or inventory differ"):
                self.fit(self.records[:1], "changed-during-search")
        output = self.root / "changed-during-search"
        self.assertTrue((output / "ONLINE_SEARCH.json").exists())
        self.assertFalse((output / "BUNDLE.json").exists())
        self.assertFalse((output / "ROUTER_STATE.json").exists())

    def test_byte_change_during_predictor_load_closes_loaded_cells(self):
        bundle, _ = self.first()
        original_load = coding_sft.load_predictor
        closed = []

        def mutate(model, materials):
            predictor = original_load(model, materials)
            self.source.write_bytes(b"value = 2\n")
            predictor.close = lambda: closed.append(data.digest(model))
            return predictor

        with patch.object(coding_sft, "load_predictor", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "bytes or inventory differ"):
                circuit.load_predictor(
                    bundle, self.materials, runtime_artifacts_root=self.runtime
                )
        self.assertCountEqual(
            closed, [data.digest(model) for model in self.models.values()]
        )

    def test_legacy_research_append_keeps_its_unbound_semantics(self):
        legacy_plan = replace(
            self.plan, execution_binding_digest=circuit.execution_binding()
        )
        first = circuit.fit_bundle(
            self.records[:1],
            self.models,
            self.graphs,
            self.budget,
            self.materials,
            self.root / "legacy-first",
            router_update="append",
            router_plan=legacy_plan,
        )
        resume = json.loads((self.root / "legacy-first/RESUME.json").read_bytes())
        self.source.write_bytes(b"value = 2\n")
        second = circuit.fit_bundle(
            self.records[1:],
            self.models,
            self.graphs,
            self.budget,
            self.materials,
            self.root / "legacy-second",
            router_update="append",
            router_plan=legacy_plan,
            previous_state_path=self.root / "legacy-first" / resume["state_path"],
            expected_state_digest=resume["state_digest"],
        )
        self.assertNotIn("runtime_binding", second)
        self.assertEqual(first["router"]["plan"], second["router"]["plan"])


if __name__ == "__main__":
    unittest.main()
