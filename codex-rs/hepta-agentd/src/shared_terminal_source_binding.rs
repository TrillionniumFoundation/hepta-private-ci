//! Generator-attested relation between an original Decision and a Replay source.
//!
//! The two support commitments remain distinct. This module never rewrites the
//! Decision, grants source access, or signs evidence. Its caller must obtain the
//! current source from Memory and the exact frozen records from the sole ledger,
//! and repeat both currentness checks at training, publication, load and use.

use std::borrow::Borrow;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::DatasetReceiptError;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const MAX_SOURCE_RECORDS: usize = 4096;

/// A claim for an existing Generator to attest, never a source permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionReplayBindingV1 {
    pub dataset_digest: Digest32,
    pub decision_record_id: StableId,
    pub decision_event_digest: Digest32,
    pub decision_support_digest: Digest32,
    pub source_owner: AgentId,
    pub source_policy_id: Digest32,
    pub source_policy_revision: u64,
    pub source_support_digest: Digest32,
    pub consumer: AgentId,
    pub consumer_workspace_digest: Digest32,
    pub parameter_scope: String,
    pub artifact_consumer: AgentId,
}

/// The exact original Generator signs the relation under already activated trust.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedDecisionReplayBindingV1 {
    pub binding: DecisionReplayBindingV1,
    pub evidence: SignedLearningEvidenceV1,
}

#[derive(Debug, thiserror::Error)]
pub enum DecisionReplayBindingErrorV1 {
    #[error("Decision Replay binding: {0}")]
    Binding(&'static str),
    #[error("Decision Replay evidence: {0}")]
    Evidence(#[from] SignedEvidenceError),
    #[error("Decision Replay dataset: {0}")]
    Dataset(#[from] DatasetReceiptError),
}

impl DecisionReplayBindingV1 {
    /// Derive signing material from owner-read inputs; this does not authorize it.
    pub fn for_decision(
        source: &SharedExperienceUseV1,
        dataset_digest: Digest32,
        record: &LedgerRecord,
    ) -> Result<Self, DecisionReplayBindingErrorV1> {
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event else {
            return Err(DecisionReplayBindingErrorV1::Binding(
                "authenticated Decision",
            ));
        };
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(DecisionReplayBindingErrorV1::Binding("Replay purpose"));
        };
        let binding = Self {
            dataset_digest,
            decision_record_id: decision.record_id.clone(),
            decision_event_digest: record.event_digest,
            decision_support_digest: decision.support_digest,
            source_owner: source.owner_id().clone(),
            source_policy_id: source
                .policy_id()
                .as_str()
                .parse()
                .map_err(|_| DecisionReplayBindingErrorV1::Binding("source policy digest"))?,
            source_policy_revision: source.policy_revision(),
            source_support_digest: source
                .source_support_digest()
                .as_str()
                .parse()
                .map_err(|_| DecisionReplayBindingErrorV1::Binding("source support digest"))?,
            consumer: source.consumer().agent_id().clone(),
            consumer_workspace_digest: source
                .consumer()
                .workspace_sha256()
                .as_str()
                .parse()
                .map_err(|_| DecisionReplayBindingErrorV1::Binding("consumer workspace digest"))?,
            parameter_scope: parameter_scope.clone(),
            artifact_consumer: artifact_consumer.clone(),
        };
        decision_replay_binding_payload_v1(&binding)?;
        Ok(binding)
    }
}

/// Canonical domain-separated bytes signed by the existing Generator.
pub fn decision_replay_binding_payload_v1(
    binding: &DecisionReplayBindingV1,
) -> Result<Vec<u8>, DecisionReplayBindingErrorV1> {
    let digests = [
        binding.dataset_digest,
        binding.decision_event_digest,
        binding.decision_support_digest,
        binding.source_policy_id,
        binding.source_support_digest,
        binding.consumer_workspace_digest,
    ];
    if digests.iter().copied().any(Digest32::is_zero)
        || binding.source_policy_revision == 0
        || binding.parameter_scope.trim().is_empty()
        || binding.parameter_scope.len() > 128
        || binding.parameter_scope.as_bytes().contains(&0)
        || binding.consumer != binding.artifact_consumer
    {
        return Err(DecisionReplayBindingErrorV1::Binding("relation fields"));
    }
    let mut bytes = b"hepta.agentd.decision-replay-binding.v1\0".to_vec();
    for value in [
        binding.decision_record_id.as_str(),
        binding.source_owner.as_str(),
        binding.consumer.as_str(),
        binding.artifact_consumer.as_str(),
        binding.parameter_scope.as_str(),
    ] {
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&binding.source_policy_revision.to_be_bytes());
    Ok(bytes)
}

/// Verify exactly one relation for each authenticated Decision in the dataset.
///
/// Records must come from LedgerWriter::read_dataset_records, the verifier
/// from that same owner's activated trust, and the source from a current Memory
/// Replay read for the consumer. This pure check cannot refresh a cloned grant or
/// prove attestation truth. The returned digest binds the canonical complete
/// signed relation set; retain the signatures for revalidation after admission.
pub fn verify_decision_replay_bindings_v1(
    source: &SharedExperienceUseV1,
    consumer: &FederationConsumerAccess,
    dataset: &DatasetSnapshotReceiptV3,
    records: &[impl Borrow<LedgerRecord>],
    verifier: &LearningEvidenceVerifierV1,
    bindings: &[SignedDecisionReplayBindingV1],
    now: u64,
) -> Result<Digest32, DecisionReplayBindingErrorV1> {
    if source.consumer() != consumer {
        return Err(DecisionReplayBindingErrorV1::Binding("owner/dataset bounds"));
    }
    let decisions = complete_decision_records(dataset, records, verifier, bindings, now)?;
    verify_relations(dataset.snapshot.dataset_digest, &decisions, verifier, bindings, now,
        |_| Some(source))
}

/// Verify the same complete signed relation set with a source for each Decision.
/// The map must cover exactly the original authenticated Decision IDs. Shared
/// sources are permitted; every source must name the same consumer. This pure
/// check neither reads Memory nor refreshes its validity windows or permissions.
pub fn verify_keyed_decision_replay_bindings_v1(
    sources: &BTreeMap<StableId, &SharedExperienceUseV1>,
    consumer: &FederationConsumerAccess,
    dataset: &DatasetSnapshotReceiptV3,
    records: &[impl Borrow<LedgerRecord>],
    verifier: &LearningEvidenceVerifierV1,
    bindings: &[SignedDecisionReplayBindingV1],
    now: u64,
) -> Result<Digest32, DecisionReplayBindingErrorV1> {
    if sources.is_empty() || sources.len() > MAX_SOURCE_RECORDS
        || sources.values().any(|source| source.consumer() != consumer)
    {
        return Err(DecisionReplayBindingErrorV1::Binding("owner/dataset bounds"));
    }
    let decisions = complete_decision_records(dataset, records, verifier, bindings, now)?;
    if decisions.len() != sources.len() || decisions.keys().any(|id| !sources.contains_key(*id)) {
        return Err(DecisionReplayBindingErrorV1::Binding("complete Decision source set"));
    }
    verify_relations(dataset.snapshot.dataset_digest, &decisions, verifier, bindings, now,
        |id| sources.get(id).copied())
}

// Shared complete-dataset preflight also bounds owner work before any Memory I/O.
pub(crate) fn complete_decision_records<'a>(
    dataset: &DatasetSnapshotReceiptV3,
    records: &'a [impl Borrow<LedgerRecord>],
    verifier: &LearningEvidenceVerifierV1,
    bindings: &[SignedDecisionReplayBindingV1],
    now: u64,
) -> Result<BTreeMap<&'a StableId, &'a LedgerRecord>, DecisionReplayBindingErrorV1> {
    if dataset.snapshot.objective_digest != verifier.objective_digest()
        || records.is_empty()
        || records.len() > MAX_SOURCE_RECORDS
        || dataset.snapshot.source_record_digests.len() != records.len()
        || bindings.is_empty()
        || bindings.len() > MAX_SOURCE_RECORDS
    {
        return Err(DecisionReplayBindingErrorV1::Binding(
            "owner/dataset bounds",
        ));
    }
    verify_dataset_snapshot_receipt_v3(dataset, now)?;
    let expected_digests: BTreeSet<_> = dataset
        .snapshot
        .source_record_digests
        .iter()
        .copied()
        .collect();
    let actual_digests: BTreeSet<_> = records
        .iter()
        .map(|record| Borrow::<LedgerRecord>::borrow(record).event_digest)
        .collect();
    if expected_digests.len() != dataset.snapshot.source_record_digests.len()
        || actual_digests.len() != records.len()
        || expected_digests != actual_digests
    {
        return Err(DecisionReplayBindingErrorV1::Binding(
            "exact dataset records",
        ));
    }
    let mut decisions = BTreeMap::new();
    for record in records {
        let record: &LedgerRecord = record.borrow();
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(decision) => {
                if decision.objective_digest != verifier.objective_digest()
                    || decisions
                        .insert(&decision.record_id, record)
                        .is_some()
                {
                    return Err(DecisionReplayBindingErrorV1::Binding("Decision identity"));
                }
            }
            LedgerEvent::Decision(_) => {
                return Err(DecisionReplayBindingErrorV1::Binding("legacy Decision"));
            }
            LedgerEvent::RetrievalAssignment(_)
            | LedgerEvent::Outcome(_)
            | LedgerEvent::Credit(_)
            | LedgerEvent::PromptDelivery(_)
            | LedgerEvent::Revocation(_)
            | LedgerEvent::AuthenticatedOutcomeV2(_)
            | LedgerEvent::CreditBatchV2(_)
            | LedgerEvent::UnlearningLineageV1(_) => {}
        }
    }
    if decisions.len() != bindings.len() {
        return Err(DecisionReplayBindingErrorV1::Binding(
            "complete Decision relation set",
        ));
    }
    let mut seen = BTreeSet::new();
    for signed in bindings {
        if !decisions.contains_key(&signed.binding.decision_record_id) {
            return Err(DecisionReplayBindingErrorV1::Binding("unexpected Decision relation"));
        }
        if !seen.insert(&signed.binding.decision_record_id) {
            return Err(DecisionReplayBindingErrorV1::Binding("duplicate Decision relation"));
        }
    }
    Ok(decisions)
}

fn verify_relations<'a>(
    dataset_digest: Digest32,
    decisions: &BTreeMap<&StableId, &LedgerRecord>,
    verifier: &LearningEvidenceVerifierV1,
    bindings: &[SignedDecisionReplayBindingV1],
    now: u64,
    source_for: impl Fn(&StableId) -> Option<&'a SharedExperienceUseV1>,
) -> Result<Digest32, DecisionReplayBindingErrorV1> {
    let mut authenticated = BTreeMap::new();
    for signed in bindings {
        let Some(record) = decisions.get(&signed.binding.decision_record_id) else {
            return Err(DecisionReplayBindingErrorV1::Binding(
                "unexpected Decision relation",
            ));
        };
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event else {
            return Err(DecisionReplayBindingErrorV1::Binding("authenticated Decision"));
        };
        let source = source_for(&signed.binding.decision_record_id)
            .ok_or(DecisionReplayBindingErrorV1::Binding("complete Decision source set"))?;
        let expected = DecisionReplayBindingV1::for_decision(source, dataset_digest, record)?;
        if signed.binding != expected {
            return Err(DecisionReplayBindingErrorV1::Binding(
                "Decision/source relation",
            ));
        }
        let payload = decision_replay_binding_payload_v1(&signed.binding)?;
        let verified = verifier.verify(
            LearningEvidenceRoleV1::Generator,
            &signed.evidence,
            &payload,
            now,
        )?;
        let principal = verified.principal();
        if principal.principal_id != decision.generator_id
            || verified.controller_id() != &decision.generator_controller_id
            || principal.credential_chain_digest != decision.generator_credential_chain_digest
            || principal.signing_key_digest != decision.generator_signing_key_digest
            || principal.scope_digest != decision.generator_scope_digest
            || principal.authority_epoch != decision.generator_authority_epoch
        {
            return Err(DecisionReplayBindingErrorV1::Binding(
                "original Generator identity",
            ));
        }
        let mut receipt = payload;
        receipt.extend_from_slice(Digest32::of_bytes(&signed.evidence.signing_bytes()).as_array());
        receipt.extend_from_slice(&signed.evidence.signature);
        if authenticated
            .insert(
                &signed.binding.decision_record_id,
                Digest32::of_bytes(&receipt),
            )
            .is_some()
        {
            return Err(DecisionReplayBindingErrorV1::Binding(
                "duplicate Decision relation",
            ));
        }
    }
    let mut bytes = b"hepta.agentd.decision-replay-bindings.v1\0".to_vec();
    bytes.extend_from_slice(verifier.trust_digest().as_array());
    bytes.extend_from_slice(&(authenticated.len() as u64).to_be_bytes());
    for digest in authenticated.values() {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(Digest32::of_bytes(&bytes))
}
