//! Explicit cross-consumer reuse of an immutable, owner-published terminal cell.
//!
//! Training provenance remains bound to A. A separate, current Replay grant for
//! B and independently verified evaluation/selection are required. This adapter
//! issues no grant, signature, trust, model-effect or FinalUse authority.

use std::sync::Arc;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence_eval::ProductQualificationReceiptV1;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::stable::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::stable::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::stable::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::stable::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCandidateV1;
use crate::SignedDecisionReplayBindingV1;
use crate::cross_owner_terminal_relation::CrossOwnerTerminalReuseBindingV1;
use crate::cross_owner_terminal_relation::CrossOwnerTerminalReuseErrorV1;
use crate::cross_owner_terminal_relation::SignedCrossOwnerTerminalReuseV1;
use crate::cross_owner_terminal_relation::cross_owner_terminal_reuse_payload_v1;
use crate::cross_owner_terminal_relation::replay_use_digest;

#[path = "cross_owner_terminal_validation.rs"]
mod validation;

/// Receiver policy supplied by the trusted host composition, never by an
/// untrusted reuse request. It pins B's existing consumer and independently
/// activated learning authority; constructing it grants no role or source use.
#[derive(Clone)]
pub struct CrossOwnerTerminalRecipientPolicyV1 {
    consumer: FederationConsumerAccess,
    selector_id: StableId,
    evaluation_owner: Arc<IntuitionPolicyLearningSink>,
}

impl CrossOwnerTerminalRecipientPolicyV1 {
    pub fn new(
        consumer: FederationConsumerAccess,
        selector_id: StableId,
        evaluation_owner: Arc<IntuitionPolicyLearningSink>,
    ) -> Self {
        Self {
            consumer,
            selector_id,
            evaluation_owner,
        }
    }
}

/// Original opaque candidate and receipts, retained in full for every reuse
/// check. The evaluation dataset may differ from the immutable training dataset.
#[derive(Clone, Debug)]
pub struct CrossOwnerTerminalReuseRequestV1 {
    pub candidate: SharedTerminalCandidateV1,
    pub training_source: SharedExperienceUseV1,
    pub training_dataset: DatasetSnapshotReceiptV3,
    pub evaluation_dataset: DatasetSnapshotReceiptV3,
    pub training_source_bindings: Vec<SignedDecisionReplayBindingV1>,
    pub original_publication: LearningArtifactPublishRequestV1,
    pub qualification: ProductQualificationReceiptV1,
    pub selection: VerifiedSelfEvolutionSelectionV1,
    pub relation: SignedCrossOwnerTerminalReuseV1,
}

/// Read-only admission, not an effect capability. Revalidation uses the same
/// original training receipt and the exact recipient grant revision.
pub struct PreparedCrossOwnerTerminalReuseV1 {
    request: CrossOwnerTerminalReuseRequestV1,
    recipient_source: SharedExperienceUseV1,
    recipient_policy: CrossOwnerTerminalRecipientPolicyV1,
    recipient_host: Arc<AgentdSharedReplayHostV1>,
    training_owner: Arc<IntuitionPolicyLearningSink>,
    publication: ArtifactPublicationReceiptV1,
}

impl AgentdSharedReplayHostV1 {
    /// Explicit host-composition entry. The existing Replay host authenticates
    /// B's consumer/workspace. The caller supplies its sole production sink and
    /// artifact owner; this entry creates neither another writer nor authority.
    pub async fn prepare_cross_owner_terminal_reuse(
        self: &Arc<Self>,
        recipient_policy_id: &Sha256Digest,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        request: CrossOwnerTerminalReuseRequestV1,
    ) -> Result<PreparedCrossOwnerTerminalReuseV1, CrossOwnerTerminalReuseErrorV1> {
        let recipient_source = self.read_source(recipient_policy_id).await?;
        let publication = with_owners(
            learning,
            recipient_policy,
            |training, evaluation, ms, us| {
                validation::validate(
                    &request,
                    validation::ValidationContext {
                        recipient: &recipient_source,
                        recipient_policy,
                        ledger: training,
                        evaluation_ledger: evaluation,
                        owner,
                        now: ms,
                        now_unix_micros: us,
                    },
                    || Ok(()),
                )
                .map(|(receipt, _)| receipt)
            },
        )?;
        Ok(PreparedCrossOwnerTerminalReuseV1 {
            request,
            recipient_source,
            recipient_policy: recipient_policy.clone(),
            recipient_host: Arc::clone(self),
            training_owner: Arc::clone(learning),
            publication,
        })
    }
}

impl PreparedCrossOwnerTerminalReuseV1 {
    pub fn binding(&self) -> &CrossOwnerTerminalReuseBindingV1 {
        &self.request.relation.binding
    }

    pub fn publication_receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.publication
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub(crate) async fn with_current_admission<T>(
        &self,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        admission: &(impl Fn() -> Result<(), CrossOwnerTerminalReuseErrorV1> + Sync),
        consume: impl FnOnce(VerifiedCurrentRegistryViewV1) -> Result<T, CrossOwnerTerminalReuseErrorV1>,
    ) -> Result<T, CrossOwnerTerminalReuseErrorV1> {
        if !Arc::ptr_eq(host, &self.recipient_host)
            || !Arc::ptr_eq(learning, &self.training_owner)
            || recipient_policy.consumer != self.recipient_policy.consumer
            || recipient_policy.selector_id != self.recipient_policy.selector_id
            || !Arc::ptr_eq(
                &recipient_policy.evaluation_owner,
                &self.recipient_policy.evaluation_owner,
            )
        {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "recipient authority changed",
            ));
        }
        let recipient = host.read_source(self.recipient_source.policy_id()).await?;
        if recipient != self.recipient_source {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "recipient grant changed",
            ));
        }
        with_owners(
            learning,
            recipient_policy,
            |training, evaluation, ms, us| {
                let (publication, current) = validation::validate(
                    &self.request,
                    validation::ValidationContext {
                        recipient: &recipient,
                        recipient_policy,
                        ledger: training,
                        evaluation_ledger: evaluation,
                        owner,
                        now: ms,
                        now_unix_micros: us,
                    },
                    admission,
                )?;
                if publication != self.publication {
                    return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                        "publication changed",
                    ));
                }
                // No writer guard crosses the Memory await above. The bounded
                // read-only consumer remains within these two owner writer locks.
                consume(current)
            },
        )
    }
}

// Two existing owners, each with one writer. All Memory I/O precedes this
// synchronous boundary. A process-stable total lock order prevents A→B/B→A
// deadlock, and clocks are sampled only after both locks have been acquired.
fn with_owners<T>(
    training: &Arc<IntuitionPolicyLearningSink>,
    recipient: &CrossOwnerTerminalRecipientPolicyV1,
    operation: impl FnOnce(
        &codex_hepta_learning_ledger::LedgerWriter,
        &codex_hepta_learning_ledger::LedgerWriter,
        u64,
        u64,
    ) -> Result<T, CrossOwnerTerminalReuseErrorV1>,
) -> Result<T, CrossOwnerTerminalReuseErrorV1> {
    let evaluation = &recipient.evaluation_owner;
    if Arc::ptr_eq(training, evaluation) {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "distinct time-domain owners",
        ));
    }
    let run = |training: &codex_hepta_learning_ledger::LedgerWriter,
               evaluation: &codex_hepta_learning_ledger::LedgerWriter| {
        let (ms, us) = now_pair()?;
        operation(training, evaluation, ms, us)
    };
    let lock_error = |_| CrossOwnerTerminalReuseErrorV1::Binding("learning owner lock");
    if Arc::as_ptr(training).addr() < Arc::as_ptr(evaluation).addr() {
        training
            .with_writer(|a| evaluation.with_writer(|b| run(a, b)).map_err(lock_error)?)
            .map_err(lock_error)?
    } else {
        evaluation
            .with_writer(|b| training.with_writer(|a| run(a, b)).map_err(lock_error)?)
            .map_err(lock_error)?
    }
}

// One real clock sample, preserving the evaluation owner's microsecond domain.
// Flooring milliseconds and multiplying back would discard valid sub-ms time.
pub(super) fn now_pair() -> Result<(u64, u64), CrossOwnerTerminalReuseErrorV1> {
    let elapsed = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("host clock before epoch"))?;
    let micros = u64::try_from(elapsed.as_micros())
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("host clock overflow"))?;
    Ok((micros / 1_000, micros))
}

#[path = "cross_owner_terminal_preview.rs"]
mod preview;

pub use preview::CrossOwnerTerminalPreviewV1;

#[cfg(test)]
pub(crate) use tests::observe_admitted_for_selection;

#[cfg(test)]
#[path = "cross_owner_terminal_tests.rs"]
mod tests;
