"""Admission checks independent of optional generation-model assets."""

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

PATH = Path(__file__).with_name("generation_tokenizer_artifact.py")
SPEC = importlib.util.spec_from_file_location(
    "generation_tokenizer_manifest_target", PATH
)
OWNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OWNER)


def qualification_manifest():
    """Only an admission-input fixture; this does not count tokens or grant use."""
    pin = {"bytes": 2, "sha256": OWNER.digest(b"{}")}
    return {
        "schema": "hepta.generation-tokenizer-artifact.v1",
        "role": "provider-generation",
        "provider_id": "qualification-only",
        "model": "synthetic-causal-bpe",
        "repository": "qualification/synthetic-causal-bpe",
        "revision": "1" * 40,
        "architecture": "GPT2LMHeadModel",
        "counting_profile": copy.deepcopy(OWNER.PROFILE),
        "vocabulary_sha256": OWNER.digest(b"unavailable-vocabulary"),
        "normalization_sha256": OWNER.digest(b"unavailable-normalization"),
        "assets": {
            name: copy.deepcopy(pin)
            for name in ("config.json", "tokenizer.json", "tokenizer_config.json")
        },
    }


class ManifestAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hepta-generation-manifest-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "manifest.json"

    def admit(self, value, **changes):
        raw = OWNER.canonical(value)
        self.path.write_bytes(raw)
        selected = {
            "provider_id": "qualification-only",
            "model": "synthetic-causal-bpe",
            "revision": "1" * 40,
            "profile_sha256": OWNER.digest(OWNER.canonical(OWNER.PROFILE)),
        }
        selected.update(changes)
        return OWNER.admit_manifest(self.path, OWNER.digest(raw), **selected)

    def test_rust_producer_pin_matches_complete_repository_source(self):
        rust = (
            PATH.resolve().parents[1]
            / "codex-rs/hepta-context-compiler/src/generation_tokenizer.rs"
        ).read_text(encoding="utf-8")
        pins = re.findall(
            r'(?m)^const\s+PRODUCER_SHA256:\s*&str\s*=\s*"([0-9a-f]{64})";',
            rust,
        )
        self.assertEqual(len(pins), 1)
        self.assertEqual(pins[0], hashlib.sha256(PATH.read_bytes()).hexdigest())

    def test_exact_selection_and_whole_manifest_are_retained(self):
        value = qualification_manifest()
        self.assertEqual(self.admit(value), value)

    def test_provider_model_revision_and_counting_profile_are_not_aliases(self):
        for change in (
            {"provider_id": "other-provider"},
            {"model": "other-model"},
            {"revision": "2" * 40},
            {"profile_sha256": OWNER.digest(b"other-profile")},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.admit(qualification_manifest(), **change)

    def test_encoder_and_exact_minilm_assets_cannot_mint_generation_identity(self):
        for key, replacement in (
            ("role", "retrieval-encoder"),
            ("architecture", "BertModel"),
            ("repository", "sentence-transformers/renamed-model"),
        ):
            value = qualification_manifest()
            value[key] = replacement
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.admit(value)
        value = qualification_manifest()
        value["assets"]["tokenizer.json"]["sha256"] = OWNER.RETRIEVAL_SHA256
        with self.assertRaises(ValueError):
            self.admit(value)

    def test_profile_types_and_asset_inventory_are_exact(self):
        mutations = []
        value = qualification_manifest()
        value["counting_profile"]["add_special_tokens"] = 1
        mutations.append(value)
        value = qualification_manifest()
        value["assets"]["../tokenizer.json"] = value["assets"].pop("tokenizer.json")
        mutations.append(value)
        value = qualification_manifest()
        del value["assets"]["config.json"]
        mutations.append(value)
        value = qualification_manifest()
        value["assets"]["tokenizer.json"]["bytes"] = True
        mutations.append(value)
        for value in mutations:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.admit(value)

    def test_duplicate_json_and_nonfinite_json_are_rejected(self):
        for raw in (
            b'{"role":"provider-generation","role":"retrieval-encoder"}',
            b'{"x":NaN}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                OWNER.parse_json(raw)

    def test_physical_input_pins_reject_changes_and_aliases_but_allow_own_read(self):
        raw = b"complete immutable manifest"
        self.path.write_bytes(raw)
        os.utime(self.path, ns=(1, 1))
        self.assertEqual(OWNER.physical_bytes(self.path, 128, OWNER.digest(raw)), raw)
        self.assertEqual(OWNER.physical_bytes(self.path, 128, OWNER.digest(raw)), raw)
        self.path.write_bytes(b"different immutable manifest")
        with self.assertRaises(ValueError):
            OWNER.physical_bytes(self.path, 128, OWNER.digest(raw))
        link = self.path.with_name("alias")
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            OWNER.physical_bytes(link, 128, OWNER.digest(raw))
        link.unlink()
        os.link(self.path, link)
        with self.assertRaises(ValueError):
            OWNER.physical_bytes(self.path, 128, OWNER.digest(raw))

    def test_missing_manifest_and_missing_model_assets_fail_before_engine_load(self):
        with self.assertRaises(FileNotFoundError):
            OWNER.admit_manifest(
                self.path,
                OWNER.digest(b"missing"),
                "qualification-only",
                "synthetic-causal-bpe",
                "1" * 40,
                OWNER.digest(OWNER.canonical(OWNER.PROFILE)),
            )
        manifest = qualification_manifest()
        self.admit(manifest)
        with self.assertRaises(FileNotFoundError):
            OWNER.GenerationTokenizerArtifactOwnerV1(
                self.path.parent,
                self.path.parent,
                self.path,
                OWNER.digest(self.path.read_bytes()),
                "qualification-only",
                "synthetic-causal-bpe",
                "1" * 40,
                OWNER.digest(OWNER.canonical(OWNER.PROFILE)),
            )

    def test_complete_postflight_rejects_content_replacement_metadata_and_population_changes(
        self,
    ):
        raw = b"complete pinned runtime input"
        for mutation in (
            "content",
            "same-bytes-new-inode",
            "permissions",
            "hardlink",
            "missing",
        ):
            with self.subTest(mutation=mutation):
                path = self.path.with_name(mutation)
                path.write_bytes(raw)
                custody = OWNER.PhysicalInputs()
                self.assertEqual(custody.read(path, 128, OWNER.digest(raw)), raw)
                custody.verify()
                if mutation == "content":
                    path.write_bytes(b"changed pinned runtime input")
                elif mutation == "same-bytes-new-inode":
                    replacement = path.with_suffix(".replacement")
                    replacement.write_bytes(raw)
                    replacement.replace(path)
                elif mutation == "permissions":
                    path.chmod(0o400)
                elif mutation == "hardlink":
                    os.link(path, path.with_suffix(".alias"))
                else:
                    path.unlink()
                with self.assertRaises((OSError, ValueError)):
                    custody.verify()
        package = self.path.parent / "tokenizers"
        package.mkdir()
        (package / "__init__.py").write_bytes(b"# qualification inventory only\n")
        names = {"tokenizers/__init__.py"}
        before = OWNER.runtime_inventory(self.path.parent, names)
        self.assertEqual(before, OWNER.runtime_inventory(self.path.parent, names))
        for extra in ("unadmitted.py", "ignored.txt", "__pycache__"):
            path = package / extra
            path.write_bytes(b"unadmitted")
            with self.assertRaises(ValueError):
                OWNER.runtime_inventory(self.path.parent, names)
            path.unlink()


if __name__ == "__main__":
    unittest.main()
