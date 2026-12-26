//! Cold outcome bytes remain facts until every original owner is re-entered.
use super::super::CellHeadTrainingErrorV1 as E;
use super::CellHeadDualTrainingJournalV1;
use super::types::*;
use crate::AnchorWitnessStore;
use crate::CellHeadDualUpdateRequestV1;

impl<W: AnchorWitnessStore> CellHeadDualTrainingJournalV1<W> {
    /// Reconcile the actual original file/witness, then re-enter the same
    /// ModelUpdate and every source for this training-result consumer only.
    /// A new lease cannot retrospectively qualify an old withdrawn attempt.
    pub fn with_recorded_completion<A: CellHeadDualTrainingAuthorizationOwnerV1, T>(
        &mut self,
        request: &CellHeadDualUpdateRequestV1,
        authorization: &mut A,
        consume: impl FnOnce(CellHeadDualCompletedEntryV1<'_>) -> T,
    ) -> Result<CellHeadDualTrainingRecordedUseOutcomeV1<T>, E> {
        self.store.recover()?;
        let (admission, outcome) = match self.readback(request)? {
            CellHeadDualTrainingStatusV1::OutcomeRecorded { admission, outcome } => {
                (admission, outcome)
            }
            CellHeadDualTrainingStatusV1::Empty
            | CellHeadDualTrainingStatusV1::AdmittedUnknown(_) => {
                return Err(E::AttemptAlreadyAdmitted);
            }
        };
        let owners = self.store.owners.clone();
        let usage = CellHeadDualTrainingUseV1 {
            owners: &owners,
            inputs: &admission.inputs,
            digest: admission.use_digest,
        };
        let mut captured = None;
        let exit = authorization.with_model_update(&usage, |model_entry, guard| {
            let before_consumer = guard.observe_all(&usage);
            let mut qualification = if model_entry == admission.model_update {
                Ok(())
            } else {
                Err(E::AuthorizationChanged)
            };
            qualification = qualification
                .and_then(|()| {
                    super::outcome_validate::qualification(&owners, &admission, &outcome)
                })
                .and_then(|()| {
                    super::grants::equal_to_admission(&owners, &admission, &before_consumer)
                });
            let (consumer, after_consumer) = if qualification.is_ok() {
                let value = consume(CellHeadDualCompletedEntryV1 {
                    usage: &usage,
                    outcome: &outcome,
                });
                let current = guard.observe_all(&usage);
                qualification = super::grants::equal_to_admission(&owners, &admission, &current);
                (Some(value), Some(current))
            } else {
                (None, None)
            };
            captured = Some(CellHeadDualTrainingRecordedUseOutcomeV1 {
                model_entry: Ok(model_entry),
                before_consumer,
                consumer,
                after_consumer,
                model_scope_exit: Err(E::AuthorizationUnavailable),
                qualification,
            });
        });
        if let Some(mut outcome) = captured {
            outcome.model_scope_exit = exit.clone();
            if let Err(error) = exit {
                outcome.qualification = Err(error);
            }
            return Ok(outcome);
        }
        let error = exit.err().unwrap_or(E::InvalidInput);
        Ok(CellHeadDualTrainingRecordedUseOutcomeV1 {
            model_entry: Err(error.clone()),
            before_consumer: authorization.observe_all(&usage),
            consumer: None,
            after_consumer: None,
            model_scope_exit: Err(error.clone()),
            qualification: Err(error),
        })
    }
}
