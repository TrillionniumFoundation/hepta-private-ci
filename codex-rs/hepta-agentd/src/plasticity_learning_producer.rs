//! Internal producer and lifetime holder for Agentd's governed plasticity runtime.
//!
//! Production learning submissions use the same bounded runtime handle retained
//! by AgentdState. Qualification-only self-iteration uses that owner as well.
//! This adapter installs no scheduler and owns no writer, trust root or authority.
//! The runtime revalidates current frontiers and independent evidence before
//! acknowledging the rollback-domain anchor commit.
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;

use crate::PlasticityRuntimeCallErrorV1;
use crate::PlasticityRuntimeHandleV1;

/// Bounded runtime lifetime holder bound to one Agentd generation.
///
/// It contains only the bounded runtime handle and cannot access proposal
/// writers, anchor stores, trust roots or authoritative owner stores.
#[derive(Clone)]
pub(crate) struct AgentdLearningPlasticityProducerV1 {
    handle: PlasticityRuntimeHandleV1,
}

impl AgentdLearningPlasticityProducerV1 {
    pub(crate) fn new(handle: PlasticityRuntimeHandleV1) -> Self {
        Self { handle }
    }

    /// A closed governed proposal queue means the attached owner is unavailable.
    pub(crate) fn owner_channel_open(&self) -> bool {
        self.handle.is_open()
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

    pub(crate) async fn submit_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.handle.propose_parameter(request, now).await
    }

    pub(crate) async fn submit_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        self.handle.propose_topology(request, now).await
    }
}
