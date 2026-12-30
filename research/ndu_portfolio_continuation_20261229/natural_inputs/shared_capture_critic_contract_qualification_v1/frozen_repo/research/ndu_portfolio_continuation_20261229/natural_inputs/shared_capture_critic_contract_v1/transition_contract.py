"""Same-task artifact transitions, not active-owner migration or quality claims."""
from dataclasses import asdict, dataclass

from ._wire import AUTHORITY, digest, integer, object_identity
from .artifact_contract import VersionBundle


@dataclass(frozen=True)
class ModelUpdateRecord:
    task_preference_digest: str
    parent_model_generation: str
    model_generation: str
    training_receipt_sha256: str
    training_input_manifest_sha256: str
    accepted_updates: int

    def __post_init__(self):
        for key, value in asdict(self).items():
            if key != "accepted_updates":
                digest(value, key)
        integer(self.accepted_updates, "reported accepted updates", 1_000_000)
        if self.parent_model_generation == self.model_generation:
            raise ValueError("model-generation transition requires distinct identities")

    def identity(self):
        return object_identity(self)


def validate_transition(old, new, mode, model_update=None):
    if type(old) is not VersionBundle or type(new) is not VersionBundle:
        raise ValueError("exact old and new bundles")
    if old.task != new.task or old.task.identity() != new.task.identity():
        raise ValueError("different task preference is not the same problem")
    if old.critic.generation() == new.critic.generation():
        raise ValueError("new critic artifact required")
    if mode == "critic_only":
        if model_update is not None or old.bank != new.bank:
            raise ValueError("critic-only refresh retains the exact law/model bank")
    elif mode == "model_rebuild":
        if type(model_update) is not ModelUpdateRecord:
            raise ValueError("explicit parent/model/training record")
        if (model_update.task_preference_digest != old.task.identity()
                or model_update.parent_model_generation != old.bank.model_generation
                or model_update.model_generation != new.bank.model_generation):
            raise ValueError("model update parent/child/task chain")
        if old.bank.model_generation == new.bank.model_generation:
            raise ValueError("new model identity required")
        if (old.bank.bank_raw_sha256 == new.bank.bank_raw_sha256
                or old.bank.bank_canonical_digest == new.bank.bank_canonical_digest
                or old.bank.collector_receipt_sha256 == new.bank.collector_receipt_sha256
                or old.bank.scorer_receipt_sha256 == new.bank.scorer_receipt_sha256
                or old.critic.training_receipt_sha256 == new.critic.training_receipt_sha256):
            raise ValueError("bind distinct rebuilt outputs/law and new critic training")
    else:
        raise ValueError("only critic_only or model_rebuild is supported")
    return dict(schema="hepta.same-task-artifact-transition.v1", authority=AUTHORITY,
        mode=mode, task_preference_digest=old.task.identity(),
        old_bundle=old.identity(), new_bundle=new.identity(),
        model_update=None if model_update is None else model_update.identity(),
        new_request_required=True, existing_run_rebinding_authorized=False,
        metadata_chain_consistent=True, external_receipt_truth_verified=False,
        actual_bank_recollection_performed=False, critic_training_performed=False,
        old_uniform_error_bound=None, new_uniform_error_bound=None,
        true_regret_bound=None, output_improvement=None, full_setup_value=None,
        scope="fixed-task version-chain admissibility only; score actual quality separately")
