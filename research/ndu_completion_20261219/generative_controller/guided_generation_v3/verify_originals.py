"""Verify collected bytes and lexical completions without reading any targets."""
import argparse
import hashlib
import json
import math
import numpy as np
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


ALPHABET = "".join(chr(value) for value in range(32, 127) if value != 95)
BYTE_INDEX = {ord(value): index for index, value in enumerate(ALPHABET)}


def byte_context(prefix):
    a = b = 94
    for value in prefix:
        a, b = b, BYTE_INDEX[value]
    return a*95+b


def absolute_backward_reference(prob, mask):
    """Independent scaled-probability recurrence, restoring every suffix scale."""
    contexts = [np.array([94*95+94], dtype=np.int64)]
    alpha, layers, scales = np.ones(1), [], []
    for known in mask:
        allowed = np.array([i for i, char in enumerate(ALPHABET) if char != " "]
                           if known == "_" else [ALPHABET.index(known)], dtype=np.int64)
        source = np.repeat(np.arange(len(contexts[-1]), dtype=np.int64), len(allowed))
        token = np.tile(allowed, len(contexts[-1]))
        next_ids = (contexts[-1][source] % 95)*95+token
        destination_contexts, destination = np.unique(next_ids, return_inverse=True)
        edges = prob[contexts[-1][source], token]
        raw = np.bincount(destination, weights=alpha[source]*edges,
                          minlength=len(destination_contexts))
        scale = float(raw.sum()); assert math.isfinite(scale) and scale > 0
        alpha = raw/scale
        contexts.append(destination_contexts)
        scales.append(scale)
        layers.append((source, destination, edges))
    beta, result = np.ones(len(contexts[-1])), [None]*(len(mask)+1)
    result[-1] = {int(context): 0. for context in contexts[-1]}
    suffix_scale = 0.
    for position in range(len(mask)-1, -1, -1):
        source, destination, edges = layers[position]
        beta = np.bincount(source, weights=edges*beta[destination]/scales[position],
                           minlength=len(contexts[position]))
        suffix_scale += math.log(scales[position])
        values = np.log(beta)+suffix_scale
        assert np.isfinite(values).all()
        result[position] = {int(context): float(value)
                            for context, value in zip(contexts[position], values)}
    return result


def check(directory, frozen, tokenizer_json, guide_directory):
    manifest = json.loads((directory / "ORIGINAL_ARTIFACT_MANIFEST.json").read_text())
    expected_names = {"PLAN.json", "INPUTS.json", "OUTPUTS.json", "TOKENIZER_ADMISSION.json",
                      "ADAPTER_TENSOR_CHECKS.json", "MODEL_MANIFEST.json", "RUN_MANIFEST.json",
                      "PREDICTIONS_FIXED_BEFORE_SCORING.json", "dependencies.log", "GUIDE_MODELS_MANIFEST.json"}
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
    assert tensors["guided_boundary"]["passed"] and tensors["guided_boundary"]["model_calls"] == 0
    guide_manifest = json.loads((directory / "GUIDE_MODELS_MANIFEST.json").read_text())
    assert guide_manifest["complete"] and guide_manifest["model_training"] is False
    assert guide_manifest["source_commit"] == plan["guidance"]["source_commit"]
    assert plan["guidance"]["arms"] == ["initial", "conditional_nll", "ndu"]
    guide_probabilities = {}
    for arm in plan["guidance"]["arms"]:
        identity = plan["guidance"]["models"][arm]
        raw = (guide_directory / (arm+".npz")).read_bytes()
        assert len(raw) == identity["bytes"] and sha(raw) == identity["sha256"]
        with np.load(guide_directory / (arm+".npz"), allow_pickle=False) as obj:
            assert obj.files == ["logits"]
            logits = obj["logits"]
        assert logits.shape == (9025, 94) and logits.dtype == np.float64
        assert sha(logits.astype("<f8", copy=False).tobytes(order="C")) == identity["logits_float64_le_sha256"]
        weights = np.exp(logits-logits.max(axis=1, keepdims=True))
        guide_probabilities[arm] = weights / weights.sum(axis=1, keepdims=True)
        assert np.isfinite(guide_probabilities[arm]).all() and (guide_probabilities[arm] > 0).all()
        retained = guide_manifest["models"][arm]
        assert retained["npz_bytes"] == identity["bytes"] and retained["npz_sha256"] == identity["sha256"]
        assert retained["logits_float64_le_sha256"] == identity["logits_float64_le_sha256"]
        assert retained["trained_in_this_actor"] is False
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
    assert len(rows) == len(run["attempts"]) == fixed["model_calls"] == 288
    assert [row["packet_index"] for row in rows] == [index//3 for index in range(288)]
    jobs = [(packet, arm) for packet in inputs["packets"] for arm in plan["guidance"]["arms"]]
    maximum_h_error, h_checks = 0., 0
    for logical_index, (row, attempt, (packet, arm)) in enumerate(zip(rows, run["attempts"], jobs)):
        assert row["logical_call_index"] == attempt["logical_call_index"] == logical_index
        assert row["guide_arm"] == attempt["guide_arm"] == arm
        assert row["action"] == "guided_generation"
        assert attempt["guide_manifest"] == guide_manifest["models"][arm]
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
        assert byte_payloads is not None
        assert b"".join(byte_payloads[value] for value in ids[:-1]) == actual.encode("ascii")
        reference = absolute_backward_reference(guide_probabilities[arm], damaged)
        guidance = row["guidance"]
        assert guidance["guide"]["absolute_log_scale"] and not guidance["guide"]["per_position_normalization"]
        assert len(guidance["steps"]) == len(guidance["selected_token_next_log_h"]) == len(ids)
        assert guidance["steps"] == attempt["guidance_steps"]
        assert abs(guidance["guide"]["mask_log_probability"]-reference[0][94*95+94]) < 2e-10
        prefix = b""
        for step, token, selected in zip(guidance["steps"], ids, guidance["selected_token_next_log_h"]):
            context = byte_context(prefix)
            assert step["byte_position"] == len(prefix) and step["context_id"] == context
            current = reference[len(prefix)][context]
            next_prefix = prefix if token in (151643, 151645) else prefix+byte_payloads[token]
            expected = reference[len(next_prefix)][byte_context(next_prefix)]
            error = max(abs(current-step["absolute_current_log_h"]), abs(expected-selected))
            assert error < 2e-10
            maximum_h_error = max(maximum_h_error, error); h_checks += 2
            assert step["temperature_multiplier"] == .7 and step["candidate_count"] > 0
            assert step["minimum_next_log_h"]-2e-10 <= selected <= step["maximum_next_log_h"]+2e-10
            prefix = next_prefix
        assert prefix == actual.encode("ascii") and guidance["selected_token_next_log_h"][-1] == 0.
        assert math.isfinite(guidance["processor_wall_seconds"]) and 0 <= guidance["processor_wall_seconds"] <= row["generation_call_wall_seconds"]+.001
        assert row["lookahead_preparation_seconds"] == attempt["lookahead_preparation_seconds"]
        assert 0 <= row["lookahead_preparation_seconds"] <= row["preparation_wall_seconds"]
        assert all(math.isfinite(row[key]) and row[key] >= 0 for key in
                   ("generation_call_wall_seconds", "cuda_event_span_milliseconds", "preparation_wall_seconds"))
    return {"schema": "hepta.ndu.guided288-original-verification.v3", "passed": True,
            "artifact_files_verified": len(expected_names), "model_calls": len(rows),
            "raw_mask_valid_completions": len(rows),
            "output_tokens": sum(row["output_token_count"] for row in rows),
            "input_tokens": sum(row["input_token_count"] for row in rows),
            "generation_wall_seconds": sum(row["generation_call_wall_seconds"] for row in rows),
            "preparation_wall_seconds": sum(row["preparation_wall_seconds"] for row in rows),
            "semantic_targets_read": False, "quality_score_calculated": False,
            "guidance_reference_log_h_checks": h_checks,
            "maximum_absolute_log_h_error": maximum_h_error,
            "guidance_reference_method": "independent probability-space forward-scaled backward with restored suffix scales",
            "by_guide": {arm: {"model_calls": sum(row["guide_arm"] == arm for row in rows),
                               "output_tokens": sum(row["output_token_count"] for row in rows if row["guide_arm"] == arm),
                               "generation_wall_seconds": sum(row["generation_call_wall_seconds"] for row in rows if row["guide_arm"] == arm)}
                         for arm in plan["guidance"]["arms"]},
            "tokenizer_decode_reexecuted_locally": False,
            "independent_token_byte_reconstruction": byte_payloads is not None,
            "actual_tokenizer_admission": admission["observations"], "device": run["device"],
            "reused_previously_scored_cohort": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, default=Path(__file__).parent / "frozen_bundle")
    parser.add_argument("--tokenizer-json", type=Path, required=True, help="Exact pinned file for independent token-byte reconstruction")
    parser.add_argument("--guide-directory", type=Path, default=Path(__file__).parent.parent.parent / "conditional_bridge_20261219/run/models")
    args = parser.parse_args()
    print(json.dumps(check(args.originals, args.frozen, args.tokenizer_json, args.guide_directory), indent=2, sort_keys=True))
