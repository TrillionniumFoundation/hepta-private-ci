"""Strict software-outcome panels and encoder-bound retention checkpoints.

Metadata commits the producer's claims; it does not authenticate a model run or
external outcome. Those original receipts remain the source owner's obligation.
Routing uses public context, never task_id, fault names, or private target labels.
"""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re

import numpy as np

from .retention import RetentionBank
from .retention_controls import Monolith
from .semantic import SemanticBinding, _frozen


CONTEXTS = ("numeric", "sequence", "text")
FIELDS = {
    "schema",
    "task_id",
    "source_group",
    "split",
    "context",
    "encoder_identity",
    "feature_operation_id",
    "evidence_sha256",
    "features",
    "target",
    "outcome_operation_id",
}
ENCODER_FIELDS = {
    "model_repository",
    "model_revision",
    "weight_files",
    "tokenizer_sha256",
    "prompt_template_sha256",
    "hidden_layer",
    "normalization",
    "backend_sha256",
}


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON field")
        value[key] = item
    return value


def identifier(value):
    return (
        isinstance(value, str)
        and 1 <= len(value.encode()) <= 256
        and all(ord(c) >= 32 for c in value)
    )


def digest(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-f]{64}", value)
        and value != "0" * 64
    )


def validate_encoder(value):
    if type(value) is not dict or set(value) != ENCODER_FIELDS:
        raise ValueError("complete versioned encoder identity required")
    if (
        not identifier(value["model_repository"])
        or not isinstance(value["model_revision"], str)
        or not re.fullmatch(r"[0-9a-f]{40}", value["model_revision"])
    ):
        raise ValueError("repository and immutable model revision required")
    weights = value["weight_files"]
    if (
        type(weights) is not dict
        or not 1 <= len(weights) <= 128
        or any(
            not identifier(name) or not name.endswith(".safetensors") or not digest(pin)
            for name, pin in weights.items()
        )
    ):
        raise ValueError("actual safetensors file commitments required")
    if not digest(value["tokenizer_sha256"]) or not digest(
        value["prompt_template_sha256"]
    ):
        raise ValueError(
            "tokenizer mapping and public-view template commitments required"
        )
    if not digest(value["backend_sha256"]):
        raise ValueError(
            "execution backend and feature-extraction implementation commitment required"
        )
    if (
        type(value["hidden_layer"]) is not int
        or not -128 <= value["hidden_layer"] <= 1024
    ):
        raise ValueError("explicit bounded hidden layer required")
    if not identifier(value["normalization"]):
        raise ValueError("explicit normalization convention required")
    return canonical(value).decode()


@dataclass(frozen=True)
class SoftwareRecord:
    task_id: str
    source_group: str
    context: str
    feature_operation_id: str
    evidence_sha256: str
    outcome_operation_id: str
    features: tuple
    target: float


@dataclass(frozen=True)
class SoftwarePanel:
    split: str
    encoder_json: str
    width: int
    records: tuple
    file_sha256: str

    @property
    def source_groups(self):
        return frozenset(row.source_group for row in self.records)

    def arrays(self):
        result = {}
        for context in CONTEXTS:
            rows = [r for r in self.records if r.context == context]
            if rows:
                result[context] = (
                    _frozen([r.features for r in rows]),
                    _frozen([[r.target] for r in rows]),
                )
        return result


def load_software_panel(path, *, expected_split):
    """Read one training/development file; reject mixed or confirmation files."""
    if expected_split not in ("train", "development"):
        raise ValueError(
            "confirmation is evaluator-only and cannot enter this importer"
        )
    records, encoder_json, width, seen = [], None, None, set()
    file_hash, total = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        while raw := stream.readline(262145):
            total += len(raw)
            file_hash.update(raw)
            if len(raw) > 262144 or total > 64 * 1024 * 1024 or len(records) >= 4096:
                raise ValueError("software panel resource envelope exceeded")
            row = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
            if (
                type(row) is not dict
                or set(row) != FIELDS
                or row["schema"] != "hepta.software-feature.v1"
            ):
                raise ValueError("strict software feature v1 record required")
            if row["split"] != expected_split:
                raise ValueError(
                    "mixed split or confirmation data refused before training"
                )
            if (
                row["context"] not in CONTEXTS
                or any(
                    not identifier(row[k])
                    for k in (
                        "task_id",
                        "source_group",
                        "feature_operation_id",
                        "outcome_operation_id",
                    )
                )
                or not digest(row["evidence_sha256"])
            ):
                raise ValueError(
                    "public context and original operation/evidence identities required"
                )
            identity = validate_encoder(row["encoder_identity"])
            features, target = row["features"], row["target"]
            if (
                type(features) is not list
                or not 1 <= len(features) <= 1024
                or any(
                    type(v) not in (int, float) or not np.isfinite(v) for v in features
                )
            ):
                raise ValueError(
                    "bounded finite numeric features required; no implicit projection"
                )
            if (
                type(target) is not list
                or len(target) != 1
                or type(target[0]) not in (int, float)
                or target[0] not in (0, 1)
            ):
                raise ValueError("target must be one observed binary goal_error")
            if encoder_json is not None and (
                identity != encoder_json or width != len(features)
            ):
                raise ValueError("mixed feature basis or width refused")
            encoder_json, width = identity, len(features)
            for field in ("feature_operation_id", "outcome_operation_id"):
                key = field, row[field]
                if key in seen:
                    raise ValueError(
                        "replayed operation must not count as a new training row"
                    )
                seen.add(key)
            records.append(
                SoftwareRecord(
                    *(
                        row[k]
                        for k in (
                            "task_id",
                            "source_group",
                            "context",
                            "feature_operation_id",
                            "evidence_sha256",
                            "outcome_operation_id",
                        )
                    ),
                    tuple(map(float, features)),
                    float(target[0]),
                )
            )
    if not records:
        raise ValueError("empty software feature panel")
    return SoftwarePanel(
        expected_split, encoder_json, width, tuple(records), file_hash.hexdigest()
    )


def admit_training_pair(train, development):
    if train.split != "train" or development.split != "development":
        raise ValueError("distinct train and development panels required")
    if (train.encoder_json, train.width) != (
        development.encoder_json,
        development.width,
    ):
        raise ValueError("training and development feature identities differ")
    if train.source_groups & development.source_groups:
        raise ValueError("program-template/source groups cross splits")
    for field in ("feature_operation_id", "outcome_operation_id"):
        if {getattr(r, field) for r in train.records} & {
            getattr(r, field) for r in development.records
        }:
            raise ValueError("original operation reused across splits")
    if set(train.arrays()) != set(development.arrays()):
        raise ValueError("every training context needs a distinct development panel")
    return train.arrays(), development.arrays()


class BoundSoftwareBank:
    """Bind reusable numeric weights to one measured encoder and goal_error semantics."""

    def __init__(self, bank, encoder_identity):
        if type(bank) not in (RetentionBank, Monolith) or any(
            t not in CONTEXTS for t in bank.tasks
        ):
            raise ValueError(
                "supported retention family with public software contexts required"
            )
        self.bank = bank
        self.encoder_json = validate_encoder(encoder_identity)

    @property
    def model_kind(self):
        return "factor" if isinstance(self.bank, RetentionBank) else "monolith"

    @property
    def tasks(self):
        return self.bank.tasks

    @property
    def parameters(self):
        return self.bank.parameters

    @property
    def digest(self):
        return sha256(
            dict(
                schema="hepta.software-retention-binding.v1",
                weights=self.bank.digest,
                model_kind=self.model_kind,
                encoder=json.loads(self.encoder_json),
                target="goal_error",
                arithmetic="input values converted to fp64; no projection or whitening",
            )
        )

    @property
    def semantic_binding(self):
        identity = json.loads(self.encoder_json)
        return SemanticBinding(
            base=sha256([identity["model_repository"], identity["model_revision"]]),
            model=sha256(identity["weight_files"]),
            encoder=sha256(identity),
            tokenizer=identity["tokenizer_sha256"],
            numeric_profile=sha256("retention-fp64-from-committed-features-v1"),
        )

    def head(self, context):
        return self.bank.head(context)

    def infer(self, context, features, *, encoder_identity):
        if validate_encoder(encoder_identity) != self.encoder_json:
            raise ValueError("encoder identity changed at final use")
        if context not in self.tasks:
            return dict(status="unknown_context", logits=None, model_digest=self.digest)
        if self.model_kind == "factor":
            group = self.bank.groups[self.bank._group(context)]
            steps = group.steps[group.config["task_ids"].index(context)]
        else:
            steps = self.bank.steps[self.bank.tasks.index(context)]
        if steps == 0:
            return dict(
                status="untrained_context", logits=None, model_digest=self.digest
            )
        x = _frozen(features)
        if (
            x.ndim != 2
            or x.shape[1] != self.head(context).first.shape[0]
            or not 1 <= len(x) <= 256
        ):
            raise ValueError("bounded original feature rows required")
        return dict(
            status="predicted_uncalibrated",
            logits=self.head(context).predict(x).tolist(),
            model_digest=self.digest,
            target_semantics="goal_error",
        )

    def register_task(self, context, **kwargs):
        if context not in CONTEXTS:
            raise ValueError("unrecognized public software context")
        return BoundSoftwareBank(
            self.bank.register_task(context, **kwargs), json.loads(self.encoder_json)
        )

    def split(self, context):
        if self.model_kind != "factor":
            raise ValueError("direct-weight monolith has no factor split proposal")
        candidate = self.bank.split(context)
        return (
            None
            if candidate is None
            else BoundSoftwareBank(candidate, json.loads(self.encoder_json))
        )

    def step(self, context, features, targets, rate):
        candidate, receipt = self.bank.step(context, features, targets, rate)
        return BoundSoftwareBank(candidate, json.loads(self.encoder_json)), receipt

    def private_function_step(self, context, features, targets, rate):
        if self.model_kind != "factor":
            raise ValueError("factor geometry applies only to an isolated factor model")
        candidate, receipt = self.bank.private_function_step(
            context, features, targets, rate
        )
        return BoundSoftwareBank(candidate, json.loads(self.encoder_json)), receipt

    def readout_step(self, context, features, targets, rate):
        if self.model_kind != "factor":
            raise ValueError("fixed shared-basis readout requires a factor model")
        candidate, receipt = self.bank.readout_step(context, features, targets, rate)
        return BoundSoftwareBank(candidate, json.loads(self.encoder_json)), receipt

    def checkpoint(self, directory, *, cursor, plan_sha256):
        root = Path(directory)
        root.mkdir(exist_ok=False)
        parameters = self.bank.checkpoint(
            root / "parameters", cursor=cursor, plan_sha256=plan_sha256
        )
        record = dict(
            schema="hepta.software-retention-checkpoint.v1",
            encoder=json.loads(self.encoder_json),
            model_kind=self.model_kind,
            target_semantics="goal_error",
            model_digest=self.digest,
            parameters=parameters,
            plan_sha256=plan_sha256,
            cursor=cursor,
        )
        raw = canonical(record)
        with (root / "manifest.json").open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def restore(cls, directory, *, manifest_sha256, plan_sha256, encoder_identity):
        root = Path(directory)
        raw = (root / "manifest.json").read_bytes()
        if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != manifest_sha256:
            raise ValueError("software binding manifest changed")
        record = json.loads(raw, object_pairs_hook=unique_object)
        if (
            record["schema"] != "hepta.software-retention-checkpoint.v1"
            or record["target_semantics"] != "goal_error"
        ):
            raise ValueError("software checkpoint semantics differ")
        if (
            validate_encoder(record["encoder"]) != validate_encoder(encoder_identity)
            or record["plan_sha256"] != plan_sha256
        ):
            raise ValueError(
                "expected encoder or training plan differs on cold recovery"
            )
        families = dict(factor=RetentionBank, monolith=Monolith)
        if record["model_kind"] not in families:
            raise ValueError("unsupported checkpoint model family")
        bank, cursor = families[record["model_kind"]].restore(
            root / "parameters",
            manifest_sha256=record["parameters"],
            plan_sha256=plan_sha256,
        )
        result = cls(bank, encoder_identity)
        if result.digest != record["model_digest"] or cursor != record["cursor"]:
            raise ValueError("software checkpoint parameters or cursor differ")
        return result, cursor
