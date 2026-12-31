//! Historical inspection through the original anchored writer.

use super::*;

impl AnchoredPlasticityWriterV1 {
    /// Inspect an expected historical proposal without re-running admission.
    /// The host supplies its independently retained current anchor.
    pub fn historical_parameter_v1(
        &mut self,
        query: &codex_hepta_plasticity::ParameterProposalHistoryQueryV1,
        independent_anchor: Option<DurableRegistryAnchorV1>,
    ) -> Result<
        Option<codex_hepta_plasticity::HistoricalParameterProposalV1>,
        DurableProposalRegistryError,
    > {
        if self.state != PlasticityWriterStateV1::Healthy {
            return Err(DurableProposalRegistryError::Poisoned);
        }
        self.registry
            .historical_parameter_v1(query, independent_anchor)
    }
}
