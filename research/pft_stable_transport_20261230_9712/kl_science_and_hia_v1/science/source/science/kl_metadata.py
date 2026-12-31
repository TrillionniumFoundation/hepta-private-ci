"""Stdlib contract admission and one offline tokenizer stage before model loading."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from kl_io import ROWS, V, D, require, identity, strict_json, read_bound, write_json, exact_float_hex

POLICY = {
    "schema": "pft.pythia-kl-comparison-policy.v1", "lambda": "0", "gamma": "5001/5000",
    "native_margin": "1", "old_protection_logit_difference": "1/5000",
    "new_retention_comparison_threshold": "1/5000", "candidate_count": 1,
    "old_baseline_patch_unchanged": True, "new_retention_used_for_fit": False,
    "adaptive_selection": False, "model_instances": 1, "safetensors_loads": 1, "strict_loads": 1,
    "tokenizer_init": 1, "tokenizer_encode": 32, "tokenizer_decode": 32,
    "maximum_forwards": 152, "maximum_positions_before_tokenization": 6594,
    "exact_positions_formula": "450+3*S", "new_prefix_minimum_tokens": 1, "new_prefix_maximum_tokens": 64,
    "edited_rows": [0, 2502, 4797], "eos_id": 0, "new_prefix_count": 32,
    "teacher_prefix_count": 12, "fitted_protection_count": 32, "old_unique_prefix_count": 44,
    "batch_size": 1, "threads": 1, "device": "cpu", "attention": "eager",
    "use_cache": False, "sampling": False, "logit_processors": False, "optimizer_steps": 0,
    "model_revision": "f1545025bb394553a7f4e547db0874886f05ef9c",
    "checkpoint": {"bytes": 28143920, "sha256": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"},
    "parent_head_sha256": "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6",
    "old_input_sha256": "54ae17f938ad30bb7dbaf630d680457485346c86eb2d874d7efad2b7c10ea065",
    "old_archive_sha256": "d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484",
    "old_patch_sha256": "ed5a7dc75a30a0f5fbd14bf0381b60fcca9f66ffd910ff08c421d8d364500426",
    "stored_candidate_frozen_before_first_new_prefix_output": True,
    "capsule_binary_bytes": 26296, "cached_hidden_mismatch_action": "stop_without_extra_parent_forward",
    "completed_negative_result_is_valid_measurement": True,
}
FIXED_DATA = {
    "data/RETENTION_TEXTS_V1.json": {"bytes": 3079, "sha256": "ee27508a9bf432dfa451ad00ed9348456c8eacb59778e203fb19903ef5b37af4"},
    "data/SOFTWARE_LOCK.json": {"bytes": 1399, "sha256": "834f679c544e2917d9ead0e729446678a81ede6f3f351493e9b9ceab35ef8836"},
    "data/ORIGINAL_ASSETS_MANIFEST.json": {"bytes": 984, "sha256": "cdc53a4dba8a2b1ed7deaca4a02e471bc524d5e36e1b8c7f2e24028399c562e3"},
}
LAYOUT = (
    ("row_ids", (3,), "int64"), ("target_hidden", (12, 128), "float32"),
    ("protect_hidden", (32, 128), "float32"), ("parent_rows", (3, 128), "float32"),
    ("v3_rows", (3, 128), "float32"), ("target_native_edited", (12, 3), "float32"),
    ("v3_teacher_edited", (12, 3), "float32"), ("protect_native_edited", (32, 3), "float32"))
SCIENCE_MODULES = {"run_kl_comparison.py", "kl_metadata.py", "kl_io.py", "kl_candidate.py",
                   "compressed_projection.py", "kl_native.py", "kl_metrics.py",
                   "greedy_loader_compat.py", "greedy_io.py"}


def typed_same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False, separators=(",", ":")) == \
           json.dumps(b, sort_keys=True, allow_nan=False, separators=(",", ":"))


def verify_source(source, freeze, counts):
    require(type(freeze) is dict and set(freeze) == {"schema", "files"} and
            freeze["schema"] == "pft.pythia-kl-source-freeze.v1", "FULL_SOURCE_FREEZE_SCHEMA")
    require(type(freeze["files"]) is dict and 1 <= len(freeze["files"]) <= 48, "SOURCE_FILE_COUNT")
    observed = {}
    for rel, pin in freeze["files"].items():
        p = Path(rel)
        require(not p.is_absolute() and ".." not in p.parts and "\\" not in rel and
                str(p) == rel and rel != "SOURCE_FREEZE.json", "SOURCE_RELATIVE_PATH")
        observed[rel] = identity(read_bound(source/p, pin, counts, 4*1024**2))
    require({"science/"+name for name in SCIENCE_MODULES}.issubset(observed), "COMPLETE_EXECUTABLE_MODULE_ROSTER")
    require({str(p.relative_to(source)) for p in (source/"science").glob("*.py")} ==
            {"science/"+name for name in SCIENCE_MODULES}, "NO_UNLISTED_SCIENCE_MODULE")
    return observed


def load_contract(source, freeze_sha, result):
    source = Path(source).resolve()
    counts = result["io"]
    raw = (source/"SOURCE_FREEZE.json").read_bytes()
    require(len(raw) <= 65536 and identity(raw)["sha256"] == freeze_sha, "FULL_SOURCE_FREEZE_IDENTITY")
    counts["source_freeze_reads"] = counts.get("source_freeze_reads", 0)+1
    counts["source_freeze_bytes"] = counts.get("source_freeze_bytes", 0)+len(raw)
    freeze = strict_json(raw)
    result["source_before"] = verify_source(source, freeze, counts)
    pins = freeze["files"]
    protocol = strict_json(read_bound(source/"SCIENTIFIC_PROTOCOL.json", pins["SCIENTIFIC_PROTOCOL.json"], counts))
    require(type(protocol) is dict and set(protocol) == {"schema", "policy", "inputs", "capsule_preparation",
            "loader_compatibility", "scope"}, "SCIENTIFIC_PROTOCOL_KEYS")
    require(protocol["schema"] == "pft.pythia-kl-comparison-protocol.v1" and typed_same(protocol["policy"], POLICY),
            "SCIENTIFIC_FIXED_POLICY")
    require(set(protocol["inputs"]) == set(FIXED_DATA) | {"data/CAPSULE.json", "data/CAPSULE_DATA.bin"},
            "INPUT_ROSTER")
    for rel, pin in FIXED_DATA.items():
        require(protocol["inputs"][rel] == pin, "FIXED_DATA_PIN")
    for rel, pin in protocol["inputs"].items():
        require(pins[rel] == pin, "DATA_SOURCE_FREEZE_PIN")
    data = {rel: read_bound(source/rel, pin, counts, 262144)
            for rel, pin in protocol["inputs"].items()}
    capsule = strict_json(data["data/CAPSULE.json"])
    binary = data["data/CAPSULE_DATA.bin"]
    texts = strict_json(data["data/RETENTION_TEXTS_V1.json"])
    software = strict_json(data["data/SOFTWARE_LOCK.json"])
    assets = strict_json(data["data/ORIGINAL_ASSETS_MANIFEST.json"])
    require(capsule["schema"] == "pft.pythia.kl-reuse-capsule.v1" and capsule["gamma"] == "5001/5000"
            and capsule["edited_rows"] == list(ROWS) and capsule["eos_id"] == 0, "CAPSULE_POLICY")
    require(capsule["old_software_lock"] == software and
            capsule["origin_pins"]["old_archive"]["sha256"] == POLICY["old_archive_sha256"] and
            capsule["origin_pins"]["old_inputs"]["sha256"] == POLICY["old_input_sha256"], "CAPSULE_OLD_BINDING")
    require(capsule["data"] == {"path": "CAPSULE_DATA.bin", **protocol["inputs"]["data/CAPSULE_DATA.bin"]}
            and len(binary) == 26296, "CAPSULE_BINARY_PIN")
    require(set(capsule["arrays"]) == {name for name, _, _ in LAYOUT}, "CAPSULE_ARRAY_ROSTER")
    offset, views = 0, {}
    for name, shape, dtype in LAYOUT:
        size = math.prod(shape)*(8 if dtype == "int64" else 4)
        payload = memoryview(binary)[offset:offset+size]
        require(capsule["arrays"][name] == {"offset": offset, "shape": list(shape), "dtype": dtype,
                                          **identity(payload)}, "CAPSULE_SEGMENT_IDENTITY")
        if dtype == "float32":
            require(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f", payload)), "CAPSULE_FINITE_F32")
        views[name] = payload
        offset += size
    require(offset == len(binary) and list(struct.unpack("<qqq", views["row_ids"])) == list(ROWS), "CAPSULE_LAYOUT_END")
    targets, expected = capsule["targets"], []
    require(len(targets) == 4, "FOUR_TARGET_SEQUENCES")
    for r in targets:
        p, y = r["prompt_ids"], r["target_ids"]
        require(r["K"] == 3 and len(y) == 3 and y[-1] == 0 and p and 0 not in p+y[:-1], "TARGET_EOS_CHAIN")
        for step, token in enumerate(y):
            expected.append({"id": r["id"]+"_step_"+str(step), "sequence_id": r["id"], "step": step,
                             "input_ids": p+y[:step], "target_id": token})
    keys = ("id", "sequence_id", "step", "input_ids", "target_id")
    require([{k:r[k] for k in keys} for r in capsule["target_prefixes"]] == expected, "TARGET_PREFIX_CHAIN_BINDING")
    protect = capsule["protected_prefixes"]
    require(len(protect) == 32 and len(expected) == 12, "OLD_PREFIX_COUNTS")
    prefixes = [r["input_ids"] for r in expected+protect]
    require(len({tuple(x) for x in prefixes}) == 44 and
            all(1 <= len(x) <= 64 and all(type(v) is int and 0 < v < V for v in x) for x in prefixes), "OLD_PREFIX_LEGALITY")
    require(sum(len(r["input_ids"]) for r in expected) == 120 and
            sum(len(r["input_ids"]) for r in protect) == 210, "OLD_POSITION_BUDGET")
    require(texts["count"] == len(texts["prefixes"]) == 32 and texts["candidate_feedback_allowed"] is False and
            texts["target_or_protection_fit_allowed"] is False and texts["lambda"] == "0", "NEW_TEXT_SCOPE")
    require([r["id"] for r in texts["prefixes"]] == ["new"+str(i).zfill(2) for i in range(1,33)]
            and all(type(r["text"]) is str and 1 <= len(r["text"]) <= 256 for r in texts["prefixes"]), "NEW_TEXT_ROSTER")
    exact_float_hex(capsule["alpha_binary64_hex"], True)
    result["metadata_admission_completed_before_numeric_imports"] = True
    return protocol, freeze, capsule, views, texts, software, assets


def tokenize_new(cache, texts, capsule, assets, tokenizer_class, result, out):
    """One explicit local-file tokenizer; no from_pretrained or fallback source."""
    counts = result["tokenizer_counts"]
    io_counts = result["io"]
    before = {}
    expected = {r["path"]: {k:r[k] for k in ("bytes", "sha256")} for r in assets["files"]}
    require(set(expected) == {"config.json", "tokenizer.json", "tokenizer_config.json"}, "TOKEN_ASSET_ROSTER")
    raw = {}
    for name, pin in expected.items():
        raw[name] = read_bound(Path(cache)/name, pin, io_counts, 4*1024**2)
        before[name] = identity(raw[name])
    config, tc = strict_json(raw["config.json"]), strict_json(raw["tokenizer_config.json"])
    require(config["model_type"] == "gpt_neox" and config["hidden_size"] == 128 and config["vocab_size"] == V
            and config["tie_word_embeddings"] is False and config["eos_token_id"] == 0, "TOKEN_MODEL_CONFIG")
    require(all(tc.get(k, False) is False for k in ("add_prefix_space", "add_bos_token", "add_eos_token")), "TOKEN_SPECIAL_PREFIX")
    def special(value):
        if type(value) is dict:
            require(type(value.get("content")) is str, "SPECIAL_TOKEN_CONTENT")
            return value["content"]
        require(value is None or type(value) is str, "SPECIAL_TOKEN_TYPE")
        return value
    kwargs = {k:special(tc.get(k)) for k in ("unk_token", "bos_token", "eos_token", "pad_token")}
    counts["init_attempted"] += 1
    tokenizer = tokenizer_class(tokenizer_file=str(Path(cache)/"tokenizer.json"), add_prefix_space=False,
        add_bos_token=False, add_eos_token=False, clean_up_tokenization_spaces=False, **kwargs)
    counts["init_returned"] += 1
    require(type(tokenizer) is tokenizer_class and getattr(tokenizer, "is_fast", None) is True and
            tokenizer.eos_token_id == 0, "TOKENIZER_ACTUAL_CLASS_EOS")
    counts["init_validated"] += 1
    seen = {tuple(r["input_ids"]) for r in capsule["target_prefixes"]+capsule["protected_prefixes"]}
    frozen = {"schema": "pft.pythia-kl-new-retention-inputs.v1", "scope": "32 fixed synthetic comparison prefixes only",
              "candidate_feedback_used": False, "original_prefix_count": 44, "prefixes": [],
              "tokenizer_asset_identities": before, "eos_id": 0}
    result["tokenizer_partial_inputs"] = frozen["prefixes"]
    for row in texts["prefixes"]:
        counts["encode_attempted"] += 1
        ids = tokenizer.encode(row["text"], add_special_tokens=False)
        counts["encode_returned"] += 1
        require(type(ids) is list and 1 <= len(ids) <= 64 and all(type(i) is int and 0 < i < V for i in ids),
                "NEW_PREFIX_TOKEN_CONTRACT")
        counts["encode_validated"] += 1
        counts["decode_attempted"] += 1
        decoded = tokenizer.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False)
        counts["decode_returned"] += 1
        require(decoded == row["text"], "NEW_PREFIX_TEXT_ROUNDTRIP")
        counts["decode_validated"] += 1
        require(tuple(ids) not in seen, "NEW_PREFIX_OLD_OR_NEW_OVERLAP")
        seen.add(tuple(ids))
        frozen["prefixes"].append({**row, "input_ids": ids})
    require(len(seen) == 76 and counts["encode_validated"] == counts["decode_validated"] == 32, "TOKEN_ACTION_COVERAGE")
    total = sum(len(r["input_ids"]) for r in frozen["prefixes"])
    require(32 <= total <= 2048 and 450+3*total <= 6594, "ACTUAL_POSITION_CAP")
    frozen.update(S=total, exact_forward_position_upper_bound=450+3*total,
                  tokenizer_counts=dict(counts), model_instances_before_freeze=0, forwards_before_freeze=0)
    after = {name:identity(read_bound(Path(cache)/name, pin, io_counts, 4*1024**2)) for name,pin in expected.items()}
    require(before == after, "TOKEN_ASSETS_CHANGED")
    record = write_json(Path(out)/"RETENTION_INPUTS.json", frozen, io_counts, 65536)
    result["new_inputs_before_model"] = {"identity": record, "S": total, "position_cap": 450+3*total,
                                       "tokenizer_asset_before": before, "tokenizer_asset_after": after}
    return frozen, record

