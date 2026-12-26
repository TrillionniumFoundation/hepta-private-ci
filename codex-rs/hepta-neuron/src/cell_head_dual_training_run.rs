//! Retain numerical facts across write failure or original-authority loss.
use super::super::CellHeadTrainingErrorV1 as E;
use super::CellHeadDualTrainingJournalV1;
use super::CellHeadDualTrainingPermitV1;
use super::types::*;
use crate::AnchorWitnessStore;

impl<W: AnchorWitnessStore, A: CellHeadDualTrainingAuthorizationOwnerV1>
    CellHeadDualTrainingPermitV1<'_, '_, W, A>
{
    /// The completion callback is provisional to the following current checks
    /// and original ModelUpdate wrapper exit. Its value is kept on refusal;
    /// neither that value nor historical bytes carry future-use authority.
    pub fn run_with<T>(
        self,
        consume: impl FnOnce(CellHeadDualCompletedEntryV1<'_>) -> T,
    ) -> Result<CellHeadDualTrainingRunOutcomeV1<T>, E> {
        let Self {
            journal,
            learner,
            authorization,
        } = self;
        journal.store.require_healthy()?;
        let admission = match &journal.store.status {
            CellHeadDualTrainingStatusV1::AdmittedUnknown(a) => a.clone(),
            CellHeadDualTrainingStatusV1::Empty
            | CellHeadDualTrainingStatusV1::OutcomeRecorded { .. } => {
                return Err(E::AttemptAlreadyAdmitted);
            }
        };
        if learner.attempt_receipt().is_some() {
            return Err(E::AttemptAlreadyAdmitted);
        }
        learner.check_request(&admission.inputs.request)?;
        let (parent, binding, rows) = learner.admission_parts();
        if parent != &admission.inputs.parent
            || binding != &admission.inputs.binding
            || rows != admission.inputs.material_observations
        {
            return Err(E::ContextMismatch);
        }
        let owners = journal.store.owners.clone();
        let usage = CellHeadDualTrainingUseV1 {
            owners: &owners,
            inputs: &admission.inputs,
            digest: admission.use_digest,
        };
        let mut consume = Some(consume);
        // Capture outside the original token wrapper. A verifier may execute
        // its closure and then deny on its own exit check; the fit is not lost.
        let mut captured = None;
        let exit = authorization.with_model_update(&usage, |model_entry, guard| {
            let before_fit = guard.observe_all(&usage);
            let mut live_integrity = Ok(());
            if model_entry == admission.model_update
                && super::grants::equal_to_admission(&owners, &admission, &before_fit).is_ok()
            {
                let returned = learner.propose(&admission.inputs.request);
                if learner
                    .attempt_receipt()
                    .is_none_or(|receipt| receipt.result != returned)
                {
                    live_integrity = Err(E::ContextMismatch);
                }
            }
            let outcome = CellHeadDualTrainingRecordedOutcomeV1 {
                model_entry: Ok(model_entry),
                before_fit,
                attempt: learner.attempt_receipt().cloned(),
                artifact: learner.candidate_artifact().cloned(),
                before_record: guard.observe_all(&usage),
            };
            captured = Some(journal.finish_record(
                &admission,
                &usage,
                outcome,
                guard,
                &mut consume,
                live_integrity,
            ));
        });
        if let Some(mut outcome) = captured {
            outcome.model_scope_exit = exit.clone();
            if let Err(error) = exit {
                outcome.qualification = Err(error);
            }
            return Ok(outcome);
        }
        let error = exit.err().unwrap_or(E::InvalidInput);
        let outcome = CellHeadDualTrainingRecordedOutcomeV1 {
            model_entry: Err(error.clone()),
            before_fit: authorization.observe_all(&usage),
            attempt: None,
            artifact: None,
            before_record: authorization.observe_all(&usage),
        };
        let mut outcome = journal.finish_record(
            &admission,
            &usage,
            outcome,
            authorization,
            &mut consume,
            Ok(()),
        );
        outcome.model_scope_exit = Err(error.clone());
        outcome.qualification = Err(error);
        Ok(outcome)
    }
}

impl<W: AnchorWitnessStore> CellHeadDualTrainingJournalV1<W> {
    fn finish_record<T>(
        &mut self,
        admission: &CellHeadDualTrainingAdmissionV1,
        usage: &CellHeadDualTrainingUseV1<'_>,
        outcome: CellHeadDualTrainingRecordedOutcomeV1,
        guard: &mut dyn CellHeadDualTrainingCurrentGuardV1,
        consume: &mut Option<impl FnOnce(CellHeadDualCompletedEntryV1<'_>) -> T>,
        live_integrity: Result<(), E>,
    ) -> CellHeadDualTrainingRunOutcomeV1<T> {
        let storage = live_integrity.and_then(|()| {
            super::outcome_validate::validate(usage.owners, admission, &outcome)?;
            let bytes = super::outcome::encode(
                &outcome,
                admission.inputs.owner_budget.maximum_frame_payload_bytes,
            )?;
            if super::outcome::decode(&bytes, usage.owners, admission)? != outcome {
                return Err(E::ContextMismatch);
            }
            self.store.persist(&bytes)?;
            self.store.status = CellHeadDualTrainingStatusV1::OutcomeRecorded {
                admission: Box::new(admission.clone()),
                outcome: Box::new(outcome.clone()),
            };
            Ok(())
        });
        // Always run all independent checks, including after an uncertain write.
        // The second frame cannot claim to contain this subsequent observation.
        let after_record = guard.observe_all(usage);
        let mut qualification = storage
            .clone()
            .and_then(|()| {
                super::outcome_validate::qualification(usage.owners, admission, &outcome)
            })
            .and_then(|()| {
                super::grants::equal_to_admission(usage.owners, admission, &after_record)
            });
        let mut consumer = None;
        let mut after_consumer = None;
        if qualification.is_ok() {
            match consume.take() {
                Some(consume) => {
                    consumer = Some(consume(CellHeadDualCompletedEntryV1 {
                        usage,
                        outcome: &outcome,
                    }));
                    let current = guard.observe_all(usage);
                    qualification =
                        super::grants::equal_to_admission(usage.owners, admission, &current);
                    after_consumer = Some(current);
                }
                None => qualification = Err(E::InvalidInput),
            }
        }
        CellHeadDualTrainingRunOutcomeV1 {
            recorded_outcome: outcome,
            storage,
            after_record: Some(after_record),
            consumer,
            after_consumer,
            model_scope_exit: Err(E::AuthorizationUnavailable),
            qualification,
        }
    }
}
