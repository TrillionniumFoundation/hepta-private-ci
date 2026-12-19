//! Native owner-produced training attempts for the existing terminal profile.
//! Fit observations do not authorize CellUpdate: working memory remains absent.
//! Source acquisition/verification and payload encoding are outside fit elapsed.

use codex_hepta_bellman_operator::LearnedOperatorError;
use codex_hepta_bellman_operator::StrictLearnedOperatorError;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_bellman_operator::TerminalCellFitWorkV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::SharedExperienceUseV1;

use super::AgentdSharedReplayHostV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError;
use super::bound_training::SharedTerminalSourceRelationV1;
use crate::SignedDecisionReplayBindingV1;
use crate::verify_decision_replay_bindings_v1;

/// Only the native owner constructs this value. None means fit was not entered;
/// it never means a measured zero cost. An ordinary fit Err retains its work.
#[derive(Debug)]
pub struct SharedTerminalTrainingAttemptV1 {
    outcome: Result<SharedTerminalCandidateV1, SharedTerminalCellError>,
    fit_work: Option<TerminalCellFitWorkV1>,
}

impl SharedTerminalTrainingAttemptV1 {
    pub fn outcome(&self) -> Result<&SharedTerminalCandidateV1, &SharedTerminalCellError> {
        self.outcome.as_ref()
    }

    pub fn fit_work(&self) -> Option<&TerminalCellFitWorkV1> {
        self.fit_work.as_ref()
    }

    pub fn into_parts(
        self,
    ) -> (
        Result<SharedTerminalCandidateV1, SharedTerminalCellError>,
        Option<TerminalCellFitWorkV1>,
    ) {
        (self.outcome, self.fit_work)
    }

    pub(crate) fn before_fit(error: SharedTerminalCellError) -> Self {
        Self {
            outcome: Err(error),
            fit_work: None,
        }
    }

    pub(crate) fn control_error(error: WorkControlError) -> SharedTerminalCellError {
        TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
            LearnedOperatorError::WorkControl(error),
        ))
        .into()
    }

    /// Preserve an earlier fit error. A later owner refusal destroys a successful
    /// candidate while retaining the actual fit observation.
    pub(crate) fn reject_candidate(&mut self, error: SharedTerminalCellError) {
        if self.outcome.is_ok() {
            self.outcome = Err(error);
        }
    }

    pub(crate) fn finish_control(&mut self, control: &WorkControlV1) {
        if self.outcome.is_ok() {
            let check = self
                .fit_work
                .as_ref()
                .and_then(codex_hepta_bellman_operator::TerminalCellFitWorkV1::required_units)
                .ok_or(SharedTerminalCellError::Binding(
                    "missing observed fit work",
                ))
                .and_then(|units| control.checkpoint(units).map_err(Self::control_error));
            if let Err(error) = check {
                self.reject_candidate(error);
            }
        }
    }
}

impl AgentdSharedReplayHostV1 {
    /// Called by the native actor while holding its actual learning writer.
    /// No caller-provided artifact, meter result or authorization flag is accepted.
    pub(crate) fn fit_bound_observed_from_source(
        source: SharedExperienceUseV1,
        ledger: &LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        profile: TerminalCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
        control: &WorkControlV1,
    ) -> SharedTerminalTrainingAttemptV1 {
        let mut fit_work = None;
        let outcome = (|| {
            control
                .checkpoint(0)
                .map_err(SharedTerminalTrainingAttemptV1::control_error)?;
            let frozen = freeze_terminal_cell_from_owner_v1(ledger, dataset, profile, now)?;
            let records = ledger.read_dataset_records(dataset, now)?;
            let digest = verify_decision_replay_bindings_v1(
                &source,
                source.consumer(),
                dataset,
                &records,
                ledger.verifier(),
                &bindings,
                now,
            )?;
            drop(records);
            let (outcome, work) = frozen.fit_observed_v3(ledger, now, control).into_parts();
            fit_work = Some(work);
            let artifact = outcome?;
            let candidate = SharedTerminalCandidateV1::from_artifact(
                artifact,
                dataset,
                source,
                SharedTerminalSourceRelationV1::GeneratorAttested { bindings, digest },
            )?;
            candidate.revalidate_ledger(ledger, now)?;
            Ok(candidate)
        })();
        let mut attempt = SharedTerminalTrainingAttemptV1 { outcome, fit_work };
        attempt.finish_control(control);
        attempt
    }
}
