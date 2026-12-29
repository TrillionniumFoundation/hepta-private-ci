//! Cumulative family-risk accounting in the original holdout CAS journal.
//!
//! Each campaign needs one authoritative binding and conditionally valid plans.
//! The adapter cannot authenticate data independence or prevent an operator from
//! issuing unrelated campaigns. It grants no evaluation or adoption authority.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::FencedHoldoutError;
use crate::FinalHoldoutCasAnchorV1;
use crate::FinalHoldoutCasRecordV1;
use crate::FinalHoldoutCasStoreError;
use crate::FinalHoldoutCasStoreV1;
use crate::FinalHoldoutJournalV1;

/// Immutable scope and cumulative family-risk limit for one authoritative owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FinalHoldoutRiskPolicyV1 {
    binding: Digest32,
    global_alpha_ppm: u32,
}

impl FinalHoldoutRiskPolicyV1 {
    pub fn new(
        campaign_id: StableId,
        global_alpha_ppm: u32,
        evaluation_protocol_digest: Digest32,
    ) -> Result<Self, FencedHoldoutError> {
        if !(1..=100_000).contains(&global_alpha_ppm) || evaluation_protocol_digest.is_zero() {
            return Err(FencedHoldoutError::Binding);
        }
        let campaign = campaign_id.as_str().as_bytes();
        let length = u32::try_from(campaign.len()).map_err(|_| FencedHoldoutError::Binding)?;
        let mut bytes = b"hepta.intelligence-eval.family-risk-policy.v1".to_vec();
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(campaign);
        bytes.extend_from_slice(&global_alpha_ppm.to_be_bytes());
        bytes.extend_from_slice(evaluation_protocol_digest.as_array());
        let binding = Digest32::of_bytes(&bytes);
        if binding.is_zero() {
            return Err(FencedHoldoutError::Binding);
        }
        Ok(Self {
            binding,
            global_alpha_ppm,
        })
    }

    #[must_use]
    pub const fn binding(&self) -> Digest32 {
        self.binding
    }
}

/// Accounting snapshot derived from a validated original CAS record.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FinalHoldoutRiskAnchorV1 {
    pub policy_binding: Digest32,
    pub global_alpha_ppm: u32,
    pub spent_alpha_ppm: u32,
    pub remaining_alpha_ppm: u32,
    pub holdout: FinalHoldoutCasAnchorV1,
    pub authority: AuthorityPosture,
}

/// Optional CAS policy for cumulative risk and one provider release per plan.
///
/// The original store remains authoritative. No-op CAS is rejected deliberately:
/// an idempotent plan retry must not cause the product runner to reveal again.
/// Fence takeover with identical history is allowed. An uncertain underlying
/// commit remains Indeterminate and must not be retried as a fresh evaluation.
pub struct BudgetedFinalHoldoutCasStoreV1<S> {
    inner: S,
    policy: FinalHoldoutRiskPolicyV1,
}

impl<S: FinalHoldoutCasStoreV1> BudgetedFinalHoldoutCasStoreV1<S> {
    #[must_use]
    pub fn new(inner: S, policy: FinalHoldoutRiskPolicyV1) -> Self {
        Self { inner, policy }
    }

    #[cfg(test)]
    pub(crate) fn inner_mut(&mut self) -> &mut S {
        &mut self.inner
    }

    /// Return the accounting at this load, not a promise of perpetual currency.
    pub fn risk_anchor(
        &mut self,
    ) -> Result<Option<FinalHoldoutRiskAnchorV1>, FinalHoldoutCasStoreError> {
        let Some(record) = self.load(self.policy.binding)? else {
            return Ok(None);
        };
        let spent_alpha_ppm = self.validate_record(&record)?;
        Ok(Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: self.policy.binding,
            global_alpha_ppm: self.policy.global_alpha_ppm,
            spent_alpha_ppm,
            remaining_alpha_ppm: self.policy.global_alpha_ppm - spent_alpha_ppm,
            holdout: FinalHoldoutCasAnchorV1 {
                fence_generation: record.fence.generation,
                record_count: record.journal.records.len() as u64,
                state_digest: record.state_digest,
            },
            authority: AuthorityPosture::DENY_ALL,
        }))
    }

    fn validate_record(
        &self,
        record: &FinalHoldoutCasRecordV1,
    ) -> Result<u32, FinalHoldoutCasStoreError> {
        record
            .validate(self.policy.binding)
            .map_err(|_| FinalHoldoutCasStoreError::Rejected)?;
        let journal = FinalHoldoutJournalV1::from_snapshot(record.journal.clone())
            .map_err(|_| FinalHoldoutCasStoreError::Rejected)?;
        let mut spent = 0_u32;
        for entry in journal.records() {
            spent = spent
                .checked_add(entry.plan.family_alpha_ppm)
                .filter(|total| *total <= self.policy.global_alpha_ppm)
                .ok_or(FinalHoldoutCasStoreError::Rejected)?;
        }
        Ok(spent)
    }
}

impl<S: FinalHoldoutCasStoreV1> FinalHoldoutCasStoreV1 for BudgetedFinalHoldoutCasStoreV1<S> {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<FinalHoldoutCasRecordV1>, FinalHoldoutCasStoreError> {
        if binding != self.policy.binding {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        let record = self.inner.load(binding)?;
        if let Some(record) = &record {
            self.validate_record(record)?;
        }
        Ok(record)
    }

    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &FinalHoldoutCasRecordV1,
    ) -> Result<(), FinalHoldoutCasStoreError> {
        if binding != self.policy.binding || next.binding != binding {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        let current = self.load(binding)?;
        if current.as_ref().map(|record| record.state_digest) != expected {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        self.validate_record(next)?;
        match &current {
            None if next.journal.records.is_empty() => {}
            None => return Err(FinalHoldoutCasStoreError::Rejected),
            Some(current) if next.journal == current.journal => {
                if next.fence.generation <= current.fence.generation {
                    return Err(FinalHoldoutCasStoreError::Rejected);
                }
            }
            Some(current) => {
                let count = current.journal.records.len();
                if next.fence != current.fence
                    || count.checked_add(/*rhs*/ 1) != Some(next.journal.records.len())
                    || next.journal.records.get(..count) != Some(current.journal.records.as_slice())
                {
                    return Err(FinalHoldoutCasStoreError::Rejected);
                }
            }
        }
        self.inner.compare_and_swap(binding, expected, next)
    }
}

// Strong reads must reach the actual inner current-read capability. Accounting
// is validated unchanged; this never performs or permits a repeated-consume CAS.
impl<S: crate::FinalHoldoutCurrentStoreV1> crate::FinalHoldoutCurrentStoreV1
    for BudgetedFinalHoldoutCasStoreV1<S>
{
    fn load_current(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<FinalHoldoutCasRecordV1>, FinalHoldoutCasStoreError> {
        if binding != self.policy.binding {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        let record = self.inner.load_current(binding)?;
        if let Some(record) = &record {
            self.validate_record(record)?;
        }
        Ok(record)
    }
}
