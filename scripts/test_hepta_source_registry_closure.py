"""Source evidence stays explicit without acquiring a namespace or writer."""

import contextlib
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parent
SOURCE = SCRIPTS.parent
SPEC = importlib.util.spec_from_file_location(
    "source_registry_closure_controls", SCRIPTS / "hepta_source_registry_closure.py"
)
CLOSURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CLOSURE)


class SourceRegistryClosureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        paths = {
            "MODULES_PATH": "docs/modules/MODULES.json",
            "BINDINGS_PATH": "docs/modules/SOURCE_BINDINGS.json",
            "WORK_PACKAGES_PATH": "docs/delivery/WORK_PACKAGES.json",
            "READINESS_GAPS_PATH": "docs/readiness/GAPS.json",
            "QUALIFICATION_MANIFEST_PATH": "qualification/gap-closure/MANIFEST.json",
            "AUDIT_PATH": "qualification/gap-closure/PLAN_AUDIT.json",
        }
        for relative in paths.values():
            self.write(relative, (SOURCE / relative).read_bytes())
        modules = self.read("docs/modules/MODULES.json")["modules"]
        self.original_bindings = copy.deepcopy(
            self.read("docs/modules/SOURCE_BINDINGS.json")["bindings"]
        )
        for module in modules:
            for binding in module["rootBindings"]:
                source = SOURCE / binding["path"]
                target = self.root / binding["path"]
                if source.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                elif source.is_file():
                    self.write(binding["path"], b"source-presence fixture\n")
            if module["id"] in CLOSURE.SOURCE_ROOTS:
                relative = module["technicalDocument"]
                self.write(relative, (SOURCE / relative).read_bytes())
        # Independently take the actual registered evidence from the source
        # registry, not from the implementation's expected-evidence constant.
        for module in modules:
            if module["id"] not in {"neuron.runtime", "utility.ndu"}:
                continue
            declared = {binding["path"] for binding in module["rootBindings"]}
            for relative in module["sourceEvidenceRoots"]:
                if relative not in declared:
                    self.write(relative, b"regular evidence fixture; not executable\n")
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(CLOSURE, "ROOT", self.root))
        for name, relative in paths.items():
            stack.enter_context(patch.object(CLOSURE, name, self.root / relative))

    def write(self, relative, data):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, relative):
        return json.loads((self.root / relative).read_text())

    def save(self, relative, value):
        self.write(relative, (json.dumps(value, indent=2) + "\n").encode())

    def snapshot(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def test_current_evidence_normalizes_without_new_owner_or_authority(self):
        self.assertEqual(CLOSURE.verify(), [])
        original_registry = self.read("docs/modules/MODULES.json")
        self.assertTrue(CLOSURE.normalize())
        self.assertEqual(CLOSURE.verify(), [])
        self.assertEqual(self.read("docs/modules/MODULES.json"), original_registry)
        self.assertEqual(
            self.read("docs/modules/SOURCE_BINDINGS.json")["bindings"],
            self.original_bindings,
        )
        normalized = self.snapshot()
        self.assertFalse(CLOSURE.normalize())
        self.assertEqual(self.snapshot(), normalized)

    def test_missing_evidence_rejects_before_normalization_writes(self):
        for relative in (
            "hia/neuron_sparse.hepta",
            "codex-rs/utils/hia-native/src/fixed.rs",
        ):
            with self.subTest(relative=relative):
                path = self.root / relative
                original = path.read_bytes()
                path.unlink()
                try:
                    before = self.snapshot()
                    self.assertTrue(
                        any(relative in failure for failure in CLOSURE.verify())
                    )
                    with self.assertRaisesRegex(
                        CLOSURE.RegistryClosureError, "not a regular file"
                    ):
                        CLOSURE.normalize()
                    self.assertEqual(self.snapshot(), before)
                finally:
                    path.write_bytes(original)

    def test_directory_cannot_substitute_for_an_evidence_file(self):
        relative = "hia/ndu_pareto.hepta"
        path = self.root / relative
        path.unlink()
        path.mkdir()
        self.assertTrue(any(relative in failure for failure in CLOSURE.verify()))
        with self.assertRaisesRegex(CLOSURE.RegistryClosureError, "regular file"):
            CLOSURE.normalize()

    def test_existing_unregistered_and_duplicate_sources_remain_rejected(self):
        relative = "hia/unregistered_evidence.hepta"
        self.write(relative, b"existing but not registered\n")
        original_modules = self.read("docs/modules/MODULES.json")
        original_bindings = self.read("docs/modules/SOURCE_BINDINGS.json")
        for extra in (relative, "hia/neuron_sparse.hepta"):
            with self.subTest(extra=extra):
                modules = copy.deepcopy(original_modules)
                bindings = copy.deepcopy(original_bindings)
                next(
                    row for row in modules["modules"] if row["id"] == "neuron.runtime"
                )["sourceEvidenceRoots"].append(extra)
                next(
                    row
                    for row in bindings["bindings"]
                    if row["module"] == "neuron.runtime"
                )["sourceEvidenceRoots"].append(extra)
                self.save("docs/modules/MODULES.json", modules)
                self.save("docs/modules/SOURCE_BINDINGS.json", bindings)
                failures = CLOSURE.verify()
                self.assertIn(
                    "module source evidence roots are incorrect: neuron.runtime",
                    failures,
                )
                self.assertIn(
                    "binding evidence roots are incorrect: neuron.runtime", failures
                )

    def test_source_evidence_cannot_be_promoted_to_an_exclusive_owner_root(self):
        modules = self.read("docs/modules/MODULES.json")
        row = next(row for row in modules["modules"] if row["id"] == "utility.ndu")
        row["rootBindings"].append(
            {"path": "hia/types_fixed.hepta", "mode": "exclusive"}
        )
        self.save("docs/modules/MODULES.json", modules)
        self.assertIn(
            "declared source roots are incorrect: utility.ndu", CLOSURE.verify()
        )
        before = self.read("docs/modules/MODULES.json")
        with self.assertRaisesRegex(CLOSURE.RegistryClosureError, "declared roots"):
            CLOSURE.normalize()
        self.assertEqual(self.read("docs/modules/MODULES.json"), before)


if __name__ == "__main__":
    unittest.main()
