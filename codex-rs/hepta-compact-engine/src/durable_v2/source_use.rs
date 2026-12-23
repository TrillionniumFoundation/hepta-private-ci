//! Current-source validation for recovered checkpoints.
//!
//! A preparation keeps the unvalidated payload private. The same explicitly
//! supplied AuthorityClock is sampled across source-owner and host-authority
//! waits; this module does not select or attest a default clock.

use codex_hepta_contracts::AuthorityClock;

use super::CompactionCoordinatorErrorV2;
use super::CompactionErrorClassV1;
use super::CompactionErrorSemanticsV1;
use super::CompactionRecoveryDirectiveV1;
use super::VerifiedCompactionSelectionV2;
use super::durable::PublicationFenceV2;
use crate::operational_contract::CurrentSourceUseBindingV1;
use crate::operational_contract::CurrentSourceUseErrorV1;
use crate::operational_contract::CurrentSourceUseReceiptV1;

#[derive(Debug, thiserror::Error)]
pub enum CurrentSourceValidatedRecoveryErrorV1 {
    #[error(transparent)]
    Coordinator(#[from] CompactionCoordinatorErrorV2),
    #[error(transparent)]
    CurrentSource(#[from] CurrentSourceUseErrorV1),
}

impl CompactionErrorSemanticsV1 for CurrentSourceValidatedRecoveryErrorV1 {
    fn error_class(&self) -> CompactionErrorClassV1 {
        match self {
            Self::Coordinator(error) => error.error_class(),
            Self::CurrentSource(CurrentSourceUseErrorV1::InvalidBinding) => {
                CompactionErrorClassV1::InvalidInput
            }
            Self::CurrentSource(CurrentSourceUseErrorV1::Unavailable) => {
                CompactionErrorClassV1::RecoveryRequired
            }
            Self::CurrentSource(
                CurrentSourceUseErrorV1::Rejected | CurrentSourceUseErrorV1::Stale,
            ) => CompactionErrorClassV1::TrustRejected,
        }
    }

    fn recovery_directive(&self) -> CompactionRecoveryDirectiveV1 {
        match self {
            Self::Coordinator(error) => error.recovery_directive(),
            Self::CurrentSource(CurrentSourceUseErrorV1::InvalidBinding) => {
                CompactionRecoveryDirectiveV1::DoNotRetry
            }
            Self::CurrentSource(CurrentSourceUseErrorV1::Unavailable) => {
                CompactionRecoveryDirectiveV1::RunReconciler
            }
            Self::CurrentSource(
                CurrentSourceUseErrorV1::Rejected | CurrentSourceUseErrorV1::Stale,
            ) => CompactionRecoveryDirectiveV1::AwaitManifestOrOperator,
        }
    }
}

/// An in-progress validation bound to one exact owner lease and clock.
///
/// Only the immutable source binding is exposed. The payload is not available
/// until the coordinator has checked the source receipt and reselected under
/// the final durable transaction. In particular, this is not a verified-use
/// receipt and must not be cached as one.
pub struct CurrentSourceUsePreparationV1<'a> {
    pub(super) selection: VerifiedCompactionSelectionV2,
    pub(super) binding: CurrentSourceUseBindingV1,
    pub(super) active_head: CurrentCheckpointHeadV1,
    pub(super) fence: PublicationFenceV2,
    pub(super) clock: RecoveryClockV1<'a>,
}

impl CurrentSourceUsePreparationV1<'_> {
    #[must_use]
    pub fn binding(&self) -> &CurrentSourceUseBindingV1 {
        &self.binding
    }

    /// Sample immediately before invoking the external source owner.
    pub fn validation_time_unix_seconds(
        &mut self,
    ) -> Result<u64, CurrentSourceValidatedRecoveryErrorV1> {
        Ok(self.clock.sample_seconds()?)
    }

    /// Check the returned receipt after an await without releasing a payload.
    /// The final transaction performs this check again after host-authority I/O.
    pub fn validate_receipt(
        &mut self,
        receipt: &CurrentSourceUseReceiptV1,
    ) -> Result<(), CurrentSourceValidatedRecoveryErrorV1> {
        receipt.validate_for(&self.binding, self.clock.sample_seconds()?)?;
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub struct CurrentSourceValidatedSelectionV1 {
    pub(super) selection: VerifiedCompactionSelectionV2,
    pub(super) binding: CurrentSourceUseBindingV1,
    pub(super) receipt: CurrentSourceUseReceiptV1,
}

impl CurrentSourceValidatedSelectionV1 {
    #[must_use]
    pub fn selection(&self) -> &VerifiedCompactionSelectionV2 {
        &self.selection
    }

    #[must_use]
    pub fn binding(&self) -> &CurrentSourceUseBindingV1 {
        &self.binding
    }

    #[must_use]
    pub fn receipt(&self) -> &CurrentSourceUseReceiptV1 {
        &self.receipt
    }

    #[must_use]
    pub fn into_selection(self) -> VerifiedCompactionSelectionV2 {
        self.selection
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct CurrentCheckpointHeadV1 {
    pub(super) generation: i64,
    pub(super) checkpoint_digest: String,
    pub(super) publication_digest: String,
}

pub(super) struct RecoveryClockV1<'a> {
    clock: &'a dyn AuthorityClock,
    last_milliseconds: Option<u64>,
}

impl<'a> RecoveryClockV1<'a> {
    pub(super) fn new(clock: &'a dyn AuthorityClock) -> Self {
        Self {
            clock,
            last_milliseconds: None,
        }
    }

    pub(super) fn sample_seconds(&mut self) -> Result<u64, CurrentSourceUseErrorV1> {
        let milliseconds = self
            .clock
            .now_unix_ms()
            .map_err(|_| CurrentSourceUseErrorV1::Unavailable)?;
        if self
            .last_milliseconds
            .is_some_and(|previous| milliseconds < previous)
        {
            return Err(CurrentSourceUseErrorV1::Stale);
        }
        self.last_milliseconds = Some(milliseconds);
        // Stored intervals have exclusive whole-second endpoints. Flooring
        // preserves now < expiry exactly, including equality at expiry, while
        // retaining the full millisecond sample for rollback detection.
        Ok(milliseconds / 1_000)
    }
}

pub(super) fn current_source_binding(
    selection: &VerifiedCompactionSelectionV2,
    owner_generation: u64,
) -> CurrentSourceUseBindingV1 {
    let checkpoint = selection.publication().candidate().checkpoint();
    CurrentSourceUseBindingV1 {
        owner_id: selection.owner_id().to_owned(),
        owner_generation,
        source_snapshot_digest: checkpoint.source_snapshot.vector_digest,
        source_memory_snapshot_digest: checkpoint.source_memory_snapshot_digest,
        scope_id: selection.scope_id().to_owned(),
        purpose_id: selection.purpose_id().to_owned(),
        checkpoint_digest: selection.checkpoint_digest(),
        payload_digest: checkpoint.payload_digest,
    }
}

pub(super) fn same_fence_identity(left: &PublicationFenceV2, right: &PublicationFenceV2) -> bool {
    left.root_key_digest == right.root_key_digest
        && left.manifest_digest == right.manifest_digest
        && left.lease_token_digest == right.lease_token_digest
        && left.lease_epoch == right.lease_epoch
}

pub(super) fn same_selection(
    left: &VerifiedCompactionSelectionV2,
    right: &VerifiedCompactionSelectionV2,
) -> bool {
    left.owner_id() == right.owner_id()
        && left.scope_id() == right.scope_id()
        && left.purpose_id() == right.purpose_id()
        && left.generation() == right.generation()
        && left.checkpoint_digest() == right.checkpoint_digest()
        && left.publication_digest() == right.publication_digest()
        && left.fell_back_from_revoked_head() == right.fell_back_from_revoked_head()
}

#[cfg(test)]
#[path = "source_use_tests.rs"]
mod tests;
