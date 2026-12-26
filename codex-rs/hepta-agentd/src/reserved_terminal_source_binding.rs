//! Original-Generator attestations for reservation-preserving Replay datasets.
//!
//! This relation binds actual typed rows to the original V3 event and Memory
//! source. It is not evidence that a worker executed or that a target is true.
//! The consumer reopens the actual Ledger owner; a reconstructed public receipt
//! cannot substitute for the owner's admitted, current dependency closure.

use std::collections::BTreeMap;

use codex_hepta_learning_ledger::DecisionReservationBindingV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::ReservedDatasetSnapshotReceiptV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::VerifiedLearningEvidenceV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellHeadSourceRowsViewV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::DecisionReplayBindingErrorV1;
use crate::DecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;

const MAX_RELATIONS: usize = 4096;
const MAX_VERIFIED_WINDOWS: usize = 16 * MAX_RELATIONS;

/// Signing material only. `source.decision_event_digest` is the original outer
/// V3 event, never the digest of a synthetic V2 event. The common source fields
/// reuse a representation; the signature has a separate V3 relation domain.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ReservedDecisionReplayBindingV1 {
    pub source: DecisionReplayBindingV1,
    pub typed_rows_digest: Digest32,
    pub decision_sequence: u64,
    pub decision_chain_digest: Digest32,
    pub reservation: DecisionReservationBindingV1,
    pub generator_id: StableId,
    pub generator_controller_id: StableId,
    pub generator_credential_chain_digest: Digest32,
    pub generator_signing_key_digest: Digest32,
    pub generator_scope_digest: Digest32,
    pub generator_authority_epoch: u64,
    pub trust_distribution_digest: Digest32,
    pub trust_generation: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedReservedDecisionReplayBindingV1 {
    pub binding: ReservedDecisionReplayBindingV1,
    pub evidence: SignedLearningEvidenceV1,
}

#[derive(Debug, thiserror::Error)]
pub enum ReservedDecisionReplayErrorV1 {
    #[error("reserved Decision Replay binding: {0}")]
    Binding(&'static str),
    #[error("reserved Decision Replay source: {0}")]
    Source(#[from] DecisionReplayBindingErrorV1),
    #[error("reserved Decision Replay ledger: {0}")]
    Ledger(#[from] ProductionLedgerError),
    #[error("reserved Decision Replay signature: {0}")]
    Evidence(#[from] SignedEvidenceError),
}

/// Canonical records borrowed from one actual owner after its complete current
/// dataset check. This private-field view may be reused for policy shards only
/// at the same check timestamp; each later consumer boundary must read anew.
/// A read still replays the frozen ledger prefix, whose size is not bounded by
/// the selected-record limit. Deduplication reduces repeats, not that cost.
pub(crate) struct ReservedDecisionReplayViewV1<'a> {
    owner: &'a LedgerWriter,
    dataset: &'a ReservedDatasetSnapshotReceiptV1,
    records: Vec<&'a LedgerRecord>,
    verified_at: u64,
    evaluator: VerifiedLearningEvidenceV1,
    generator_windows: BTreeMap<(StableId, u64, u64), VerifiedLearningEvidenceV1>,
}

impl<'a> ReservedDecisionReplayViewV1<'a> {
    pub(crate) fn read(
        owner: &'a LedgerWriter,
        dataset: &'a ReservedDatasetSnapshotReceiptV1,
        now: u64,
    ) -> Result<Self, ReservedDecisionReplayErrorV1> {
        let (records, evaluator) =
            owner.read_reserved_dataset_records_with_authority_v1(dataset, now)?;
        if records.is_empty() || records.len() > MAX_RELATIONS {
            return Err(ReservedDecisionReplayErrorV1::Binding("record bounds"));
        }
        Ok(Self {
            owner,
            dataset,
            records,
            verified_at: now,
            evaluator,
            generator_windows: BTreeMap::new(),
        })
    }

    /// Recheck the original authenticated validity windows after expensive
    /// projection and row work. The immutable owner borrow keeps the admitted
    /// records and trust unchanged; this neither replays history nor renews any
    /// signature. Later consumer boundaries must still construct a fresh view.
    pub(crate) fn verify_windows_at(&self, now: u64) -> Result<(), ReservedDecisionReplayErrorV1> {
        self.owner.verifier().require_current(now)?;
        self.evaluator
            .revalidate_current(self.owner.verifier(), now)?;
        for verified in self.generator_windows.values() {
            verified.revalidate_current(self.owner.verifier(), now)?;
        }
        Ok(())
    }
}

/// Derive the complete signing set from an actual owner's admitted dataset.
///
/// This explicit profile requires all decisions to be V3. Mixed-profile
/// datasets require separate source relations and are not silently downgraded.
/// Memory currentness must be supplied by its live Replay consumer.
pub fn reserved_decision_replay_bindings_v1(
    owner: &LedgerWriter,
    dataset: &ReservedDatasetSnapshotReceiptV1,
    source: &SharedExperienceUseV1,
    rows: &CellHeadSourceRowsViewV1,
    now: u64,
) -> Result<Vec<ReservedDecisionReplayBindingV1>, ReservedDecisionReplayErrorV1> {
    ReservedDecisionReplayViewV1::read(owner, dataset, now)?.derive(source, rows)
}

impl ReservedDecisionReplayViewV1<'_> {
    pub(crate) fn derive(
        &self,
        source: &SharedExperienceUseV1,
        rows: &CellHeadSourceRowsViewV1,
    ) -> Result<Vec<ReservedDecisionReplayBindingV1>, ReservedDecisionReplayErrorV1> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(ReservedDecisionReplayErrorV1::Binding("Replay purpose"));
        };
        let typed_rows_digest = Digest32::of_bytes(
            &rows
                .to_payload_bytes(1_048_576)
                .map_err(|_| ReservedDecisionReplayErrorV1::Binding("typed rows"))?,
        );
        let parse = |value: &str| {
            value
                .parse::<Digest32>()
                .map_err(|_| ReservedDecisionReplayErrorV1::Binding("source digest"))
        };
        let mut bindings = BTreeMap::new();
        for record in &self.records {
            let reserved = match &record.event {
                LedgerEvent::AuthenticatedDecisionV3(value) => value,
                LedgerEvent::AuthenticatedDecisionV2(_) | LedgerEvent::Decision(_) => {
                    return Err(ReservedDecisionReplayErrorV1::Binding(
                        "V3 decision profile",
                    ));
                }
                LedgerEvent::AuthenticatedInputReservationV1(_)
                | LedgerEvent::AuthenticatedReservedOutcomeV3(_)
                | LedgerEvent::AuthenticatedOutcomeV2(_)
                | LedgerEvent::RetrievalAssignment(_)
                | LedgerEvent::Outcome(_)
                | LedgerEvent::Credit(_)
                | LedgerEvent::PromptDelivery(_)
                | LedgerEvent::Revocation(_)
                | LedgerEvent::CreditBatchV2(_)
                | LedgerEvent::UnlearningLineageV1(_) => continue,
            };
            let decision = &reserved.decision;
            let binding = ReservedDecisionReplayBindingV1 {
                source: DecisionReplayBindingV1 {
                    dataset_digest: self.dataset.dataset.snapshot.dataset_digest,
                    decision_record_id: decision.record_id.clone(),
                    decision_event_digest: record.event_digest,
                    decision_support_digest: decision.support_digest,
                    source_owner: source.owner_id().clone(),
                    source_policy_id: parse(source.policy_id().as_str())?,
                    source_policy_revision: source.policy_revision(),
                    source_support_digest: parse(source.source_support_digest().as_str())?,
                    consumer: source.consumer().agent_id().clone(),
                    consumer_workspace_digest: parse(
                        source.consumer().workspace_sha256().as_str(),
                    )?,
                    parameter_scope: parameter_scope.clone(),
                    artifact_consumer: artifact_consumer.clone(),
                },
                typed_rows_digest,
                decision_sequence: record.sequence.get(),
                decision_chain_digest: record.chain_digest,
                reservation: reserved.reservation.clone(),
                generator_id: decision.generator_id.clone(),
                generator_controller_id: decision.generator_controller_id.clone(),
                generator_credential_chain_digest: decision.generator_credential_chain_digest,
                generator_signing_key_digest: decision.generator_signing_key_digest,
                generator_scope_digest: decision.generator_scope_digest,
                generator_authority_epoch: decision.generator_authority_epoch,
                trust_distribution_digest: reserved.trust_distribution_digest,
                trust_generation: reserved.trust_generation,
            };
            reserved_decision_replay_payload_v1(&binding)?;
            if bindings
                .insert(decision.record_id.clone(), binding)
                .is_some()
            {
                return Err(ReservedDecisionReplayErrorV1::Binding("duplicate Decision"));
            }
        }
        if bindings.is_empty() {
            return Err(ReservedDecisionReplayErrorV1::Binding(
                "missing V3 Decision",
            ));
        }
        Ok(bindings.into_values().collect())
    }
}

/// Independent signing domain covering original ancestry, outputs and rows.
pub fn reserved_decision_replay_payload_v1(
    binding: &ReservedDecisionReplayBindingV1,
) -> Result<Vec<u8>, ReservedDecisionReplayErrorV1> {
    let ancestor = &binding.reservation;
    let digests = [
        binding.typed_rows_digest,
        binding.decision_chain_digest,
        ancestor.reservation_event_digest,
        ancestor.reservation_chain_digest,
        ancestor.input_context_digest,
        ancestor.canonical_envelope_digest,
        ancestor.canonical_trace_digest,
        ancestor.prepared_policy_digest,
        binding.generator_credential_chain_digest,
        binding.generator_signing_key_digest,
        binding.generator_scope_digest,
        binding.trust_distribution_digest,
    ];
    if digests.iter().copied().any(Digest32::is_zero)
        || ancestor.reservation_sequence == 0
        || binding.decision_sequence <= ancestor.reservation_sequence
        || binding.generator_authority_epoch == 0
        || binding.trust_generation == 0
    {
        return Err(ReservedDecisionReplayErrorV1::Binding("relation fields"));
    }
    let mut bytes = b"hepta.agentd.reserved-decision-replay-binding.v1\0".to_vec();
    let common = decision_replay_binding_payload_v1(&binding.source)?;
    bytes.extend_from_slice(&(common.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&common);
    for id in [
        &ancestor.reservation_record_id,
        &binding.generator_id,
        &binding.generator_controller_id,
    ] {
        bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        ancestor.reservation_sequence,
        binding.decision_sequence,
        binding.generator_authority_epoch,
        binding.trust_generation,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Ok(bytes)
}

/// Revalidate through the original Ledger owner and its currently activated
/// trust. Exactly one original-Generator signature is required per V3 Decision.
/// The returned content identity grants no training or runtime permission.
pub fn verify_reserved_decision_replay_bindings_v1(
    owner: &LedgerWriter,
    dataset: &ReservedDatasetSnapshotReceiptV1,
    source: &SharedExperienceUseV1,
    rows: &CellHeadSourceRowsViewV1,
    signed: &[SignedReservedDecisionReplayBindingV1],
    now: u64,
) -> Result<Digest32, ReservedDecisionReplayErrorV1> {
    if signed.is_empty() || signed.len() > MAX_RELATIONS {
        return Err(ReservedDecisionReplayErrorV1::Binding("signature bounds"));
    }
    ReservedDecisionReplayViewV1::read(owner, dataset, now)?.verify(source, rows, signed, now)
}

impl ReservedDecisionReplayViewV1<'_> {
    pub(crate) fn verify(
        &mut self,
        source: &SharedExperienceUseV1,
        rows: &CellHeadSourceRowsViewV1,
        signed: &[SignedReservedDecisionReplayBindingV1],
        now: u64,
    ) -> Result<Digest32, ReservedDecisionReplayErrorV1> {
        if signed.is_empty() || signed.len() > MAX_RELATIONS {
            return Err(ReservedDecisionReplayErrorV1::Binding("signature bounds"));
        }
        if now != self.verified_at {
            return Err(ReservedDecisionReplayErrorV1::Binding("view time changed"));
        }
        let expected = self.derive(source, rows)?;
        let mut by_id = BTreeMap::new();
        for relation in signed {
            if by_id
                .insert(&relation.binding.source.decision_record_id, relation)
                .is_some()
            {
                return Err(ReservedDecisionReplayErrorV1::Binding(
                    "duplicate signature",
                ));
            }
        }
        if expected.len() != signed.len() {
            return Err(ReservedDecisionReplayErrorV1::Binding(
                "complete relation set",
            ));
        }
        let mut result = b"hepta.agentd.reserved-decision-replay-bindings.v1\0".to_vec();
        result.extend_from_slice(self.owner.verifier().trust_digest().as_array());
        result.extend_from_slice(&(expected.len() as u64).to_be_bytes());
        let mut windows = BTreeMap::new();
        for binding in expected {
            let relation = by_id
                .get(&binding.source.decision_record_id)
                .ok_or(ReservedDecisionReplayErrorV1::Binding("missing signature"))?;
            if relation.binding != binding {
                return Err(ReservedDecisionReplayErrorV1::Binding(
                    "exact source and ancestry",
                ));
            }
            let payload = reserved_decision_replay_payload_v1(&binding)?;
            let verified = self.owner.verifier().verify(
                LearningEvidenceRoleV1::Generator,
                &relation.evidence,
                &payload,
                now,
            )?;
            let principal = verified.principal();
            if principal.principal_id != binding.generator_id
                || verified.controller_id() != &binding.generator_controller_id
                || principal.credential_chain_digest != binding.generator_credential_chain_digest
                || principal.signing_key_digest != binding.generator_signing_key_digest
                || principal.scope_digest != binding.generator_scope_digest
                || principal.authority_epoch != binding.generator_authority_epoch
            {
                return Err(ReservedDecisionReplayErrorV1::Binding("original Generator"));
            }
            // Every payload/signature was verified above. Only identical time
            // windows for the same immutable trusted principal are coalesced;
            // no row, policy, payload or signature verification is skipped.
            windows
                .entry((
                    relation.evidence.principal_id.clone(),
                    relation.evidence.issued_at,
                    relation.evidence.expires_at,
                ))
                .or_insert(verified);
            let mut authenticated = payload;
            authenticated.extend_from_slice(&relation.evidence.signing_bytes());
            authenticated.extend_from_slice(&relation.evidence.signature);
            result.extend_from_slice(Digest32::of_bytes(&authenticated).as_array());
        }
        let additional = windows
            .keys()
            .filter(|key| !self.generator_windows.contains_key(*key))
            .count();
        if self
            .generator_windows
            .len()
            .checked_add(additional)
            .is_none_or(|count| count > MAX_VERIFIED_WINDOWS)
        {
            return Err(ReservedDecisionReplayErrorV1::Binding(
                "verified window bounds",
            ));
        }
        self.generator_windows.extend(windows);
        Ok(Digest32::of_bytes(&result))
    }
}
