"""Generation-bound law banks and critic targets; no fitting or file access."""
from dataclasses import asdict, dataclass
import hashlib

from shared_capture_conditional_ndu_v1.decision_types import BindingSet
from shared_capture_conditional_selector_v1.return_contract import validate_training_bank

from ._wire import AUTHORITY, canonical, digest, identity, integer, name, object_identity, strict_json
from .task_contract import CATALOG_DIGEST, FEATURE_DIGEST, SCORE_DIGEST, TARGET_KIND, TaskPreferenceManifest

RETURN_CONTRACT_SHA256 = "d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69"


@dataclass(frozen=True)
class LawBankManifest:
    task_preference_digest: str
    model_generation: str
    bank_raw_sha256: str
    bank_raw_bytes: int
    bank_canonical_digest: str
    dataset_manifest_sha256: str
    capture_ids: tuple[str, ...]
    collector_source_sha256: str
    scorer_source_sha256: str
    collector_receipt_sha256: str
    scorer_receipt_sha256: str
    feature_schema_digest: str = FEATURE_DIGEST
    score_rule_digest: str = SCORE_DIGEST
    return_contract_sha256: str = RETURN_CONTRACT_SHA256

    def __post_init__(self):
        for key, value in asdict(self).items():
            if key not in ("bank_raw_bytes", "capture_ids"):
                digest(value, key)
        integer(self.bank_raw_bytes, "bank byte count", 1_048_576)
        if self.bank_raw_bytes == 0:
            raise ValueError("nonempty original train bank")
        if (type(self.capture_ids) is not tuple or len(self.capture_ids) != 21
                or len(set(self.capture_ids)) != 21):
            raise ValueError("exact immutable 21-capture train order")
        for capture in self.capture_ids:
            name(capture, "capture")
        if (self.feature_schema_digest != FEATURE_DIGEST
                or self.score_rule_digest != SCORE_DIGEST
                or self.return_contract_sha256 != RETURN_CONTRACT_SHA256):
            raise ValueError("unchanged shared-capture return contract")

    def generation(self):
        return object_identity(self)

    def split_digest(self):
        return identity(dict(dataset_manifest_sha256=self.dataset_manifest_sha256,
                             split="train", ordered_capture_ids=list(self.capture_ids), window_start=0))

    def verify_supplied_bytes(self, raw):
        """The trusted paid caller supplies bytes; this does not read a path or authorize access."""
        if (type(raw) is not bytes or len(raw) != self.bank_raw_bytes
                or hashlib.sha256(raw).hexdigest() != self.bank_raw_sha256):
            raise ValueError("bank raw identity")
        bank = strict_json(raw, 1_048_576)
        if type(bank) is not dict or identity(bank) != self.bank_canonical_digest:
            raise ValueError("bank canonical identity")
        if (bank.get("collector_source_freeze_sha256") != self.collector_source_sha256
                or bank.get("scorer_source_freeze_sha256") != self.scorer_source_sha256
                or bank.get("contract_source_sha256") != self.return_contract_sha256):
            raise ValueError("bank collector/scorer/source chain")
        rows = validate_training_bank(bank, self.dataset_manifest_sha256,
                                      self.model_generation, self.capture_ids)
        return dict(authority=AUTHORITY, bank_generation=self.generation(),
                    rows=len(rows), statistical_error_bound=None,
                    scope="supplied byte/metadata consistency; receipt truth is external")


@dataclass(frozen=True)
class CriticTarget:
    task_preference_digest: str
    model_generation: str
    bank_generation: str
    training_split_digest: str
    feature_schema_digest: str
    catalog_digest: str
    kind: str = TARGET_KIND
    estimator_rule: str = "image-cell-mean-point/video-paired-empirical"

    def __post_init__(self):
        for key, value in asdict(self).items():
            if key not in ("kind", "estimator_rule"):
                digest(value, key)
        if (self.kind != TARGET_KIND
                or self.estimator_rule != "image-cell-mean-point/video-paired-empirical"
                or self.feature_schema_digest != FEATURE_DIGEST
                or self.catalog_digest != CATALOG_DIGEST):
            raise ValueError("fixed generation-value critic target")

    def identity(self):
        return object_identity(self)


def target_for(task, bank):
    if type(task) is not TaskPreferenceManifest or type(bank) is not LawBankManifest:
        raise ValueError("nominal task and law bank")
    if bank.task_preference_digest != task.identity():
        raise ValueError("bank belongs to a different task preference")
    return CriticTarget(task.identity(), bank.model_generation, bank.generation(),
                        bank.split_digest(), FEATURE_DIGEST, CATALOG_DIGEST)


@dataclass(frozen=True)
class CriticArtifact:
    target: CriticTarget
    weights_sha256: str
    source_sha256: str
    training_receipt_sha256: str
    validation_receipt_sha256: str | None = None
    uniform_error_bound: None = None

    def __post_init__(self):
        if type(self.target) is not CriticTarget:
            raise ValueError("nominal critic target")
        for key in ("weights_sha256", "source_sha256", "training_receipt_sha256"):
            digest(getattr(self, key), key)
        if self.validation_receipt_sha256 is not None:
            digest(self.validation_receipt_sha256, "validation receipt")
        if self.uniform_error_bound is not None:
            raise ValueError("no proved uniform error accepted by this first interface")

    def generation(self):
        return object_identity(self)


def execution_objective_digest(task, bank, critic, source_generation):
    digest(source_generation, "execution source generation")
    return identity(dict(schema="hepta.fixed-task-critic-execution-objective.v1",
        task_preference=task.descriptor(), model_generation=bank.model_generation,
        bank_generation=bank.generation(), critic_generation=critic.generation(),
        critic_target=critic.target.identity(), source_generation=source_generation,
        scope="ten front-loaded plans, generation value before common setup"))


@dataclass(frozen=True)
class VersionBundle:
    task: TaskPreferenceManifest
    bank: LawBankManifest
    critic: CriticArtifact
    source_generation: str
    owner_binding_set_digest: str
    scientific_bindings: BindingSet

    def __post_init__(self):
        if (type(self.task) is not TaskPreferenceManifest
                or type(self.bank) is not LawBankManifest
                or type(self.critic) is not CriticArtifact
                or type(self.scientific_bindings) is not BindingSet):
            raise ValueError("exact version-bundle types")
        digest(self.source_generation, "execution source generation")
        digest(self.owner_binding_set_digest, "actual four-member Binding collection")
        if self.critic.target != target_for(self.task, self.bank):
            raise ValueError("critic is stale for task/model/rebuilt law or train split")
        expected = dict(model_generation=self.bank.model_generation,
            objective_digest=execution_objective_digest(self.task, self.bank, self.critic,
                                                       self.source_generation),
            resource_profile_digest=self.task.resource_profile_digest,
            conditional_law_digest=self.bank.generation(), critic_generation=self.critic.generation(),
            feature_schema_digest=FEATURE_DIGEST, ndu_profile_digest=self.task.profile_digest(),
            score_rule_digest=SCORE_DIGEST)
        if any(getattr(self.scientific_bindings, key) != value for key, value in expected.items()):
            raise ValueError("unchanged BindingSet fields do not match this exact version bundle")

    def identity(self):
        return object_identity(self)
