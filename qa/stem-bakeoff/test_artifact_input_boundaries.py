"""New merge regressions for the declared artifact input boundary gate."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

import torch

from cell_head_training import (
    HeadTrainingError,
    MAX_ARTIFACT_BYTES,
    MAX_MANIFEST_BYTES as HEAD_MANIFEST_BYTES,
    load_head_artifact,
)
from cell_router_artifact import (
    MAX_MANIFEST_BYTES as ROUTER_MANIFEST_BYTES,
    MAX_WEIGHTS_BYTES,
    load_router_artifact,
)
from cell_router_training import RouterTrainingError
from feature_bundle import FeatureIdentityV1
from feature_shard import MAX_FEATURE_FILE, FeatureShardError, read_shard, write_shard


class ArtifactInputBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="artifact-boundary-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.identity = FeatureIdentityV1(
            encoder_sha256="a" * 64,
            checkpoint_revision="b" * 40,
            preprocess_sha256="c" * 64,
        )
        digest = hashlib.sha256(b"{}").hexdigest()
        self.profiles = (
            (
                "shard",
                read_shard,
                FeatureShardError,
                {"features.npy": MAX_FEATURE_FILE, "manifest.json": 8192},
                "linked, irregular or oversized file",
            ),
            (
                "head",
                lambda path: load_head_artifact(
                    path,
                    expected_manifest_sha256=digest,
                    expected_identity=self.identity,
                ),
                HeadTrainingError,
                {
                    "manifest.json": HEAD_MANIFEST_BYTES,
                    "weights.npz": MAX_ARTIFACT_BYTES,
                },
                "linked, irregular or oversized Head artifact",
            ),
            (
                "router",
                lambda path: load_router_artifact(
                    path,
                    expected_manifest_sha256=digest,
                    expected_identity=self.identity,
                    cells=[],
                ),
                RouterTrainingError,
                {
                    "manifest.json": ROUTER_MANIFEST_BYTES,
                    "weights.npz": MAX_WEIGHTS_BYTES,
                },
                "exceeds file/byte boundary",
            ),
        )

    def artifact(self, name, members):
        target = self.root / name
        target.mkdir()
        for member in members:
            (target / member).write_bytes(b"{}")
        return target

    def test_directory_symlinks_are_rejected_by_all_three_public_readers(self):
        for name, read, error, members, _ in self.profiles:
            with self.subTest(profile=name):
                original = self.artifact(name, members)
                alias = self.root / (name + "-alias")
                alias.symlink_to(original, target_is_directory=True)
                with self.assertRaises(error):
                    read(alias)
                self.assertTrue(original.is_dir())

    def test_each_member_hardlink_is_rejected_before_decoding(self):
        for name, read, error, members, pattern in self.profiles:
            for member in members:
                with self.subTest(profile=name, member=member):
                    target = self.artifact(name + "-" + member, members)
                    extra_link = self.root / (name + "-" + member + "-link")
                    os.link(target / member, extra_link)
                    self.assertEqual((target / member).stat().st_nlink, 2)
                    with self.assertRaisesRegex(error, pattern):
                        read(target)
                    self.assertEqual(extra_link.read_bytes(), b"{}")

    def test_each_member_symlink_or_directory_is_rejected(self):
        for name, read, error, members, pattern in self.profiles:
            for member in members:
                for kind in ("symlink", "directory"):
                    with self.subTest(profile=name, member=member, kind=kind):
                        target = self.artifact(
                            name + "-" + member + "-" + kind, members
                        )
                        selected = target / member
                        selected.unlink()
                        if kind == "directory":
                            selected.mkdir()
                        else:
                            outside = self.root / (name + "-" + member + "-outside")
                            outside.write_bytes(b"{}")
                            selected.symlink_to(outside)
                        with self.assertRaisesRegex(error, pattern):
                            read(target)

    def test_each_file_budget_rejects_a_sparse_one_byte_overflow(self):
        for name, read, error, members, pattern in self.profiles:
            for member, budget in members.items():
                with self.subTest(profile=name, member=member, budget=budget):
                    target = self.artifact(name + "-" + member + "-oversized", members)
                    with (target / member).open("wb") as stream:
                        stream.truncate(budget + 1)
                    self.assertEqual((target / member).stat().st_size, budget + 1)
                    with self.assertRaisesRegex(error, pattern):
                        read(target)

    def test_retained_head_and_router_manifest_digest_cannot_be_substituted(self):
        for name, read, error, members, _ in self.profiles[1:]:
            with self.subTest(profile=name):
                target = self.artifact(name + "-digest", members)
                (target / "manifest.json").write_bytes(b'{"changed":true}')
                with self.assertRaisesRegex(error, "manifest.*(digest|retained)"):
                    read(target)

    def make_valid_shard(self, name):
        target = self.root / name
        write_shard(
            target,
            torch.ones((1, 4), dtype=torch.float32),
            candidate="embeddinggemma2_740m",
            revision="a" * 40,
            checkpoint_inventory_sha256="b" * 64,
            ordered_source_manifest_sha256="c" * 64,
        )
        return target

    def test_feature_shard_inventory_rejects_an_unregistered_extra_member(self):
        target = self.make_valid_shard("extra-member")
        (target / "unexpected.json").write_text("{}")
        with self.assertRaisesRegex(FeatureShardError, "only canonical"):
            read_shard(target)

    def test_authority_flags_require_literal_false_including_optimized_python(self):
        for key in (
            "source_independently_attested",
            "checkpoint_pretraining_qualified",
            "production_activation_allowed",
        ):
            with self.subTest(field=key):
                target = self.make_valid_shard(key)
                manifest_path = target / "manifest.json"
                manifest = json.loads(manifest_path.read_text())
                manifest[key] = 0
                manifest_path.write_text(json.dumps(manifest))
                with self.assertRaisesRegex(FeatureShardError, "authority-smuggled"):
                    read_shard(target)


if __name__ == "__main__":
    unittest.main()
