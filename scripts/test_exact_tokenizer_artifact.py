"""Actual-library qualification; artifact locations are explicit test inputs."""

import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from exact_tokenizer_artifact import ExactTokenizerArtifactOwnerV1
from exact_tokenizer_artifact import MAX_PAYLOAD_BYTES
from exact_tokenizer_artifact import TokenizerArtifactError
from exact_tokenizer_artifact import _encode_complete_payload
from exact_tokenizer_artifact import canonical
from exact_tokenizer_artifact import read_pinned
from exact_tokenizer_artifact import ARTIFACTS, MODEL, REVISION

INPUTS = Path(os.environ["HEPTA_TOKENIZER_QUALIFICATION_INPUTS"])
RUNTIME = Path(os.environ["HEPTA_TOKENIZER_QUALIFICATION_RUNTIME"])


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


class ExactTokenizerArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner = ExactTokenizerArtifactOwnerV1(INPUTS, RUNTIME, MODEL, REVISION)

    def test_upstream_bert_original_pair_and_special_token_vectors(self):
        from tokenizers import BertWordPieceTokenizer

        source = (INPUTS / "upstream-test-bert-wordpiece.py").read_bytes()
        self.assertEqual(
            sha(source),
            "51cab1df7f9f4693b143f670b2aa1b3c5fc01dc609b18f1127f9e8d07743794a",
        )
        original = ast.parse(source)
        method = next(
            node
            for node in original.body[2].body
            if isinstance(node, ast.FunctionDef) and node.name == "test_basic_encode"
        )
        module = ast.Module(body=[method], type_ignores=[])
        namespace = {"BertWordPieceTokenizer": BertWordPieceTokenizer}
        exec(
            compile(
                ast.fix_missing_locations(module),
                "upstream-original-test-basic-encode",
                "exec",
            ),
            namespace,
        )
        # The complete original body and all ids/tokens/offsets/type-id assertions.
        namespace["test_basic_encode"](
            object(), {"vocab": str(INPUTS / "official-bert-vocab.txt")}
        )

    def test_upstream_quicktour_fixed_ids_through_complete_byte_counter(self):
        from tokenizers import Tokenizer

        payload = (INPUTS / "official-quicktour-tokenizer.json").read_bytes()
        self.assertEqual(
            sha(payload),
            "8a963d7790d1e67c683ba923eeb22db9e67d00ee70abdf8dcebe86b8421f2012",
        )
        tokenizer = Tokenizer.from_str(payload.decode())
        tokenizer.no_padding()
        tokenizer.no_truncation()
        encoded = _encode_complete_payload(
            tokenizer, "Hello, y'all! How are you 😁 ?".encode()
        )
        self.assertEqual(
            encoded.ids, [27253, 16, 93, 11, 5097, 5, 7961, 5112, 6218, 0, 35]
        )
        self.assertEqual(
            encoded.tokens,
            ["Hello", ",", "y", "'", "all", "!", "How", "are", "you", "[UNK]", "?"],
        )

    def test_original_artifact_truncates_but_owner_counts_all_602_tokens(self):
        from tokenizers import Tokenizer

        text = "hello world " * 200
        original = Tokenizer.from_str((INPUTS / "tokenizer.json").read_text())
        self.assertEqual(len(original.encode(text).ids), 128)
        measured = self.owner.count_tokens(text.encode())
        self.assertEqual(measured["token_count"], 602)
        self.assertEqual(measured["payload_bytes"], 2400)

    def test_final_serialized_payload_includes_template_schema_and_framing(self):
        payload = canonical(
            {
                "model": MODEL,
                "instructions": "Count every final byte.",
                "input": [{"role": "user", "content": "中文é"}],
                "tools": [
                    {
                        "type": "function",
                        "name": "search",
                        "parameters": {
                            "type": "object",
                            "properties": {"q": {"type": "string"}},
                        },
                    }
                ],
            }
        )
        actual = self.owner.count_tokens(payload)
        content_only = self.owner.count_tokens("中文é".encode())
        self.assertEqual(actual["payload_sha256"], sha(payload))
        self.assertEqual(actual["payload_bytes"], len(payload))
        self.assertGreater(actual["token_count"], content_only["token_count"])
        changed = self.owner.count_tokens(
            payload.replace(b"search", b"search search search")
        )
        self.assertNotEqual(changed["payload_sha256"], actual["payload_sha256"])
        self.assertGreater(changed["token_count"], actual["token_count"])

    def test_no_extra_casefold_date_or_entity_preprocessing(self):
        values = [
            b"My name is John",
            b"my name is john",
            b"2026-12-17",
            b"date",
            "ＡＢＣ".encode(),
            b"ABC",
        ]
        counts = [self.owner.count_tokens(value) for value in values]
        self.assertNotEqual(
            counts[0]["token_ids_sha256"], counts[1]["token_ids_sha256"]
        )
        self.assertNotEqual(
            counts[2]["token_ids_sha256"], counts[3]["token_ids_sha256"]
        )
        # The artifact's real precompiled normalizer, unlike external rewriting,
        # canonically maps these forms while preserving each actual input binding.
        self.assertEqual(counts[4]["token_ids_sha256"], counts[5]["token_ids_sha256"])
        self.assertNotEqual(counts[4]["payload_sha256"], counts[5]["payload_sha256"])

    def test_missing_selected_hosted_model_and_wrong_revision_reject(self):
        for model, revision in [("gpt-5", REVISION), (MODEL, "0" * 40)]:
            with self.assertRaisesRegex(TokenizerArtifactError, "selected model"):
                ExactTokenizerArtifactOwnerV1(INPUTS, RUNTIME, model, revision)

    def test_empty_invalid_utf8_and_oversize_are_rejected_without_lossy_decode(self):
        for payload in [b"", b"\xff", b"a" * (MAX_PAYLOAD_BYTES + 1)]:
            with self.assertRaises(TokenizerArtifactError):
                self.owner.count_tokens(payload)

    def test_runtime_truncation_and_padding_drift_reject(self):
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_str((INPUTS / "tokenizer.json").read_text())
        with self.assertRaisesRegex(TokenizerArtifactError, "truncation or padding"):
            _encode_complete_payload(tokenizer, b"hello")
        tokenizer.no_truncation()
        with self.assertRaisesRegex(TokenizerArtifactError, "truncation or padding"):
            _encode_complete_payload(tokenizer, b"hello")

    def test_same_size_artifact_mutation_and_symlink_are_rejected(self):
        original = (INPUTS / "config.json").read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "config.json"
            target.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaisesRegex(
                TokenizerArtifactError, "artifact bytes mismatch"
            ):
                read_pinned(target, ARTIFACTS["config.json"])
            target.unlink()
            target.symlink_to(INPUTS / "config.json")
            with self.assertRaisesRegex(TokenizerArtifactError, "physical path"):
                read_pinned(target, ARTIFACTS["config.json"])

    def test_runtime_wrong_root_and_missing_artifact_reject(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(OSError):
                ExactTokenizerArtifactOwnerV1(INPUTS, Path(directory), MODEL, REVISION)
            with self.assertRaises(OSError):
                ExactTokenizerArtifactOwnerV1(Path(directory), RUNTIME, MODEL, REVISION)

    def test_unverified_bytecode_cannot_override_verified_python_source(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory) / "runtime"
            shutil.copytree(RUNTIME / "tokenizers", runtime / "tokenizers")
            cache = runtime / "tokenizers" / "__pycache__"
            cache.mkdir()
            (cache / "__init__.cpython-312.pyc").write_bytes(b"unverified cached code")
            with self.assertRaisesRegex(
                TokenizerArtifactError, "unexpected tokenizer runtime code"
            ):
                ExactTokenizerArtifactOwnerV1(INPUTS, runtime, MODEL, REVISION)

    def test_observation_is_defensive_and_concurrent_inputs_remain_separate(self):
        observation = self.owner.observation()
        observation["policy"]["truncation"] = "128"
        self.assertEqual(self.owner.observation()["policy"]["truncation"], "disabled")
        payloads = [f"request {i}: 中文".encode() for i in range(16)]
        expected = [self.owner.count_tokens(payload) for payload in payloads]
        with ThreadPoolExecutor(max_workers=4) as executor:
            self.assertEqual(
                list(executor.map(self.owner.count_tokens, payloads)), expected
            )

    def test_real_isolated_cli_counts_exact_input_and_never_downloads(self):
        script = Path(__file__).with_name("exact_tokenizer_artifact.py")
        adapter = (
            Path(__file__).parents[1]
            / "codex-rs/hepta-context-compiler/src/artifact_tokenizer.rs"
        )
        rust = adapter.read_text()
        self.assertEqual(
            re.search(r'PRODUCER_SHA256: &str =\s*"([0-9a-f]{64})"', rust).group(1),
            sha(script.read_bytes()),
        )
        self.assertEqual(
            re.search(r'PINS_SHA256: &str =\s*"([0-9a-f]{64})"', rust).group(1),
            sha(script.with_name("exact_tokenizer_pins.json").read_bytes()),
        )
        argv = [
            sys.executable,
            "-I",
            "-B",
            str(script),
            "count",
            "--artifact-root",
            str(INPUTS),
            "--runtime-root",
            str(RUNTIME),
            "--model",
            MODEL,
            "--revision",
            REVISION,
        ]
        payload = b'{"input":"complete final request","tools":[{"name":"lookup"}]}'
        result = subprocess.run(
            argv,
            input=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=35,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(result.stderr, b"")
        self.assertEqual(json.loads(result.stdout), self.owner.count_tokens(payload))


if __name__ == "__main__":
    unittest.main()
