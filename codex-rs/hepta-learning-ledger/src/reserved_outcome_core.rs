use super::LearningLedger;
use crate::AuthenticatedReservedOutcomeRecordV3;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::ReservedOutcomeBindingV1;

impl LearningLedger {
    pub(super) fn validate_reserved_outcome(
        &self,
        value: &AuthenticatedReservedOutcomeRecordV3,
    ) -> Result<(), LedgerError> {
        value.decision.validate()?;
        let outcome = &value.outcome;
        if self.outcomes.contains_key(&outcome.outcome_id) {
            return Err(LedgerError::OutcomeAlreadyExists(
                outcome.outcome_id.to_string(),
            ));
        }
        let record = self
            .active_record_by_id(&value.decision.decision_record_id)?
            .ok_or(LedgerError::ReservedDecisionBinding)?;
        let LedgerEvent::AuthenticatedDecisionV3(decision) = &record.event else {
            return Err(LedgerError::ReservedDecisionProfileRequired);
        };
        if decision.decision.episode_id != outcome.episode_id
            || ReservedOutcomeBindingV1::for_decision(record)? != value.decision
        {
            return Err(LedgerError::ReservedDecisionBinding);
        }
        let indexed = self
            .decisions
            .get(&outcome.episode_id)
            .ok_or(LedgerError::InternalInvariant)?;
        self.validate_authenticated_outcome_fields(outcome, indexed)
    }
}
