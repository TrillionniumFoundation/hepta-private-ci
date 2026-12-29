"""Regression for source identity at the historical/stabilized execution boundary."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ..foundation_20261227.artifacts import ArtifactError, verify_checkpoint
from . import consumer, program


class SourceProfiles(unittest.TestCase):
    def test_new_checkpoint_binds_actual_sources_and_compiler(self):
        root = Path(program.__file__).parent
        actual = {name: hashlib.sha256((root / "upstream" / name).read_bytes()).hexdigest()
                  for name in ("config.py", "model.py")}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "smoke"
            program.build("smoke", path)
            metadata = verify_checkpoint(path)["metadata"]
            self.assertEqual(metadata["source"]["normalized_sha256"], actual)
            consumer._verify_source_binding(metadata, actual)
            other = (program.LEGACY_UPSTREAM if metadata["source"] == program.UPSTREAM
                     else program.UPSTREAM)
            with self.assertRaisesRegex(ArtifactError, "checkpoint source"):
                consumer._verify_source_binding(metadata, other["normalized_sha256"])
            with patch.object(consumer, "check_upstream_source",
                              return_value=other["normalized_sha256"]):
                with self.assertRaisesRegex(ArtifactError, "checkpoint source"):
                    consumer.load_direct_stem(path)

    def test_historical_receipt_must_match_both_compiler_and_execution_profile(self):
        archive = (Path(__file__).resolve().parents[3] / "research" /
                   "hcsn_foundation_20261227" / "direct_stem" / "smoke_cpu_load.json")
        receipt = json.loads(archive.read_bytes())
        metadata = {"source": receipt["source"], "typed_contract": program.head_contract(),
                    "compiler_source_sha256": receipt["compiler_source_sha256"]}
        consumer._verify_source_binding(metadata, receipt["normalized_upstream_sha256"])
        current = program.UPSTREAM["normalized_sha256"]
        with self.assertRaisesRegex(ArtifactError, "checkpoint source"):
            consumer._verify_source_binding(metadata, current)
        with self.assertRaisesRegex(ArtifactError, "compiler source"):
            consumer._verify_source_binding(dict(metadata, source=program.UPSTREAM), current)
        with self.assertRaisesRegex(ArtifactError, "compiler source"):
            consumer._verify_source_binding(dict(metadata, compiler_source_sha256="0" * 64),
                                            receipt["normalized_upstream_sha256"])

    def test_unknown_source_bytes_rejected_before_checkpoint_creation(self):
        root = Path(program.__file__).parent / "upstream"
        for name in ("config.py", "model.py"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                clone = Path(tmp) / "upstream"
                clone.mkdir()
                for leaf in ("config.py", "model.py"):
                    (clone / leaf).write_bytes((root / leaf).read_bytes() +
                                               (b"\n" if leaf == name else b""))
                out = Path(tmp) / "output"
                with patch.object(program, "__file__", str(Path(tmp) / "program.py")):
                    with self.assertRaisesRegex(ValueError, "frozen upstream source"):
                        program.build("smoke", out)
                self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
