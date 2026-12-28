//! Live neural owner boundary between the actual NDU prefix and its continuation.
//! Pure canonical stages retain their original owners. The asynchronous Cell
//! future publishes only through its original durable writer/control owners.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

pub use codex_hepta_intelligence::CanonicalNeuralRequestV1 as AgentdCanonicalNeuralRequestV1;
use codex_hepta_intelligence::CanonicalOwnedNduPrefixV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellPopulationCommittedStepV1;

use super::*;

pub(super) type AgentdOwnedNduPrefixV1 =
    CanonicalOwnedNduPrefixV1<AgentdOwnerPortsV1, FileBackedFreshnessOracleV1>;

pub(super) enum AgentdOwnerPreparationV1 {
    Complete(Box<CanonicalRunOutcomeV1>),
    Neural(Box<AgentdOwnedNduPrefixV1>),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdCanonicalNeuralErrorV1 {
    BindingMismatch,
    Canonical(CanonicalIntelligenceError),
    TimedOut,
    AlreadyInstalled,
    Cell(CellExecutionError),
    Host(String),
}

impl fmt::Display for AgentdCanonicalNeuralErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for AgentdCanonicalNeuralErrorV1 {}

impl From<CanonicalIntelligenceError> for AgentdCanonicalNeuralErrorV1 {
    fn from(error: CanonicalIntelligenceError) -> Self {
        Self::Canonical(error)
    }
}

/// Installed host owner, never a provider of arbitrary neural hashes. Execute
/// must preserve its original Cell/control/source/artifact/clock owners and
/// return their opaque current committed readback. Cancellation may retain a
/// pending operation; retry must read the original facts without redispatch.
/// The boxed future is required for this host-selected trait object.
pub trait AgentdCanonicalNeuralOwnerV1: Send + Sync {
    fn execute<'a>(
        &'a self,
        request: &'a AgentdCanonicalNeuralRequestV1,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<CellPopulationCommittedStepV1, AgentdCanonicalNeuralErrorV1>>
                + Send
                + 'a,
        >,
    >;
}

impl AgentdIntelligenceProductRunnerV1 {
    /// Install one real neural owner before this runner is attached to Agentd.
    /// This selects a trusted host; it does not authenticate a deployment mapping
    /// or confer source/model/effect authority. The default path is unchanged.
    pub fn with_neural_owner(
        mut self,
        owner: Arc<dyn AgentdCanonicalNeuralOwnerV1>,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        if self.neural_owner.is_some() {
            return Err(AgentdIntelligenceProductError::Neural(
                AgentdCanonicalNeuralErrorV1::AlreadyInstalled,
            ));
        }
        self.neural_owner = Some(owner);
        Ok(self)
    }

    pub(super) async fn continue_with_neural(
        &self,
        prefix: AgentdOwnedNduPrefixV1,
        budget: AgentdInvocationBudgetV1,
    ) -> Result<(CanonicalRunOutcomeV1, AgentdInvocationBudgetV1), AgentdIntelligenceProductError>
    {
        let owner = self
            .neural_owner
            .as_ref()
            .ok_or(AgentdIntelligenceProductError::Neural(
                AgentdCanonicalNeuralErrorV1::BindingMismatch,
            ))?;
        let ((prefix, request), budget) = budget
            .run(move || {
                let mut prefix = prefix;
                let request = prefix
                    .neural_request()
                    .map_err(AgentdIntelligenceProductError::Canonical)?;
                Ok((prefix, request))
            })
            .await?;
        budget.require_live()?;
        let committed = tokio::time::timeout_at(
            tokio::time::Instant::from_std(request.deadline()),
            owner.execute(&request),
        )
        .await
        .map_err(|_| AgentdIntelligenceProductError::TimedOut)?
        .map_err(AgentdIntelligenceProductError::Neural)?;
        budget.require_live()?;
        let receipt = request
            .committed_cell_receipt(committed)
            .map_err(|error| AgentdIntelligenceProductError::Neural(error.into()))?;
        budget
            .run(move || {
                prefix
                    .resume_with_neural(receipt)
                    .map_err(AgentdIntelligenceProductError::Canonical)
            })
            .await
    }
}
