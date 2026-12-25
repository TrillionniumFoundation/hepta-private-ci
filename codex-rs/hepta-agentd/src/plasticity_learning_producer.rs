//! Internal lifetime holder for Agentd's governed plasticity runtime.
//!
//! Production keeps the bounded runtime handle alive with AgentdState. Explicit
//! self-iteration and ordinary parameter/topology qualification submissions use
//! this same holder. The public runtime handle remains the production submission
//! API; no current production caller submits through AgentdState. No automatic learning scheduler
//! is installed here. This holder owns no writer, trust root or authority. The
//! long-lived runtime owner still revalidates current frontiers and independent
//! evidence before acknowledging the rollback-domain anchor commit.
#[cfg(test)]
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
#[cfg(test)]
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
#[cfg(test)]
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
#[cfg(test)]
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;

#[cfg(test)]
use crate::PlasticityRuntimeCallErrorV1;
use crate::PlasticityRuntimeHandleV1;

/// Bounded runtime lifetime holder bound to one Agentd generation.
///
/// It contains only the bounded runtime handle and cannot access proposal
/// writers, anchor stores, trust roots or authoritative owner stores.
#[derive(Clone)]
pub(crate) struct AgentdLearningPlasticityProducerV1 {
    #[cfg(test)]
    handle: PlasticityRuntimeHandleV1,
    #[cfg(not(test))]
    _keepalive: PlasticityRuntimeHandleV1,
}

impl AgentdLearningPlasticityProducerV1 {
    pub(crate) fn new(handle: PlasticityRuntimeHandleV1) -> Self {
        Self {
            #[cfg(test)]
            handle,
            #[cfg(not(test))]
            _keepalive: handle,
        }
    }

    #[cfg(test)]
    pub(crate) async fn submit_self_iteration_parameter(
        &self,
        submission: crate::SelfIterationParameterSubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationParameterReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.handle
            .propose_self_iteration_parameter(submission, now, cancellation)
            .await
    }

    #[cfg(test)]
    pub(crate) async fn submit_self_iteration_topology(
        &self,
        submission: crate::SelfIterationTopologySubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationTopologyReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.handle
            .propose_self_iteration_topology(submission, now, cancellation)
            .await
    }

    #[cfg(test)]
    pub(crate) async fn submit_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.handle.propose_parameter(request, now).await
    }

    #[cfg(test)]
    pub(crate) async fn submit_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.handle.propose_topology(request, now).await
    }
}

/// Exactly one producer profile is installed for an Agentd generation.
/// The Current handle remains a lifetime holder outside qualification tests.
#[derive(Clone)]
pub(crate) enum PlasticityProducerProfileV1 {
    Current {
        _producer: AgentdLearningPlasticityProducerV1,
    },
    Source16d(crate::plasticity_source16d_v1::producer::AgentdLearningPlasticityProducerV1),
}

#[cfg(test)]
impl PlasticityProducerProfileV1 {
    pub(crate) async fn submit_self_iteration_parameter(
        &self,
        submission: crate::SelfIterationParameterSubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationParameterReceiptV1, PlasticityRuntimeCallErrorV1> {
        match self {
            Self::Current { _producer } => {
                _producer
                    .submit_self_iteration_parameter(submission, now, cancellation)
                    .await
            }
            Self::Source16d(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }
    pub(crate) async fn submit_self_iteration_topology(
        &self,
        submission: crate::SelfIterationTopologySubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationTopologyReceiptV1, PlasticityRuntimeCallErrorV1> {
        match self {
            Self::Current { _producer } => {
                _producer
                    .submit_self_iteration_topology(submission, now, cancellation)
                    .await
            }
            Self::Source16d(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }
    pub(crate) async fn submit_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        match self {
            Self::Current { _producer } => _producer.submit_parameter(request, now).await,
            Self::Source16d(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }
    pub(crate) async fn submit_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        match self {
            Self::Current { _producer } => _producer.submit_topology(request, now).await,
            Self::Source16d(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }
}
