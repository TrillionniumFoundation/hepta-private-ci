//! Typed terminal learning caller for one live Agentd generation.
//!
//! The runtime shares the configured production intuition sink's one writer.
//! Every ledger operation is synchronous; Memory I/O never holds its mutex.
//! This endpoint creates no signer, trust root, selection or effect authority.

use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use tokio::sync::mpsc;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::PublishedHcsnPenPhaseModelV1;
use crate::PublishedSharedTerminalModelV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "shared_terminal_attempt_settlement.rs"]
mod attempt_settlement;
#[path = "shared_terminal_runtime_observed.rs"]
mod observed;
#[path = "shared_terminal_pen_runtime.rs"]
mod pen;
#[path = "shared_terminal_process_memory.rs"]
mod process_memory;
pub use attempt_settlement::TerminalAttemptCheckpointV3;
pub use attempt_settlement::TerminalAttemptHistoryV3;
pub use attempt_settlement::TerminalAttemptOpenV1;
pub use attempt_settlement::TerminalAttemptReadbackV1;
pub use attempt_settlement::TerminalAttemptStoreErrorV1;
pub use attempt_settlement::TerminalLegacyTrainingOutcomeV2;
#[path = "shared_terminal_table_update_runtime.rs"]
mod table_update;
pub use process_memory::ProcessMemoryObservationErrorV2;
pub use process_memory::ProcessMemoryRefusalV2;
pub use process_memory::ProcessMemorySampleV2;
pub use process_memory::SharedTerminalProcessBudgetV2;
pub use process_memory::SharedTerminalProcessTrainingAttemptV2;
pub use process_memory::SharedTerminalProcessTrainingErrorV2;
pub use process_memory::SharedTerminalProcessTrainingRequestV2;
pub use process_memory::SharedTerminalProcessWorkV2;
pub use table_update::TerminalTableUpdateAttemptV2;
pub use table_update::TerminalTableUpdateErrorV2;
pub use table_update::TerminalTableUpdateRequestV2;
#[path = "shared_terminal_runtime_protocol.rs"]
mod protocol;
use protocol::Command;
pub use protocol::SharedTerminalRuntimeErrorV1;
pub use protocol::SharedTerminalRuntimeHandleV1;
pub use protocol::SharedTerminalRuntimeModelV1;
pub use protocol::SharedTerminalRuntimeRecoveryV1;
pub use protocol::SharedTerminalRuntimeReplyV1;
pub use protocol::SharedTerminalRuntimeRequestV1;

#[path = "native_terminal_capture.rs"]
mod native_capture;
pub use native_capture::*;

const MAX_TERMINAL_RUNTIME_QUEUE: usize = 64;
const MAX_TERMINAL_RESIDENT_MODELS: usize = 64;

#[cfg(test)]
#[path = "hcsn_pen_runtime_tests.rs"]
mod pen_tests;

/// Consumed once by AgentdConfig. Signed ledger/artifact lifetimes use the native
/// Agentd Unix millisecond clock. Memory grants keep their own seconds clock.
/// No request executes until the real daemon runs this exact owner composition.
pub struct SharedTerminalRuntimeBootstrapV1 {
    owner: SharedTerminalRuntimeOwnerV1,
}

impl SharedTerminalRuntimeBootstrapV1 {
    pub(crate) fn terminal_attempt_storage_attached_v1(&self) -> bool {
        self.owner.terminal_attempts.is_some()
    }
    pub fn new(
        agent_id: AgentId,
        spawn_generation: u64,
        replay: AgentdSharedReplayHostV1,
        learning: Arc<IntuitionPolicyLearningSink>,
        artifacts: LearningArtifactOwnerService,
        capacity: usize,
    ) -> Result<(Self, SharedTerminalRuntimeHandleV1), SharedTerminalRuntimeErrorV1> {
        if spawn_generation == 0 || !(1..=MAX_TERMINAL_RUNTIME_QUEUE).contains(&capacity) {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "generation or capacity",
            ));
        }
        let (sender, receiver) = mpsc::channel(capacity);
        Ok((
            Self {
                owner: SharedTerminalRuntimeOwnerV1 {
                    agent_id,
                    spawn_generation,
                    replay,
                    learning,
                    artifacts,
                    receiver,
                    identity: Arc::new(()),
                    models: Vec::new(),
                    terminal_attempts: None,
                },
            },
            SharedTerminalRuntimeHandleV1 { sender },
        ))
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        self.owner.require_identity(identity)
    }

    pub(crate) fn require_policy_host(
        &self,
        host: &AgentdIntuitionPolicyHostV1,
    ) -> Result<(), AgentdError> {
        host.require_learning_sink(&self.owner.learning)
            .map_err(|error| AgentdError::Invalid(error.to_string()))
    }

    pub(crate) fn into_owner(self) -> SharedTerminalRuntimeOwnerV1 {
        self.owner
    }
}

pub(crate) struct SharedTerminalRuntimeOwnerV1 {
    agent_id: AgentId,
    spawn_generation: u64,
    replay: AgentdSharedReplayHostV1,
    learning: Arc<IntuitionPolicyLearningSink>,
    artifacts: LearningArtifactOwnerService,
    receiver: mpsc::Receiver<Command>,
    identity: Arc<()>,
    models: Vec<ResidentModel>,
    terminal_attempts: Option<attempt_settlement::TerminalAttemptOwnerV1>,
}

// Only this owner stores model bytes. A caller's cloneable slot contains no
// cache; dropping all handles makes the resident entry eligible for eviction.
struct ResidentModel {
    slot: Weak<()>,
    model: ResidentValue,
}

enum ResidentValue {
    Terminal(Box<PublishedSharedTerminalModelV1>),
    PenPhase(Box<PublishedHcsnPenPhaseModelV1>),
}

impl SharedTerminalRuntimeOwnerV1 {
    fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if self.agent_id != identity.agent_id || self.spawn_generation != identity.spawn_generation
        {
            return Err(AgentdError::Invalid(
                "shared terminal runtime identity/generation".into(),
            ));
        }
        self.replay
            .require_native_consumer(&identity.agent_id, &identity.workspace)
            .map_err(|error| AgentdError::Invalid(error.to_string()))
    }

    pub(crate) async fn run(
        mut self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        self.require_identity(state.identity())?;
        let host = state.intuition_policy.get().ok_or_else(|| {
            AgentdError::Invalid(
                "shared terminal runtime requires the product intuition owner".into(),
            )
        })?;
        host.require_learning_sink(&self.learning)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        loop {
            let command = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Ok(()),
                command = self.receiver.recv() => command,
            };
            let Some(command) = command else {
                cancellation.cancelled().await;
                return Ok(());
            };
            self.prune_models();
            let result = match state.automation_admission_ready() {
                Ok(true) if !cancellation.is_cancelled() => {
                    self.execute(command.request, &state, &cancellation).await
                }
                Ok(_) => {
                    self.models.clear();
                    Err(SharedTerminalRuntimeErrorV1::NotReady)
                }
                Err(error) => {
                    self.models.clear();
                    Err(error.into())
                }
            };
            let result = match result {
                Ok(reply) => {
                    if matches!(state.automation_admission_ready(), Ok(true))
                        && !cancellation.is_cancelled()
                    {
                        Ok(reply)
                    } else {
                        self.models.clear();
                        Err(Self::admission_changed_reply(reply))
                    }
                }
                Err(error) => Err(error),
            };
            let result = self.finish_terminal_management_v3(result);
            let result = self.settle_terminal_result_v1(result);
            // Cancelling a producer future does not cancel an admitted operation.
            // A lost reply is reconciled through the existing durable owners.
            let _ = command.response.send(result);
            self.prune_models();
        }
    }

    fn prune_models(&mut self) {
        self.models
            .retain(|resident| resident.slot.strong_count() > 0);
    }

    fn require_admission(
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<(), SharedTerminalRuntimeErrorV1> {
        if state.automation_admission_ready()? && !cancellation.is_cancelled() {
            Ok(())
        } else {
            Err(SharedTerminalRuntimeErrorV1::NotReady)
        }
    }

    async fn execute(
        &mut self,
        request: SharedTerminalRuntimeRequestV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        use SharedTerminalRuntimeReplyV1 as Reply;
        use SharedTerminalRuntimeRequestV1 as Request;
        let request = match self.prepare_training_dispatch_v2(request)? {
            attempt_settlement::TrainingDispatchV2::Execute(request) => request,
            attempt_settlement::TrainingDispatchV2::Readback(reply) => return Ok(reply),
        };
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let learning = Arc::clone(&self.learning);
        let mut check_ledger = |candidate: &SharedTerminalCandidateV1, _| {
            learning
                .with_writer(|writer| {
                    Self::require_admission(state, cancellation)
                        .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                    // Waiting for the shared synchronous owner cannot extend a lease.
                    candidate.revalidate_ledger(writer, clock.now()?)
                })
                .map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
        };
        Ok(match request {
            Request::ObserveCurrentNativeTerminal(request) => {
                Reply::CurrentNativeTerminal(Box::new(
                    self.observe_current_native_terminal(*request, state, cancellation)
                        .await?,
                ))
            }
            Request::PrepareNativeTerminal {
                policy_id,
                observation,
                decision,
            } => Reply::NativeTerminalPrepared(Box::new(
                self.prepare_native_terminal(
                    policy_id,
                    *observation,
                    *decision,
                    state,
                    cancellation,
                )
                .await?,
            )),
            Request::CommitNativeTerminal { prepared, signed } => Reply::Append(Box::new(
                self.commit_native_terminal(*prepared, *signed, state, cancellation)
                    .await?,
            )),
            Request::Snapshot => {
                let snapshot = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        Ok(writer.snapshot()?)
                    },
                )??;
                Reply::Snapshot(Box::new(snapshot))
            }
            Request::Decision {
                predecessor,
                decision,
                evidence,
            } => {
                let receipt = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        Ok(writer.append_decision(
                            predecessor,
                            *decision,
                            &evidence,
                            clock.now()?,
                        )?)
                    },
                )??;
                Reply::Append(Box::new(receipt))
            }
            Request::Outcome {
                predecessor,
                outcome,
                evidence,
            } => {
                let receipt =
                    learning.with_writer(
                        |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                            Self::require_admission(state, cancellation)?;
                            Ok(writer.append_outcome(
                                predecessor,
                                *outcome,
                                &evidence,
                                clock.now()?,
                            )?)
                        },
                    )??;
                Reply::Append(Box::new(receipt))
            }
            Request::HistoricalDecision {
                predecessor,
                decision,
                evidence,
            } => {
                let receipt =
                    learning.with_writer(
                        |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                            Self::require_admission(state, cancellation)?;
                            Ok(writer.historical_decision_receipt(
                                predecessor,
                                &decision,
                                &evidence,
                            )?)
                        },
                    )??;
                Reply::HistoricalAppend(receipt.map(Box::new))
            }
            Request::HistoricalOutcome {
                predecessor,
                outcome,
                evidence,
            } => {
                let receipt = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        Ok(writer.historical_outcome_receipt(predecessor, &outcome, &evidence)?)
                    },
                )??;
                Reply::HistoricalAppend(receipt.map(Box::new))
            }
            Request::Freeze { plan, evidence } => {
                let dataset = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        Ok(writer.freeze_dataset(plan, &evidence, clock.now()?)?)
                    },
                )??;
                Reply::Dataset(Box::new(dataset))
            }
            Request::Train {
                policy_id,
                dataset,
                profile,
            } => {
                let source = self.replay.read_source(&policy_id).await?;
                let candidate = learning.with_writer(|writer| {
                    Self::require_admission(state, cancellation)
                        .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                    AgentdSharedReplayHostV1::fit_from_source(
                        source,
                        writer,
                        &dataset,
                        profile,
                        clock.now()?,
                    )
                })??;
                self.replay
                    .revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
                    .await?;
                Reply::Candidate(Box::new(candidate))
            }
            Request::TrainBound {
                policy_id,
                dataset,
                profile,
                source_bindings,
            } => {
                let source = self.replay.read_source(&policy_id).await?;
                let candidate = learning.with_writer(|writer| {
                    Self::require_admission(state, cancellation)
                        .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                    AgentdSharedReplayHostV1::fit_bound_from_source(
                        source,
                        writer,
                        &dataset,
                        profile,
                        source_bindings,
                        clock.now()?,
                    )
                })??;
                self.replay
                    .revalidate_with_ledger_check(&candidate, clock, &mut check_ledger)
                    .await?;
                Reply::Candidate(Box::new(candidate))
            }
            request @ Request::TrainBoundObserved { .. } => {
                self.train_bound_observed(request, state, cancellation)
                    .await?
            }
            Request::TrainBoundProcessObservedV2(request) => {
                self.train_bound_process_observed_v2(*request, state, cancellation)
                    .await
            }
            Request::TrainWithAttemptV2 { .. } => {
                return Err(SharedTerminalRuntimeErrorV1::Binding(
                    "nested training envelope",
                ));
            }
            Request::ReadTerminalAttemptV1 { attempt_id } => {
                self.read_terminal_attempt_v1(&attempt_id)?
            }
            Request::ReadTerminalAttemptStoreV3 => self.read_terminal_attempt_store_v3()?,
            Request::ResumeTerminalAttemptsV3 { expected } => {
                self.manage_terminal_attempt_v3(&expected, false)?
            }
            Request::RollTerminalAttemptSegmentV3 { expected } => {
                self.manage_terminal_attempt_v3(&expected, true)?
            }
            Request::TrainTerminalTableSettledV1 {
                attempt_id,
                request,
            } => {
                self.train_terminal_table_settled_v1(attempt_id, *request, state, cancellation)
                    .await?
            }
            Request::TrainTerminalTableV2(request) => {
                self.train_terminal_table_update_v2(*request, state, cancellation)
                    .await
            }
            Request::PublishTerminalTableV2 { candidate, request } => {
                self.publish_terminal_table_update_v2(*candidate, *request, state, cancellation)
                    .await?
            }
            Request::Publish { candidate, request } => Reply::Publication(Box::new(
                self.replay
                    .publish_with_ledger_check(
                        *candidate,
                        &mut self.artifacts,
                        *request,
                        clock,
                        check_ledger,
                    )
                    .await?,
            )),
            Request::Load {
                publication,
                snapshot,
                payload,
            } => {
                let model = self
                    .replay
                    .load_with_ledger_check(
                        *publication,
                        snapshot,
                        payload,
                        &self.artifacts,
                        clock,
                        check_ledger,
                    )
                    .await?;
                Self::require_admission(state, cancellation)?;
                Reply::Loaded(self.store_model(ResidentValue::Terminal(Box::new(model)))?)
            }
            Request::Predict {
                model,
                sensor,
                action,
            } => {
                // Own the cache across asynchronous source checks. An error or
                // stopping this owner drops it; caller handles retain no cache.
                // No mutex guard crosses an await.
                let mut resident = self.take_model(&model)?;
                let ResidentValue::Terminal(terminal) = &mut resident.model else {
                    return Err(SharedTerminalRuntimeErrorV1::Binding("model family"));
                };
                let prediction = tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => {
                        return Err(SharedTerminalRuntimeErrorV1::NotReady);
                    }
                    prediction = self.replay.predict_with_ledger_check(
                        terminal,
                        &self.artifacts,
                        &sensor,
                        &action,
                        clock,
                        check_ledger,
                    ) => prediction?,
                };
                Self::require_admission(state, cancellation)?;
                self.models.push(resident);
                Reply::Prediction(prediction)
            }
            Request::LoadPenPhase {
                manifest,
                policy_id,
                snapshot,
                payload,
            } => {
                self.load_pen_phase(
                    *manifest,
                    &policy_id,
                    snapshot,
                    payload,
                    state,
                    cancellation,
                )
                .await?
            }
            Request::PredictPenPhase { model, points } => {
                self.predict_pen_phase(&model, &points, state, cancellation)
                    .await?
            }
        })
    }
}
