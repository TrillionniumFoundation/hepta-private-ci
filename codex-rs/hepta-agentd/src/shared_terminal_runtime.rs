//! Typed terminal learning caller for one live Agentd generation.
//!
//! The runtime shares the configured production intuition sink's one writer.
//! Every ledger operation is synchronous; Memory I/O never holds its mutex.
//! This endpoint creates no signer, trust root, selection or effect authority.

use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence::OutcomeCreditHistoryRequestV1;
use codex_hepta_intelligence::read_outcome_credit_history_v1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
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
use crate::hcsn_native24_model::PublishedHcsnNative24ModelV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "shared_terminal_native24_runtime.rs"]
mod native24;
#[path = "shared_terminal_pen_runtime.rs"]
mod pen;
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

#[cfg(test)]
#[path = "hcsn_native24_runtime_tests.rs"]
mod native24_tests;

#[cfg(test)]
#[path = "hcsn_native24_research_tests.rs"]
mod native24_research_tests;

/// Consumed once by AgentdConfig. Signed ledger/artifact lifetimes use the native
/// Agentd Unix millisecond clock. Memory grants keep their own seconds clock.
/// No request executes until the real daemon runs this exact owner composition.
pub struct SharedTerminalRuntimeBootstrapV1 {
    owner: SharedTerminalRuntimeOwnerV1,
}

impl SharedTerminalRuntimeBootstrapV1 {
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
        let identity = Arc::new(());
        Ok((
            Self {
                owner: SharedTerminalRuntimeOwnerV1 {
                    agent_id,
                    spawn_generation,
                    capture: NativeTerminalCaptureOwnerV1::new(
                        replay.clone(),
                        Arc::clone(&learning),
                        Arc::clone(&identity),
                    ),
                    replay,
                    learning,
                    artifacts,
                    native24: None,
                    receiver,
                    identity,
                    models: Vec::new(),
                },
            },
            SharedTerminalRuntimeHandleV1 { sender },
        ))
    }

    /// Bind a dedicated native24 Replay host and independent selector together.
    /// Requests cannot replace either dependency or change the Replay scope.
    pub fn with_native24_family(
        mut self,
        replay: AgentdSharedReplayHostV1,
        verifier: ArtifactSelectionVerifierV1,
    ) -> Result<Self, SharedTerminalRuntimeErrorV1> {
        if self.owner.native24.is_some() {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "native24 family already configured",
            ));
        }
        replay.require_parameter_scope(crate::HcsnNative24ModelProfileV1::parameter_scope())?;
        self.owner.native24 = Some(Native24Family { replay, verifier });
        Ok(self)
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

// Both dependencies belong to this daemon generation, never a load request.
struct Native24Family {
    replay: AgentdSharedReplayHostV1,
    verifier: ArtifactSelectionVerifierV1,
}

pub(crate) struct SharedTerminalRuntimeOwnerV1 {
    agent_id: AgentId,
    spawn_generation: u64,
    replay: AgentdSharedReplayHostV1,
    learning: Arc<IntuitionPolicyLearningSink>,
    capture: NativeTerminalCaptureOwnerV1,
    artifacts: LearningArtifactOwnerService,
    native24: Option<Native24Family>,
    receiver: mpsc::Receiver<Command>,
    identity: Arc<()>,
    models: Vec<ResidentModel>,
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
    Native24(Box<PublishedHcsnNative24ModelV1>),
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
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if let Some(family) = &self.native24 {
            family
                .replay
                .require_native_consumer(&identity.agent_id, &identity.workspace)
                .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        }
        Ok(())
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
                        let recovery = match reply {
                            SharedTerminalRuntimeReplyV1::Append(receipt) => Some(
                                SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt),
                            ),
                            SharedTerminalRuntimeReplyV1::Publication(publication) => {
                                Some(SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged(
                                    publication.receipt().clone(),
                                ))
                            }
                            SharedTerminalRuntimeReplyV1::HistoricalAppend(receipt) => {
                                receipt.map(|receipt| {
                                    SharedTerminalRuntimeRecoveryV1::HistoricalAppend(*receipt)
                                })
                            }
                            SharedTerminalRuntimeReplyV1::HistoricalOutcomeCredit(receipt) => Some(
                                SharedTerminalRuntimeRecoveryV1::HistoricalOutcomeCredit(receipt),
                            ),
                            SharedTerminalRuntimeReplyV1::NativeTerminalPrepared(_)
                            | SharedTerminalRuntimeReplyV1::Snapshot(_)
                            | SharedTerminalRuntimeReplyV1::Dataset(_)
                            | SharedTerminalRuntimeReplyV1::Candidate(_)
                            | SharedTerminalRuntimeReplyV1::Loaded(_)
                            | SharedTerminalRuntimeReplyV1::Prediction(_)
                            | SharedTerminalRuntimeReplyV1::PenPhasePrediction(_)
                            | SharedTerminalRuntimeReplyV1::Native24Prediction(_) => None,
                        };
                        Err(SharedTerminalRuntimeErrorV1::AdmissionChanged {
                            recovery: recovery.map(Box::new),
                        })
                    }
                }
                Err(error) => Err(error),
            };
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
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let learning = Arc::clone(&self.learning);
        let append = |pending,
                      original: NativeTerminalDecisionV1|
         -> Result<Reply, SharedTerminalRuntimeErrorV1> {
            let result =
                learning.with_writer(|writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                    Self::require_admission(state, cancellation)?;
                    Ok(writer.append_decision(
                        original.predecessor,
                        original.decision,
                        &original.evidence,
                        clock.now()?,
                    )?)
                })?;
            let receipt = crate::ordinary_decision::retain_terminal(pending, result)?;
            Ok(Reply::Append(Box::new(receipt)))
        };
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
            Request::PrepareNativeTerminal {
                policy_id,
                observation,
                decision,
            } => Reply::NativeTerminalPrepared(Box::new(
                self.capture
                    .prepare_native_terminal(
                        policy_id,
                        *observation,
                        *decision,
                        state,
                        cancellation,
                    )
                    .await?,
            )),
            Request::CommitNativeTerminal { prepared, signed } => Reply::Append(Box::new(
                self.capture
                    .commit_native_terminal(*prepared, *signed, state, cancellation)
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
                // Use exactly the same reserved generator evidence as policy
                // admission. The reservation I/O runs outside the writer lock.
                Self::require_admission(state, cancellation)?;
                let pending = crate::ordinary_decision::start(
                    learning.decision_journal(),
                    predecessor,
                    Some(&decision),
                    Some(&evidence),
                )?;
                append(
                    pending,
                    NativeTerminalDecisionV1 {
                        predecessor,
                        decision: *decision,
                        evidence: *evidence,
                    },
                )?
            }
            Request::ReservedDecision(ticket) => {
                Self::require_admission(state, cancellation)?;
                let (pending, original) = ticket.claim(learning.decision_journal())?;
                append(Some(pending), original)?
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
            Request::BoundHistoricalDecision { ledger, original } => {
                let receipt = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        if ledger.is_zero() || writer.binding_digest() != ledger {
                            return Err(SharedTerminalRuntimeErrorV1::Binding(
                                "Decision ledger owner",
                            ));
                        }
                        Ok(writer.historical_decision_receipt(
                            original.predecessor,
                            &original.decision,
                            &original.evidence,
                        )?)
                    },
                )??;
                Reply::HistoricalAppend(receipt.map(Box::new))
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
            Request::HistoricalOutcomeCredit {
                decision_predecessor,
                decision,
                decision_evidence,
                closure,
            } => {
                let receipt = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        Ok(read_outcome_credit_history_v1(
                            writer,
                            OutcomeCreditHistoryRequestV1 {
                                decision_predecessor,
                                decision: &decision,
                                decision_evidence: &decision_evidence,
                                closure: &closure,
                            },
                        )?)
                    },
                )??;
                Reply::HistoricalOutcomeCredit(Box::new(receipt))
            }
            Request::Freeze { plan, evidence } => {
                let dataset = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        Ok(codex_hepta_learning_ledger::LedgerWriter::freeze_dataset(
                            writer,
                            plan,
                            &evidence,
                            clock.now()?,
                        )?)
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
            Request::LoadNative24(request) => {
                self.load_native24(*request, state, cancellation).await?
            }
            Request::PredictNative24 { model, selection } => {
                self.predict_native24(&model, &selection, state, cancellation)
                    .await?
            }
        })
    }
}
