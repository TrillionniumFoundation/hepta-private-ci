//! Actual native actor wiring for observed terminal fits; no new authority.

use std::sync::Arc;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use super::SharedTerminalRuntimeRecoveryV1 as Recovery;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use super::SharedTerminalRuntimeRequestV1 as Request;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalTrainingAttemptV1 as Attempt;
use crate::shared_terminal_clock::SharedTerminalClockV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn train_bound_observed(
        &self,
        request: Request,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let Request::TrainBoundObserved {
            policy_id,
            dataset,
            profile,
            source_bindings,
            control,
        } = request
        else {
            return Err(Error::Binding("observed training request"));
        };
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let learning = Arc::clone(&self.learning);
        let source = match control.checkpoint(0) {
            Ok(()) => self.replay.read_source(&policy_id).await,
            Err(error) => Err(Attempt::control_error(error)),
        };
        let mut attempt = match source {
            Err(error) => Attempt::before_fit(error),
            Ok(source) => learning.with_writer(|writer| {
                let admitted_now = Self::require_admission(state, cancellation)
                    .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))
                    .and_then(|()| clock.now());
                match admitted_now {
                    Err(error) => Attempt::before_fit(error),
                    Ok(now) => AgentdSharedReplayHostV1::fit_bound_observed_from_source(
                        source,
                        writer,
                        &dataset,
                        profile,
                        source_bindings,
                        now,
                        &control,
                    ),
                }
            })?,
        };
        if let Ok(candidate) = attempt.outcome() {
            let mut check_ledger = |candidate: &SharedTerminalCandidateV1, _| {
                learning
                    .with_writer(|writer| {
                        Self::require_admission(state, cancellation).map_err(|_| {
                            SharedTerminalCellError::Binding("native owner admission")
                        })?;
                        candidate.revalidate_ledger(writer, clock.now()?)
                    })
                    .map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
            };
            let current = self
                .replay
                .revalidate_with_ledger_check(candidate, clock, &mut check_ledger)
                .await;
            if let Err(error) = current {
                attempt.reject_candidate(error);
            }
        }
        attempt.finish_control(&control);
        Ok(Reply::TrainingAttempt(Box::new(attempt)))
    }

    pub(crate) fn admission_changed_reply(reply: Reply) -> Error {
        let recovery = match reply {
            Reply::LegacyTrainingSettledV2 { outcome, receipt } => {
                let original = match outcome.into_result() {
                    Ok(reply) => Self::admission_changed_reply(reply),
                    Err(error) => error,
                };
                return Error::LegacyTrainingSettledAdmissionChangedV2 {
                    original: Box::new(original),
                    receipt,
                };
            }
            Reply::TerminalTableSettledV1 {
                mut attempt,
                receipt,
            } => {
                attempt.reject_after_admission_change();
                return Error::TerminalTableSettledAdmissionChangedV1 { attempt, receipt };
            }
            Reply::TerminalAttemptHistoryV3(history) => {
                return Error::TerminalAttemptHistoryAdmissionChangedV3(history);
            }
            Reply::TerminalAttemptReadbackV1(receipt) => {
                return Error::TerminalAttemptReadbackAdmissionChangedV1(receipt);
            }
            Reply::TerminalTableUpdateV2(mut attempt) => {
                attempt.reject_after_admission_change();
                return Error::TerminalTableAdmissionChangedV2(attempt);
            }
            Reply::ProcessTrainingAttemptV2(mut attempt) => {
                attempt.reject_after_admission_change();
                return Error::ProcessTrainingAdmissionChangedV2(attempt);
            }
            Reply::TrainingAttempt(mut attempt) => {
                attempt.reject_candidate(SharedTerminalCellError::Binding(
                    "native owner admission changed",
                ));
                return Error::ObservedTrainingAdmissionChanged(attempt);
            }
            Reply::Append(receipt) => Some(Recovery::LedgerAcknowledged(*receipt)),
            Reply::Publication(publication) => Some(Recovery::PublicationAcknowledged(
                publication.receipt().clone(),
            )),
            Reply::HistoricalAppend(receipt) => {
                receipt.map(|receipt| Recovery::HistoricalAppend(*receipt))
            }
            Reply::CurrentNativeTerminal(_)
            | Reply::NativeTerminalPrepared(_)
            | Reply::Snapshot(_)
            | Reply::Dataset(_)
            | Reply::Candidate(_)
            | Reply::Loaded(_)
            | Reply::Prediction(_)
            | Reply::PenPhasePrediction(_) => None,
        };
        Error::AdmissionChanged {
            recovery: recovery.map(Box::new),
        }
    }
}
