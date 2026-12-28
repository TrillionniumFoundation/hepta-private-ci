//! Reconcile one retained-model Selection with two existing verifier domains.
//! This opt-in check cannot install a model, authorize use or advance an iteration.
use std::fs::File;

use codex_hepta_learning_artifacts as art;
use codex_hepta_learning_ledger as ledger;

/// Supplied independently by the authorized host. The host owns the rollback
/// floor, the authenticated original update scope, the current trust distribution
/// and the current registry view. Never derive these from the selector or file.
pub struct RetainedSelectionPinsV1<'a> {
    pub owner_checkpoint: art::LearningIterationSnapshotReceiptV1,
    pub frozen_scope: &'a art::FrozenLearningScopeV2,
    pub current_registry: &'a art::VerifiedCurrentRegistryViewV1,
    pub selection_policy: &'a art::ArtifactSelectionVerifierV1,
    pub learning_trust: &'a ledger::ActivatedLearningTrustV1,
}

#[derive(Debug, thiserror::Error)]
pub enum RetainedSelectionErrorV1 {
    #[error("iteration checkpoint read failed")]
    Checkpoint(#[from] art::ArtifactStorageError),
    #[error("retained iteration validation failed")]
    Iteration(#[from] art::LearningIterationError),
    #[error("independent artifact selection verification failed")]
    Selection(#[from] art::ArtifactSelectionError),
    #[error("detached selection observation verification failed")]
    Evidence(#[from] ledger::SignedEvidenceError),
    #[error("retained selection context mismatch: {0}")]
    Mismatch(&'static str),
}

/// Read only. The caller must first authenticate the current iteration head
/// and earlier owner observations in their independent domains. The selector
/// attests only its own existing Selection, never the head's currency, training,
/// decision, task publication or next-use evidence. All clocks here are Unix
/// seconds. Even an exact match returns only the existing NextTask wait.
pub fn recheck_retained_selection_v1(
    file: File,
    pins: &RetainedSelectionPinsV1<'_>,
    ticket: &art::SignedArtifactSelectionV1,
    selector_attestation: &ledger::SignedLearningEvidenceV1,
    now_unix_seconds: u64,
) -> Result<art::RetainedUseWaitV1, RetainedSelectionErrorV1> {
    use RetainedSelectionErrorV1::Mismatch;
    let restored = art::read_learning_iteration_snapshot(
        file,
        pins.owner_checkpoint,
        pins.frozen_scope.clone(),
    )?;
    let wait = art::RetainedUseInputsV1 {
        iteration: Some(&restored),
        progress: None,
    }
    .wait()?;
    if wait != art::RetainedUseWaitV1::NextTask {
        return Err(Mismatch("expected a retained selection"));
    }
    let snapshot = restored.snapshot();
    let request = &snapshot.request;
    let last = snapshot
        .receipts
        .last()
        .ok_or(Mismatch("missing selection"))?;
    let art::LearningIterationObservationV1::Selection {
        selection_digest, ..
    } = &last.observation
    else {
        return Err(Mismatch("not a selection"));
    };
    if now_unix_seconds >= request.envelope.expiry_unix_seconds
        || ticket.issued_at > last.observed_unix_seconds
        || last.observed_unix_seconds > selector_attestation.issued_at
        || pins.learning_trust.effective_at() > selector_attestation.issued_at
    {
        return Err(Mismatch("observation time"));
    }
    let verifier = pins.learning_trust.verifier();
    if verifier.trust_digest() != snapshot.owners.evidence_trust_digest
        || verifier.objective_digest() != request.envelope.objective_digest
    {
        return Err(Mismatch("iteration trust or objective"));
    }
    let payload = art::learning_iteration_receipt_signing_bytes_v1(last)?;
    let attested = verifier.verify(
        ledger::LearningEvidenceRoleV1::Selector,
        selector_attestation,
        &payload,
        now_unix_seconds,
    )?;
    if attested.payload_digest() != pins.owner_checkpoint.head_digest
        || attested.principal().principal_id != last.actor_id
        || last.actor_id != snapshot.owners.selector
    {
        return Err(Mismatch("selector observation"));
    }
    let verified = pins
        .selection_policy
        .verify(ticket, pins.current_registry, now_unix_seconds)?;
    let baseline = &request.selected_bundle;
    if verified.selector_id() != &last.actor_id
        || verified.selection_digest() != *selection_digest
        || verified.artifact_id() != &baseline.artifact_id
        || ticket.artifact_generation != baseline.generation
        || ticket.content_digest != request.selected_artifact_digest
        || ticket.objective_digest != request.envelope.objective_digest
        || !matches!(
            ticket.artifact_kind,
            art::ArtifactKind::Model | art::ArtifactKind::Parameters
        )
    {
        return Err(Mismatch("original retained model selection"));
    }
    Ok(wait)
}

#[cfg(test)]
#[path = "retained_selection_tests.rs"]
mod tests;
