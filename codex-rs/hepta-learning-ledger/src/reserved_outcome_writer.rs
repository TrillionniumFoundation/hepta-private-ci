//! Explicit Observer authentication for a reserved Decision's outcome.

use super::LedgerWriter;
use super::ProductionLedgerError;
use super::ensure_independent_from_decision;
use super::outcome_signing_payload_v2;
use super::require_role;
use super::signed_evidence_digest;
use super::validate_outcome_time;
use crate::AppendReceipt;
use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::AuthenticatedOutcomeV1;
use crate::AuthenticatedReservedOutcomeRecordV3;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::OutcomeTerminalityV1;
use crate::ReservedOutcomeBindingV1;
use crate::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;

/// Current Observer claims and the exact reserved Decision they concern.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductionReservedOutcomeV3 {
    pub outcome: AuthenticatedOutcomeV1,
    pub decision: ReservedOutcomeBindingV1,
}

/// The V3 domain and full Decision reference prevent reusing a V2 signature.
pub fn reserved_outcome_signing_payload_v3(
    request: &ProductionReservedOutcomeV3,
) -> Result<Vec<u8>, ProductionLedgerError> {
    request.decision.validate()?;
    let nested = outcome_signing_payload_v2(&request.outcome);
    let mut bytes = b"hepta.learning-ledger.production-reserved-outcome.v3".to_vec();
    bytes.extend_from_slice(&(nested.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&nested);
    request.decision.encode(&mut bytes);
    Ok(bytes)
}

impl LedgerWriter {
    /// Verify the current independent Observer and append through the original
    /// durable owner. This authenticates an outcome claim, not physical work.
    pub fn append_reserved_outcome_v3(
        &mut self,
        expected_predecessor: Digest32,
        request: ProductionReservedOutcomeV3,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        let payload = reserved_outcome_signing_payload_v3(&request)?;
        let verified = self.trust.verifier().verify(
            LearningEvidenceRoleV1::Observer,
            evidence,
            &payload,
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::Observer)?;
        let outcome = request.outcome;
        if verified.principal() != &outcome.observer {
            return Err(ProductionLedgerError::Binding("reserved outcome observer"));
        }
        validate_outcome_time(&outcome, now)?;
        let record = self
            .backend
            .core()?
            .historical_reserved_decision(&outcome.episode_id)?
            .ok_or(ProductionLedgerError::AuthenticatedDecisionRequired)?;
        let LedgerEvent::AuthenticatedDecisionV3(decision) = &record.event else {
            return Err(ProductionLedgerError::Binding("reserved outcome Decision"));
        };
        if ReservedOutcomeBindingV1::for_decision(record)? != request.decision
            || decision.decision.objective_digest != self.trust.verifier().objective_digest()
        {
            return Err(ProductionLedgerError::Binding(
                "reserved outcome Decision identity",
            ));
        }
        ensure_independent_from_decision(&decision.decision, &verified)?;
        let principal = verified.principal();
        let event =
            LedgerEvent::AuthenticatedReservedOutcomeV3(AuthenticatedReservedOutcomeRecordV3 {
                outcome: AuthenticatedOutcomeRecordV2 {
                    record_id: outcome.record_id,
                    outcome_id: outcome.outcome_id,
                    episode_id: outcome.episode_id,
                    observer_id: principal.principal_id.clone(),
                    observer_controller_id: verified.controller_id().clone(),
                    observer_credential_chain_digest: principal.credential_chain_digest,
                    observer_signing_key_digest: principal.signing_key_digest,
                    observer_scope_digest: principal.scope_digest,
                    observer_authority_epoch: principal.authority_epoch,
                    observed_at: outcome.observed_at,
                    value: outcome.value,
                    unit_profile_digest: outcome.unit_profile_digest,
                    support_digest: outcome.support_digest,
                    latest_observable_at: outcome.watermark.latest_observable_at,
                    expected_delay_profile_digest: outcome.watermark.expected_delay_profile_digest,
                    terminality: match outcome.watermark.terminality {
                        OutcomeTerminalityV1::Pending => AuthenticatedOutcomeTerminality::Pending,
                        OutcomeTerminalityV1::Censored => AuthenticatedOutcomeTerminality::Censored,
                        OutcomeTerminalityV1::Terminal => AuthenticatedOutcomeTerminality::Terminal,
                    },
                    censoring_reason: outcome.watermark.censoring_reason,
                    correction_predecessor: outcome.watermark.correction_predecessor,
                    finalized_at: outcome.watermark.finalized_at,
                    authentication_digest: signed_evidence_digest(evidence),
                },
                decision: request.decision,
            });
        self.commit(expected_predecessor, event)
    }
}
