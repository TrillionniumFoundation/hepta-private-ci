"""Pair two already scored full plans; no output generation or target access."""
import copy
from fractions import Fraction

from shared_capture_conditional_selector_v1.return_contract import (
    digest, sha, unpack_loss, validate_features)
from .future_bank import (DATASET_SHA, FEATURE_DIGEST, SCORE_DIGEST, MODES,
    fresh_work, require, tick, validate_row, validate_training_bank)
from .future_catalog import all_plans, catalog_identity

META_KEYS = {"capture_id", "split", "window_start", "past_rgb_sha256",
             "future_rgb_sha256", "features"}
SCORE_KEYS = {"schema", "score_rule_digest", "selected_plan_digest", "future_identity",
    "output_identity", "image_target_frame", "video_target_frames", "loss_bits",
    "terminal_before_any_integer_quantization", "neural_calls", "inverse_roots",
    "owner_adoption_authority", "owner_commit_must_be_checked_by_caller",
    "future_loss_is_not_assumed_zero"}
BIND_KEYS = {"schema", "capture_id", "split", "window_start", "past_rgb_sha256",
    "model_family_generation", "selected_plan_digest", "output_identity",
    "output_commit_receipt_sha256", "trace_sha256"}


def pair_full_scores(meta, scores, execution_bindings, model_generation, work=None):
    """The caller must authenticate execution bindings and commit receipts."""
    meter = fresh_work() if work is None else work
    tick(meter, "pairing_attempts")
    require(type(meta) is dict and set(meta) == META_KEYS, "explicit one-capture metadata")
    require(type(scores) is dict and set(scores) == set(MODES) and
            type(execution_bindings) is dict and set(execution_bindings) == set(MODES),
            "both independently committed full-mode runs")
    sha(model_generation, "frozen common model generation")
    for name in ("past_rgb_sha256", "future_rgb_sha256"):
        sha(meta[name], name)
    validate_features(meta["features"])
    tick(meter, "catalog_builds")
    plans = {p["key"]: p for p in all_plans()}
    losses, identities, evidence = {}, {}, {}
    for mode in MODES:
        score, binding = copy.deepcopy(scores[mode]), copy.deepcopy(execution_bindings[mode])
        require(type(score) is dict and set(score) == SCORE_KEYS,
                "complete new future score, not old reconstruction score")
        plan_digest = digest(plans[mode+"_"+mode+"_video4"])
        require(score["schema"] == "hepta.paired-future-output-score.v1" and
                score["score_rule_digest"] == SCORE_DIGEST and
                score["selected_plan_digest"] == plan_digest,
                "same-mode complete future plan identity")
        require(type(score["image_target_frame"]) is int and score["image_target_frame"] == 4
                and type(score["video_target_frames"]) is list
                and all(type(x) is int for x in score["video_target_frames"])
                and score["video_target_frames"] == [4, 5, 6, 7], "future target clock")
        require(type(score["future_identity"]) is dict and
                score["future_identity"] == {"bytes":12288, "sha256":meta["future_rgb_sha256"]}
                and type(score["future_identity"]["bytes"]) is int,
                "paired same-capture four future frames")
        require(type(score["output_identity"]) is dict and
                set(score["output_identity"]) == {"bytes", "sha256"} and
                type(score["output_identity"]["bytes"]) is int and
                score["output_identity"]["bytes"] == 52288, "complete emitted bytes")
        sha(score["output_identity"]["sha256"], "full output identity")
        require(type(score["neural_calls"]) is int and score["neural_calls"] == 0 and
                type(score["inverse_roots"]) is int and score["inverse_roots"] == 0 and
                score["owner_adoption_authority"] is False and
                score["owner_commit_must_be_checked_by_caller"] is True and
                score["future_loss_is_not_assumed_zero"] is True, "scorer scope only")
        bits = score["loss_bits"]
        require(type(bits) is dict and set(bits) == {"image_mse", "video_frame_mse"} and
                type(bits["video_frame_mse"]) is list and len(bits["video_frame_mse"]) == 4,
                "five actual future losses; no missing prefix imputation")
        exact = []
        for word in (bits["image_mse"], *bits["video_frame_mse"]):
            tick(meter, "loss_words_attempted")
            exact.append(Fraction.from_float(unpack_loss(word)))
            tick(meter, "loss_words_completed")
        terminal = -exact[0]/2-sum(exact[1:], Fraction())/8
        require(score["terminal_before_any_integer_quantization"] ==
                {"numerator":str(terminal.numerator), "denominator":str(terminal.denominator)},
                "score terminal matches the original five loss words")
        require(type(binding) is dict and set(binding) == BIND_KEYS,
                "explicit execution-to-score association")
        expected = dict(schema="hepta.paired-future-full-execution-binding.v1",
            capture_id=meta["capture_id"], split=meta["split"], window_start=meta["window_start"],
            past_rgb_sha256=meta["past_rgb_sha256"], model_family_generation=model_generation,
            selected_plan_digest=plan_digest, output_identity=score["output_identity"])
        require(all(binding[k] == value for k, value in expected.items()) and
                type(binding["window_start"]) is int, "capture/model/output pairing")
        for name in ("output_commit_receipt_sha256", "trace_sha256"):
            sha(binding[name], name)
        losses[mode], identities[mode] = bits, score["output_identity"]
        evidence[mode] = dict(trace_sha256=binding["trace_sha256"],
            execution_bindings_sha256=digest(binding),
            output_commit_receipt_sha256=binding["output_commit_receipt_sha256"])
    row = dict(schema="hepta.paired-future-scored-row.v1", **copy.deepcopy(meta),
        model_family_generation=model_generation, feature_schema_digest=FEATURE_DIGEST,
        score_rule_digest=SCORE_DIGEST, loss_bits=losses, output_identities=identities,
        evidence=evidence, complete=True)
    validate_row(row, model_generation, meter)
    tick(meter, "pairing_completed")
    return row


def assemble_training_bank(rows, model_generation, collector_sha256, scorer_sha256,
                           contract_source_sha256, work=None):
    """Exactly 21 ordered train captures; heldout rows cause rejection."""
    meter = fresh_work() if work is None else work
    tick(meter, "bank_assembly_attempts")
    tick(meter, "catalog_builds")
    bank = dict(schema="hepta.paired-future-training-bank.v1",
        dataset_manifest_sha256=DATASET_SHA, model_family_generation=model_generation,
        collector_source_freeze_sha256=collector_sha256,
        scorer_source_freeze_sha256=scorer_sha256, contract_source_sha256=contract_source_sha256,
        feature_schema_digest=FEATURE_DIGEST, score_rule_digest=SCORE_DIGEST,
        portfolio_catalog_digest=catalog_identity(), rows=copy.deepcopy(rows))
    validate_training_bank(bank, model_generation, collector_sha256, scorer_sha256,
                           contract_source_sha256, meter)
    tick(meter, "bank_assembly_completed")
    return bank
