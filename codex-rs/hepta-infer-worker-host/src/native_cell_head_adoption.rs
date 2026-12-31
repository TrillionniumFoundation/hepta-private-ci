//! The sealed original proposal supplies its actual Replay capability to the
//! host's existing mutable adoption owners. No DTO creates either capability.
use codex_hepta_agentd::{CellHeadAdoptionErrorV1, CellHeadAdoptionReceiptV1,
    PublishedCellHeadAdoptionOwnerV1};
use codex_hepta_memory::CognitiveStore;
use codex_hepta_types::{AuthorityPosture, Digest32};
use super::super::super::NativeReplayTurnV1;
use super::super::{E, binding};
use super::NativeReplayCellProposalV1;

/// Actual adoption history plus the original opaque training Replay. This
/// first Native profile keeps both turns on the same real Memory source owner.
/// No deserialization or digest can recreate the retained source capability.
pub struct NativeAdoptedCellHeadV1 {
    receipt: CellHeadAdoptionReceiptV1,
    training_source: NativeReplayTurnV1,
}
impl std::fmt::Debug for NativeAdoptedCellHeadV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("NativeAdoptedCellHeadV1")
            .field("receipt", &self.receipt)
            .field("training_source", &self.training_source.binding_digest()).finish()
    }
}
impl NativeAdoptedCellHeadV1 {
    pub fn receipt(&self) -> &CellHeadAdoptionReceiptV1 { &self.receipt }
    pub fn training_source_binding_digest(&self) -> Digest32 { self.training_source.binding_digest() }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }

    pub async fn revalidate_source(&self, source_owner: &CognitiveStore) -> Result<(), E> {
        source_owner.revalidate_shared_experience(self.training_source.source_use()).await?;
        self.require_live_window()
    }

    pub(crate) fn training_source_use(&self) -> &codex_hepta_memory::SharedExperienceUseV1 {
        self.training_source.source_use()
    }

    pub(crate) fn require_live_window(&self) -> Result<(), E> {
        self.training_source.source_use().revalidate_time_window(binding::unix_seconds()?)?;
        Ok(())
    }
}

#[derive(Debug)]
pub enum NativeCellHeadAdoptionErrorV1 {
    Source(E),
    Adoption(CellHeadAdoptionErrorV1),
    AfterAdoption {
        adopted: Box<NativeAdoptedCellHeadV1>,
        source: Box<NativeCellHeadAdoptionErrorV1>,
    },
}
impl NativeCellHeadAdoptionErrorV1 {
    /// Actual committed history survives a failed post-commit source/current
    /// readback. This is not a current-use permit or a rollback receipt.
    pub fn adopted_receipt(&self) -> Option<&CellHeadAdoptionReceiptV1> {
        match self { Self::AfterAdoption { adopted, .. } => Some(adopted.receipt()), _ => None }
    }
}


impl std::fmt::Display for NativeCellHeadAdoptionErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Source(source) => write!(f, "original Native proposal/source: {source}"),
            Self::Adoption(source) => write!(f, "published head adoption: {source}"),
            Self::AfterAdoption { source, .. } =>
                write!(f, "adoption acknowledged; later current-use validation rejected: {source}"),
        }
    }
}
impl std::error::Error for NativeCellHeadAdoptionErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Source(source) => Some(source),
            Self::Adoption(source) => Some(source),
            Self::AfterAdoption { source, .. } => Some(source.as_ref()),
        }
    }
}
impl From<E> for NativeCellHeadAdoptionErrorV1 {
    fn from(source: E) -> Self { Self::Source(source) }
}
impl From<CellHeadAdoptionErrorV1> for NativeCellHeadAdoptionErrorV1 {
    fn from(source: CellHeadAdoptionErrorV1) -> Self { Self::Adoption(source) }
}

impl NativeReplayCellProposalV1 {
    pub async fn adopt_published(
        &self,
        source_owner: &CognitiveStore,
        owners: &mut PublishedCellHeadAdoptionOwnerV1<'_>,
    ) -> Result<NativeAdoptedCellHeadV1, NativeCellHeadAdoptionErrorV1> {
        if self.prepared() != Some(owners.prepared_update()) {
            return Err(E::Binding("original complete Native prepared update").into());
        }
        owners.require_publication_source(&self.publication_source())?;
        self.revalidate_source(source_owner).await?;
        let training_source = self.replay.clone();
        let receipt = owners.adopt(source_owner, self.replay.source_use()).await?;
        let adopted = NativeAdoptedCellHeadV1 { receipt, training_source };
        let finish = async {
            adopted.revalidate_source(source_owner).await?;
            owners.revalidate_current(adopted.receipt())?;
            adopted.require_live_window()?;
            Ok::<_, NativeCellHeadAdoptionErrorV1>(())
        }.await;
        if let Err(source) = finish {
            return Err(NativeCellHeadAdoptionErrorV1::AfterAdoption {
                adopted: Box::new(adopted), source: Box::new(source),
            });
        }
        Ok(adopted)
    }
}
