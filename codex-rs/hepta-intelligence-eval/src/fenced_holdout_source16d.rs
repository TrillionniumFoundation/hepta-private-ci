//! Explicit source16d observation-error profile on the same fenced CAS.
//! The persisted grammar, binding, writer fence and CAS transitions are shared.
//! Default constructors retain the current fail-once poison contract.

use super::*;
use crate::HoldoutPlanEnvelopeV2;
use crate::HoldoutUseEnvelopeV2;

impl<S: FinalHoldoutCasStoreV1> FencedFinalHoldoutOwnerV1<S> {
    /// Select the source16d cached-observation error protocol explicitly.
    pub fn initialize_source16d_v1(
        store: S,
        binding: Digest32,
        fence: HoldoutWriterFenceV1,
    ) -> Result<Self, FencedHoldoutError> {
        let mut owner = Self::initialize(store, binding, fence)?;
        owner.profile = HoldoutOwnerProfile::Source16dV1;
        Ok(owner)
    }

    /// Recover with the original binding/fence checks and source16d errors.
    pub fn recover_source16d_v1(
        store: S,
        binding: Digest32,
        fence: HoldoutWriterFenceV1,
    ) -> Result<Self, FencedHoldoutError> {
        let mut owner = Self::recover(store, binding, fence)?;
        owner.profile = HoldoutOwnerProfile::Source16dV1;
        Ok(owner)
    }

    pub(super) fn consume_source16d_v1(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<FinalHoldoutJournalReceiptV1, FencedHoldoutError> {
        if self.poisoned {
            return Err(FencedHoldoutError::Poisoned);
        }
        if self.read_error.is_some() {
            self.poisoned = true;
            return Err(FencedHoldoutError::Indeterminate);
        }
        let mut candidate = self.journal.clone();
        let receipt = candidate
            .consume(candidate.head_digest(), plan)
            .map_err(FencedHoldoutError::Journal)?;
        let next =
            FinalHoldoutCasRecordV1::new(self.binding, self.fence.clone(), candidate.snapshot())?;

        match self
            .store
            .compare_and_swap(self.binding, Some(self.state_digest), &next)
        {
            Ok(()) => {
                self.journal = candidate;
                self.state_digest = next.state_digest;
                Ok(receipt)
            }
            Err(FinalHoldoutCasStoreError::Conflict) => {
                self.poisoned = true;
                Err(FencedHoldoutError::Conflict)
            }
            Err(FinalHoldoutCasStoreError::Rejected) => Err(FencedHoldoutError::Rejected),
            Err(FinalHoldoutCasStoreError::Indeterminate) => {
                self.poisoned = true;
                Err(FencedHoldoutError::Indeterminate)
            }
        }
    }

    pub(super) fn read_consumption_source16d_v1(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<(Digest32, Option<FinalHoldoutJournalReceiptV1>), FencedHoldoutError> {
        if self.poisoned {
            return Err(FencedHoldoutError::Poisoned);
        }
        if let Some(error) = self.read_error {
            return Err(FencedHoldoutError::Store(error));
        }
        let current = match self.store.load(self.binding) {
            Ok(current) => current.ok_or(FencedHoldoutError::Missing)?,
            Err(FinalHoldoutCasStoreError::Indeterminate) => {
                self.read_error = Some(FinalHoldoutCasStoreError::Indeterminate);
                return Err(FencedHoldoutError::Store(
                    FinalHoldoutCasStoreError::Indeterminate,
                ));
            }
            Err(error) => return Err(FencedHoldoutError::Store(error)),
        };
        current.validate(self.binding)?;
        if current.fence != self.fence {
            self.poisoned = true;
            return Err(FencedHoldoutError::StaleFence);
        }
        if current.state_digest != self.state_digest {
            self.poisoned = true;
            return Err(FencedHoldoutError::Conflict);
        }
        let journal =
            HoldoutJournalV2::from_snapshot_with_record_limit(current.journal, MAX_RECORDS)
                .map_err(|_| FencedHoldoutError::Corrupt)?;
        if journal.snapshot() != self.journal.snapshot() {
            return Err(FencedHoldoutError::Corrupt);
        }
        let Some(record) = journal.records().iter().find(|record| match &record.plan {
            HoldoutPlanEnvelopeV2::CrossFold(stored) => stored.plan_id == plan.plan_id,
            HoldoutPlanEnvelopeV2::Paired(stored) => stored.spec().plan_id == plan.plan_id,
        }) else {
            return Ok((self.binding, None));
        };
        let (
            HoldoutPlanEnvelopeV2::CrossFold(stored_plan),
            HoldoutUseEnvelopeV2::CrossFold(stored_use),
        ) = (&record.plan, &record.use_receipt)
        else {
            return Err(FencedHoldoutError::Binding);
        };
        if stored_plan.as_ref() != plan {
            return Err(FencedHoldoutError::Binding);
        }
        Ok((
            self.binding,
            Some(FinalHoldoutJournalReceiptV1 {
                disposition: crate::HoldoutUseDispositionV1::Recorded,
                sequence: record.sequence,
                record_digest: record.record_digest,
                head_digest: record.record_digest,
                use_receipt: stored_use.as_ref().clone(),
                authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
            }),
        ))
    }

    /// Execution reconciliation reports uncertainty at the owner boundary.
    /// Retain the original store error for release observations, while fencing
    /// every later execution read after the first indeterminate observation.
    pub(crate) fn read_consumption_for_execution(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<(Digest32, Option<FinalHoldoutJournalReceiptV1>), FencedHoldoutError> {
        match self.read_consumption(plan) {
            Err(FencedHoldoutError::Store(FinalHoldoutCasStoreError::Indeterminate)) => {
                self.poisoned = true;
                Err(FencedHoldoutError::Indeterminate)
            }
            observed => observed,
        }
    }

    /// The source release protocol always rereads the exact original owner.
    /// A current-profile caller keeps its immediate uncertainty/poison result.
    pub(crate) fn require_paired_consumption(
        &mut self,
        plan: &FrozenPairedPlanV1,
        receipt: &PairedHoldoutJournalReceiptV1,
    ) -> Result<Digest32, FencedHoldoutError> {
        let observed = self.require_paired_consumption_source16d_v1(plan, receipt);
        if self.profile == HoldoutOwnerProfile::Current
            && matches!(
                observed,
                Err(FencedHoldoutError::Store(
                    FinalHoldoutCasStoreError::Indeterminate
                ))
            )
        {
            self.poisoned = true;
            return Err(FencedHoldoutError::Indeterminate);
        }
        observed
    }
}

#[cfg(feature = "qualification-owned-file-read")]
impl FencedFinalHoldoutOwnerV1<crate::LockedFileFinalHoldoutCasStoreV1> {
    /// Observe physical holdout bytes without releasing the retained writer.
    pub fn qualification_owned_file_bytes_source16d_v1(
        &mut self,
        max_bytes: usize,
    ) -> Result<Vec<u8>, crate::LockedFileCasErrorV1> {
        let observed = self
            .store
            .qualification_owned_file_bytes_source16d_v1(max_bytes);
        if observed.is_err() {
            self.poisoned = true;
        }
        observed
    }
}
