//! Read-only two-candidate WSP composition into the existing NDU evaluator.
//! Missing registered context or physical pricing remains Unpriced. A result
//! never grants model activation, file mutation, trading, or rollback authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::UtilityContribution;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::EvaluatedPlanV1;
use crate::GlobalStateSnapshotV1;
use crate::NduPlanningError;
use crate::NduPlanningInputV1;
use crate::PreparedPlanInputV1;
use crate::evaluate_prepared_plan_with_ndu;
use crate::wsp_context::ResolvedWeightUtilityContext;
use crate::wsp_context::WeightAxisClass;
use crate::wsp_context::WeightContextError;
use crate::wsp_context::WeightNormalization;
use crate::wsp_context::validate_scope;
use crate::wsp_evidence::VerifiedWspEvidence;
use crate::wsp_evidence::WeightEvidencePin;
use crate::wsp_fixed::WEIGHT_Q32_CONVERSION_PROFILE;
use crate::wsp_fixed::WeightNumericError;
use crate::wsp_fixed::WeightQ32Interval;
use crate::wsp_pricing::VerifiedWeightCostObservations;
use crate::wsp_pricing::WeightCostBasis;
use crate::wsp_pricing::WeightOwnerCostObservation;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightNduStatus {
    Unpriced,
    ConditionalScenario,
    ProfileBoundAdvisory,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightUnpricedReason {
    MissingContext,
    MissingRegisteredPricing,
    MissingCostObservations,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightContributionInterval {
    pub candidate_id: StableId,
    pub owner_id: StableId,
    pub class: WeightAxisClass,
    pub axis: StableId,
    pub interval: WeightQ32Interval,
    pub submitted: FixedQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightNduComparison {
    pub status: WeightNduStatus,
    pub unpriced_reason: Option<WeightUnpricedReason>,
    pub evidence_digest: Digest32,
    pub context_digest: Option<Digest32>,
    pub observations_digest: Option<Digest32>,
    /// Difference of independently normalized absolute quality bands, before work prices.
    pub normalized_quality_difference: Option<WeightQ32Interval>,
    pub conversion_profile: &'static str,
    pub evaluator_arithmetic: &'static str,
    pub bounds: Vec<WeightContributionInterval>,
    pub evaluation: Option<EvaluatedPlanV1>,
    pub all_state_net_noninferiority_evaluated: bool,
    pub global_weight_space_optimum_established: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightNduError {
    BindingMismatch,
    CandidateCoverage,
    OwnerCoverage,
    ResourceBinding,
    MissingAbsoluteQuality,
    Numeric(WeightNumericError),
    Context(WeightContextError),
    Ndu(NduPlanningError),
}

impl fmt::Display for WeightNduError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for WeightNduError {}
impl From<WeightNumericError> for WeightNduError {
    fn from(error: WeightNumericError) -> Self {
        Self::Numeric(error)
    }
}
impl From<WeightContextError> for WeightNduError {
    fn from(error: WeightContextError) -> Self {
        Self::Context(error)
    }
}

/// The initial reservation contract uses the registered normalized resource
/// axes exactly. Other duration/reservation conventions are not reinterpreted.
pub fn weight_resource_profile_digest(context: &ResolvedWeightUtilityContext) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.weight.normalized-resource-reservation.v1\0",
        context.record.profile.axis_registry_digest.as_array(),
        context
            .record
            .profile
            .normalization_manifest_digest
            .as_array(),
    ])
}

pub fn weight_owner_observation_digest(
    costs: &VerifiedWeightCostObservations,
    owner: &StableId,
) -> Option<Digest32> {
    costs
        .rows
        .iter()
        .any(|row| &row.scope.owner_id == owner)
        .then(|| {
            Digest32::of_parts(&[
                b"hepta.weight.snapshot-owner-observation.v1\0",
                costs.digest.as_array(),
                owner.as_str().as_bytes(),
            ])
        })
}

pub fn plan_weight_comparison(
    evidence: &VerifiedWspEvidence,
    context: Option<&ResolvedWeightUtilityContext>,
    costs: Option<&VerifiedWeightCostObservations>,
    snapshot: &GlobalStateSnapshotV1,
    prepared: &PreparedPlanInputV1,
    now_micros: u64,
) -> Result<WeightNduComparison, WeightNduError> {
    let mut receipt = WeightNduComparison {
        status: WeightNduStatus::Unpriced,
        unpriced_reason: None,
        evidence_digest: evidence.record_digest(),
        context_digest: context.map(|value| value.contents_digest),
        observations_digest: costs.map(|value| value.digest),
        normalized_quality_difference: None,
        conversion_profile: WEIGHT_Q32_CONVERSION_PROFILE,
        evaluator_arithmetic: "signed-q32-nearest-ties-even-v1",
        bounds: vec![],
        evaluation: None,
        all_state_net_noninferiority_evaluated: false,
        global_weight_space_optimum_established: false,
    };
    let Some(context) = context else {
        receipt.unpriced_reason = Some(WeightUnpricedReason::MissingContext);
        return Ok(receipt);
    };
    if context.record.pricing.is_none() {
        receipt.unpriced_reason = Some(WeightUnpricedReason::MissingRegisteredPricing);
        return Ok(receipt);
    }
    let Some(costs) = costs else {
        receipt.unpriced_reason = Some(WeightUnpricedReason::MissingCostObservations);
        return Ok(receipt);
    };
    validate_scope(evidence.scope(), evidence.scope(), now_micros)?;
    validate_scope(&context.record.scope, &context.record.scope, now_micros)?;
    if context.record.scope.objective_digest != evidence.scope().objective_digest
        || context.record.scope.generation != evidence.scope().generation
        || context.record.quality_owner != evidence.scope().owner_id
        || costs.context_digest != context.contents_digest
        || costs.evidence_digest != evidence.record_digest()
        || prepared.objective_digest() != evidence.scope().objective_digest
        || prepared.body_generation() != evidence.scope().generation
        || prepared.evaluation_policy_digest() != context.policy_digest
    {
        return Err(WeightNduError::BindingMismatch);
    }
    if evidence.binding().measure != context.record.quality_measure {
        return Err(WeightNduError::BindingMismatch);
    }
    let absolute_quality = normalized_quality_pair(evidence, context)?;
    receipt.normalized_quality_difference =
        Some(absolute_quality[1].checked_sub(absolute_quality[0])?);
    let required: BTreeSet<_> = context
        .record
        .profile
        .required_organs
        .organ_ids
        .iter()
        .cloned()
        .collect();
    let candidates = prepared.feasible_candidates();
    if candidates.len() != 2 || !prepared.resource_rejected_candidate_ids().is_empty() {
        return Err(WeightNduError::CandidateCoverage);
    }
    let mut candidate_ids = BTreeSet::new();
    for candidate in candidates {
        candidate_ids.insert(candidate.candidate_id.clone());
        let expected_plan = if candidate.candidate_id.as_str() == "abstain" {
            evidence.binding().pin(WeightEvidencePin::BaseContainer)
        } else if &candidate.candidate_id == context.candidate_id() {
            evidence.binding().pin(WeightEvidencePin::CandidateArtifact)
        } else {
            return Err(WeightNduError::CandidateCoverage);
        };
        if candidate.plan_digest != expected_plan
            || !candidate.final_payload_digests.is_empty()
            || candidate
                .required_owner_ids
                .iter()
                .cloned()
                .collect::<BTreeSet<_>>()
                != required
        {
            return Err(WeightNduError::CandidateCoverage);
        }
    }
    if !candidate_ids.iter().any(|id| id.as_str() == "abstain")
        || !candidate_ids.contains(context.candidate_id())
    {
        return Err(WeightNduError::CandidateCoverage);
    }
    for row in &costs.rows {
        validate_scope(&row.scope, &row.scope, now_micros)?;
        let summary = snapshot
            .owner_summaries()
            .iter()
            .find(|owner| owner.owner_id == row.scope.owner_id)
            .ok_or(WeightNduError::OwnerCoverage)?;
        if summary.objective_digest != row.scope.objective_digest
            || summary.body_generation != row.scope.generation
            || summary.observed_at_micros != row.scope.observed_at_micros
            || summary.expires_at_micros != row.scope.expires_at_micros
            || summary.source_frontier_digest != row.scope.source_frontier_digest
            || Some(summary.support_digest)
                != weight_owner_observation_digest(costs, &row.scope.owner_id)
        {
            return Err(WeightNduError::OwnerCoverage);
        }
    }
    let support = Digest32::of_parts(&[
        b"hepta.weight.conservative-two-candidate-support.v1\0",
        evidence.record_digest().as_array(),
        context.contents_digest.as_array(),
        costs.digest.as_array(),
        prepared.candidate_set_digest().as_array(),
        WEIGHT_Q32_CONVERSION_PROFILE.as_bytes(),
        b"signed-q32-nearest-ties-even-v1",
    ]);
    let mut contributions = Vec::with_capacity(costs.rows.len());
    for row in &costs.rows {
        let candidate = &row.candidate_id == context.candidate_id();
        let mut utility = vec![];
        let mut uncertainty = vec![];
        let mut risk = vec![];
        let mut resource = vec![];
        for (axis, direction) in &context.record.profile.dimensions {
            let mut interval = utility_interval(evidence, context, row, axis, candidate)?;
            interval = apply_priced_work(interval, context, row, axis, *direction)?;
            let submitted = match (direction, candidate) {
                (AxisDirection::Maximize, true) | (AxisDirection::Minimize, false) => {
                    interval.lower()
                }
                (AxisDirection::Maximize, false) | (AxisDirection::Minimize, true) => {
                    interval.upper()
                }
            };
            let width = interval
                .upper()
                .checked_sub(interval.lower())
                .map_err(|_| WeightNumericError::Overflow)?;
            utility.push(AxisValue {
                axis: axis.clone(),
                value: submitted,
            });
            uncertainty.push(AxisValue {
                axis: axis.clone(),
                value: width,
            });
            receipt.bounds.push(WeightContributionInterval {
                candidate_id: row.candidate_id.clone(),
                owner_id: row.scope.owner_id.clone(),
                class: WeightAxisClass::Utility,
                axis: axis.clone(),
                interval,
                submitted,
            });
        }
        for (class, observed, output) in [
            (WeightAxisClass::Risk, &row.risk, &mut risk),
            (WeightAxisClass::Resource, &row.resource, &mut resource),
        ] {
            for axis in observed {
                let interval = normalize(
                    axis.value.directed_q32()?,
                    context,
                    class,
                    &axis.axis,
                    &row.scope.owner_id,
                    NormalizationPart::Observation,
                )?;
                if interval.lower().raw() < 0 {
                    return Err(WeightNduError::ResourceBinding);
                }
                let submitted = interval.upper();
                output.push(AxisValue {
                    axis: axis.axis.clone(),
                    value: submitted,
                });
                receipt.bounds.push(WeightContributionInterval {
                    candidate_id: row.candidate_id.clone(),
                    owner_id: row.scope.owner_id.clone(),
                    class,
                    axis: axis.axis.clone(),
                    interval,
                    submitted,
                });
            }
        }
        contributions.push(UtilityContribution {
            candidate_id: row.candidate_id.clone(),
            organ_id: row.scope.owner_id.clone(),
            objective_digest: evidence.scope().objective_digest,
            generation: evidence.scope().generation,
            feasibility: FeasibilityPosture::Feasible,
            utility,
            risk,
            resource,
            uncertainty,
            support_digest: Digest32::of_parts(&[
                support.as_array(),
                row.support_digest.as_array(),
            ]),
        });
    }
    if prepared.resource_profile_digest() != weight_resource_profile_digest(context) {
        return Err(WeightNduError::ResourceBinding);
    }
    for candidate in candidates {
        let mut absolute = BTreeMap::<StableId, FixedQ32>::new();
        for contribution in contributions
            .iter()
            .filter(|row| row.candidate_id == candidate.candidate_id)
        {
            for value in &contribution.resource {
                let old = absolute.entry(value.axis.clone()).or_insert(FixedQ32::ZERO);
                *old = old
                    .checked_add(value.value)
                    .map_err(|_| WeightNumericError::Overflow)?;
            }
        }
        let supplied: BTreeMap<_, _> = candidate
            .resource_costs
            .iter()
            .map(|value| (value.axis.clone(), value.value))
            .collect();
        if supplied != absolute {
            return Err(WeightNduError::ResourceBinding);
        }
    }
    let input = NduPlanningInputV1 {
        contributions: ContributionSet {
            objective_digest: evidence.scope().objective_digest,
            generation: evidence.scope().generation,
            contributions,
        },
        profile: context.record.profile.clone(),
        policy: context.record.policy.clone(),
        scalarization: context.record.scalarization.clone(),
    };
    receipt.evaluation = Some(
        evaluate_prepared_plan_with_ndu(snapshot, prepared, input, now_micros)
            .map_err(WeightNduError::Ndu)?,
    );
    receipt.status = if costs.conditional {
        WeightNduStatus::ConditionalScenario
    } else {
        WeightNduStatus::ProfileBoundAdvisory
    };
    Ok(receipt)
}

fn utility_interval(
    evidence: &VerifiedWspEvidence,
    context: &ResolvedWeightUtilityContext,
    row: &WeightOwnerCostObservation,
    axis: &StableId,
    candidate: bool,
) -> Result<WeightQ32Interval, WeightNduError> {
    let semantic =
        row.scope.owner_id == context.record.quality_owner && axis == &context.record.quality_axis;
    let rule = context
        .record
        .normalizations
        .iter()
        .find(|rule| rule.class == WeightAxisClass::Utility && &rule.axis == axis)
        .ok_or(WeightContextError::Incomplete)?;
    if semantic {
        return Ok(normalized_quality_pair(evidence, context)?[usize::from(candidate)]);
    }
    let observed = row
        .utility
        .iter()
        .find(|value| &value.axis == axis)
        .ok_or(WeightContextError::Incomplete)?;
    if matches!(rule.rule, WeightNormalization::AffineRelative { .. }) {
        return Err(WeightContextError::UnsupportedNormalization.into());
    }
    let raw = observed.value.directed_q32()?;
    normalize(
        raw,
        context,
        WeightAxisClass::Utility,
        axis,
        &row.scope.owner_id,
        NormalizationPart::Observation,
    )
}

fn normalized_quality_pair(
    evidence: &VerifiedWspEvidence,
    context: &ResolvedWeightUtilityContext,
) -> Result<[WeightQ32Interval; 2], WeightNduError> {
    let absolute = evidence
        .absolute_quality()
        .ok_or(WeightNduError::MissingAbsoluteQuality)?;
    let baseline = normalize(
        absolute[0].directed_q32()?,
        context,
        WeightAxisClass::Utility,
        &context.record.quality_axis,
        &context.record.quality_owner,
        NormalizationPart::Observation,
    )?;
    let candidate = normalize(
        absolute[1].directed_q32()?,
        context,
        WeightAxisClass::Utility,
        &context.record.quality_axis,
        &context.record.quality_owner,
        NormalizationPart::Observation,
    )?;
    Ok([baseline, candidate])
}

#[derive(Clone, Copy)]
enum NormalizationPart {
    Observation,
    Cost,
}

fn normalize(
    raw: WeightQ32Interval,
    context: &ResolvedWeightUtilityContext,
    class: WeightAxisClass,
    axis: &StableId,
    owner: &StableId,
    part: NormalizationPart,
) -> Result<WeightQ32Interval, WeightNduError> {
    let registered = context
        .record
        .axis_registry
        .iter()
        .find(|value| value.class == class && &value.axis == axis)
        .ok_or(WeightContextError::Incomplete)?;
    let rule = context
        .record
        .normalizations
        .iter()
        .find(|value| value.class == class && &value.axis == axis)
        .ok_or(WeightContextError::Incomplete)?;
    let (scale, offset) = match rule.rule {
        WeightNormalization::ClippedAffineAbsolute {
            scale,
            offset,
            lower,
            upper,
        } => {
            if matches!(part, NormalizationPart::Observation) && &registered.offset_owner == owner {
                return Ok(raw.affine(scale, offset)?.clamp(lower, upper)?);
            }
            // Other owners and work charges are additive terms outside the
            // quality owner's clip. The registered contract explicitly binds this order.
            (scale, FixedQ32::ZERO)
        }
        WeightNormalization::AffineAbsolute { scale, offset } => (
            scale,
            if matches!(part, NormalizationPart::Observation) && &registered.offset_owner == owner {
                offset
            } else {
                FixedQ32::ZERO
            },
        ),
        WeightNormalization::AffineRelative { .. } => {
            return Err(WeightContextError::UnsupportedNormalization.into());
        }
        WeightNormalization::Unsupported { .. } => {
            return Err(WeightContextError::UnsupportedNormalization.into());
        }
    };
    Ok(raw.affine(scale, offset)?)
}

fn apply_priced_work(
    mut interval: WeightQ32Interval,
    context: &ResolvedWeightUtilityContext,
    row: &WeightOwnerCostObservation,
    axis: &StableId,
    direction: AxisDirection,
) -> Result<WeightQ32Interval, WeightNduError> {
    for price in context
        .record
        .pricing
        .as_ref()
        .ok_or(WeightContextError::Incomplete)?
        .iter()
        .filter(|price| price.owner_id == row.scope.owner_id && &price.utility_axis == axis)
    {
        let observation = row
            .priced_work
            .iter()
            .find(|value| value.accounting_id == price.accounting_id)
            .ok_or(WeightContextError::Incomplete)?;
        let quantity = observation.quantity.directed_q32()?;
        let lower = quantity
            .affine(price.price_per_unit.lower(), FixedQ32::ZERO)?
            .lower();
        let upper = quantity
            .affine(price.price_per_unit.upper(), FixedQ32::ZERO)?
            .upper();
        let mut charge = WeightQ32Interval::new(lower, upper)?;
        if let WeightCostBasis::OneTimeAmortized { comparisons } = price.basis {
            charge = charge.divide_positive_integer(comparisons)?;
        }
        let normalized = normalize(
            charge,
            context,
            WeightAxisClass::Utility,
            axis,
            &row.scope.owner_id,
            NormalizationPart::Cost,
        )?;
        interval = match direction {
            AxisDirection::Maximize => interval.checked_sub(normalized)?,
            AxisDirection::Minimize => interval.checked_add(normalized)?,
        };
    }
    Ok(interval)
}

#[cfg(test)]
#[path = "planner_weight_tests.rs"]
mod tests;
