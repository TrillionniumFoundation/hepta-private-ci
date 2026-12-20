"""Seal pinning and pre-label completeness tests; no fitting or label generation."""

import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import joint_continual_sealed_v2 as sealed


def require(value, message):
    if not value:
        raise ValueError(message)


class SealedV2Tests(unittest.TestCase):
    def setUp(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
        )
        self.p = json.loads(path.read_text())
        self.core = SimpleNamespace(require=require)
        self.study = SimpleNamespace(
            clock=lambda: {},
            elapsed=lambda _: {},
            verify_fit=Mock(),
            confirm_retained=Mock(side_effect=AssertionError("labels called")),
        )
        self.keys = [
            (seed, rho) for seed in self.p["confirmation_seeds"] for rho in (0, 1, 2)
        ]
        self.metadata = dict(
            partition="confirmation",
            smoke=False,
            seeds=self.p["confirmation_seeds"],
            correlation_indices=[0, 1, 2],
            source_sha256={},
        )

    def test_real_external_path_change_is_rejected_before_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "GLOBAL_SEAL.json"
            expected = dict(protocol_sha256="protocol", source_sha256={}, fit_shards=[])
            path.write_text(json.dumps(expected))
            expected_sha = sealed.sha(path)

            def changed_during_gather(*args):
                path.write_text(json.dumps(dict(expected, unexpected="changed")))
                return None, self.core, self.study, self.p, expected, {}

            with (
                patch.object(
                    sealed, "gather_shards", side_effect=changed_during_gather
                ),
                patch.object(sealed, "confirm_copied") as label_path,
            ):
                with self.assertRaisesRegex(ValueError, "changed after validation"):
                    sealed.confirm_global(
                        root / "source", [], path, expected_sha, root / "output"
                    )
                label_path.assert_not_called()
            self.study.confirm_retained.assert_not_called()

    def test_missing_pinned_case_rejected_before_copy_or_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            keys = self.keys[:-1]
            value = dict(
                cases=[dict(seed=s, rho=r) for s, r in keys],
                fit_artifacts=[dict(seed=s, rho=r, sha256="fit") for s, r in keys],
            )
            raw = json.dumps(value).encode()
            with patch.object(sealed, "copy_fit") as copy:
                with self.assertRaisesRegex(ValueError, "complete pinned case set"):
                    sealed.confirm_copied(
                        root / "source",
                        root / "output",
                        self.core,
                        self.study,
                        self.p,
                        self.metadata,
                        raw,
                        hashlib.sha256(raw).hexdigest(),
                        {key: root / "input" / str(i) for i, key in enumerate(keys)},
                        [],
                    )
                copy.assert_not_called()
            self.study.confirm_retained.assert_not_called()
            self.assertFalse((root / "output").exists())

    def test_duplicate_restored_identity_rejected_before_any_label_call(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            value = dict(
                cases=[dict(seed=s, rho=r, models=[]) for s, r in self.keys],
                fit_artifacts=[dict(seed=s, rho=r, sha256="fit") for s, r in self.keys],
            )
            raw = json.dumps(value).encode()
            restored = [dict(seed=s, rho=r, models=[]) for s, r in self.keys]
            restored[-1] = restored[0]
            with (
                patch.object(sealed, "copy_fit"),
                patch.object(sealed, "restore_case", side_effect=restored),
                patch.object(sealed, "source_manifest", return_value={}),
            ):
                with self.assertRaisesRegex(ValueError, "restored case set differs"):
                    sealed.confirm_copied(
                        root / "source",
                        root / "output",
                        self.core,
                        self.study,
                        self.p,
                        self.metadata,
                        raw,
                        hashlib.sha256(raw).hexdigest(),
                        {
                            key: root / "input" / str(i)
                            for i, key in enumerate(self.keys)
                        },
                        [],
                    )
            self.assertEqual(self.study.verify_fit.call_count, 24)
            self.study.confirm_retained.assert_not_called()
            self.assertFalse((root / "output/RESTORE.json").exists())


if __name__ == "__main__":
    unittest.main()
