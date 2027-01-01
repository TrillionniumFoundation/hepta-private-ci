//! Read exact proposals only at an independently acknowledged registry frontier.

use std::error::Error;
use std::fmt;

use codex_hepta_plasticity::DurableProposalRegistryError;
use codex_hepta_plasticity::DurableRegistryAnchorV1;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AnchoredPlasticityWriterV1;
use super::PlasticityWriterStateV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PlasticityProposalReadErrorV1 {
    WriterUnavailable(PlasticityWriterStateV1),
    ScopeMismatch,
    WriterFenceMismatch,
    FrontierMismatch,
    EmptyProposalDigest,
    ProposalIdentityMismatch,
    Registry(DurableProposalRegistryError),
}

impl fmt::Display for PlasticityProposalReadErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for PlasticityProposalReadErrorV1 {}

/// Trusted host reader of a proposal anchor retained in an independent rollback
/// domain. Implementations must check the enrolled scope and current writer fence
/// before returning their acknowledged anchor. They must not derive that anchor
/// from the proposal registry being checked or persist new history during a read.
/// The production owner fixes this implementation at bootstrap; a request cannot
/// substitute an implementation or a caller-constructed anchor value.
pub trait PlasticityAcknowledgedAnchorReaderV1 {
    fn acknowledged_anchor(
        &self,
        expected_scope: Digest32,
        expected_writer_fence: u64,
    ) -> Result<Option<DurableRegistryAnchorV1>, PlasticityProposalReadErrorV1>;
}

impl AnchoredPlasticityWriterV1 {
    /// Return the original record only after the independent host anchor exactly
    /// matches the complete registry frontier. Missing records return `None`;
    /// identity, context and unacknowledged-history failures remain errors.
    /// This read performs no append, repair, acceptance, selection or activation.
    pub fn get_v2(
        &self,
        proposal_id: &StableId,
        expected_proposal_digest: Digest32,
        independently_retained: &impl PlasticityAcknowledgedAnchorReaderV1,
    ) -> Result<Option<&ParameterProposalV2>, PlasticityProposalReadErrorV1> {
        use PlasticityProposalReadErrorV1 as E;

        if self.state != PlasticityWriterStateV1::Healthy {
            return Err(E::WriterUnavailable(self.state));
        }
        if expected_proposal_digest.is_zero() {
            return Err(E::EmptyProposalDigest);
        }
        let acknowledged = independently_retained
            .acknowledged_anchor(self.registry_scope_digest, self.writer_fence)?;
        if self.registry.current_anchor().map_err(E::Registry)? != acknowledged
            || (acknowledged.is_none() && self.registry.record_count().map_err(E::Registry)? != 0)
        {
            return Err(E::FrontierMismatch);
        }
        let Some(proposal) = self
            .registry
            .get_v2_by_proposal_id(proposal_id)
            .map_err(E::Registry)?
        else {
            return Ok(None);
        };
        if proposal.proposal_digest != expected_proposal_digest {
            return Err(E::ProposalIdentityMismatch);
        }
        Ok(Some(proposal))
    }
}

#[cfg(test)]
#[path = "plasticity_read_tests.rs"]
mod tests;
