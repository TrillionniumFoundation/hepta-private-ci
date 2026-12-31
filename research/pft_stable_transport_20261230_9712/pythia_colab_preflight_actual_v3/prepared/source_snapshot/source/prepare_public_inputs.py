"""Freeze public tokenizer-derived inputs; never open checkpoint weights or run a model."""
import argparse
import json
from pathlib import Path
import time
import greedy_io
from greedy_io import (read_bound, sha, verify_roster, write_json, software_identity,
                       sanitized_error, source_module_bindings)

MODEL = "EleutherAI/pythia-14m"
REVISION = "f1545025bb394553a7f4e547db0874886f05ef9c"
RAW_SHA = "bb89aa4c7ffe6ddda352852bcc315f797f92aec13036faf0d559fcca303c3f99"
MODEL_SHA = "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
REQUIRED_ASSETS = ("config.json", "tokenizer.json", "tokenizer_config.json")
ALLOWED_ASSETS = set(REQUIRED_ASSETS) | {"special_tokens_map.json", "added_tokens.json", "vocab.json", "merges.txt", "generation_config.json"}
SOURCES = ("prepare_public_inputs.py", "run_greedy_replay.py", "greedy_io.py", "greedy_core.py")


def special(value):
    if isinstance(value, dict):
        value = value.get("content")
    if value is not None and not isinstance(value, str):
        raise ValueError("invalid_special_token_metadata")
    return value


def prepare(args):
    if Path(greedy_io.__file__).resolve() != Path(__file__).with_name("greedy_io.py").resolve():
        raise ValueError("executing_module_outside_sealed_source")
    module_before = source_module_bindings(Path(__file__).parent, [(greedy_io, "greedy_io.py")])
    source = read_bound(args.source_manifest, args.source_sha256)
    source_before = verify_roster(Path(__file__).parent, source, SOURCES)
    raw = read_bound(args.raw, RAW_SHA)
    assets = read_bound(args.assets_manifest, args.assets_sha256)
    if assets["model_repository"] != MODEL or assets["model_revision"] != REVISION:
        raise ValueError("public_asset_revision_mismatch")
    if any(item["path"] not in ALLOWED_ASSETS for item in assets["files"]):
        raise ValueError("preparation_may_not_open_weights_or_other_files")
    asset_before = verify_roster(args.cache, assets, REQUIRED_ASSETS, allow_symlink=True)
    config = json.loads((args.cache / "config.json").read_text())
    tc = json.loads((args.cache / "tokenizer_config.json").read_text())
    if config.get("model_type") != "gpt_neox" or config.get("hidden_size") != 128 or config.get("vocab_size") != 50304 or config.get("tie_word_embeddings") is not False:
        raise ValueError("fixed_model_config_gate")
    if tc.get("add_prefix_space", False) is not False or tc.get("add_bos_token", False) is not False or tc.get("add_eos_token", False) is not False:
        raise ValueError("tokenizer_special_prefix_contract")
    from transformers import GPTNeoXForCausalLM, GPTNeoXConfig, GPTNeoXTokenizerFast
    token_kwargs = {k: special(tc.get(k)) for k in ("unk_token", "bos_token", "eos_token", "pad_token")}
    tokenizer = GPTNeoXTokenizerFast(tokenizer_file=str(args.cache / "tokenizer.json"),
                                    add_prefix_space=False, add_bos_token=False, add_eos_token=False,
                                    clean_up_tokenization_spaces=False, **token_kwargs)
    if type(tokenizer) is not GPTNeoXTokenizerFast or getattr(tokenizer, "is_fast", None) is not True:
        raise ValueError("actual_tokenizer_fast_class_contract")
    eos = config.get("eos_token_id")
    if type(eos) is not int or not 0 <= eos < 50304 or tokenizer.eos_token_id != eos:
        raise ValueError("eos_identity_mismatch")
    software = software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
    def encode(text):
        ids = tokenizer.encode(text, add_special_tokens=False)
        if not ids or any(type(i) is not int or not 0 <= i < 50304 for i in ids) or eos in ids:
            raise ValueError("invalid_plain_text_token_sequence")
        return ids
    targets, prefixes, protected, seen = [], [], [], set()
    if len(raw["targets"]) != 4 or len(raw["protected_prefixes"]) != 32:
        raise ValueError("fixed_four_and_thirty_two_input_count")
    for entry in raw["targets"]:
        prompt, text = encode(entry["prompt"]), encode(entry["target_text"])
        if tokenizer.decode(text, skip_special_tokens=False, clean_up_tokenization_spaces=False) != entry["target_text"]:
            raise ValueError("target_text_roundtrip_mismatch")
        if tokenizer.decode(prompt + text, skip_special_tokens=False, clean_up_tokenization_spaces=False) != entry["prompt"] + entry["target_text"]:
            raise ValueError("concatenated_text_roundtrip_mismatch")
        target = text + [eos]
        targets.append({**entry, "prompt_ids": prompt, "target_ids": target, "K": len(target)})
        for step, token in enumerate(target):
            ids = prompt + target[:step]
            if tuple(ids) in seen or len(ids) > 64:
                raise ValueError("duplicate_or_overlong_target_prefix")
            seen.add(tuple(ids))
            prefixes.append({"id": entry["id"] + "_step_" + str(step), "sequence_id": entry["id"],
                             "step": step, "input_ids": ids, "target_id": token})
    for index, text in enumerate(raw["protected_prefixes"]):
        ids = encode(text)
        if tuple(ids) in seen or len(ids) > 64:
            raise ValueError("duplicate_overlapping_or_overlong_protected_prefix")
        seen.add(tuple(ids))
        protected.append({"id": "protect_" + str(index + 1).zfill(2), "text": text, "input_ids": ids})
    n = len(prefixes)
    if not 1 <= n <= 32:
        raise ValueError("target_token_count_outside_fixed_cap")
    bound = {"schema": "hepta.public_greedy_replay.inputs.v1", "raw_sha256": RAW_SHA,
             "model_repository": MODEL, "model_revision": REVISION, "assets_manifest_sha256": args.assets_sha256,
             "eos_id": eos, "targets": targets, "target_prefixes": prefixes, "protected_prefixes": protected,
             "N": n, "edited_token_ids": sorted({r["target_id"] for r in prefixes})}
    if (source_before != verify_roster(Path(__file__).parent, source, SOURCES)
        or asset_before != verify_roster(args.cache, assets, REQUIRED_ASSETS, allow_symlink=True)
        or sha(args.raw) != RAW_SHA or sha(args.source_manifest) != args.source_sha256
        or sha(args.assets_manifest) != args.assets_sha256
        or module_before != source_module_bindings(Path(__file__).parent, [(greedy_io, "greedy_io.py")])):
        raise ValueError("preparation_inputs_or_sources_changed")
    if software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig) != software:
        raise ValueError("software_or_official_model_source_changed")
    write_json(args.out / "INPUTS.json", bound)
    write_json(args.out / "SOFTWARE_LOCK.json", software)
    positions = 4 * sum(r["K"] * len(r["prompt_ids"]) + r["K"] * (r["K"] - 1) // 2 for r in targets)
    positions += 2 * sum(len(r["input_ids"]) for r in protected)
    protocol = {"schema": "hepta.public_greedy_replay.protocol.v1", "status": "prepared_not_executed",
                "model_repository": MODEL, "model_revision": REVISION,
                "model_file": "model.safetensors", "model_bytes": 28143920, "model_sha256": MODEL_SHA,
                "parent_f32_head_sha256": "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6",
                "raw_sha256": RAW_SHA, "assets_manifest_sha256": args.assets_sha256,
                "source_manifest_sha256": args.source_sha256, "inputs_sha256": sha(args.out / "INPUTS.json"),
                "software_lock_sha256": sha(args.out / "SOFTWARE_LOCK.json"),
                "N": n, "target_sequences": 4, "protected_prefixes": 32, "eos_id": eos,
                "candidate_count": 1, "storage_dtype": "float32", "construct_margin": "1.0002",
                "native_margin": "1", "protection_logit_difference": "1/5000", "radius_constraint": None,
                "max_complete_model_forward_attempts": 4 * n + 64,
                "max_processed_token_positions": positions,
                "device": "cpu", "attention_implementation": "eager", "use_cache": False,
                "threads": 1, "batch_size": 1, "sampling": False, "logit_processors": False,
                "optimizer_updates": 0, "autograd_calls": 0, "independent_holdout": False,
                "scope": "Four public synthetic sequences and 32 fitted protection prefixes; no generalization, radius, recovery or speedup claim."}
    write_json(args.out / "PROTOCOL.json", protocol)
    return {"prepared": True, "N": n, "target_lengths_including_eos": [r["K"] for r in targets],
            "edited_token_ids": bound["edited_token_ids"], "max_forwards": 4 * n + 64,
            "max_processed_positions": positions, "source_sha256": args.source_sha256,
            "assets_sha256": args.assets_sha256, "protocol_sha256": sha(args.out / "PROTOCOL.json"),
            "checkpoint_weights_opened": False, "model_forwards": 0,
            "tokenizer_fast_instance_verified": True,
            "tokenizer_resolved_class": type(tokenizer).__module__ + "." + type(tokenizer).__name__,
            "executing_module_bindings": module_before,
            "source_and_assets_unchanged": True}


def main():
    parser = argparse.ArgumentParser()
    for key in ("raw", "assets-manifest", "source-manifest", "cache", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--assets-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {"prepared": False, "checkpoint_weights_opened": False, "model_forwards": 0}
    try:
        result.update(prepare(args))
    except Exception as error:
        result["failure"] = sanitized_error(error)
    result["elapsed_seconds"] = time.perf_counter() - started
    write_json(args.out / "PREPARATION_STATUS.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["prepared"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
