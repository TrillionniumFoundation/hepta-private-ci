"""Exercise the actual pinned tokenizers engine, never a substitute counter.

The generated tiny BPE assets are labelled qualification-only. They verify the
loader/counting contract and are not a hosted-model binding or production asset.
Missing runtime files fail this command; there is no skipped-success path.
"""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PRODUCER = Path(__file__).with_name("generation_tokenizer_artifact.py").resolve()
SPEC = importlib.util.spec_from_file_location(
    "generation_tokenizer_engine_test_target", PRODUCER
)
OWNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OWNER)


def fixture(root):
    vocabulary = {"[UNK]": 0}
    for character in [*(chr(i) for i in range(32, 127)), "\n", "\0", "é", "你", "好"]:
        vocabulary[character] = len(vocabulary)
    vocabulary["ab"] = len(vocabulary)
    specification = {
        "version": "1.0",
        "truncation": None,
        "padding": None,
        "added_tokens": [],
        "normalizer": None,
        "pre_tokenizer": None,
        "post_processor": None,
        "decoder": None,
        "model": {
            "type": "BPE",
            "dropout": None,
            "unk_token": "[UNK]",
            "continuing_subword_prefix": None,
            "end_of_word_suffix": None,
            "fuse_unk": False,
            "byte_fallback": False,
            "ignore_merges": False,
            "vocab": vocabulary,
            "merges": [["a", "b"]],
        },
    }
    values = {
        "tokenizer.json": specification,
        "config.json": {
            "architectures": ["GPT2LMHeadModel"],
            "is_encoder_decoder": False,
            "model_type": "gpt2",
        },
        "tokenizer_config.json": {
            "tokenizer_class": "PreTrainedTokenizerFast",
            "model_max_length": 1048576,
        },
    }
    pins = {}
    for name, value in values.items():
        raw = OWNER.canonical(value)
        (root / name).write_bytes(raw)
        pins[name] = {"bytes": len(raw), "sha256": OWNER.digest(raw)}
    manifest = {
        "schema": "hepta.generation-tokenizer-artifact.v1",
        "role": "provider-generation",
        "provider_id": "qualification-real-engine",
        "model": "synthetic-causal-bpe",
        "repository": "qualification/synthetic-causal-bpe",
        "revision": "1" * 40,
        "architecture": "GPT2LMHeadModel",
        "counting_profile": OWNER.PROFILE,
        "vocabulary_sha256": OWNER.digest(
            OWNER.canonical({"model": specification["model"], "added_tokens": []})
        ),
        "normalization_sha256": OWNER.digest(
            OWNER.canonical(
                {
                    key: specification[key]
                    for key in (
                        "normalizer",
                        "pre_tokenizer",
                        "post_processor",
                        "decoder",
                    )
                }
                | {"policy": OWNER.PROFILE}
            )
        ),
        "assets": pins,
    }
    path = root / "generation-manifest.json"
    path.write_bytes(OWNER.canonical(manifest))
    return path, manifest, vocabulary


def oracle_ids(text, vocabulary):
    # Independent reference for this one explicit test vocabulary and sole merge.
    # The production owner never calls this function.
    result, offset = [], 0
    while offset < len(text):
        if text[offset : offset + 2] == "ab":
            result.append(vocabulary["ab"])
            offset += 2
        else:
            result.append(vocabulary.get(text[offset], 0))
            offset += 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", type=Path, required=True)
    args = parser.parse_args()
    checks = []
    with tempfile.TemporaryDirectory(
        prefix="hepta-generation-real-engine-"
    ) as directory:
        root = Path(directory).resolve()
        manifest_path, manifest, vocabulary = fixture(root)
        argv = [
            sys.executable,
            "-I",
            "-S",
            "-B",
            str(PRODUCER),
            "count",
            "--artifact-root",
            str(root),
            "--runtime-root",
            str(args.runtime_root),
            "--manifest",
            str(manifest_path),
            "--manifest-sha256",
            OWNER.digest(manifest_path.read_bytes()),
            "--provider-id",
            manifest["provider_id"],
            "--model",
            manifest["model"],
            "--revision",
            manifest["revision"],
            "--profile-sha256",
            OWNER.digest(OWNER.canonical(OWNER.PROFILE)),
        ]
        binding = None
        payloads = [
            b"ab",
            b"a",
            b"b",
            "é你好".encode(),
            b'a\0b\n\\"',
            b"ab" * 602,
            OWNER.canonical(
                {
                    "model": manifest["model"],
                    "input": [{"role": "user", "text": "ab é你好"}],
                }
            ),
        ]
        counts = []
        for payload in payloads:
            result = subprocess.run(
                argv,
                input=payload,
                capture_output=True,
                timeout=40,
                check=True,
                env={"TOKENIZERS_PARALLELISM": "false", "HF_HUB_OFFLINE": "1"},
            )
            assert not result.stderr, result.stderr
            actual = json.loads(result.stdout)
            expected_ids = oracle_ids(payload.decode("utf-8"), vocabulary)
            expected = {
                "schema": "hepta.generation-tokenizer-count.v1",
                "binding": actual["binding"],
                "payload_bytes": len(payload),
                "payload_sha256": OWNER.digest(payload),
                "token_count": len(expected_ids),
                "token_ids_sha256": OWNER.digest(
                    b"".join(i.to_bytes(4, "big") for i in expected_ids)
                ),
            }
            assert actual == expected, (actual, expected)
            assert actual["binding"]["provider_id"] == manifest["provider_id"]
            assert actual["binding"]["model"] == manifest["model"]
            assert (
                actual["binding"]["vocabulary_sha256"] == manifest["vocabulary_sha256"]
            )
            assert (
                actual["binding"]["normalization_sha256"]
                == manifest["normalization_sha256"]
            )
            if binding is None:
                binding = actual["binding"]
            assert actual["binding"] == binding
            counts.append(actual["token_count"])
            checks.append(
                {
                    "payload_sha256": OWNER.digest(payload),
                    "bytes": len(payload),
                    "token_count": len(expected_ids),
                    "token_ids_sha256": actual["token_ids_sha256"],
                }
            )
        assert counts[0] == 1 and counts[0] != counts[1] + counts[2]
        assert counts[3] == 3 and counts[3] != len(payloads[3])
        for payload in (b"", b"\xff"):
            result = subprocess.run(
                argv,
                input=payload,
                capture_output=True,
                timeout=40,
                env={"TOKENIZERS_PARALLELISM": "false", "HF_HUB_OFFLINE": "1"},
            )
            assert result.returncode != 0 and not result.stdout and result.stderr
        print(
            json.dumps(
                {
                    "schema": "hepta.generation-tokenizer-real-engine-tests.v1",
                    "passed": True,
                    "real_engine_cases": checks,
                    "invalid_payload_cases": 2,
                    "skip_count": 0,
                    "production_model_binding_qualified": False,
                    "binding": binding,
                },
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
