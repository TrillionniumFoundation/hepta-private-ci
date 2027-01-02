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
use crate::PublishedHcsnLatticeModelV1;
use crate::PublishedHcsnPenPhaseModelV1;
use crate::PublishedHcsnThreeStepModelV1;
use crate::PublishedSharedTerminalModelV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::hcsn_native24_model::PublishedHcsnNative24ModelV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "shared_terminal_runtime_credit.rs"]
mod credit;
#[cfg(test)]
#[path = "shared_terminal_runtime_credit_tests.rs"]
mod credit_tests;
#[path = "shared_terminal_lattice_runtime.rs"]
mod lattice;
#[path = "shared_terminal_native24_runtime.rs"]
mod native24;
#[path = "shared_terminal_pen_runtime.rs"]
mod pen;
#[path = "shared_terminal_runtime_protocol.rs"]
mod protocol;
#[path = "shared_terminal_stopping_runtime.rs"]
mod stopping;

#[path = "hcsn_authored_stopping.rs"]
mod authored;
pub use authored::HcsnAuthoredStoppingIntentV1;
pub use authored::HcsnAuthoredStoppingReceiptV1;
pub use authored::HcsnAuthoredStoppingRequestV1;
pub use authored::hcsn_authored_stopping_intent_digest_v1;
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

#[path = "canonical_provider_output_capture.rs"]
mod canonical_capture;
pub use canonical_capture::*;

#[path = "shared_terminal_parameter_plasticity.rs"]
mod parameter_plasticity;
#[path = "shared_terminal_retrieval_runtime.rs"]
mod retrieval_runtime;
pub use parameter_plasticity::SharedTerminalParameterPlasticityV1;

const MAX_TERMINAL_RUNTIME_QUEUE: usize = 64;
const MAX_TERMINAL_RESIDENT_MODELS: usize = 64;

#[cfg(test)]
#[path = "hcsn_pen_runtime_tests.rs"]
mod pen_tests;

#[cfg(test)]
#[path = "hcsn_lattice_runtime_tests.rs"]
mod lattice_tests;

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
    handle: SharedTerminalRuntimeHandleV1,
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
        let handle = SharedTerminalRuntimeHandleV1 { sender };
        Ok((
            Self {
                owner: SharedTerminalRuntimeOwnerV1 {
                    agent_id,
                    spawn_generation,
                    replay,
                    learning,
                    artifacts,
                    retrieval_history: Default::default(),
                    native24: None,
                    receiver,
                    identity: Arc::new(()),
                    models: Vec::new(),
                    #[cfg(test)]
                    retrieval_post_append_pause: std::sync::Mutex::new(None),
                    parameter_plasticity: None,
                    producer: None,
                },
                handle: handle.clone(),
            },
            handle,
        ))
    }

    /// Enable retention in the already configured artifact owner. This adds no
    /// writer or namespace outside that owner. Restoring and loading still require
    /// separate explicit typed requests after startup.
    pub fn with_retrieval_history(mut self) -> Self {
        self.owner.enable_retrieval_history();
        self
    }

    /// Opt in to parameter proposals through this exact live ledger/artifact
    /// owner. Topology and ordinary task triggers are not supplied by this route.
    pub fn with_parameter_plasticity(
        mut self,
        proposals: SharedTerminalParameterPlasticityV1,
    ) -> Result<Self, SharedTerminalRuntimeErrorV1> {
        if self.owner.parameter_plasticity.is_some() {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "parameter plasticity already configured",
            ));
        }
        self.owner.parameter_plasticity = Some(proposals);
        Ok(self)
    }

    pub(crate) fn has_parameter_plasticity(&self) -> bool {
        self.owner.parameter_plasticity.is_some()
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

    pub(crate) fn into_owner(mut self) -> SharedTerminalRuntimeOwnerV1 {
        if self.owner.parameter_plasticity.is_some() {
            self.owner.producer = Some(self.handle);
        }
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
    artifacts: LearningArtifactOwnerService,
    retrieval_history:
        crate::shared_terminal_cell::retrieval_history::RetrievalHistoryConfiguration,
    native24: Option<Native24Family>,
    receiver: mpsc::Receiver<Command>,
    identity: Arc<()>,
    models: Vec<ResidentModel>,
    parameter_plasticity: Option<SharedTerminalParameterPlasticityV1>,
    producer: Option<SharedTerminalRuntimeHandleV1>,
    #[cfg(test)]
    retrieval_post_append_pause: std::sync::Mutex<Option<RetrievalPostAppendPause>>,
}

#[cfg(test)]
struct RetrievalPostAppendPause {
    entered: Arc<tokio::sync::Notify>,
    release: Arc<tokio::sync::Notify>,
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
    Lattice(Box<PublishedHcsnLatticeModelV1>),
    ThreeStep(Box<PublishedHcsnThreeStepModelV1>),
    Native24(Box<PublishedHcsnNative24ModelV1>),
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(crate) fn enable_retrieval_history(&mut self) {
        self.retrieval_history.enabled = true;
    }

    #[cfg(test)]
    pub(crate) fn pause_retrieval_history_for_test(
        &mut self,
        delay: std::time::Duration,
    ) -> Arc<std::sync::atomic::AtomicU64> {
        let observed = Arc::new(std::sync::atomic::AtomicU64::new(0));
        self.retrieval_history.pause_after_persist = Some((delay, Arc::clone(&observed)));
        observed
    }

    #[cfg(test)]
    pub(crate) fn pause_next_retrieval_append_for_test(
        &self,
    ) -> (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>) {
        let entered = Arc::new(tokio::sync::Notify::new());
        let release = Arc::new(tokio::sync::Notify::new());
        let mut slot = self
            .retrieval_post_append_pause
            .lock()
            .expect("test pause lock");
        assert!(slot.is_none(), "one original owner pause at a time");
        *slot = Some(RetrievalPostAppendPause {
            entered: Arc::clone(&entered),
            release: Arc::clone(&release),
        });
        (entered, release)
    }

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
        if let Some(handle) = self.producer.take() {
            state.attach_shared_parameter_plasticity(handle)?;
        }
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
            // This new message only reconciles immutable original owners.
            // Every existing message and Resume keep the original admission gate.
            let historical_only = matches!(
                &command.request,
                SharedTerminalRuntimeRequestV1::ReconcileCanonicalProviderOutput { .. },
            );
            let result = if historical_only {
                self.execute(command.request, &state, &cancellation).await
            } else {
                match state.automation_admission_ready() {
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
                }
            };
            let result = result.and_then(|reply| {
                if historical_only {
                    Ok(reply)
                } else {
                    self.finish_reply(reply, &state, &cancellation)
                }
            });
            // Cancelling a producer future does not cancel an admitted operation.
            // A lost reply is reconciled through the existing durable owners.
            let _ = command.response.send(result);
            self.prune_models();
        }
    }

    fn finish_reply(
        &mut self,
        reply: SharedTerminalRuntimeReplyV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<SharedTerminalRuntimeReplyV1, SharedTerminalRuntimeErrorV1> {
        if matches!(state.automation_admission_ready(), Ok(true)) && !cancellation.is_cancelled() {
            Ok(reply)
        } else {
            self.models.clear();
            let recovery = match reply {
                SharedTerminalRuntimeReplyV1::Append(receipt) => Some(
                    SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt),
                ),
                SharedTerminalRuntimeReplyV1::ParameterProposal(receipt) => Some(
                    SharedTerminalRuntimeRecoveryV1::ParameterAcknowledged(receipt),
                ),
                SharedTerminalRuntimeReplyV1::Publication(publication) => {
                    Some(SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged(
                        publication.receipt().clone(),
                    ))
                }
                SharedTerminalRuntimeReplyV1::AuthoredStoppingPublication(receipt) => Some(
                    SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged(receipt.publication),
                ),
                SharedTerminalRuntimeReplyV1::HistoricalAuthoredStoppingPublication(receipt) => {
                    receipt.map(|receipt| {
                        SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged(
                            receipt.publication,
                        )
                    })
                }
                SharedTerminalRuntimeReplyV1::HistoricalAppend(receipt) => receipt
                    .map(|receipt| SharedTerminalRuntimeRecoveryV1::HistoricalAppend(*receipt)),
                SharedTerminalRuntimeReplyV1::HistoricalOutcomeCredit(receipt) => Some(
                    SharedTerminalRuntimeRecoveryV1::HistoricalOutcomeCredit(*receipt),
                ),
                SharedTerminalRuntimeReplyV1::CanonicalProviderOutputRecovery(value) => {
                    match *value {
                        CanonicalProviderOutputRecoveryV1::Historical { receipt, .. } => {
                            Some(SharedTerminalRuntimeRecoveryV1::HistoricalAppend(*receipt))
                        }
                        _ => None,
                    }
                }
                SharedTerminalRuntimeReplyV1::CanonicalProviderOutputPrepared(_)
                | SharedTerminalRuntimeReplyV1::NativeTerminalPrepared(_)
                | SharedTerminalRuntimeReplyV1::NativeRetrievalTerminalPrepared(_)
                | SharedTerminalRuntimeReplyV1::Snapshot(_)
                | SharedTerminalRuntimeReplyV1::Dataset(_)
                | SharedTerminalRuntimeReplyV1::RetrievalDataset(_)
                | SharedTerminalRuntimeReplyV1::Candidate(_)
                | SharedTerminalRuntimeReplyV1::Loaded(_)
                | SharedTerminalRuntimeReplyV1::Prediction(_)
                | SharedTerminalRuntimeReplyV1::PenPhasePrediction(_)
                | SharedTerminalRuntimeReplyV1::Native24Prediction(_)
                | SharedTerminalRuntimeReplyV1::LatticePrediction(_)
                | SharedTerminalRuntimeReplyV1::ThreeStepPrediction(_)
                | SharedTerminalRuntimeReplyV1::StoppingComparison(_) => None,
            };
            Err(SharedTerminalRuntimeErrorV1::AdmissionChanged {
                recovery: recovery.map(Box::new),
            })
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
        let mut check_ledger = |candidate: &SharedTerminalCandidateV1, _| {
            Self::revalidate_candidate_from_owners(&learning, state, cancellation, candidate, clock)
        };
        Ok(match request {
            Request::PrepareCanonicalProviderOutput {
                policy_id,
                run_id,
                host_attempt_id,
                decision,
            } => Reply::CanonicalProviderOutputPrepared(Box::new(
                self.prepare_canonical_provider_output(
                    policy_id,
                    run_id,
                    host_attempt_id,
                    *decision,
                    state,
                    cancellation,
                )
                .await?,
            )),
            Request::CommitCanonicalProviderOutput { prepared, signed } => Reply::Append(Box::new(
                self.commit_canonical_provider_output(*prepared, *signed, state, cancellation)
                    .await?,
            )),
            Request::PersistCanonicalProviderOutput { prepared, signed } => {
                Reply::CanonicalProviderOutputPrepared(Box::new(
                    self.persist_canonical_provider_output(*prepared, *signed, state, cancellation)
                        .await?,
                ))
            }
            Request::ReconcileCanonicalProviderOutput {
                run_id,
                host_attempt_id,
            } => Reply::CanonicalProviderOutputRecovery(Box::new(
                self.reconcile_canonical_provider_output(run_id, host_attempt_id, state)
                    .await?,
            )),
            Request::ResumeCanonicalProviderOutput {
                run_id,
                host_attempt_id,
            } => Reply::Append(Box::new(
                self.resume_canonical_provider_output(run_id, host_attempt_id, state, cancellation)
                    .await?,
            )),
            Request::PrepareNativeRetrievalTerminal {
                policy_id,
                observation,
                decision,
                retrieval,
            } => Reply::NativeRetrievalTerminalPrepared(Box::new(
                self.prepare_native_retrieval_terminal(
                    policy_id,
                    *observation,
                    *decision,
                    *retrieval,
                    state,
                    cancellation,
                )
                .await?,
            )),
            Request::CommitNativeRetrievalTerminal { prepared, signed } => Reply::Append(Box::new(
                self.commit_native_retrieval_terminal(*prepared, *signed, state, cancellation)
                    .await?,
            )),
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
            Request::ProposeParameter { request } => {
                let proposals = self.parameter_plasticity.as_mut().ok_or(
                    SharedTerminalRuntimeErrorV1::Binding("parameter plasticity not configured"),
                )?;
                let receipt = learning.with_writer(
                    |writer| -> Result<_, SharedTerminalRuntimeErrorV1> {
                        Self::require_admission(state, cancellation)?;
                        proposals.propose(*request, &self.artifacts, writer, clock.now()?)
                    },
                )??;
                Reply::ParameterProposal(Box::new(receipt))
            }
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
            Request::Credit {
                predecessor,
                batch,
                evidence,
            } => {
                self.append_terminal_credit(predecessor, *batch, &evidence, state, cancellation)?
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
            Request::FreezeRetrieval { plan, evidence } => Reply::RetrievalDataset(Box::new(
                self.freeze_retrieval_dataset(plan, *evidence, state, cancellation)?,
            )),
            Request::RestoreRetrieval { policy_id, history } => Reply::RetrievalDataset(Box::new(
                self.restore_retrieval_dataset(policy_id, *history, state, cancellation)
                    .await?,
            )),
            Request::RestoreRetrievalPublication { policy_id, history } => {
                Reply::Publication(Box::new(
                    self.restore_retrieval_publication(policy_id, *history, state, cancellation)
                        .await?,
                ))
            }
            Request::RestoreStoredRetrievalPublication {
                policy_id,
                operation_id,
            } => {
                if !self.retrieval_history.enabled {
                    return Err(SharedTerminalRuntimeErrorV1::Binding(
                        "history retention not configured",
                    ));
                }
                let history = crate::shared_terminal_cell::retrieval_history::read(
                    &self.artifacts,
                    &self.agent_id,
                    &policy_id,
                    &operation_id,
                )?;
                Reply::Publication(Box::new(
                    self.restore_retrieval_publication(policy_id, history, state, cancellation)
                        .await?,
                ))
            }
            Request::TrainRetrievalBound {
                policy_id,
                dataset,
                profile,
                source_bindings,
            } => Reply::Candidate(Box::new(
                self.train_retrieval_bound(
                    policy_id,
                    *dataset,
                    profile,
                    source_bindings,
                    state,
                    cancellation,
                )
                .await?,
            )),
            Request::TrainRetrievalSupportedBound {
                policy_id,
                dataset,
                profile,
                source_bindings,
            } => Reply::Candidate(Box::new(
                self.train_retrieval_supported_bound(
                    policy_id,
                    *dataset,
                    profile,
                    source_bindings,
                    state,
                    cancellation,
                )
                .await?,
            )),
            Request::HistoricalCredit {
                predecessor,
                batch,
                evidence,
            } => self.read_terminal_credit(predecessor, &batch, &evidence, state, cancellation)?,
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
            Request::TrainSupportedBound {
                policy_id,
                dataset,
                profile,
                source_bindings,
            } => {
                let source = self.replay.read_source(&policy_id).await?;
                let candidate = learning.with_writer(|writer| {
                    Self::require_admission(state, cancellation)
                        .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                    AgentdSharedReplayHostV1::fit_supported_bound_from_source(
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
                    .publish_with_history_and_ledger_check(
                        *candidate,
                        &mut self.artifacts,
                        *request,
                        &self.retrieval_history,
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
            Request::PublishAuthoredStopping { request } => {
                self.publish_authored_stopping(*request, state, cancellation)?
            }
            Request::HistoricalAuthoredStopping { intent } => {
                self.historical_authored_stopping(*intent, state, cancellation)?
            }
            Request::LoadThreeStep {
                manifest,
                snapshot,
                payload,
            } => self.load_three_step(*manifest, snapshot, payload, state, cancellation)?,
            Request::PredictThreeStep {
                model,
                clocked_state,
            } => self.predict_three_step(&model, clocked_state, state, cancellation)?,
            Request::CompareStopping {
                candidate,
                baseline,
            } => self.compare_stopping(&candidate, &baseline, state, cancellation)?,
            Request::LoadLattice {
                manifest,
                snapshot,
                payload,
            } => self.load_lattice(*manifest, snapshot, payload, state, cancellation)?,
            Request::PredictLattice {
                model,
                belief_state,
            } => self.predict_lattice(&model, belief_state, state, cancellation)?,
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
