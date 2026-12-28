//! Real g3 owner entry points for original/g3/g4 source admission.
//! These operations neither fit nor mutate the durable runtime history.
use super::RegisteredRidgeReadoutErrorV1 as Error;
use super::RegisteredRidgeReadoutOwnerV1;
use super::RegisteredRidgeReadoutVersionV1;
use super::RidgeReadoutErrorV1;
use crate::FixedAnchorRidgeTargetV3;
use crate::PreparedRidgeG4InputV1;
use crate::RidgeG4InputOriginV1;
use crate::SharedRidgeSourceBatchV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Explicit grants and original Generator relations are required for every
    /// R4 member. The existing g3 still retains its own R3 source obligations.
    #[allow(
        clippy::too_many_arguments,
        reason = "independent runtime and exact source request"
    )]
    pub async fn prepare_ridge_g4_sources_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        target: &FixedAnchorRidgeTargetV3,
        origin: RidgeG4InputOriginV1,
        new_original_batches: &[SharedRidgeSourceBatchV2],
        exact_g4_batches: &[SharedRidgeSourceBatchV2],
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<PreparedRidgeG4InputV1, Error> {
        self.require_version(expected)?;
        self.require_native_scope(owner, now)?;
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        if self.slot.journal.state.adoption.is_none() {
            return Err(Error::Binding("g4 sources require actual adopted g3"));
        }
        // No live g3 remains in self across any await. Cancellation cannot
        // skip an Err handler and restore an unchecked consumer.
        let (descendant, mut model) = self.g3.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        if &self.exact_g4_target(expected, &model, &head)? != target {
            return Err(Error::Binding("g4 exact current target"));
        }
        let prepared = PreparedRidgeG4InputV1::collect(
            &mut model,
            &descendant,
            expected,
            target,
            origin,
            new_original_batches,
            exact_g4_batches,
            self.ledger,
            owner,
            now,
        )
        .await?;
        let after = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        self.require_native_scope(owner, now)?;
        if after != head || &self.exact_g4_target(expected, &model, &after)? != target {
            return Err(Error::Binding("g4 sources current owner changed"));
        }
        self.g3 = Some((descendant, model));
        Ok(prepared)
    }

    /// Consume the old admission before any await and repeat the complete
    /// current-owner reconstruction. Inference tail growth is not a model CAS.
    pub async fn revalidate_ridge_g4_sources_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        prepared: &mut PreparedRidgeG4InputV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), Error> {
        let (target, state, batches) =
            prepared.take_revalidation(expected, self.slot.host.ridge_memory_owner())?;
        let next = self
            .prepare_ridge_g4_sources_v1(
                expected,
                &target,
                RidgeG4InputOriginV1::Pending(state),
                &[],
                &batches,
                owner,
                now,
            )
            .await?;
        if next.summary() != prepared.summary() {
            self.g3 = None;
            return Err(Error::Binding("g4 source closure changed"));
        }
        *prepared = next;
        Ok(())
    }
}
