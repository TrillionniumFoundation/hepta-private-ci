use super::DecisionIndex;
use super::LearningLedger;
use crate::AuthenticatedDecisionRecordV3;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::input_reservation_context_digest_v1;
use codex_hepta_types::StableId;

impl LearningLedger {
    /// Exact original Decision V3, including revoked history. This immutable
    /// observation neither constructs a worker completion nor renews authority.
    pub fn historical_reserved_decision(
        &self,
        episode_id: &StableId,
    ) -> Result<Option<&LedgerRecord>, LedgerError> {
        let Some(index) = self.decisions.get(episode_id) else {
            return Ok(None);
        };
        if index.reservation_id.is_none() {
            return Ok(None);
        }
        let record = self
            .record_by_id(&index.record_id)?
            .ok_or(LedgerError::InternalInvariant)?;
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV3(value)
                if &value.decision.episode_id == episode_id =>
            {
                Ok(Some(record))
            }
            _ => Err(LedgerError::InternalInvariant),
        }
    }

    pub(super) fn validate_reserved_decision(
        &self,
        value: &AuthenticatedDecisionRecordV3,
    ) -> Result<(), LedgerError> {
        value.validate_binding_structure()?;
        let decision = &value.decision;
        self.validate_authenticated_decision_fields(decision)?;
        let original = self
            .historical_input_reservation(&decision.episode_id)?
            .ok_or(LedgerError::ReservedDecisionBinding)?;
        let LedgerEvent::AuthenticatedInputReservationV1(reserved) = &original.event else {
            return Err(LedgerError::InternalInvariant);
        };
        if !self.record_is_active(original) {
            return Err(LedgerError::EpisodeRevoked(decision.episode_id.to_string()));
        }
        let binding = &value.reservation;
        if binding.reservation_record_id != reserved.record_id
            || binding.reservation_sequence != original.sequence.get()
            || binding.reservation_event_digest != original.event_digest
            || binding.reservation_chain_digest != original.chain_digest
            || binding.input_context_digest
                != input_reservation_context_digest_v1(&reserved.context)?
            || decision.run_snapshot_digest != reserved.context.run_snapshot_digest
            || decision.objective_digest != reserved.context.objective_digest
            || decision.policy_digest != reserved.context.policy_digest
            || decision.generator_id != reserved.generator_id
            || decision.generator_controller_id != reserved.generator_controller_id
            || decision.generator_credential_chain_digest
                != reserved.generator_credential_chain_digest
            || decision.generator_signing_key_digest != reserved.generator_signing_key_digest
            || decision.generator_scope_digest != reserved.generator_scope_digest
            || decision.generator_authority_epoch != reserved.generator_authority_epoch
            || value.trust_distribution_digest != reserved.trust_distribution_digest
            || value.trust_generation != reserved.trust_generation
        {
            return Err(LedgerError::ReservedDecisionBinding);
        }
        Ok(())
    }

    pub(super) fn index_reserved_decision(&mut self, value: &AuthenticatedDecisionRecordV3) {
        let decision = &value.decision;
        self.decisions.insert(
            decision.episode_id.clone(),
            DecisionIndex {
                record_id: decision.record_id.clone(),
                policy_id: decision.generator_id.clone(),
                controller_id: Some(decision.generator_controller_id.clone()),
                credential_chain_digest: Some(decision.generator_credential_chain_digest),
                signing_key_digest: Some(decision.generator_signing_key_digest),
                reservation_id: Some(value.reservation.reservation_record_id.clone()),
            },
        );
    }

    pub(super) fn decision_is_active(&self, decision: &DecisionIndex) -> bool {
        !self.revoked.contains(&decision.record_id)
            && decision
                .reservation_id
                .as_ref()
                .is_none_or(|id| !self.revoked.contains(id))
    }
}
