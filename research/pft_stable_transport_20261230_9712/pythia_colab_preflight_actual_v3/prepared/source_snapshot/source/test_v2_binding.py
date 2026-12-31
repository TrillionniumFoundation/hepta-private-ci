"""V2 binding controls with synthetic metadata and fake official aliases only."""
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import greedy_io
import greedy_core
import prepare_public_inputs as prep
import run_greedy_replay as runner


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True) + "\n")


def synthetic_args(root):
    cache, out = root/"cache", root/"out"
    cache.mkdir(); out.mkdir()
    write(cache/"config.json", {"model_type": "gpt_neox", "hidden_size": 128,
          "vocab_size": 50304, "tie_word_embeddings": False, "eos_token_id": 0})
    write(cache/"tokenizer.json", {})
    write(cache/"tokenizer_config.json", {"add_prefix_space": False, "add_bos_token": False,
          "add_eos_token": False, "eos_token": "EOS", "unk_token": "EOS", "bos_token": "EOS"})
    raw = root/"raw.json"
    write(raw, {"targets": [{"id": "t"+str(i), "prompt": "p"+str(i)+":",
                            "target_text": " x" if i % 2 == 0 else " y"} for i in range(4)],
                "protected_prefixes": ["guard_"+str(i).zfill(2) for i in range(32)]})
    assets = root/"assets.json"
    write(assets, {"model_repository": prep.MODEL, "model_revision": prep.REVISION,
                  "files": [greedy_io.file_record(cache/n) for n in prep.REQUIRED_ASSETS]})
    source = root/"sources.json"
    write(source, {"files": [greedy_io.file_record(p) for p in sorted(Path(prep.__file__).parent.glob("*.py"))]})
    return types.SimpleNamespace(raw=raw, cache=cache, out=out, assets_manifest=assets,
          assets_sha256=greedy_io.sha(assets), source_manifest=source, source_sha256=greedy_io.sha(source))


def fake_official_aliases(on_first_encode=None, fast=True):
    seen = {"encode": 0, "model_instances": 0}
    class GPTNeoXTokenizer:
        is_fast = fast
        eos_token_id = 0
        def __init__(self, **kwargs):
            self.kwargs = kwargs
        def encode(self, text, add_special_tokens=False):
            seen["encode"] += 1
            if seen["encode"] == 1 and on_first_encode is not None:
                on_first_encode()
            return [ord(c)+1 for c in text]
        def decode(self, ids, **kwargs):
            return "".join(chr(v-1) for v in ids)
    class GPTNeoXForCausalLM:
        def __init__(self, *args, **kwargs):
            seen["model_instances"] += 1
            raise AssertionError("metadata preparation must not instantiate a model")
    class GPTNeoXConfig:
        pass
    module = types.ModuleType("transformers")
    module.GPTNeoXTokenizerFast = GPTNeoXTokenizer
    module.GPTNeoXForCausalLM = GPTNeoXForCausalLM
    module.GPTNeoXConfig = GPTNeoXConfig
    return module, seen


def prepare_synthetic(args, aliases, software_sequence=None):
    identities = software_sequence or [{"synthetic_software": "fixed"}]*2
    with mock.patch.object(prep, "RAW_SHA", greedy_io.sha(args.raw)), \
         mock.patch.dict(sys.modules, {"transformers": aliases}), \
         mock.patch.object(prep, "software_identity", side_effect=identities):
        return prep.prepare(args)


class BindingControls(unittest.TestCase):
    def test_source_manifest_midflight_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            args = synthetic_args(Path(d))
            def change():
                args.source_manifest.write_bytes(args.source_manifest.read_bytes()+b"\n")
            aliases, seen = fake_official_aliases(change)
            with self.assertRaisesRegex(ValueError, "preparation_inputs_or_sources_changed"):
                prepare_synthetic(args, aliases)
            self.assertFalse((args.out/"INPUTS.json").exists())
            self.assertEqual(seen["model_instances"], 0)

    def test_asset_manifest_midflight_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            args = synthetic_args(Path(d))
            def change():
                args.assets_manifest.write_bytes(args.assets_manifest.read_bytes()+b"\n")
            aliases, seen = fake_official_aliases(change)
            with self.assertRaisesRegex(ValueError, "preparation_inputs_or_sources_changed"):
                prepare_synthetic(args, aliases)
            self.assertFalse((args.out/"INPUTS.json").exists())
            self.assertEqual(seen["model_instances"], 0)

    def test_foreign_imported_io_rejected_before_metadata(self):
        with mock.patch.object(greedy_io, "__file__", "/synthetic/foreign/greedy_io.py"):
            with self.assertRaisesRegex(ValueError, "executing_module_outside_sealed_source"):
                prep.prepare(types.SimpleNamespace())

    def test_foreign_loader_origin_rejected(self):
        with mock.patch.object(greedy_io.__spec__, "origin", "/synthetic/foreign/greedy_io.py"):
            with self.assertRaisesRegex(ValueError, "executing_module_origin_outside_sealed_source"):
                prep.prepare(types.SimpleNamespace())

    def test_runner_foreign_core_and_preparer_rejected_before_checkpoint(self):
        for module in (greedy_core, prep):
            with self.subTest(module=module.__name__):
                with mock.patch.object(module, "__file__", "/synthetic/foreign/"+module.__name__+".py"):
                    result = {"checkpoint_weights_read": False}
                    with self.assertRaisesRegex(ValueError, "executing_module_outside_sealed_source"):
                        runner.perform(types.SimpleNamespace(), result)
                    self.assertFalse(result["checkpoint_weights_read"])

    def test_requested_fast_alias_records_real_class_identity(self):
        aliases, seen = fake_official_aliases()
        with mock.patch.object(greedy_io.importlib.metadata, "version", return_value="synthetic"):
            result = greedy_io.software_identity(aliases.GPTNeoXForCausalLM,
                                                  aliases.GPTNeoXTokenizerFast, aliases.GPTNeoXConfig)
        resolved = result["requested_official_aliases"]["transformers.GPTNeoXTokenizerFast"]
        self.assertTrue(resolved["resolved_class"].endswith(".GPTNeoXTokenizer"))
        self.assertEqual(resolved["source_sha256"], greedy_io.sha(__file__))
        self.assertEqual(seen["model_instances"], 0)

    def test_slow_tokenizer_instance_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            args = synthetic_args(Path(d)); aliases, seen = fake_official_aliases(fast=False)
            with self.assertRaisesRegex(ValueError, "actual_tokenizer_fast_class_contract"):
                prepare_synthetic(args, aliases)
            self.assertEqual(seen["model_instances"], 0)

    def test_software_identity_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            args = synthetic_args(Path(d)); aliases, seen = fake_official_aliases()
            with self.assertRaisesRegex(ValueError, "software_or_official_model_source_changed"):
                prepare_synthetic(args, aliases, [{"synthetic": "before"}, {"synthetic": "after"}])
            self.assertFalse((args.out/"INPUTS.json").exists())
            self.assertEqual(seen["model_instances"], 0)

    def test_synthetic_alias_preparation_succeeds_without_model(self):
        with tempfile.TemporaryDirectory() as d:
            args = synthetic_args(Path(d)); aliases, seen = fake_official_aliases()
            result = prepare_synthetic(args, aliases)
            self.assertTrue(result["prepared"])
            self.assertTrue(result["tokenizer_fast_instance_verified"])
            self.assertTrue(result["tokenizer_resolved_class"].endswith(".GPTNeoXTokenizer"))
            self.assertEqual(result["N"], 12)
            self.assertEqual(result["max_forwards"], 112)
            self.assertEqual(result["model_forwards"], 0)
            self.assertFalse(result["checkpoint_weights_opened"])
            self.assertEqual(seen["model_instances"], 0)
            self.assertTrue((args.out/"SOFTWARE_LOCK.json").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
