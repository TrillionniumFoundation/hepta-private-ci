#!/usr/bin/env python3
"""Exercise the restored status owner's source and non-qualification boundaries."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

REPOSITORY = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "inference_worker_status",
    Path(__file__).with_name("hepta-inference-worker-status.py"),
)
STATUS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STATUS)


class WorkerStatusTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        paths = set(STATUS.SOURCE_PATHS)
        paths.add("docs/modules/inference.worker/CURRENT_STATUS.json")
        for relative in sorted(paths):
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPOSITORY / relative, destination)
        self.environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-q")
        self.git("add", "--all")
        self.git(
            "-c",
            "user.name=Status fixture",
            "-c",
            "user.email=status@example.invalid",
            "commit",
            "-qm",
            "source",
        )
        self.addCleanup(patch.stopall)
        patch.object(STATUS, "ROOT", self.root).start()
        patch.object(
            STATUS,
            "STATUS_PATH",
            self.root / "docs/modules/inference.worker/CURRENT_STATUS.json",
        ).start()

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args],
            cwd=self.root,
            env=self.environment,
            text=True,
        ).strip()

    def template(self, change):
        path = STATUS.STATUS_PATH
        value = json.loads(path.read_text(encoding="utf-8"))
        change(value)
        path.write_text(json.dumps(value) + "\n", encoding="utf-8")

    def arguments(self):
        return argparse.Namespace(
            output=str(self.root.parent / (self.root.name + "-status.json")),
            exact_head_run="https://example.invalid/actions/runs/1",
            merge_candidate_run=None,
            linux_result="failure",
            macos_result="not-run",
            lib_test_result="linux=failure;macos=not-run",
            binary_test_result="not-run",
            clippy_result="not-run",
            real_hardware_result="not-run",
            composition_result="production-not-qualified",
            independent_acceptance_result="not-run",
        )

    def test_current_profile_truth_and_signed_recovery_source_verify(self):
        STATUS.verify()
        self.assertEqual(set(STATUS.exact_blob_map()), set(STATUS.SOURCE_PATHS))

    def test_generated_summary_keeps_failure_and_does_not_promote(self):
        args = self.arguments()
        self.addCleanup(Path(args.output).unlink, missing_ok=True)
        STATUS.generate(args)
        result = json.loads(Path(args.output).read_text(encoding="utf-8"))
        self.assertEqual(result["source_head"], self.git("rev-parse", "HEAD"))
        self.assertEqual(result["source_tree"], self.git("rev-parse", "HEAD^{tree}"))
        self.assertEqual(result["linux_result"], "failure")
        self.assertEqual(result["real_hardware_result"], "not-run")
        self.assertFalse(result["claim_boundary"]["production_activation"])
        self.assertFalse(result["claim_boundary"]["independent_acceptance"])

    def test_raw_source_drift_is_rejected_even_if_index_assumes_unchanged(self):
        relative = "codex-rs/hepta-infer-worker-host/src/profiles.rs"
        self.git("update-index", "--assume-unchanged", relative)
        with (self.root / relative).open("a", encoding="utf-8") as stream:
            stream.write("\n// changed source bytes\n")
        with self.assertRaisesRegex(ValueError, "source bytes differ"):
            STATUS.generate(self.arguments())

    def test_tracked_template_cannot_impersonate_an_execution_receipt(self):
        self.template(lambda value: value.update(source_head="1" * 40))
        with self.assertRaisesRegex(ValueError, "impersonate"):
            STATUS.verify()

    def test_local_profile_cannot_claim_default_product_evidence(self):
        self.template(
            lambda value: value["profiles"]["LocalModelWorker"].update(
                product_execution_evidence_allowed=True,
            )
        )
        with self.assertRaisesRegex(ValueError, "evidence ceiling"):
            STATUS.verify()

    def test_source_presence_does_not_promote_external_acceptance(self):
        self.template(
            lambda value: value["claim_boundary"].update(independent_acceptance=True)
        )
        with self.assertRaisesRegex(ValueError, "cannot assert independent_acceptance"):
            STATUS.verify()

    def test_reference_driver_must_keep_its_explicit_feature_boundary(self):
        path = self.root / "codex-rs/hepta-infer-worker-host/src/lib.rs"
        source = path.read_text(encoding="utf-8")
        source = source.replace(
            '#[cfg(any(test, feature = "legacy-local-model-boundary"))]\nmod memory_cell_driver;',
            "pub mod memory_cell_driver;",
        )
        path.write_text(source, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "reference driver"):
            STATUS.verify()

    def test_declared_recovery_source_must_exist(self):
        (
            self.root
            / "codex-rs/hepta-infer-worker-host/src/recovery_evidence_storage.rs"
        ).unlink()
        with self.assertRaisesRegex(ValueError, "absent or not a regular file"):
            STATUS.generate(self.arguments())


if __name__ == "__main__":
    unittest.main()
