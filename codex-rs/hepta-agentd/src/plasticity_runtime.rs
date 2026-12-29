//! Long-lived Agentd owner for governed plasticity proposal admission.
//!
//! The owner is deliberately internal to Agentd rather than a new public wire API.
//! Callers receive a bounded typed handle; all mutable proposal writers, current
//! artifact/learning frontiers, trust verification and external anchor stores stay
//! inside the daemon task. This is source composition only and grants no selection,
//! model installation, topology application, promotion or release authority.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::sync::OnceLock;

use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdPlasticityAnchorStoreV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdPlasticitySubmissionClientV1;
use crate::AgentdState;
use crate::AgentdTopologyAnchorStoreV1;
use crate::AgentdTopologyHostErrorV1;
use crate::AgentdTopologyWriterV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::plasticity_submission_client::PlasticitySubmissionOwnerV1;
#[path = "plasticity_shared_learning.rs"]
mod shared_learning;
use shared_learning::PlasticityLearningOwnerV1;


const MAX_PLASTICITY_RUNTIME_QUEUE: usize = 64;

#[derive(Debug)]
pub enum PlasticityRuntimeCallErrorV1 {
    Unavailable,
    Closed,
    LearningOwner(Box<crate::AgentdIntuitionPolicyError>),
    Runtime(Box<AgentdError>),
    Parameter(AgentdPlasticityHostErrorV1),
    Topology(AgentdTopologyHostErrorV1),
}

impl fmt::Display for PlasticityRuntimeCallErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for PlasticityRuntimeCallErrorV1 {}

enum PlasticityRuntimeCommandV1 {
    Parameter {
        request: Box<ParameterPlasticityProductRequestV1>,
        response: oneshot::Sender<
            Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1>,
        >,
    },
    Topology {
        request: Box<TopologyPlasticityProductRequestV1>,
        response: oneshot::Sender<
            Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1>,
        >,
    },
}

/// Bounded in-process product handle. It contains no writer, store or trust-root
/// material, so dropping/recreating a handle cannot create another owner.
#[derive(Clone)]
pub struct PlasticityRuntimeHandleV1 {
    sender: mpsc::Sender<PlasticityRuntimeCommandV1>,
}

impl PlasticityRuntimeHandleV1 {
    /// Submit a parameter proposal. The legacy `now` argument is retained for
    /// source compatibility and is not an admission clock. The daemon samples
    /// its Unix-millisecond clock after dequeue and readiness, then rechecks
    /// time and readiness after owner resolution. Authenticated event times
    /// and learning windows stay in `request`.
    pub async fn propose_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let _ = now;
        let (response, receive) = oneshot::channel();
        self.sender
            .send(PlasticityRuntimeCommandV1::Parameter {
                request: Box::new(request),
                response,
            })
            .await
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
        receive
            .await
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?
    }

    /// Submit a topology proposal. The legacy `now` argument is retained for
    /// source compatibility and never controls admission time. Original event
    /// times and signed windows in `request` remain unchanged.
    pub async fn propose_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let _ = now;
        let (response, receive) = oneshot::channel();
        self.sender
            .send(PlasticityRuntimeCommandV1::Topology {
                request: Box::new(request),
                response,
            })
            .await
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
        receive
            .await
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?
    }
}

/// Compatibility name for the single generation-bound submission client.
pub type PlasticitySubmissionV1 = AgentdPlasticitySubmissionClientV1;

/// Immutable construction envelope consumed exactly once by Agentd runtime
/// composition. Creating this value does not start a second owner or grant
/// proposal authority; the real daemon creates the bounded channel and retains
/// the resulting owner/handle pair for its generation.
pub struct PlasticityRuntimeBootstrapV1 {
    submission: OnceLock<(
        PlasticitySubmissionOwnerV1,
        AgentdPlasticitySubmissionClientV1,
    )>,
    capacity: usize,
    artifacts: ArtifactRegistry,
    learning: PlasticityLearningOwnerV1,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
}

impl PlasticityRuntimeBootstrapV1 {
    /// Use only inside the trusted host that owns this bootstrap. Calls return
    /// Closed until composition succeeds and after this generation shuts down.
    #[must_use]
    pub fn submission(&self) -> PlasticitySubmissionV1 {
        self.submission
            .get_or_init(PlasticitySubmissionOwnerV1::new)
            .1
            .clone()
    }

    /// Request the bootstrap's one submission capability. A prior call to either
    /// accessor has already created it. Use clones to share that exact binding.
    pub fn with_submission_client(
        self,
    ) -> Result<(Self, AgentdPlasticitySubmissionClientV1), AgentdError> {
        if self.submission.get().is_some() {
            return Err(AgentdError::Invalid(
                "plasticity submission client already requested".to_string(),
            ));
        }
        let client = self.submission();
        Ok((self, client))
    }

    #[allow(clippy::too_many_arguments)]
    pub fn new(
        capacity: usize,
        artifacts: ArtifactRegistry,
        ledger: DurableLedger,
        owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
        owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
        verifier: LearningEvidenceVerifierV1,
        parameter_writer: AnchoredPlasticityWriterV1,
        parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
        topology_writer: AgentdTopologyWriterV1,
        topology_anchor_store: AgentdTopologyAnchorStoreV1,
    ) -> Result<Self, AgentdError> {
        validate_plasticity_runtime_capacity(capacity)?;
        Ok(Self {
            submission: OnceLock::new(),
            capacity,
            artifacts,
            learning: PlasticityLearningOwnerV1::dedicated(ledger, verifier),
            owner_evidence_resolver,
            owner_evidence_policy,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        })
    }

    /// Use the configured product intuition sink's exact writer. The native
    /// clock, witnessed frontier and current verifier are read under that
    /// writer's lock for each proposal; caller-supplied time is ignored.
    #[allow(clippy::too_many_arguments)]
    pub fn new_shared(
        capacity: usize,
        artifacts: ArtifactRegistry,
        learning: Arc<crate::IntuitionPolicyLearningSink>,
        owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
        owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
        parameter_writer: AnchoredPlasticityWriterV1,
        parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
        topology_writer: AgentdTopologyWriterV1,
        topology_anchor_store: AgentdTopologyAnchorStoreV1,
    ) -> Result<Self, AgentdError> {
        validate_plasticity_runtime_capacity(capacity)?;
        Ok(Self {
            submission: OnceLock::new(),
            capacity,
            artifacts,
            learning: PlasticityLearningOwnerV1::Shared(learning),
            owner_evidence_resolver,
            owner_evidence_policy,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        })
    }

    pub(crate) fn require_policy_host(
        &self,
        host: Option<&crate::AgentdIntuitionPolicyHostV1>,
    ) -> Result<(), AgentdError> {
        self.learning.require_policy_host(host)
    }

    pub(crate) fn into_channel(
        self,
    ) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
        let (sender, receiver) = mpsc::channel(self.capacity);
        Ok((
            PlasticityRuntimeHandleV1 { sender },
            PlasticityRuntimeOwnerV1 {
                receiver,
                submission: self.submission.into_inner().map(|(owner, _)| owner),
                artifacts: self.artifacts,
                learning: self.learning,
                owner_evidence_resolver: self.owner_evidence_resolver,
                owner_evidence_policy: self.owner_evidence_policy,
                parameter_writer: self.parameter_writer,
                parameter_anchor_store: self.parameter_anchor_store,
                topology_writer: self.topology_writer,
                topology_anchor_store: self.topology_anchor_store,
            },
        ))
    }
}

/// Exact mutable owner retained for the lifetime of the Agentd generation.
pub struct PlasticityRuntimeOwnerV1 {
    receiver: mpsc::Receiver<PlasticityRuntimeCommandV1>,
    artifacts: ArtifactRegistry,
    learning: PlasticityLearningOwnerV1,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
    submission: Option<PlasticitySubmissionOwnerV1>,
}

#[allow(clippy::too_many_arguments)]
pub fn plasticity_runtime_channel_v1(
    capacity: usize,
    artifacts: ArtifactRegistry,
    ledger: DurableLedger,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    verifier: LearningEvidenceVerifierV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
    validate_plasticity_runtime_capacity(capacity)?;
    let (sender, receiver) = mpsc::channel(capacity);
    Ok((
        PlasticityRuntimeHandleV1 { sender },
        PlasticityRuntimeOwnerV1 {
            receiver,
            artifacts,
            learning: PlasticityLearningOwnerV1::dedicated(ledger, verifier),
            owner_evidence_resolver,
            owner_evidence_policy,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
            submission: None,
        },
    ))
}

fn validate_plasticity_runtime_capacity(capacity: usize) -> Result<(), AgentdError> {
    if !(1..=MAX_PLASTICITY_RUNTIME_QUEUE).contains(&capacity) {
        return Err(AgentdError::Invalid(format!(
            "plasticity runtime queue capacity must be within 1..={MAX_PLASTICITY_RUNTIME_QUEUE}"
        )));
    }
    Ok(())
}

pub(crate) fn compose_plasticity_runtime_v1(
    state: &Arc<AgentdState>,
    bootstrap: Option<PlasticityRuntimeBootstrapV1>,
) -> Result<Option<PlasticityRuntimeOwnerV1>, AgentdError> {
    match bootstrap {
        Some(bootstrap) => {
            let (handle, owner) = bootstrap.into_channel()?;
            state.attach_plasticity_runtime(handle)?;
            if let Some(submission) = &owner.submission {
                submission.bind(state)?;
            }
            Ok(Some(owner))
        }
        None => Ok(None),
    }
}

#[cfg(test)]
pub(crate) fn spawn_plasticity_runtime_v1(
    state: Arc<AgentdState>,
    owner: Option<PlasticityRuntimeOwnerV1>,
    cancellation: CancellationToken,
) -> tokio::task::JoinHandle<Result<(), AgentdError>> {
    tokio::spawn(async move {
        match owner {
            Some(owner) => owner.run(state, cancellation).await,
            None => {
                // Plasticity is opt-in. The absence of an explicitly composed
                // owner means this generation has no proposal writer.
                cancellation.cancelled().await;
                Ok(())
            }
        }
    })
}

enum PlasticityRuntimeClockV1 {
    NativeMilliseconds,
    #[cfg(test)]
    Test(Box<dyn FnMut() -> Result<u64, AgentdError> + Send>),
}

impl PlasticityRuntimeClockV1 {
    fn sample(&mut self) -> Result<u64, PlasticityRuntimeCallErrorV1> {
        let sampled = match self {
            Self::NativeMilliseconds => crate::authbus_ingress::now_ms(),
            #[cfg(test)]
            Self::Test(clock) => clock(),
        };
        sampled.map_err(|error| {
            tracing::warn!(error = %error, "plasticity host clock unavailable");
            PlasticityRuntimeCallErrorV1::Unavailable
        })
    }
}

impl PlasticityRuntimeOwnerV1 {
    pub(crate) async fn run(
        self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        self.run_owned(
            state,
            cancellation,
            PlasticityRuntimeClockV1::NativeMilliseconds,
        )
        .await
    }

    #[cfg(test)]
    async fn run_with_clock(
        self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
        clock: impl FnMut() -> Result<u64, AgentdError> + Send + 'static,
    ) -> Result<(), AgentdError> {
        self.run_owned(
            state,
            cancellation,
            PlasticityRuntimeClockV1::Test(Box::new(clock)),
        )
        .await
    }

    async fn run_owned(
        mut self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
        mut clock: PlasticityRuntimeClockV1,
    ) -> Result<(), AgentdError> {
        self.learning
            .require_policy_host(state.intuition_policy.get().map(Arc::as_ref))?;
        loop {
            let command = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Ok(()),
                command = self.receiver.recv() => command,
            };
            let Some(command) = command else {
                // Losing all producer handles is not a daemon failure. Keep the
                // exclusive stores/fences alive until the generation shuts down.
                cancellation.cancelled().await;
                return Ok(());
            };

            let ready = state.plasticity_admission_ready()? && !cancellation.is_cancelled();
            // This is current admission time, not a replacement for any event
            // time inside the request. Dequeue and readiness precede sampling.
            // Parameter resolution may wait for independent owner locks. That
            // path rechecks readiness and every observed receipt window using
            // another host sample before product authentication and writes.
            let admission_time = if ready {
                clock.sample()
            } else {
                Err(PlasticityRuntimeCallErrorV1::Unavailable)
            };
            match command {
                PlasticityRuntimeCommandV1::Parameter { request, response } => {
                    let now = match admission_time {
                        Ok(now) => now,
                        Err(error) => {
                            let _ = response.send(Err(error));
                            continue;
                        }
                    };
                    let result = self.propose_parameter(
                        *request, now, &state, &cancellation, &mut clock,
                    );
                    let _ = response.send(result);
                }
                PlasticityRuntimeCommandV1::Topology { request, response } => {
                    let now = match admission_time {
                        Ok(now) => now,
                        Err(error) => {
                            let _ = response.send(Err(error));
                            continue;
                        }
                    };
                    let result = self.propose_topology(*request, now, &state, &cancellation, &mut clock);
                    let _ = response.send(result);
                }
            }
        }
    }
}

#[cfg(test)]
#[path = "plasticity_runtime_lifetime_tests.rs"]
mod lifetime_tests;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn runtime_queue_capacity_is_bounded() {
        assert!(validate_plasticity_runtime_capacity(1).is_ok());
        assert!(validate_plasticity_runtime_capacity(MAX_PLASTICITY_RUNTIME_QUEUE).is_ok());
        assert!(validate_plasticity_runtime_capacity(0).is_err());
        assert!(validate_plasticity_runtime_capacity(MAX_PLASTICITY_RUNTIME_QUEUE + 1).is_err());
    }
}

#[cfg(test)]
#[path = "plasticity_shared_runtime_tests.rs"]
mod shared_learning_tests;
