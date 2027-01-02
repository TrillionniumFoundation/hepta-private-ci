//! Reconcile one retained-model Selection with two existing verifier domains.
//! This opt-in check cannot install a model, authorize use or advance an iteration.
use std::fs::File;

use codex_hepta_learning_artifacts as art;
use codex_hepta_learning_ledger as ledger;
use codex_hepta_types::Digest32;

#[path = "gaussian_retained_adoption.rs"]
mod gaussian;

pub use gaussian::GaussianAdoptionRefusalReasonV1;
pub use gaussian::GaussianRetainedAdoptionErrorV1;
pub use gaussian::GaussianRetainedAdoptionInputsV1;
pub use gaussian::GaussianRetainedAdoptionRefusalV1;
pub use gaussian::GaussianRetainedOwnerEvidenceV1;
pub use gaussian::reject_gaussian_adoption_at_retained_selection_v1;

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
    let (wait, _) =
        checked_retained_selection(file, pins, ticket, selector_attestation, now_unix_seconds)?;
    Ok(wait)
}

/// A redacted projection for comparing two independently retained local records.
/// This is not a use receipt, a historical checkpoint, or an authorization.
/// It is intentionally serialize-only. Keep even the digests local to the host.
#[derive(serde::Serialize)]
pub struct RetainedSelectionReadbackV1 {
    schema: &'static str,
    authority: &'static str,
    current_permission: &'static str,
    snapshot_sha256: String,
    scope_binding: String,
    records: usize,
    learning_head: String,
    learning_decision_head: String,
    selection_digest: String,
    source_task_receipt: String,
    source_selected_artifact: String,
    source_selected_bundle: String,
    source_partition_digest: String,
    retained_operation_digest: String,
    principal_is_digest: bool,
}

/// Same caller obligations and verifier domains as [`recheck_retained_selection_v1`].
/// Inspect only the same replayed file. A successful observation is still waiting
/// for the next task. A principal outside the digest grammar has no exact v1
/// scope join. Never normalize or re-hash that identifier to force a match.
pub fn read_retained_selection_v1(
    file: File,
    pins: &RetainedSelectionPinsV1<'_>,
    ticket: &art::SignedArtifactSelectionV1,
    selector_attestation: &ledger::SignedLearningEvidenceV1,
    now_unix_seconds: u64,
) -> Result<RetainedSelectionReadbackV1, RetainedSelectionErrorV1> {
    use RetainedSelectionErrorV1::Mismatch;
    let (_, restored) =
        checked_retained_selection(file, pins, ticket, selector_attestation, now_unix_seconds)?;
    let snapshot = restored.snapshot();
    let request = &snapshot.request;
    let last = snapshot
        .receipts
        .last()
        .ok_or(Mismatch("missing selection"))?;
    let art::LearningIterationObservationV1::Selection {
        candidate_bundle,
        selection_digest,
    } = &last.observation
    else {
        return Err(Mismatch("not a selection"));
    };
    // Use the source run only. The next run belongs to a distinct task.
    let source = art::CellStatePartitionV1 {
        principal_id: request.principal_id.clone(),
        agent_id: request.agent_id.clone(),
        cell_id: request.cell_id.clone(),
        run_id: request.source_run_id.clone(),
    };
    // Existing retained publication operation suffix. It makes no claim that
    // a publication exists. Its input is the decision head before Selection.
    let operation = Digest32::of_parts(&[
        b"hepta.agentd.learning-retained-task-operation.v1\0",
        request.operation_id.as_str().as_bytes(),
        last.predecessor.as_array(),
    ]);
    Ok(RetainedSelectionReadbackV1 {
        schema: "hepta.agentd.retained-selection-pins.v1",
        authority: "DENY_ALL",
        current_permission: "NOT_EXPORTED",
        snapshot_sha256: pins.owner_checkpoint.file_digest.to_string(),
        scope_binding: pins.owner_checkpoint.scope_binding.to_string(),
        records: snapshot.receipts.len(),
        learning_head: snapshot.head_digest.to_string(),
        learning_decision_head: last.predecessor.to_string(),
        selection_digest: selection_digest.to_string(),
        source_task_receipt: request.completed_task_receipt.to_string(),
        source_selected_artifact: request.selected_artifact_digest.to_string(),
        source_selected_bundle: candidate_bundle.to_string(),
        source_partition_digest: source.digest().to_string(),
        retained_operation_digest: operation.to_string(),
        principal_is_digest: request
            .principal_id
            .as_str()
            .parse::<Digest32>()
            .is_ok_and(|value| !value.is_zero()),
    })
}

fn checked_retained_selection(
    file: File,
    pins: &RetainedSelectionPinsV1<'_>,
    ticket: &art::SignedArtifactSelectionV1,
    selector_attestation: &ledger::SignedLearningEvidenceV1,
    now_unix_seconds: u64,
) -> Result<(art::RetainedUseWaitV1, art::LearningIterationCoordinatorV1), RetainedSelectionErrorV1>
{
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
    Ok((wait, restored))
}

#[cfg(test)]
#[path = "retained_selection_tests.rs"]
mod tests;
