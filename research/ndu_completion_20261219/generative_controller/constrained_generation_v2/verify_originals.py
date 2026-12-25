"""Verify collected bytes and lexical completions without reading any targets."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(directory, frozen, tokenizer_json=None):
    manifest = json.loads((directory / "ORIGINAL_ARTIFACT_MANIFEST.json").read_text())
    expected_names = {"PLAN.json", "INPUTS.json", "OUTPUTS.json", "TOKENIZER_ADMISSION.json",
                      "ADAPTER_TENSOR_CHECKS.json", "MODEL_MANIFEST.json", "RUN_MANIFEST.json",
                      "PREDICTIONS_FIXED_BEFORE_SCORING.json", "dependencies.log"}
    assert {row["name"] for row in manifest["files"]} == expected_names
    assert len(manifest["files"]) == len(expected_names)
    for row in manifest["files"]:
        raw = (directory / row["name"]).read_bytes()
        assert len(raw) == row["bytes"] and sha(raw) == row["sha256"], row["name"]
    for name in ("PLAN.json", "INPUTS.json"):
        assert (directory / name).read_bytes() == (frozen / name).read_bytes(), name
    outputs = json.loads((directory / "OUTPUTS.json").read_text())
    run = json.loads((directory / "RUN_MANIFEST.json").read_text())
    fixed = json.loads((directory / "PREDICTIONS_FIXED_BEFORE_SCORING.json").read_text())
    admission = json.loads((directory / "TOKENIZER_ADMISSION.json").read_text())
    tensors = json.loads((directory / "ADAPTER_TENSOR_CHECKS.json").read_text())
    plan = json.loads((directory / "PLAN.json").read_text())
    inputs = json.loads((directory / "INPUTS.json").read_text())
    bundle = json.loads((frozen / "BUNDLE_MANIFEST.json").read_text())
    model = json.loads((directory / "MODEL_MANIFEST.json").read_text())
    assert run["module_identities"] == bundle["modules"]
    assert run["plan"] == plan
    assert model["complete"] and model["model"] == plan["model"]
    weights = [row for row in model["files"] if row["path"] == plan["model"]["weight"]["path"]]
    assert weights == [dict(plan["model"]["weight"], storage="bounded RAM; no weight file created")]
    assert run["passed"] and outputs["complete"] and fixed["outputs_fixed"]
    assert run["model_training"] is False and run["target_content_received"] is False
    assert fixed["reused_previously_scored_cohort"] is True
    assert "T4" in run["device"]["name"]
    assert all(run["libraries"][name] == version for name, version in plan["libraries"].items()
               if name != "torch")
    assert admission["passed"] and tensors["passed"] and tensors["model_calls"] == 0
    assert admission["definition"]["input_normalizer"] == {"type": "NFC"}
    assert admission["observations"]["single_token_checks"] == admission["definition"]["admitted_ascii_tokens"]
    assert admission["observations"]["one_byte_ordered_pair_checks"] == 94**2
    assert admission["observations"]["terminal_eos_checks"] == 2
    assert sha((directory / "OUTPUTS.json").read_bytes()) == fixed["outputs_sha256"]
    assert sha((directory / "PLAN.json").read_bytes()) == fixed["plan_sha256"]
    assert sha((directory / "INPUTS.json").read_bytes()) == fixed["input_sha256"]
    assert sha((directory / "TOKENIZER_ADMISSION.json").read_bytes()) == fixed["tokenizer_admission_sha256"]
    rows = outputs["records"]
    byte_payloads = None
    if tokenizer_json is not None:
        tokenizer_raw = tokenizer_json.read_bytes()
        assert len(tokenizer_raw) == 11422654
        assert sha(tokenizer_raw) == "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
        definition = json.loads(tokenizer_raw)
        assert definition["normalizer"] == {"type": "NFC"}
        assert definition["decoder"]["type"] == "ByteLevel" and definition["model"]["type"] == "BPE"
        direct = list(range(33, 127))+list(range(161, 173))+list(range(174, 256))
        alphabet = {value: chr(value) for value in direct}
        for index, value in enumerate(value for value in range(256) if value not in alphabet):
            alphabet[value] = chr(256+index)
        inverse = {char: value for value, char in alphabet.items()}
        excluded = {row["id"] for row in definition["added_tokens"]}
        used_ids = {value for row in rows for value in row["output_token_ids"][:-1]}
        assert not used_ids.intersection(excluded)
        byte_payloads = {value: bytes(inverse[char] for char in token)
                         for token, value in definition["model"]["vocab"].items() if value in used_ids}
        assert set(byte_payloads) == used_ids
    assert len(rows) == len(run["attempts"]) == fixed["model_calls"] == 96
    assert [row["packet_index"] for row in rows] == list(range(96))
    for row, attempt, packet in zip(rows, run["attempts"], inputs["packets"]):
        assert row["packet_index"] == attempt["packet_index"] == packet["packet_index"]
        assert row["experimental_split"] == packet["experimental_split"]
        assert row["seed"] == plan["generation"]["seed_base"]+row["packet_index"]
        assert row["postprocessing_applied"] is False and row["raw_bytes_verified"] is True
        assert attempt["dispatch_intent_recorded"] and attempt["synchronized_completed"]
        assert attempt["verified_output_retained"] and attempt["raw_generated_ids"] == row["output_token_ids"]
        assert attempt["use_model_defaults"] is False
        effective = attempt["effective_generation_config"]
        assert effective["max_new_tokens"] == row["maximum_new_tokens"]
        assert effective["temperature"] == 0.7 and effective["top_k"] == 20 and effective["top_p"] == 0.8
        assert effective["do_sample"] and effective["num_beams"] == 1
        assert effective["eos_token_id"] == [151643, 151645]
        assert set(attempt["legacy_special_token_defaults_applied"]) <= {"bos_token_id", "decoder_start_token_id"}
        assert attempt["resolved_sequence_max_length"] == row["input_token_count"]+row["maximum_new_tokens"]
        assert row["damaged_input_sha256"] == packet["input_sha256"]
        actual, damaged = row["raw_text"], packet["damaged_text"]
        assert actual.isascii() and len(actual) == len(damaged)
        assert all(33 <= ord(a) <= 126 and a != "_" if b == "_" else a == b
                   for a, b in zip(actual, damaged))
        assert sha(actual.encode("ascii")) == row["raw_text_sha256"]
        ids = row["output_token_ids"]
        assert len(ids) == row["output_token_count"] <= row["maximum_new_tokens"] == len(damaged)+1
        assert row["eos_observed"] and ids[-1] in (151643, 151645)
        assert not set(ids[:-1]).intersection((151643, 151645))
        if byte_payloads is not None:
            assert b"".join(byte_payloads[value] for value in ids[:-1]) == actual.encode("ascii")
        assert all(math.isfinite(row[key]) and row[key] >= 0 for key in
                   ("generation_call_wall_seconds", "cuda_event_span_milliseconds", "preparation_wall_seconds"))
    return {"schema": "hepta.ndu.constrained96-original-verification.v1", "passed": True,
            "artifact_files_verified": len(expected_names), "model_calls": len(rows),
            "raw_mask_valid_completions": len(rows),
            "output_tokens": sum(row["output_token_count"] for row in rows),
            "input_tokens": sum(row["input_token_count"] for row in rows),
            "generation_wall_seconds": sum(row["generation_call_wall_seconds"] for row in rows),
            "preparation_wall_seconds": sum(row["preparation_wall_seconds"] for row in rows),
            "semantic_targets_read": False, "quality_score_calculated": False,
            "tokenizer_decode_reexecuted_locally": False,
            "independent_token_byte_reconstruction": byte_payloads is not None,
            "actual_tokenizer_admission": admission["observations"], "device": run["device"],
            "reused_previously_scored_cohort": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, default=Path(__file__).parent / "frozen_bundle")
    parser.add_argument("--tokenizer-json", type=Path, help="Optional exact pinned file for independent token-byte reconstruction")
    args = parser.parse_args()
    print(json.dumps(check(args.originals, args.frozen, args.tokenizer_json), indent=2, sort_keys=True))
