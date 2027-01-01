//! Directly authored candidate publication on the existing two durable owners.
//! The original Generator Decision must already be witnessed and must commit
//! to this exact intent. Externally supplied CURRENT is verified by the
//! original artifact owner. Publication is neither evaluation nor selection.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_artifacts::verify_artifact_admission_v3;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeOwnerV1;
use crate::AgentdState;
use crate::NativeTerminalDecisionV1;
use crate::PublishedHcsnThreeStepModelV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::hcsn_lattice_model::validate_authored_lattice_head;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Retain these exact bytes and signatures for historical ACK reconciliation.
/// The artifact owner replaces publication.now with its native use clock.
#[derive(Clone, Debug)]
pub struct HcsnAuthoredStoppingIntentV1 {
    pub expected_ledger_binding: Digest32,
    pub original_decision: NativeTerminalDecisionV1,
    pub baseline_manifest: LearningArtifactManifestV2,
    pub publication: LearningArtifactPublishRequestV1,
}

pub struct HcsnAuthoredStoppingRequestV1 {
    pub intent: HcsnAuthoredStoppingIntentV1,
    pub baseline_snapshot: File,
    pub baseline_payload: File,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnAuthoredStoppingReceiptV1 {
    pub candidate_artifact: StableId,
    pub candidate_generation: Generation,
    pub candidate_manifest_digest: Digest32,
    pub candidate_digest: Digest32,
    pub baseline_artifact: StableId,
    pub baseline_digest: Digest32,
    pub proposal_digest: Digest32,
    pub original_decision: HistoricalAppendReceiptV1,
    pub publication: ArtifactPublicationReceiptV1,
    pub authority: AuthorityPosture,
}

pub(super) fn validate_bounds(intent: &HcsnAuthoredStoppingIntentV1) -> Result<(), Error> {
    let publication = &intent.publication;
    for m in [
        &intent.baseline_manifest,
        &publication.admission.validated_manifest.manifest,
    ] {
        if !m.source_dataset_digests.is_empty()
            || !(2..=32).contains(&m.lineage_digests.len())
            || m.predecessor_ids.len() > 1
            || !(1..=16_384).contains(&m.encoded_size_bytes)
        {
            return Err(Error::Binding("authored stopping manifest bounds"));
        }
    }
    if !(1..=16_384).contains(&publication.payload.len())
        || intent.original_decision.decision.candidate_ids.len() != 3
        || intent.expected_ledger_binding.is_zero()
    {
        return Err(Error::Binding("authored stopping intent bounds"));
    }
    Ok(())
}

/// Canonical support preimage. Only Decision.support_digest is replaced by a
/// domain-separated constant to avoid a self-reference; the complete original
/// Decision, its predecessor, both manifest identities and signed CURRENT are
/// otherwise retained. This function issues no signature or authorization.
pub fn hcsn_authored_stopping_intent_digest_v1(
    intent: &HcsnAuthoredStoppingIntentV1,
) -> Result<Digest32, Error> {
    validate_bounds(intent)?;
    let publication = &intent.publication;
    let a = &publication.admission;
    verify_artifact_admission_v3(a, a.withdrawal_head_digest, a.admitted_at)
        .map_err(|_| Error::Binding("authored original admission"))?;
    let candidate = &a.validated_manifest.manifest;
    validate_authored_lattice_head(candidate, &publication.payload)?;
    let baseline = validate_artifact_manifest_v2(intent.baseline_manifest.clone(), a.admitted_at)
        .map_err(|_| Error::Binding("authored original baseline manifest"))?;
    let b = &baseline.manifest;
    let d = &intent.original_decision.decision;
    if candidate.kind != b.kind
        || candidate.generation
            != b.generation
                .next()
                .map_err(|_| Error::Binding("authored generation"))?
        || candidate.predecessor_ids != [b.artifact_id.clone()]
        || candidate.rollback_predecessor.as_ref() != Some(&b.artifact_id)
        || candidate.artifact_id == b.artifact_id
        || candidate.artifact_id.as_str() == "abstain"
        || b.artifact_id.as_str() == "abstain"
        || candidate.bytes_digest == b.bytes_digest
        || candidate.objective_class_digest != b.objective_class_digest
        || d.objective_digest != candidate.objective_class_digest
        || d.selected_candidate_id != candidate.artifact_id
        || !d.candidate_ids.contains(&b.artifact_id)
        || !d.candidate_ids.contains(&candidate.artifact_id)
        || !d
            .candidate_ids
            .iter()
            .any(|candidate| candidate.as_str() == "abstain")
    {
        return Err(Error::Binding(
            "authored predecessor, objective or original Decision",
        ));
    }
    let mut projection = d.clone();
    projection.support_digest = Digest32::of_bytes(b"hepta.hcsn-authored-stopping.support-slot.v1");
    let decision = decision_signing_payload_v2(&projection)?;
    let mut bytes = b"hepta.hcsn-authored-stopping.intent.v1\0".to_vec();
    let operation = publication.operation_id.as_str().as_bytes();
    bytes.extend_from_slice(&(operation.len() as u64).to_be_bytes());
    bytes.extend_from_slice(operation);
    for digest in [
        intent.expected_ledger_binding,
        intent.original_decision.predecessor,
        baseline.manifest_digest,
        a.admission_digest,
        publication.expected_registry_predecessor_head,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(decision.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&decision);
    let head = publication.signed_current_head.signing_bytes();
    bytes.extend_from_slice(&(head.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&head);
    bytes.extend_from_slice(&publication.signed_current_head.signature);
    Ok(Digest32::of_bytes(&bytes))
}

fn receipt(
    intent: &HcsnAuthoredStoppingIntentV1,
    proposal_digest: Digest32,
    original_decision: HistoricalAppendReceiptV1,
    publication: ArtifactPublicationReceiptV1,
) -> HcsnAuthoredStoppingReceiptV1 {
    let c = &intent.publication.admission.validated_manifest;
    HcsnAuthoredStoppingReceiptV1 {
        candidate_artifact: c.manifest.artifact_id.clone(),
        candidate_generation: c.manifest.generation,
        candidate_manifest_digest: c.manifest_digest,
        candidate_digest: c.manifest.bytes_digest,
        baseline_artifact: intent.baseline_manifest.artifact_id.clone(),
        baseline_digest: intent.baseline_manifest.bytes_digest,
        proposal_digest,
        original_decision,
        publication,
        authority: AuthorityPosture::DENY_ALL,
    }
}

pub(super) enum OriginUse {
    Current,
    Historical,
}

pub(super) fn original_ack(
    intent: &HcsnAuthoredStoppingIntentV1,
    ledger: &LedgerWriter,
    use_kind: OriginUse,
    now: u64,
) -> Result<(Digest32, HistoricalAppendReceiptV1), Error> {
    let digest = hcsn_authored_stopping_intent_digest_v1(intent)?;
    let original = &intent.original_decision;
    if original.decision.support_digest != digest {
        return Err(Error::Binding(
            "authored Decision does not commit exact intent",
        ));
    }
    let receipt = ledger
        .historical_decision_receipt(original.predecessor, &original.decision, &original.evidence)?
        .ok_or(Error::Binding("authored original Decision missing"))?;
    if receipt.ledger_binding_digest != intent.expected_ledger_binding
        || receipt.state != HistoricalAppendStateV1::WitnessAcknowledged
    {
        return Err(Error::Binding("authored original Decision owner or ACK"));
    }
    if matches!(use_kind, OriginUse::Current) {
        let snapshot = ledger.snapshot()?;
        let witness = ledger.witness_frontier()?;
        if witness.anchor.chain_digest != snapshot.head_digest
            || usize::try_from(witness.anchor.sequence).ok() != Some(snapshot.records().len())
        {
            return Err(Error::Binding(
                "authored publication requires the acknowledged ledger frontier",
            ));
        }
        ledger.verify_active_decision_binding(
            &original.decision.record_id,
            &original.decision.episode_id,
        )?;
        ledger
            .verifier()
            .verify(
                LearningEvidenceRoleV1::Generator,
                &original.evidence,
                &decision_signing_payload_v2(&original.decision)?,
                now,
            )
            .map_err(ProductionLedgerError::from)?;
    }
    Ok((digest, receipt))
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn publish_authored_stopping(
        &mut self,
        request: HcsnAuthoredStoppingRequestV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        Self::require_admission(state, cancellation)?;
        hcsn_authored_stopping_intent_digest_v1(&request.intent)?;
        let mut baseline = PublishedHcsnThreeStepModelV1::load(
            &self.artifacts,
            request.intent.baseline_manifest.clone(),
            request.baseline_snapshot,
            request.baseline_payload,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        let learning = Arc::clone(&self.learning);
        let receipt = learning.with_writer(|ledger| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            let (proposal_digest, original_decision) =
                original_ack(&request.intent, ledger, OriginUse::Current, now)?;
            baseline.predict(&self.artifacts, 0, now)?;
            let mut publication = request.intent.publication.clone();
            publication.now = now;
            let publication = self.artifacts.publish(publication)?;
            Ok(receipt(
                &request.intent,
                proposal_digest,
                original_decision,
                publication,
            ))
        })??;
        Ok(Reply::AuthoredStoppingPublication(Box::new(receipt)))
    }

    pub(super) fn historical_authored_stopping(
        &self,
        intent: HcsnAuthoredStoppingIntentV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let receipt = self.learning.with_writer(|ledger| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            let (proposal_digest, original_decision) = original_ack(
                &intent,
                ledger,
                OriginUse::Historical,
                SharedTerminalClockV1::NativeMilliseconds.now()?,
            )?;
            Ok(self
                .artifacts
                .acknowledged_publication_receipt(&intent.publication)?
                .map(|publication| {
                    Box::new(receipt(
                        &intent,
                        proposal_digest,
                        original_decision,
                        publication,
                    ))
                }))
        })??;
        Ok(Reply::HistoricalAuthoredStoppingPublication(receipt))
    }
}
