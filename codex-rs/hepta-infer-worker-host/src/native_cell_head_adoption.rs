//! The sealed original proposal supplies its actual Replay capability to the
//! host's existing mutable adoption owners. No DTO creates either capability.
use codex_hepta_agentd::{CellHeadAdoptionErrorV1, CellHeadAdoptionReceiptV1,
    PublishedCellHeadAdoptionOwnerV1};
use codex_hepta_memory::CognitiveStore;
use super::super::{E, binding};
use super::NativeReplayCellProposalV1;

#[derive(Debug, thiserror::Error)]
pub enum NativeCellHeadAdoptionErrorV1 {
    #[error("original Native proposal/source: {0}")]
    Source(#[from] E),
    #[error("published head adoption: {0}")]
    Adoption(#[from] CellHeadAdoptionErrorV1),
    #[error("adoption acknowledged; later current-use validation rejected: {source}")]
    AfterAdoption {
        receipt: Box<CellHeadAdoptionReceiptV1>,
        source: Box<NativeCellHeadAdoptionErrorV1>,
    },
}
impl NativeCellHeadAdoptionErrorV1 {
    /// Actual committed history survives a failed post-commit source/current
    /// readback. This is not a current-use permit or a rollback receipt.
    pub fn adopted_receipt(&self) -> Option<&CellHeadAdoptionReceiptV1> {
        match self { Self::AfterAdoption { receipt, .. } => Some(receipt), _ => None }
    }
}

impl NativeReplayCellProposalV1 {
    pub async fn adopt_published(
        &self,
        source_owner: &CognitiveStore,
        owners: &mut PublishedCellHeadAdoptionOwnerV1<'_>,
    ) -> Result<CellHeadAdoptionReceiptV1, NativeCellHeadAdoptionErrorV1> {
        if self.prepared() != Some(owners.prepared_update()) {
            return Err(E::Binding("original complete Native prepared update").into());
        }
        owners.require_publication_source(&self.publication_source())?;
        self.revalidate_source(source_owner).await?;
        let receipt = owners.adopt(source_owner, self.replay.source_use()).await?;
        let finish = async {
            self.revalidate_source(source_owner).await?;
            owners.revalidate_current(&receipt)?;
            self.replay.source_use().revalidate_time_window(binding::unix_seconds()?).map_err(E::from)?;
            Ok::<_, NativeCellHeadAdoptionErrorV1>(())
        }.await;
        if let Err(source) = finish {
            return Err(NativeCellHeadAdoptionErrorV1::AfterAdoption {
                receipt: Box::new(receipt), source: Box::new(source),
            });
        }
        Ok(receipt)
    }
}
