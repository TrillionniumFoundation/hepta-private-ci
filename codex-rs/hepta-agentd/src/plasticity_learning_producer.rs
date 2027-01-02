//! Named non-test learning/self-iteration producer for governed plasticity.
//!
//! This adapter is intentionally internal to Agentd. It owns no mutable writer,
//! trust root, owner-evidence store or authority. AgentdState retains it as the
//! only product-side producer façade; the long-lived runtime owner still
//! re-resolves current owner frontiers, revalidates independent
//! Generator/Observer/Evaluator evidence and withholds success until the
//! rollback-domain anchor commit succeeds.

use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;

use crate::PlasticityRuntimeCallErrorV1;
use crate::PlasticityRuntimeHandleV1;

/// Product-side learning producer bound to one Agentd generation.
///
/// It contains only the bounded runtime handle and cannot access proposal
/// writers, anchor stores, trust roots or authoritative owner stores.
#[derive(Clone)]
pub(crate) struct AgentdLearningPlasticityProducerV1 {
    handle: ProducerHandleV1,
}

#[derive(Clone)]
enum ProducerHandleV1 {
    Legacy(PlasticityRuntimeHandleV1),
    SharedParameter(crate::SharedTerminalRuntimeHandleV1),
}

impl AgentdLearningPlasticityProducerV1 {
    pub(crate) fn new(handle: PlasticityRuntimeHandleV1) -> Self {
        Self {
            handle: ProducerHandleV1::Legacy(handle),
        }
    }

    pub(crate) fn shared_parameter(handle: crate::SharedTerminalRuntimeHandleV1) -> Self {
        Self {
            handle: ProducerHandleV1::SharedParameter(handle),
        }
    }

    #[cfg(test)]
    pub(crate) async fn submit_self_iteration_parameter(
        &self,
        submission: crate::SelfIterationParameterSubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationParameterReceiptV1, PlasticityRuntimeCallErrorV1> {
        match &self.handle {
            ProducerHandleV1::Legacy(handle) => {
                handle
                    .propose_self_iteration_parameter(submission, now, cancellation)
                    .await
            }
            ProducerHandleV1::SharedParameter(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }

    #[cfg(test)]
    pub(crate) async fn submit_self_iteration_topology(
        &self,
        submission: crate::SelfIterationTopologySubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationTopologyReceiptV1, PlasticityRuntimeCallErrorV1> {
        match &self.handle {
            ProducerHandleV1::Legacy(handle) => {
                handle
                    .propose_self_iteration_topology(submission, now, cancellation)
                    .await
            }
            ProducerHandleV1::SharedParameter(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }
    pub(crate) async fn submit_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        match &self.handle {
            ProducerHandleV1::Legacy(handle) => handle.propose_parameter(request, now).await,
            ProducerHandleV1::SharedParameter(handle) => {
                // The legacy argument cannot backdate this native owner. Its
                // signatures and owner receipts must use Unix milliseconds.
                let reply = handle
                    .call(crate::SharedTerminalRuntimeRequestV1::ProposeParameter {
                        request: Box::new(request),
                    })
                    .await
                    .map_err(|error| {
                        PlasticityRuntimeCallErrorV1::SharedParameter(Box::new(error))
                    })?;
                let crate::SharedTerminalRuntimeReplyV1::ParameterProposal(receipt) = reply else {
                    return Err(PlasticityRuntimeCallErrorV1::SharedParameter(Box::new(
                        crate::SharedTerminalRuntimeErrorV1::Binding("parameter proposal reply"),
                    )));
                };
                Ok(*receipt)
            }
        }
    }

    pub(crate) async fn submit_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        match &self.handle {
            ProducerHandleV1::Legacy(handle) => handle.propose_topology(request, now).await,
            ProducerHandleV1::SharedParameter(_) => Err(PlasticityRuntimeCallErrorV1::Unavailable),
        }
    }
}
