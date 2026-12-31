//! The original external proposal joins the existing publication and adoption
//! owners. A source record never supplies mutation or effect authority.
use codex_hepta_agentd::{CellHeadAdoptionErrorV1, CellHeadAdoptionReceiptV1,
    ExternalReplayMcpTurnV1, PublishedCellHeadAdoptionOwnerV1};
use codex_hepta_memory::{CognitiveStore, SharedExperienceUseV1};
use codex_hepta_types::{AuthorityPosture, Digest32};
use super::ExternalMcpCellProposalV1;
use super::super::{E, unix_seconds};

/// Actual local owner history together with the original independently granted
/// training source. This is not a durable owner snapshot or a current-use permit.
/// Saved JSON cannot reconstruct either the observation or its Replay grant.
pub struct ExternalMcpAdoptedCellHeadV1 {
    receipt: CellHeadAdoptionReceiptV1,
    training_source: ExternalReplayMcpTurnV1,
}
impl std::fmt::Debug for ExternalMcpAdoptedCellHeadV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("ExternalMcpAdoptedCellHeadV1")
            .field("receipt", &self.receipt)
            .field("training_source", &self.training_source.binding_digest()).finish()
    }
}
impl ExternalMcpAdoptedCellHeadV1 {
    pub fn receipt(&self) -> &CellHeadAdoptionReceiptV1 { &self.receipt }
    pub fn training_source_binding_digest(&self) -> Digest32 { self.training_source.binding_digest() }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }

    pub async fn revalidate_source(&self, owner: &CognitiveStore) -> Result<(), E> {
        self.training_source.read_observation(owner).await?;
        self.require_live_window()
    }

    pub(crate) fn training_source_use(&self) -> &SharedExperienceUseV1 {
        self.training_source.source_use()
    }

    pub(crate) fn require_live_window(&self) -> Result<(), E> {
        self.training_source.source_use().revalidate_time_window(unix_seconds()?)?;
        Ok(())
    }
}

#[derive(Debug)]
pub enum ExternalMcpCellAdoptionErrorV1 {
    Source(E),
    Adoption(CellHeadAdoptionErrorV1),
    AfterAdoption {
        adopted: Box<ExternalMcpAdoptedCellHeadV1>,
        source: Box<ExternalMcpCellAdoptionErrorV1>,
    },
}
impl ExternalMcpCellAdoptionErrorV1 {
    /// An actual acknowledged cutover survives a later failed source/current
    /// read. This historical result never means the cutover was rolled back.
    pub fn adopted_receipt(&self) -> Option<&CellHeadAdoptionReceiptV1> {
        match self {
            Self::AfterAdoption { adopted, .. } => Some(adopted.receipt()),
            Self::Source(_) | Self::Adoption(_) => None,
        }
    }
}
impl std::fmt::Display for ExternalMcpCellAdoptionErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Source(source) => write!(f, "original external proposal/source: {source}"),
            Self::Adoption(source) => write!(f, "published head adoption: {source}"),
            Self::AfterAdoption { source, .. } =>
                write!(f, "adoption acknowledged; later current-use check rejected: {source}"),
        }
    }
}
impl std::error::Error for ExternalMcpCellAdoptionErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Source(source) => Some(source),
            Self::Adoption(source) => Some(source),
            Self::AfterAdoption { source, .. } => Some(source.as_ref()),
        }
    }
}
impl From<E> for ExternalMcpCellAdoptionErrorV1 {
    fn from(source: E) -> Self { Self::Source(source) }
}
impl From<CellHeadAdoptionErrorV1> for ExternalMcpCellAdoptionErrorV1 {
    fn from(source: CellHeadAdoptionErrorV1) -> Self { Self::Adoption(source) }
}

impl ExternalMcpCellProposalV1 {
    /// The trusted host separately supplies its actual mutation owners, selected
    /// published head and admitted successor definition/calibration. This method
    /// only binds them to this sealed proposal and its original live source.
    pub async fn adopt_published(&self, source_owner: &CognitiveStore,
        owners: &mut PublishedCellHeadAdoptionOwnerV1<'_>)
        -> Result<ExternalMcpAdoptedCellHeadV1, ExternalMcpCellAdoptionErrorV1>
    {
        if self.prepared() != Some(owners.prepared_update()) {
            return Err(E::Binding("original complete external prepared update").into());
        }
        owners.require_publication_source(&self.publication_source())?;
        self.revalidate_source(source_owner).await?;
        let training_source = self.replay.clone();
        let receipt = owners.adopt(source_owner, self.replay.source_use()).await?;
        let adopted = ExternalMcpAdoptedCellHeadV1 { receipt, training_source };
        let finish = async {
            adopted.revalidate_source(source_owner).await?;
            owners.revalidate_current(adopted.receipt())?;
            adopted.require_live_window()?;
            Ok::<_, ExternalMcpCellAdoptionErrorV1>(())
        }.await;
        if let Err(source) = finish {
            return Err(ExternalMcpCellAdoptionErrorV1::AfterAdoption {
                adopted: Box::new(adopted), source: Box::new(source),
            });
        }
        Ok(adopted)
    }
}
