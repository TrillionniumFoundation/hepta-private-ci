"""Strict train-only paired future-loss contract; no scoring or file access."""
from dataclasses import dataclass
from fractions import Fraction
import copy

from shared_capture_conditional_data_v1.bank_contract import BANK, BANK_MANIFEST
from shared_capture_conditional_selector_v1.return_contract import (
    FEATURE_SPEC, canonical, digest, sha, unpack_loss, validate_features)
from .future_contract import SCORE_SPEC
from .future_catalog import catalog_identity

TRAIN_CAPTURES = tuple(BANK["splits"]["train"])
DATASET_SHA = BANK_MANIFEST["sha256"]
MODES = ("learned", "persistence")
FEATURE_DIGEST, SCORE_DIGEST = digest(FEATURE_SPEC), digest(SCORE_SPEC)
ROW_KEYS = {"schema", "capture_id", "split", "window_start", "past_rgb_sha256",
    "future_rgb_sha256", "model_family_generation", "features", "feature_schema_digest",
    "score_rule_digest", "loss_bits", "output_identities", "evidence", "complete"}
BANK_KEYS = {"schema", "dataset_manifest_sha256", "model_family_generation",
    "collector_source_freeze_sha256", "scorer_source_freeze_sha256",
    "contract_source_sha256", "feature_schema_digest", "score_rule_digest",
    "portfolio_catalog_digest", "rows"}
EVIDENCE_KEYS = {"trace_sha256", "execution_bindings_sha256", "output_commit_receipt_sha256"}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def tick(work, name):
    work[name] = work.get(name, 0) + 1

def fresh_work():
    return dict(bank_validations_attempted=0, bank_validations_completed=0,
        row_validations_attempted=0, row_validations_completed=0,
        loss_words_attempted=0, loss_words_completed=0, condition_attempts=0,
        condition_completed=0, support_row_checks=0, terminal_calls_attempted=0,
        terminal_calls_completed=0, terminal_atoms_attempted=0, terminal_atoms_completed=0,
        private_witness_calls=0, law_validations_attempted=0, law_validations_completed=0,
        pairing_attempts=0, pairing_completed=0, bank_assembly_attempts=0,
        bank_assembly_completed=0, catalog_builds=0, graph_attempts=0, graph_completed=0)

@dataclass(frozen=True)
class FutureRow:
    capture_id: str
    past_rgb_sha256: str
    future_rgb_sha256: str
    features: tuple
    loss_words: tuple
    losses: tuple
    row_digest: str

    @property
    def cell(self):
        return self.features[2]

    def private_witness(self):
        return dict(capture_id=self.capture_id, past_rgb_sha256=self.past_rgb_sha256,
            future_rgb_sha256=self.future_rgb_sha256, features=list(self.features),
            row_digest=self.row_digest,
            loss_bits={mode:dict(image_mse=words[0], video_frame_mse=list(words[1:]))
                       for mode, words in zip(MODES, self.loss_words)})

def validate_row(value, model_generation, work):
    tick(work, "row_validations_attempted")
    require(type(value) is dict and set(value) == ROW_KEYS, "new paired future row fields")
    row = copy.deepcopy(value)
    require(row["schema"] == "hepta.paired-future-scored-row.v1" and row["complete"] is True
        and row["split"] == "train" and type(row["window_start"]) is int
        and row["window_start"] == 0 and type(row["capture_id"]) is str
        and row["capture_id"] in TRAIN_CAPTURES, "complete original train capture/window")
    for name in ("past_rgb_sha256", "future_rgb_sha256", "model_family_generation",
                 "feature_schema_digest", "score_rule_digest"):
        sha(row[name], name)
    require(row["model_family_generation"] == model_generation and
        row["feature_schema_digest"] == FEATURE_DIGEST and
        row["score_rule_digest"] == SCORE_DIGEST, "new task and frozen model provenance")
    validate_features(row["features"])
    for name in ("loss_bits", "output_identities", "evidence"):
        require(type(row[name]) is dict and set(row[name]) == set(MODES),
                "both complete counterfactual modes: " + name)
    words_by_mode, values_by_mode = [], []
    for mode in MODES:
        bits = row["loss_bits"][mode]
        require(type(bits) is dict and set(bits) == {"image_mse", "video_frame_mse"} and
                type(bits["video_frame_mse"]) is list and len(bits["video_frame_mse"]) == 4,
                "paired image future4 plus four video future losses")
        words, values = (bits["image_mse"], *bits["video_frame_mse"]), []
        for word in words:
            tick(work, "loss_words_attempted")
            values.append(Fraction.from_float(unpack_loss(word)))
            tick(work, "loss_words_completed")
        words_by_mode.append(tuple(words))
        values_by_mode.append(tuple(values))
        out = row["output_identities"][mode]
        require(type(out) is dict and set(out) == {"bytes", "sha256"} and
                type(out["bytes"]) is int and out["bytes"] == 52288,
                "full image plus four video emission bytes per mode")
        sha(out["sha256"], "bound full-mode output")
        evidence = row["evidence"][mode]
        require(type(evidence) is dict and set(evidence) == EVIDENCE_KEYS,
                "external collector evidence identities")
        for name in EVIDENCE_KEYS:
            sha(evidence[name], mode + "." + name)
    features = tuple(row["features"][k] for k in ("last_rgb_sum", "temporal_abs_sum", "cell"))
    result = FutureRow(row["capture_id"], row["past_rgb_sha256"], row["future_rgb_sha256"],
        features, tuple(words_by_mode), tuple(values_by_mode), digest(row))
    tick(work, "row_validations_completed")
    return result

def validate_training_bank(bank, model_generation, collector_sha, scorer_sha, contract_sha, work):
    tick(work, "bank_validations_attempted")
    require(type(bank) is dict and set(bank) == BANK_KEYS, "new paired future bank only")
    frozen = copy.deepcopy(bank)
    require(len(canonical(frozen)) <= 1_048_576, "bounded explicit train bank")
    require(frozen["schema"] == "hepta.paired-future-training-bank.v1",
            "legacy image-point bank is incompatible")
    tick(work, "catalog_builds")
    expected = dict(dataset_manifest_sha256=DATASET_SHA, model_family_generation=model_generation,
        collector_source_freeze_sha256=collector_sha, scorer_source_freeze_sha256=scorer_sha,
        contract_source_sha256=contract_sha, feature_schema_digest=FEATURE_DIGEST,
        score_rule_digest=SCORE_DIGEST, portfolio_catalog_digest=catalog_identity())
    for name, value in expected.items():
        sha(value, "externally bound provenance " + name)
        require(frozen[name] == value, "paired bank provenance: " + name)
    require(type(frozen["rows"]) is list and len(frozen["rows"]) == len(TRAIN_CAPTURES) == 21,
            "exact original 21 train captures; never silently filter heldout")
    rows = tuple(validate_row(row, model_generation, work) for row in frozen["rows"])
    require(tuple(row.capture_id for row in rows) == TRAIN_CAPTURES,
            "exact train order without duplication or split leakage")
    tick(work, "bank_validations_completed")
    return rows, digest(frozen)
