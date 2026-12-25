"""Bind pinned tokenizer bytes, complete ASCII table and live preflight receipts."""
import json

from freeze_decisions import MODEL_REVISION, need, sha
from .raw_validation import EOS_IDS, TOKENIZER_FILES, reconstruct_token_bytes


def validate_normalizer_observations(observations):
    expected = {"configuration": {"type": "NFC"}, "domain": "U+0000..U+007F", "empty_string_checks": 1,
        "ascii_singleton_checks": 128, "ascii_ordered_pair_checks": 16384, "bounded_ascii_sequence_checks": 4,
        "maximum_observed_sequence_length": 128, "general_unicode_concatenation_claim": False}
    need(all(observations[key] == value for key, value in expected.items()), "live backend NFC ASCII fixed-point observations")


def validate_tokenizer(root, values, identities):
    documents, expected_files = {}, {}
    for name, original in (("tokenizer.json", "TOKENIZER_ORIGINAL.json"), ("tokenizer_config.json", "TOKENIZER_CONFIG_ORIGINAL.json")):
        size, digest = TOKENIZER_FILES[name]
        need((identities[original]["bytes"], identities[original]["sha256"]) == (size, digest), "pinned original tokenizer " + name)
        documents[name] = json.loads((root / original).read_bytes())
        expected_files[name] = {"bytes": size, "sha256": digest}
    definition = documents["tokenizer.json"]
    need(definition.get("normalizer") == {"type": "NFC"}, "actual pinned tokenizer has the exact NFC normalizer")
    table = reconstruct_token_bytes(definition)
    document, admission = values["TOKEN_BYTES.json"], values["TOKENIZER_ADMISSION.json"]
    need(admission["definition"]["normalizer"] == definition["normalizer"], "live receipt retains exact original NFC configuration")
    need(document["schema"] == "hepta.ndu.accepted-ascii-token-table.v1" and document["model_revision"] == MODEL_REVISION, "token table revision/schema")
    need(document["tokenizer_files"] == expected_files == admission["files"], "token table/receipt original files")
    specials = document["live_special_token_ids"]
    added_ids = {row["id"] for row in definition["added_tokens"]}
    registered = {row["id"] for row in definition["added_tokens"] if row["special"]}
    need(specials == sorted(set(specials)) and all(type(token) is int for token in specials)
         and set(EOS_IDS) <= set(specials) <= registered <= added_ids, "live special token roles")
    excluded = sorted(set(specials) | added_ids)
    need(document["excluded_added_or_special_ids"] == excluded == admission["definition"]["excluded_added_ids"], "excluded token IDs")
    contract = {"decoder": definition["decoder"], "normalizer": definition.get("normalizer"),
                "model_type": definition["model"]["type"], "vocab": definition["model"]["vocab"],
                "added_tokens": sorted(definition["added_tokens"], key=lambda row: row["id"]), "special_ids": specials}
    contract_sha = sha(json.dumps(contract, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())
    need(contract_sha == document["tokenizer_contract_sha256"] == admission["definition"]["contract_sha256"], "independently reconstructed tokenizer contract")
    entries = document["ordinary_entries"]
    need(entries == [[token, payload.decode("ascii")] for token, payload in sorted(table.items())], "entire independently reconstructed token table")
    need(document["eos_token_ids"] == admission["eos_token_ids"] == list(EOS_IDS), "terminal EOS identities")
    need(admission["schema"] == "hepta.ndu.live-ascii-tokenizer-admission.v1" and admission["passed"] is True
         and admission["model_calls"] == 0, "live pre-generation tokenizer admission")
    validate_normalizer_observations(admission["normalizer_observations"])
    need(admission["libraries"] == {"transformers": "4.51.3", "tokenizers": "0.21.4"}, "pinned tokenizer versions")
    need(admission["definition"]["admitted_ascii_tokens"] == len(table) and admission["definition"]["one_byte_coverage_count"] == 94,
         "complete ASCII definition counts")
    observations = admission["observations"]
    need(observations["single_token_checks"] == len(table) and observations["one_byte_ordered_pair_checks"] == 94**2
         and observations["terminal_eos_checks"] == 2 and observations["all_token_concatenation_groups"] > 0, "live decoding observation counts")
    return table, contract_sha


def validate_processor(values, packets):
    preflight, runtime = values["PROCESSOR_PREFLIGHT.json"], values["RUN_MANIFEST.json"]
    need(preflight["schema"] == "hepta.ndu.actual-processor-preflight.v1" and preflight["passed"] is True, "actual processor preflight")
    need(all(preflight[key] == 0 for key in ("model_generate_calls", "model_weight_loads", "gpu_tensor_calls"))
         and runtime["preflight_model_generate_calls"] == 0, "CPU synthetic preflight scope")
    expected = [{"mask_sha256": packet["input_sha256"], "input_bytes": packet["input_bytes"],
                 "maximum_new_tokens": packet["input_bytes"] + 1} for packet in packets]
    need(preflight["admitted_input_masks"] == expected, "all frozen masks preflighted")
    guard = preflight["model_default_merge_guard"]
    need(guard["use_model_defaults"] is False and guard["model_instantiated"] is False
         and guard["isolated_configuration_equals_requested"] is True, "actual upstream model-default isolation")
    need(guard["positive_control_inherited_fields"] == ["suppress_tokens", "stop_strings", "min_p", "renormalize_logits"], "configuration merge positive control")
    configurations = preflight["generation_configurations_by_maximum_tokens"]
    need(configurations == runtime["effective_generation_configurations"]
         and set(configurations) == {str(packet["input_bytes"] + 1) for packet in packets}, "all actual generation configurations")
    required = {"do_sample": True, "temperature": 0.7, "top_k": 20, "top_p": 0.8, "num_beams": 1,
                "num_beam_groups": 1, "num_return_sequences": 1, "eos_token_id": list(EOS_IDS),
                "min_length": 0, "min_new_tokens": 0, "no_repeat_ngram_size": 0, "repetition_penalty": 1.0,
                "return_dict_in_generate": True, "output_scores": True, "output_logits": False,
                "renormalize_logits": False, "remove_invalid_values": False, "token_healing": False,
                "min_p": None, "typical_p": 1.0, "epsilon_cutoff": 0.0, "eta_cutoff": 0.0}
    for limit, configuration in configurations.items():
        need(configuration["max_new_tokens"] == int(limit) and all(configuration[key] == value for key, value in required.items()), "fixed sampling semantics")
        need(all(configuration.get(key) is None for key in ("forced_bos_token_id", "forced_eos_token_id", "forced_decoder_ids",
            "bad_words_ids", "force_words_ids", "constraints", "suppress_tokens", "begin_suppress_tokens", "sequence_bias",
            "stop_strings", "max_time", "watermarking_config", "guidance_scale", "penalty_alpha", "dola_layers", "prompt_lookup_num_tokens")), "no extra stop/force/filter mechanisms")
    need(preflight["negative_rejections"] == 5 and preflight["processor_positions_checked"] == 75, "complete live CPU boundary checks")
