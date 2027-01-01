"""One fixed tokenizer pass and syntactic exposure screen, before any model."""
from pathlib import Path
import retention64_inputs as I


def tokenize_and_screen(paths, token_config_raw, fixture, exposure, tokenizer_class, result, out):
    counts = result["tokenizer_counts"]
    trace = {"status": "entered", "prior_records": 0, "prior_unique": 0,
             "prior_ngrams_examined": 0, "prefix_pair_checks": 0,
             "new_ngram_checks": 0, "new_validated": 0, "conflicts": [],
             "semantic_novelty_proved": False, "training_corpus_novelty_proved": False}
    result["leakage"] = trace
    rows = []
    result["tokenizer_partial_inputs"] = rows
    I.require(all(x == 0 for x in result["load_counts"].values()) and
              result["forward_counts"]["attempted"] == 0, "TOKEN_STAGE_BEFORE_MODEL")
    try:
        prior = {}
        for record in exposure["records"]:
            ids = record["input_ids"]
            I.require(type(ids) is list and 1 <= len(ids) <= 64 and
                      all(type(x) is int and 0 < x < I.V for x in ids), "PRIOR_TOKEN_SHAPE")
            trace["prior_records"] += 1
            prior.setdefault(tuple(ids), {"source": record["source"], "call_id": record["call_id"]})
        I.require(trace["prior_records"] == 240 and len(prior) == 76, "PRIOR_TOKEN_ROSTER")
        trace["prior_unique"] = len(prior)
        prior_grams = set()
        for ids in prior:
            for start in range(max(0, len(ids)-7)):
                prior_grams.add(ids[start:start+8])
                trace["prior_ngrams_examined"] += 1
        tc = I.parse(token_config_raw)
        I.require(all(tc.get(k, False) is False for k in
                      ("add_prefix_space", "add_bos_token", "add_eos_token")), "TOKEN_SPECIAL_RULE")
        def special(value):
            if type(value) is dict:
                I.require(type(value.get("content")) is str, "SPECIAL_TOKEN_CONTENT")
                return value["content"]
            I.require(value is None or type(value) is str, "SPECIAL_TOKEN_TYPE")
            return value
        kwargs = {key: special(tc.get(key)) for key in
                  ("unk_token", "bos_token", "eos_token", "pad_token")}
        counts["init_attempted"] += 1
        tokenizer = tokenizer_class(tokenizer_file=str(paths["tokenizer"]), add_prefix_space=False,
            add_bos_token=False, add_eos_token=False, clean_up_tokenization_spaces=False, **kwargs)
        counts["init_returned"] += 1
        I.require(type(tokenizer) is tokenizer_class and getattr(tokenizer, "is_fast", None) is True and
                  tokenizer.eos_token_id == 0, "TOKENIZER_CLASS_EOS")
        counts["init_validated"] += 1
        new_seen, new_grams = {}, set()
        for item in fixture["prefixes"]:
            I.require(type(item["text"]) is str and item["text"].isascii() and
                      1 <= len(item["text"].encode("ascii")) <= 512, "FIXED_TEXT_BOUND")
            counts["encode_attempted"] += 1
            ids = tokenizer.encode(item["text"], add_special_tokens=False)
            counts["encode_returned"] += 1
            I.require(type(ids) is list and 8 <= len(ids) <= 32 and
                      all(type(x) is int and 0 < x < I.V for x in ids), "NEW_TOKEN_LENGTH_OR_ID")
            counts["encode_validated"] += 1
            counts["decode_attempted"] += 1
            decoded = tokenizer.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False)
            counts["decode_returned"] += 1
            I.require(decoded == item["text"], "TOKEN_EXACT_TEXT_ROUNDTRIP")
            counts["decode_validated"] += 1
            row = {**item, "input_ids": ids, "overlap_checks_passed": False}
            rows.append(row)
            key = tuple(ids)
            if key in prior or key in new_seen:
                trace["conflicts"].append({"id": item["id"], "kind": "exact_tokens"})
                raise ValueError("NEW_OR_PRIOR_EXACT_TOKEN_OVERLAP")
            for other in list(prior) + list(new_seen):
                trace["prefix_pair_checks"] += 1
                I.require(trace["prefix_pair_checks"] <= 16000, "PREFIX_WORK_CAP")
                length = min(len(key), len(other))
                if length >= 4 and key[:length] == other[:length]:
                    trace["conflicts"].append({"id": item["id"], "kind": "whole_prefix", "tokens": length})
                    raise ValueError("NEW_OR_PRIOR_WHOLE_PREFIX_OVERLAP")
            grams = [key[start:start+8] for start in range(len(key)-7)]
            for gram in grams:
                trace["new_ngram_checks"] += 1
                if gram in prior_grams or gram in new_grams:
                    trace["conflicts"].append({"id": item["id"], "kind": "shared_eight_token_window"})
                    raise ValueError("NEW_OR_PRIOR_EIGHT_TOKEN_OVERLAP")
            new_seen[key] = item["id"]
            new_grams.update(grams)
            row["overlap_checks_passed"] = True
            trace["new_validated"] += 1
        I.require(len(rows) == trace["new_validated"] == 64 and
                  counts["encode_validated"] == counts["decode_validated"] == 64, "ALL_NEW_INPUTS")
        total = sum(len(r["input_ids"]) for r in rows)
        I.require(512 <= total <= 2048 and 2*total <= 4096, "PAIRED_POSITION_BUDGET")
        frozen = {"schema": "pft.joint76.retention64.token-inputs.v1",
                  "prefixes": rows, "S": total, "complete_forwards": 128,
                  "complete_positions": 2*total, "tokenizer_counts": dict(counts),
                  "prior_exposure_records": 240, "prior_unique_prefixes": 76,
                  "candidate_outputs_used": False, "independent_probability_sample": False,
                  "model_instances_before_freeze": 0, "model_forwards_before_freeze": 0}
        after = {}
        for name in ("tokenizer", "tokenizer_config"):
            after[name] = I.identity(I.read_bound(paths[name], I.ASSETS[name], result["io"]))
            I.require(after[name] == result["input_before"][name], "TOKEN_ASSET_CHANGED")
        result["tokenizer_assets_after"] = after
        record = I.write_bound(Path(out)/"RETENTION_INPUTS.json", frozen, result["io"], 65536)
        trace["status"] = "passed"
        result["new_inputs_before_model"] = {"identity": record, "S": total, "complete_positions": 2*total}
        result["leakage_record"] = I.write_bound(Path(out)/"LEAKAGE_REPORT.json", trace, result["io"], 65536)
        return frozen
    except Exception as error:
        trace["status"] = "failed"
        trace["error_type"] = type(error).__name__
        trace["error"] = str(error)[:2048]
        raise
