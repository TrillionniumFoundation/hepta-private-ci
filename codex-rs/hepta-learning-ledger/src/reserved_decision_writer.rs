//! Current Generator authentication for a Decision V3 on the original writer.
//!
//! A verified signature attests the bound output claims. This module does not
//! construct a sealed worker completion, execute a worker, or grant model use.

use codex_hepta_types::Digest32;

use super::super::LedgerWriter;
use super::super::ProductionDecisionV2;
use super::super::ProductionLedgerError;
use super::super::decision_signing_payload_v2;
use super::super::require_role;
use super::super::signed_evidence_digest;
use super::super::validate_production_completeness;
use super::HistoricalAppendReceiptV1;
use crate::AppendReceipt;
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedDecisionRecordV3;
use crate::DecisionReservationBindingV1;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::SignedLearningEvidenceV1;

/// Complete post-computation claims for a new, separately signed V3 payload.
/// These public values are not a worker completion or permission to run one.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductionReservedDecisionV3 {
    pub decision: ProductionDecisionV2,
    pub reservation: DecisionReservationBindingV1,
    pub expected_predecessor: Digest32,
    pub expected_trust_distribution_digest: Digest32,
    pub expected_trust_generation: u64,
}

/// Sign all output claims, the original reservation and the post-computation
/// append head. Reusing bounded V2 field bytes does not accept a V2 signature.
pub fn reserved_decision_signing_payload_v3(
    request: &ProductionReservedDecisionV3,
) -> Result<Vec<u8>, ProductionLedgerError> {
    let binding = &request.reservation;
    if binding.reservation_sequence == 0
        || request.expected_trust_generation == 0
        || [
            request.expected_predecessor,
            request.expected_trust_distribution_digest,
            binding.reservation_event_digest,
            binding.reservation_chain_digest,
            binding.input_context_digest,
            binding.canonical_envelope_digest,
            binding.canonical_trace_digest,
            binding.prepared_policy_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
    {
        return Err(ProductionLedgerError::Binding(
            "reserved Decision commitments",
        ));
    }
    let decision = decision_signing_payload_v2(&request.decision)?;
    let mut bytes = b"hepta.learning-ledger.production-reserved-decision.v3".to_vec();
    bytes.extend_from_slice(&(decision.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&decision);
    bytes.extend_from_slice(request.expected_predecessor.as_array());
    bytes.extend_from_slice(request.expected_trust_distribution_digest.as_array());
    bytes.extend_from_slice(&request.expected_trust_generation.to_be_bytes());
    let id = binding.reservation_record_id.as_str().as_bytes();
    bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
    bytes.extend_from_slice(id);
    bytes.extend_from_slice(&binding.reservation_sequence.to_be_bytes());
    for digest in [
        binding.reservation_event_digest,
        binding.reservation_chain_digest,
        binding.input_context_digest,
        binding.canonical_envelope_digest,
        binding.canonical_trace_digest,
        binding.prepared_policy_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(bytes)
}

impl LedgerWriter {
    /// Authenticate current Generator evidence and commit through this writer's
    /// existing durable backend and independent witness. The original core
    /// validates the exact reservation ancestor, identity and trust version.
    ///
    /// An exact replay returns only the ordinary historical AppendReceipt. A
    /// current signature cannot make different evidence or a different head the
    /// original attempt. No result here authorizes worker execution or re-entry.
    pub fn append_reserved_decision_v3(
        &mut self,
        request: ProductionReservedDecisionV3,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        let payload = reserved_decision_signing_payload_v3(&request)?;
        if request.expected_trust_distribution_digest != self.trust.distribution_digest()
            || request.expected_trust_generation != self.trust.generation()
            || request.decision.objective_digest != self.trust.verifier().objective_digest()
        {
            return Err(ProductionLedgerError::Binding(
                "reserved Decision current trust",
            ));
        }
        let verified = self.trust.verifier().verify(
            LearningEvidenceRoleV1::Generator,
            evidence,
            &payload,
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::Generator)?;
        let principal = verified.principal();
        if request.decision.completeness.generator_id != principal.principal_id {
            return Err(ProductionLedgerError::Binding(
                "reserved Decision Generator",
            ));
        }
        let original = self
            .backend
            .core()?
            .historical_input_reservation(&request.decision.episode_id)?
            .ok_or(ProductionLedgerError::Binding(
                "reserved Decision original reservation",
            ))?;
        let LedgerEvent::AuthenticatedInputReservationV1(input) = &original.event else {
            return Err(ProductionLedgerError::Binding(
                "reserved Decision original type",
            ));
        };
        if input.context.ledger_binding != self.backend.binding() {
            return Err(ProductionLedgerError::Binding(
                "reserved Decision ledger owner",
            ));
        }
        let completeness_digest = validate_production_completeness(&request.decision)?;
        let decision = request.decision;
        let event = LedgerEvent::AuthenticatedDecisionV3(AuthenticatedDecisionRecordV3 {
            decision: AuthenticatedDecisionRecordV2 {
                record_id: decision.record_id,
                episode_id: decision.episode_id,
                run_snapshot_digest: decision.run_snapshot_digest,
                objective_digest: decision.objective_digest,
                policy_digest: decision.policy_digest,
                generator_id: principal.principal_id.clone(),
                generator_controller_id: verified.controller_id().clone(),
                generator_credential_chain_digest: principal.credential_chain_digest,
                generator_signing_key_digest: principal.signing_key_digest,
                generator_scope_digest: principal.scope_digest,
                generator_authority_epoch: principal.authority_epoch,
                candidate_ids: decision.candidate_ids,
                selected_candidate_id: decision.selected_candidate_id,
                selected_propensity: decision.selected_propensity,
                candidate_completeness_digest: completeness_digest,
                support_digest: decision.support_digest,
                authentication_digest: signed_evidence_digest(evidence),
            },
            reservation: request.reservation,
            trust_distribution_digest: self.trust.distribution_digest(),
            trust_generation: self.trust.generation(),
        });
        self.commit(request.expected_predecessor, event)
    }

    /// Read the original exact request and evidence through this owner's
    /// already validated history. Expiry, withdrawal or trust rotation does not
    /// erase it. This method never verifies new authority, changes a witness,
    /// re-signs a completion or returns a worker-execution capability.
    pub fn historical_reserved_decision_receipt_v3(
        &self,
        request: &ProductionReservedDecisionV3,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        let Some((record, witness)) = self.historical_record(&request.decision.record_id)? else {
            return Ok(None);
        };
        let LedgerEvent::AuthenticatedDecisionV3(original) = &record.event else {
            return Err(ProductionLedgerError::Binding(
                "historical reserved Decision type",
            ));
        };
        let payload = reserved_decision_signing_payload_v3(request)?;
        let generator = &original.decision;
        if record.predecessor_chain_digest != request.expected_predecessor
            || evidence.role != LearningEvidenceRoleV1::Generator
            || evidence.principal_id != generator.generator_id
            || evidence.payload_digest != Digest32::of_bytes(&payload)
        {
            return Err(ProductionLedgerError::Binding(
                "historical reserved Decision request",
            ));
        }
        let decision = &request.decision;
        let expected = AuthenticatedDecisionRecordV3 {
            decision: AuthenticatedDecisionRecordV2 {
                record_id: decision.record_id.clone(),
                episode_id: decision.episode_id.clone(),
                run_snapshot_digest: decision.run_snapshot_digest,
                objective_digest: decision.objective_digest,
                policy_digest: decision.policy_digest,
                generator_id: generator.generator_id.clone(),
                generator_controller_id: generator.generator_controller_id.clone(),
                generator_credential_chain_digest: generator.generator_credential_chain_digest,
                generator_signing_key_digest: generator.generator_signing_key_digest,
                generator_scope_digest: generator.generator_scope_digest,
                generator_authority_epoch: generator.generator_authority_epoch,
                candidate_ids: decision.candidate_ids.clone(),
                selected_candidate_id: decision.selected_candidate_id.clone(),
                selected_propensity: decision.selected_propensity,
                candidate_completeness_digest: validate_production_completeness(decision)?,
                support_digest: decision.support_digest,
                authentication_digest: signed_evidence_digest(evidence),
            },
            reservation: request.reservation.clone(),
            trust_distribution_digest: request.expected_trust_distribution_digest,
            trust_generation: request.expected_trust_generation,
        };
        self.historical_receipt(
            record,
            witness,
            LedgerEvent::AuthenticatedDecisionV3(expected),
        )
        .map(Some)
    }
}
