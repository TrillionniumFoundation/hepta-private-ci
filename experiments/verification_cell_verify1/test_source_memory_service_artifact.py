"""Estimator identity boundaries without candidate execution or learning."""

from copy import deepcopy
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from .model_protocol import canonical, digest
from .source_memory_cold import load_checkpoint
from .source_memory_service_artifact import describe_estimator, runtime_identity, source_manifest


CHECKPOINT_SHA = "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99"


class EstimatorIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[2]
        cls.saved, cls.memories = load_checkpoint(root/"qualification/cell-continuation-20261207/source-memory-confirmation-v1/frozen/CHECKPOINT.json", CHECKPOINT_SHA)
        cls.sources, cls.runtime = source_manifest(), runtime_identity()

    def describe(self, mode="identity", saved=None, sources=None, runtime=None):
        saved = self.saved if saved is None else saved
        sha = hashlib.sha256((canonical(saved)+"\n").encode()).hexdigest()
        return describe_estimator(mode, sha, saved, saved["memories"][mode],
                                  self.sources if sources is None else sources,
                                  self.runtime if runtime is None else runtime)

    def test_both_modes_bind_complete_snapshots_and_mapping(self):
        rows = [self.describe(mode) for mode in ("identity", "alpha")]
        self.assertNotEqual(rows[0]["descriptor_sha256"], rows[1]["descriptor_sha256"])
        for mode, row in zip(("identity", "alpha"), rows):
            desc = row["descriptor"]
            self.assertEqual(desc["memory_snapshot_canonical_sha256"], digest(self.saved["memories"][mode]))
            self.assertEqual(desc["calibration_mapping_canonical_sha256"], digest(self.saved["calibration"]))
            self.assertNotEqual(desc["calibration_mapping_canonical_sha256"], self.saved["calibration"]["sha256"])
            self.assertEqual(row["binding"]["risk_estimator_sha256"], digest(desc))
            self.assertEqual(row["assessment"]["status"], "UNBOUND")
            self.assertIsNone(row["assessment"]["qualified_risk"])

    def test_checkpoint_or_memory_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            describe_estimator("identity", "0"*64, self.saved, self.saved["memories"]["identity"], self.sources, self.runtime)
        with self.assertRaises(ValueError):
            describe_estimator("identity", CHECKPOINT_SHA, self.saved, self.saved["memories"]["alpha"], self.sources, self.runtime)
        changed = deepcopy(self.saved)
        changed["calibration"]["source_groups"] = ["dev/changed"]
        with self.assertRaises(ValueError):
            describe_estimator("identity", CHECKPOINT_SHA, changed, changed["memories"]["identity"], self.sources, self.runtime)

    def test_every_calibration_metadata_component_changes_full_identity(self):
        before = self.describe()["descriptor"]
        for field, value in (("data_sha256", "7"*64), ("sha256", "8"*64), ("source_groups", ["dev/other"])):
            saved = deepcopy(self.saved)
            saved["calibration"][field] = value
            after = self.describe(saved=saved)["descriptor"]
            self.assertNotEqual(before["calibration_mapping_canonical_sha256"], after["calibration_mapping_canonical_sha256"])

    def test_nested_sources_change_identity_without_basename_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("one", "two"):
                (root/name).mkdir()
                (root/name/"same.py").write_text("value = 1\n")
            first = source_manifest(root)
            (root/"two/same.py").write_text("value = 2\n")
            second = source_manifest(root)
            self.assertEqual(set(first), {"one/same.py", "two/same.py"})
            self.assertEqual(first["one/same.py"], second["one/same.py"])
            self.assertNotEqual(self.describe(sources=first)["descriptor_sha256"], self.describe(sources=second)["descriptor_sha256"])

    def test_copy_to_another_location_preserves_source_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"original/domain").mkdir(parents=True)
            (root/"original/domain/contract.py").write_text("value = 7\n")
            shutil.copytree(root/"original", root/"copied")
            self.assertEqual(source_manifest(root/"original"), source_manifest(root/"copied"))
            self.assertNotIn(str(root), canonical(self.describe()))

    def test_symlink_files_roots_and_subtrees_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"source").mkdir()
            (root/"outside.py").write_text("sensitive = 1\n")
            (root/"source/link.py").symlink_to(root/"outside.py")
            with self.assertRaises(ValueError):
                source_manifest(root/"source")
            (root/"source/link.py").unlink()
            os.link(root/"outside.py", root/"source/hardlink.py")
            with self.assertRaises(ValueError):
                source_manifest(root/"source")
            (root/"source/hardlink.py").unlink()
            (root/"source/linkdir").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                source_manifest(root/"source")
            with self.assertRaises(ValueError):
                source_manifest(root/"source/linkdir")

    def test_nonrelative_source_names_and_process_metadata_are_rejected(self):
        for path in ("../escape.py", "/absolute.py", "a//b.py", "a/./b.py", "a\\b.py", "a:b.py"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.describe(sources={path: "1"*64})
        for key in ("pid", "request_id", "path", "time"):
            runtime = dict(self.runtime, **{key: 123})
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.describe(runtime=runtime)

    def test_runtime_change_is_bound_but_final_artifact_cannot_enter_descriptor(self):
        before = self.describe()
        runtime = deepcopy(self.runtime)
        runtime["python"]["compiler"] += "; alternate build"
        after = self.describe(runtime=runtime)
        self.assertNotEqual(before["descriptor_sha256"], after["descriptor_sha256"])
        for key in ("artifact", "binding", "assessment", "PLAN", "pid", "request_id"):
            self.assertNotIn(key, before["descriptor"])
        final = {**before, "artifact_sha256": "9"*64, "pid": 7}
        self.assertEqual(final["descriptor_sha256"], digest(final["descriptor"]))
        self.assertIn("source_memory_domain/contracts.py", self.sources)
        self.assertIn("source_memory_service_artifact.py", self.sources)

    def test_binary_components_unicode_and_thread_values_are_identity_inputs(self):
        before = self.describe()["descriptor_sha256"]
        for name in ("python_executable", "math", "numpy_multiarray_umath"):
            runtime = deepcopy(self.runtime)
            runtime["binary_components"][name] = dict(kind="file", sha256="1"*64)
            self.assertNotEqual(before, self.describe(runtime=runtime)["descriptor_sha256"])
        runtime = deepcopy(self.runtime)
        runtime["unicode_database_version"] = "99.0.0"
        self.assertNotEqual(before, self.describe(runtime=runtime)["descriptor_sha256"])
        runtime = deepcopy(self.runtime)
        runtime["thread_environment"]["OMP_NUM_THREADS"] = "2,3"
        self.assertNotEqual(before, self.describe(runtime=runtime)["descriptor_sha256"])

    def test_actual_runtime_thread_capture_rejects_paths_and_extra_metadata(self):
        values = dict(OMP_NUM_THREADS="2,3", OPENBLAS_NUM_THREADS="4", MKL_NUM_THREADS="1")
        with patch.dict(os.environ, values):
            self.assertEqual(runtime_identity()["thread_environment"], values)
        for value in ("/tmp/secret", "0", "2,3", "65537", " 2"):
            with patch.dict(os.environ, {"MKL_NUM_THREADS": value}), self.assertRaises(ValueError):
                runtime_identity()
        runtime = deepcopy(self.runtime)
        runtime["binary_components"]["math"]["path"] = "/tmp/module.so"
        with self.assertRaises(ValueError):
            self.describe(runtime=runtime)


if __name__ == "__main__":
    unittest.main()
