//! Plasticity borrows the production learner's sole writer through commit.
//! No writer, trust snapshot or unacknowledged frontier is reconstructed here.

use std::sync::Arc;

use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_intelligence::propose_authenticated_parameter_plasticity_v1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdIntuitionPolicyError;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::plasticity_host::owner_frontier::prepare_parameter_at_owner_head;
use crate::propose_agentd_plasticity_v1;
use crate::propose_agentd_topology_plasticity_v1;
use crate::topology_plasticity_host::owner_frontier::propose_topology_at_owner_head;

use super::PlasticityRuntimeCallErrorV1;
use super::PlasticityRuntimeOwnerV1;

#[path = "plasticity_resolution_admission.rs"]
mod resolution_admission;
use resolution_admission::AdmissionOwnerEvidence;

pub(super) struct DedicatedLearningOwner {
    ledger: DurableLedger,
    verifier: LearningEvidenceVerifierV1,
}

pub(super) enum PlasticityLearningOwnerV1 {
    Dedicated(Box<DedicatedLearningOwner>),
    Shared(Arc<IntuitionPolicyLearningSink>),
}

impl PlasticityLearningOwnerV1 {
    pub(super) fn dedicated(ledger: DurableLedger, verifier: LearningEvidenceVerifierV1) -> Self {
        Self::Dedicated(Box::new(DedicatedLearningOwner { ledger, verifier }))
    }

    pub(super) fn require_policy_host(
        &self,
        host: Option<&AgentdIntuitionPolicyHostV1>,
    ) -> Result<(), AgentdError> {
        if let Self::Shared(learning) = self {
            host.ok_or_else(|| {
                AgentdError::Invalid(
                    "configure the product intuition owner before shared plasticity".into(),
                )
            })?
            .require_learning_sink(learning)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        }
        Ok(())
    }
}

fn current_frontier(
    writer: &LedgerWriter,
    state: &AgentdState,
    cancellation: &CancellationToken,
) -> Result<(Digest32, u64), PlasticityRuntimeCallErrorV1> {
    if cancellation.is_cancelled()
        || !state
            .plasticity_admission_ready()
            .map_err(|error| PlasticityRuntimeCallErrorV1::Runtime(Box::new(error)))?
    {
        return Err(PlasticityRuntimeCallErrorV1::Unavailable);
    }
    let head = writer.acknowledged_head_digest().map_err(|error| {
        PlasticityRuntimeCallErrorV1::LearningOwner(Box::new(AgentdIntuitionPolicyError::Learning(
            error,
        )))
    })?;
    let now = crate::authbus_ingress::now_ms()
        .map_err(|error| PlasticityRuntimeCallErrorV1::Runtime(Box::new(error)))?;
    Ok((head, now))
}

impl PlasticityRuntimeOwnerV1 {
    pub(super) fn propose_parameter(
        &mut self,
        request: ParameterPlasticityProductRequestV1,
        legacy_now: u64,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        match &self.learning {
            PlasticityLearningOwnerV1::Dedicated(owner) => propose_agentd_plasticity_v1(
                request,
                crate::AgentdPlasticityProposalContextV1 {
                    artifacts: &self.artifacts,
                    ledger: &owner.ledger,
                    owner_evidence_resolver: self.owner_evidence_resolver.as_ref(),
                    owner_evidence_policy: &self.owner_evidence_policy,
                    verifier: &owner.verifier,
                    writer: &mut self.parameter_writer,
                    anchor_store: &mut self.parameter_anchor_store,
                },
                legacy_now,
            )
            .map_err(PlasticityRuntimeCallErrorV1::Parameter),
            PlasticityLearningOwnerV1::Shared(learning) => learning
                .with_writer(|writer| {
                    let (head, query_now) = current_frontier(writer, state, cancellation)?;
                    let evidence =
                        AdmissionOwnerEvidence::new(self.owner_evidence_resolver.as_ref());
                    let request = prepare_parameter_at_owner_head(
                        request,
                        &self.artifacts,
                        head,
                        &evidence,
                        &self.owner_evidence_policy,
                        query_now,
                    )
                    .map_err(PlasticityRuntimeCallErrorV1::Parameter)?;
                    // An external resolver may block. Final admission observes current
                    // lifecycle, time and the original evidence validity after it returns.
                    let (current_head, admission_now) =
                        current_frontier(writer, state, cancellation)?;
                    if current_head != head {
                        return Err(PlasticityRuntimeCallErrorV1::Parameter(
                            AgentdPlasticityHostErrorV1::AdmissionDrift,
                        ));
                    }
                    evidence.require_current(admission_now).map_err(|error| {
                        PlasticityRuntimeCallErrorV1::Parameter(
                            AgentdPlasticityHostErrorV1::OwnerEvidence(error),
                        )
                    })?;
                    // Once this append/anchor transaction starts, return its actual
                    // terminal or indeterminate result even if shutdown is requested.
                    propose_authenticated_parameter_plasticity_v1(
                        request,
                        writer.verifier(),
                        &mut self.parameter_writer,
                        &mut self.parameter_anchor_store,
                        admission_now,
                    )
                    .map_err(AgentdPlasticityHostErrorV1::Product)
                    .map_err(PlasticityRuntimeCallErrorV1::Parameter)
                })
                .map_err(|error| PlasticityRuntimeCallErrorV1::LearningOwner(Box::new(error)))?,
        }
    }

    pub(super) fn propose_topology(
        &mut self,
        request: TopologyPlasticityProductRequestV1,
        legacy_now: u64,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        match &self.learning {
            PlasticityLearningOwnerV1::Dedicated(owner) => propose_agentd_topology_plasticity_v1(
                request,
                &self.artifacts,
                &owner.ledger,
                &owner.verifier,
                &mut self.topology_writer,
                &mut self.topology_anchor_store,
                legacy_now,
            )
            .map_err(PlasticityRuntimeCallErrorV1::Topology),
            PlasticityLearningOwnerV1::Shared(learning) => learning
                .with_writer(|writer| {
                    let (head, now) = current_frontier(writer, state, cancellation)?;
                    propose_topology_at_owner_head(
                        request,
                        &self.artifacts,
                        head,
                        writer.verifier(),
                        &mut self.topology_writer,
                        &mut self.topology_anchor_store,
                        now,
                    )
                    .map_err(PlasticityRuntimeCallErrorV1::Topology)
                })
                .map_err(|error| PlasticityRuntimeCallErrorV1::LearningOwner(Box::new(error)))?,
        }
    }
}
