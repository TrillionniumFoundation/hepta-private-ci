//! Pure, conditional pre-spend economics for a single registered utility axis.
//!
//! This is not a registry, calibrated price estimator, graph verifier, durable
//! journal, or execution authority. The consumer authenticates all manifests,
//! lower bounds, full-state law coverage, and the original owner epoch. Unknown
//! units/prices are never zero. Arithmetic uses exact Q64 products of represented
//! Q32 inputs, not FixedQ32's toward-zero or the evaluator's ties-even multiply.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::AxisDirection;
use crate::UtilityProfile;
use crate::canonical_utility_profile_digest;

const SCALE: i128 = 1_i128 << 32;
const MAX_EVENTS: usize = 128;
const MAX_LAWS: usize = 8;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InformationCostErrorV1 {
    MissingIdentity,
    MissingUnits,
    MissingNormalization,
    MissingPrice,
    MissingCostEvidence,
    InvalidProfile,
    UnsupportedUtilityAxes,
    SnapshotMismatch,
    InvalidFee,
    Arithmetic,
    InvalidBranches,
    InvalidLaws,
    KeepIdentityMismatch,
    DuplicatePhase,
    EventLimit,
    ReservationExceeded,
    UnknownEvent,
    ObservationAlreadySealed,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
#[repr(u8)]
pub enum InformationPhaseV1 {
    Build = 0,
    Plan = 1,
    Validate = 2,
    Execute = 3,
    Inverse = 4,
    Lookup = 5,
}

/// Immutable identity inputs. A nonzero digest is an equality commitment, not
/// authentication. The owner supplies one stable intent across all its phases.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InformationContextV1 {
    pub owner_epoch_digest: Digest32,
    pub intent_digest: Digest32,
    pub model_snapshot_digest: Digest32,
    pub information_state_digest: Digest32,
    pub objective_digest: Digest32,
    pub theta_digest: Digest32,
    pub numeric_profile_digest: Digest32,
}

impl InformationContextV1 {
    pub fn digest(&self) -> Result<Digest32, InformationCostErrorV1> {
        let fields = [
            self.owner_epoch_digest,
            self.intent_digest,
            self.model_snapshot_digest,
            self.information_state_digest,
            self.objective_digest,
            self.theta_digest,
            self.numeric_profile_digest,
        ];
        if fields.iter().any(|value| value.is_zero()) {
            return Err(InformationCostErrorV1::MissingIdentity);
        }
        let mut bytes = b"hepta.ndu.information-context.v1\0".to_vec();
        for value in fields {
            bytes.extend_from_slice(value.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Declared conversion of the complete proposed action's resource-cost upper
/// bound into ONE existing utility axis. Pricing/coverage/provenance remain
/// external obligations; this API cannot invent a multi-axis scalarization.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InformationCostManifestV1 {
    pub context_digest: Digest32,
    /// Shared identity of unit/price/normalization semantics for the journal.
    pub accounting_manifest_digest: Digest32,
    pub utility_profile_digest: Digest32,
    pub axis_registry_digest: Digest32,
    pub normalization_manifest_digest: Digest32,
    pub price_manifest_digest: Digest32,
    pub complete_cost_evidence_digest: Digest32,
    pub utility_axis: StableId,
    pub total_fee_upper: FixedQ32,
}

pub enum InformationCostKnowledgeV1<'a> {
    Unknown,
    Declared(&'a InformationCostManifestV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct InformationBranchV1 {
    pub weight: ProbabilityQ32,
    pub continuation: FixedQ32,
    pub outcome_fee: FixedQ32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct InformationBackupV1 {
    /// Exact signed numerator with denominator 2^64.
    pub value_q64: i128,
    /// No implicit normalization: stored weights need not sum to ONE.
    pub weight_sum_q32: u64,
}

/// The certain fee occurs outside the sum. Outcome fees occur only on their
/// branches. This is a raw-weight backup; normalization is never silently fixed.
pub fn information_backup_v1(
    branches: &[InformationBranchV1],
    certain_fee: FixedQ32,
) -> Result<InformationBackupV1, InformationCostErrorV1> {
    if branches.is_empty() || branches.len() > 128 {
        return Err(InformationCostErrorV1::InvalidBranches);
    }
    if certain_fee < FixedQ32::ZERO || branches.iter().any(|b| b.outcome_fee < FixedQ32::ZERO) {
        return Err(InformationCostErrorV1::InvalidFee);
    }
    let mut value = -i128::from(certain_fee.raw()) * SCALE;
    let mut mass = 0_u64;
    for branch in branches {
        let next = i128::from(branch.continuation.raw()) - i128::from(branch.outcome_fee.raw());
        let term = i128::from(branch.weight.raw()) * next;
        value = value
            .checked_add(term)
            .ok_or(InformationCostErrorV1::Arithmetic)?;
        mass = mass
            .checked_add(branch.weight.raw())
            .ok_or(InformationCostErrorV1::Arithmetic)?;
    }
    Ok(InformationBackupV1 {
        value_q64: value,
        weight_sum_q32: mass,
    })
}

/// A common state's already verified, same-policy Q(V_KEEP,a) in each law.
/// The pure function checks arithmetic identities, not these external proofs.
/// Pre-spend use requires the bounds to exist at the frozen information state;
/// a result from the not-yet-paid planner cannot serve as its own prior bound.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct InformationLawValueV1 {
    pub law_digest: Digest32,
    pub baseline_q64: i128,
    pub keep_q64: i128,
    pub proposed_q64: i128,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GrossKeepChoiceV1 {
    Keep,
    Proposed,
}

/// Only gross safety: common KEEP remains a witness when every law's own
/// Bellman identity holds. Adding a positive new fee invalidates that witness.
pub fn gross_common_keep_choice_v1(
    laws: &[InformationLawValueV1],
) -> Result<GrossKeepChoiceV1, InformationCostErrorV1> {
    if laws.is_empty() || laws.len() > MAX_LAWS {
        return Err(InformationCostErrorV1::InvalidLaws);
    }
    let mut seen = BTreeMap::new();
    for law in laws {
        if law.law_digest.is_zero() || seen.insert(law.law_digest, ()).is_some() {
            return Err(InformationCostErrorV1::InvalidLaws);
        }
        if law.keep_q64 != law.baseline_q64 {
            return Err(InformationCostErrorV1::KeepIdentityMismatch);
        }
    }
    Ok(
        if laws.iter().all(|law| law.proposed_q64 >= law.baseline_q64) {
            GrossKeepChoiceV1::Proposed
        } else {
            GrossKeepChoiceV1::Keep
        },
    )
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InformationPreSpendV1 {
    /// Avoids the proposed action, not previously incurred admission overhead.
    AbstainUnknown(InformationCostErrorV1),
    AbstainNoStrictNetGain {
        minimum_advantage_q64: i128,
    },
    /// Conditional on authenticated cost/utility evidence; never authority.
    ConditionalPlan {
        minimum_advantage_q64: i128,
    },
    /// No free fallback, refund, or retry can be inferred after reservation.
    UnknownAlreadyCharged {
        event_id: Digest32,
    },
}

pub fn information_pre_spend_v1(
    profile: &UtilityProfile,
    context: &InformationContextV1,
    knowledge: InformationCostKnowledgeV1<'_>,
    laws: &[InformationLawValueV1],
    journal: &InformationCostJournalV1,
) -> InformationPreSpendV1 {
    use InformationPreSpendV1 as Decision;
    if journal.owner_epoch_digest != context.owner_epoch_digest {
        return Decision::AbstainUnknown(InformationCostErrorV1::SnapshotMismatch);
    }
    if let Some(event) = journal
        .entries
        .values()
        .find(|e| e.intent_digest == context.intent_digest)
    {
        return Decision::UnknownAlreadyCharged {
            event_id: event.event_id,
        };
    }
    let check = || -> Result<i128, InformationCostErrorV1> {
        let context_digest = context.digest()?;
        if profile.axis_registry_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingUnits);
        }
        if profile.normalization_manifest_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingNormalization);
        }
        let InformationCostKnowledgeV1::Declared(cost) = knowledge else {
            return Err(InformationCostErrorV1::MissingPrice);
        };
        if cost.price_manifest_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingPrice);
        }
        if cost.complete_cost_evidence_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingCostEvidence);
        }
        if cost.axis_registry_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingUnits);
        }
        if cost.normalization_manifest_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingNormalization);
        }
        let profile_digest = canonical_utility_profile_digest(profile)
            .map_err(|_| InformationCostErrorV1::InvalidProfile)?;
        if cost.context_digest != context_digest
            || cost.utility_profile_digest != profile_digest
            || cost.accounting_manifest_digest != journal.accounting_manifest_digest
            || cost.axis_registry_digest != profile.axis_registry_digest
            || cost.normalization_manifest_digest != profile.normalization_manifest_digest
        {
            return Err(InformationCostErrorV1::SnapshotMismatch);
        }
        if profile.dimensions != [(cost.utility_axis.clone(), AxisDirection::Maximize)] {
            return Err(InformationCostErrorV1::UnsupportedUtilityAxes);
        }
        if cost.total_fee_upper < FixedQ32::ZERO {
            return Err(InformationCostErrorV1::InvalidFee);
        }
        if journal.overrun
            || journal
                .reserved
                .checked_add(cost.total_fee_upper)
                .map_err(|_| InformationCostErrorV1::Arithmetic)?
                > journal.maximum_reserved
        {
            return Err(InformationCostErrorV1::ReservationExceeded);
        }
        gross_common_keep_choice_v1(laws)?;
        let fee = i128::from(cost.total_fee_upper.raw()) * SCALE;
        laws.iter()
            .map(|law| {
                law.proposed_q64
                    .checked_sub(law.baseline_q64)
                    .and_then(|gain| gain.checked_sub(fee))
                    .ok_or(InformationCostErrorV1::Arithmetic)
            })
            .collect::<Result<Vec<_>, _>>()?
            .into_iter()
            .min()
            .ok_or(InformationCostErrorV1::InvalidLaws)
    };
    match check() {
        Err(reason) => Decision::AbstainUnknown(reason),
        Ok(value) if value <= 0 => Decision::AbstainNoStrictNetGain {
            minimum_advantage_q64: value,
        },
        Ok(value) => Decision::ConditionalPlan {
            minimum_advantage_q64: value,
        },
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InformationCostObservationV1 {
    Pending,
    Unknown,
    Measured(FixedQ32),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InformationChargeV1 {
    pub event_id: Digest32,
    pub intent_digest: Digest32,
    pub context_digest: Digest32,
    pub phase: InformationPhaseV1,
    pub fee_manifest_digest: Digest32,
    pub reserved_upper: FixedQ32,
    pub observation: InformationCostObservationV1,
}

/// Deterministic in-memory transitions only. The real effect owner must
/// durably persist a reservation before dispatch and fence unknown outcomes.
/// No method refunds, deletes, resets, replays, or changes an existing charge.
#[derive(Debug)]
pub struct InformationCostJournalV1 {
    owner_epoch_digest: Digest32,
    accounting_manifest_digest: Digest32,
    maximum_reserved: FixedQ32,
    reserved: FixedQ32,
    overrun: bool,
    entries: BTreeMap<Digest32, InformationChargeV1>,
}

impl InformationCostJournalV1 {
    pub fn new(
        owner_epoch_digest: Digest32,
        accounting_manifest_digest: Digest32,
        maximum_reserved: FixedQ32,
    ) -> Result<Self, InformationCostErrorV1> {
        if owner_epoch_digest.is_zero() || accounting_manifest_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingIdentity);
        }
        if maximum_reserved < FixedQ32::ZERO {
            return Err(InformationCostErrorV1::InvalidFee);
        }
        Ok(Self {
            owner_epoch_digest,
            accounting_manifest_digest,
            maximum_reserved,
            reserved: FixedQ32::ZERO,
            overrun: false,
            entries: BTreeMap::new(),
        })
    }

    pub fn reserve_phase(
        &mut self,
        context: &InformationContextV1,
        phase: InformationPhaseV1,
        fee_manifest_digest: Digest32,
        fee_upper: FixedQ32,
    ) -> Result<Digest32, InformationCostErrorV1> {
        let context_digest = context.digest()?;
        if context.owner_epoch_digest != self.owner_epoch_digest {
            return Err(InformationCostErrorV1::SnapshotMismatch);
        }
        if fee_manifest_digest.is_zero() {
            return Err(InformationCostErrorV1::MissingPrice);
        }
        if fee_manifest_digest != self.accounting_manifest_digest
            || self.entries.values().any(|entry| {
                entry.intent_digest == context.intent_digest
                    && entry.context_digest != context_digest
            })
        {
            return Err(InformationCostErrorV1::SnapshotMismatch);
        }
        if fee_upper < FixedQ32::ZERO {
            return Err(InformationCostErrorV1::InvalidFee);
        }
        // Cost/model changes cannot turn the same owner+intent+phase into a new event.
        let mut bytes = b"hepta.ndu.information-phase.v1\0".to_vec();
        bytes.extend_from_slice(self.owner_epoch_digest.as_array());
        bytes.extend_from_slice(context.intent_digest.as_array());
        bytes.push(phase as u8);
        let event_id = Digest32::of_bytes(&bytes);
        if self.entries.contains_key(&event_id) {
            return Err(InformationCostErrorV1::DuplicatePhase);
        }
        if self.entries.len() == MAX_EVENTS {
            return Err(InformationCostErrorV1::EventLimit);
        }
        let reserved = self
            .reserved
            .checked_add(fee_upper)
            .map_err(|_| InformationCostErrorV1::Arithmetic)?;
        if self.overrun || reserved > self.maximum_reserved {
            return Err(InformationCostErrorV1::ReservationExceeded);
        }
        self.entries.insert(
            event_id,
            InformationChargeV1 {
                event_id,
                intent_digest: context.intent_digest,
                context_digest,
                phase,
                fee_manifest_digest,
                reserved_upper: fee_upper,
                observation: InformationCostObservationV1::Pending,
            },
        );
        self.reserved = reserved;
        Ok(event_id)
    }

    pub fn observe(
        &mut self,
        event_id: Digest32,
        observation: InformationCostObservationV1,
    ) -> Result<(), InformationCostErrorV1> {
        let entry = self
            .entries
            .get_mut(&event_id)
            .ok_or(InformationCostErrorV1::UnknownEvent)?;
        if entry.observation != InformationCostObservationV1::Pending {
            return Err(InformationCostErrorV1::ObservationAlreadySealed);
        }
        match observation {
            InformationCostObservationV1::Pending => {
                return Err(InformationCostErrorV1::ObservationAlreadySealed);
            }
            InformationCostObservationV1::Measured(value) if value < FixedQ32::ZERO => {
                return Err(InformationCostErrorV1::InvalidFee);
            }
            InformationCostObservationV1::Unknown | InformationCostObservationV1::Measured(_) => {}
        }
        // Overruns are retained as observations, never dropped or clipped.
        if let InformationCostObservationV1::Measured(value) = observation {
            self.overrun |= value > entry.reserved_upper;
        }
        entry.observation = observation;
        Ok(())
    }

    pub fn entries(&self) -> impl Iterator<Item = &InformationChargeV1> {
        self.entries.values()
    }

    pub const fn reserved_total(&self) -> FixedQ32 {
        self.reserved
    }

    pub const fn observed_overrun(&self) -> bool {
        self.overrun
    }

    /// None means some cost is unknown or pending; it NEVER means zero.
    pub fn observed_total(&self) -> Result<Option<FixedQ32>, InformationCostErrorV1> {
        let mut total = FixedQ32::ZERO;
        for event in self.entries.values() {
            let InformationCostObservationV1::Measured(value) = event.observation else {
                return Ok(None);
            };
            total = total
                .checked_add(value)
                .map_err(|_| InformationCostErrorV1::Arithmetic)?;
        }
        Ok(Some(total))
    }
}

#[cfg(test)]
#[path = "information_action_tests.rs"]
mod tests;
