//! Registered utility contents resolved through a host-local capability.
//! This module does not invent a deployment profile, normalize an unknown delta,
//! or grant effect authority.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_ndu::AggregationOperator;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::NduPlanningInputV1;
use crate::canonical_ndu_planning_policy_digest;
use crate::wsp_evidence::WeightObservationScope;
use crate::wsp_measure::WeightMeasureAggregation;
use crate::wsp_measure::WeightMeasureBinding;
use crate::wsp_measure::WeightMetricKind;
use crate::wsp_measure::WeightNormalizationOrder;
use crate::wsp_measure::WeightQualityCostPlacement;
use crate::wsp_measure::encode_weight_measure;
use crate::wsp_pricing::WeightPriceRegistration;
use crate::wsp_pricing::pricing_bytes;

pub const MAX_WEIGHT_AXES: usize = 32;
pub const MAX_WEIGHT_OWNERS: usize = 8;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum WeightAxisClass {
    Utility,
    Risk,
    Resource,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightAxisRegistration {
    pub class: WeightAxisClass,
    pub axis: StableId,
    pub source_unit: StableId,
    pub normalized_unit: StableId,
    pub offset_owner: StableId,
    pub direction: Option<AxisDirection>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightNormalization {
    /// Normalize the absolute aggregated quality, then apply a monotone clip.
    /// Work prices are separate terms after this quality normalization.
    ClippedAffineAbsolute {
        scale: FixedQ32,
        offset: FixedQ32,
        lower: FixedQ32,
        upper: FixedQ32,
    },
    AffineAbsolute {
        scale: FixedQ32,
        offset: FixedQ32,
    },
    /// The registered comparison objective is affine in a matched difference.
    /// The proof binds common baseline/offset cancellation and admissible range.
    AffineRelative {
        scale: FixedQ32,
        cancellation_proof: Digest32,
    },
    /// Explicitly represent unsupported registered semantics; never linearize.
    Unsupported {
        rule_digest: Digest32,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightNormalizationRecord {
    pub class: WeightAxisClass,
    pub axis: StableId,
    pub source_unit: StableId,
    pub normalized_unit: StableId,
    pub rule: WeightNormalization,
}

#[derive(Clone, Debug)]
pub struct WeightUtilityContextRecord {
    pub scope: WeightObservationScope,
    pub profile: UtilityProfile,
    pub policy: EvaluationPolicyV1,
    pub scalarization: Option<ScalarizationProfile>,
    pub axis_registry: Vec<WeightAxisRegistration>,
    pub normalizations: Vec<WeightNormalizationRecord>,
    pub pricing: Option<Vec<WeightPriceRegistration>>,
    pub quality_measure: WeightMeasureBinding,
    pub quality_owner: StableId,
    pub quality_axis: StableId,
    pub candidate_id: StableId,
}

/// Implemented only by the selected host's registered utility owner. Returned
/// contents are authenticated observations, not caller-provided profile JSON.
pub trait WeightUtilityContextSource {
    fn read_registered_context(&self) -> Result<WeightUtilityContextRecord, WeightContextError>;
}

#[derive(Clone, Debug)]
pub struct ResolvedWeightUtilityContext {
    pub(crate) record: WeightUtilityContextRecord,
    pub(crate) policy_digest: Digest32,
    pub(crate) contents_digest: Digest32,
}

impl ResolvedWeightUtilityContext {
    pub fn policy_digest(&self) -> Digest32 {
        self.policy_digest
    }
    pub fn contents_digest(&self) -> Digest32 {
        self.contents_digest
    }
    pub fn profile(&self) -> &UtilityProfile {
        &self.record.profile
    }
    pub fn candidate_id(&self) -> &StableId {
        &self.record.candidate_id
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightContextError {
    SourceUnavailable,
    LimitExceeded,
    Incomplete,
    ContentDigestMismatch,
    UnsupportedNormalization,
    UnsupportedAggregation,
    InvalidScope,
    Expired,
    InvalidNduProfile,
    MeasurementBindingMismatch,
    UnsupportedMeasurement,
}

impl fmt::Display for WeightContextError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for WeightContextError {}

/// Canonical full registry content, including units and direction. These bytes
/// are the profile's registry object, not a claim that a nonzero hash resolves.
pub fn weight_axis_registry_digest(
    records: &[WeightAxisRegistration],
) -> Result<Digest32, WeightContextError> {
    if records.len() > MAX_WEIGHT_AXES * 3 {
        return Err(WeightContextError::LimitExceeded);
    }
    let mut bytes = b"hepta.weight.axis-registry.v1\0".to_vec();
    let mut previous = None;
    for record in records {
        ordered(&mut previous, record.class, &record.axis)?;
        bytes.push(class_tag(record.class));
        text(&mut bytes, record.axis.as_str());
        text(&mut bytes, record.source_unit.as_str());
        text(&mut bytes, record.normalized_unit.as_str());
        text(&mut bytes, record.offset_owner.as_str());
        bytes.push(match record.direction {
            None => 0,
            Some(AxisDirection::Maximize) => 1,
            Some(AxisDirection::Minimize) => 2,
        });
    }
    Ok(Digest32::of_bytes(&bytes))
}

pub fn weight_normalization_digest(
    records: &[WeightNormalizationRecord],
    pricing: Option<&[WeightPriceRegistration]>,
) -> Result<Digest32, WeightContextError> {
    if records.len() > MAX_WEIGHT_AXES * 3 {
        return Err(WeightContextError::LimitExceeded);
    }
    let mut bytes = b"hepta.weight.normalization.v1\0".to_vec();
    bytes.extend_from_slice(&pricing_bytes(pricing)?);
    let mut previous = None;
    for record in records {
        ordered(&mut previous, record.class, &record.axis)?;
        bytes.push(class_tag(record.class));
        text(&mut bytes, record.axis.as_str());
        text(&mut bytes, record.source_unit.as_str());
        text(&mut bytes, record.normalized_unit.as_str());
        match &record.rule {
            WeightNormalization::ClippedAffineAbsolute {
                scale,
                offset,
                lower,
                upper,
            } => {
                bytes.push(3);
                for word in [scale, offset, lower, upper] {
                    bytes.extend_from_slice(&word.raw().to_be_bytes());
                }
            }
            WeightNormalization::AffineAbsolute { scale, offset } => {
                bytes.push(0);
                bytes.extend_from_slice(&scale.raw().to_be_bytes());
                bytes.extend_from_slice(&offset.raw().to_be_bytes());
            }
            WeightNormalization::AffineRelative {
                scale,
                cancellation_proof,
            } => {
                bytes.push(1);
                bytes.extend_from_slice(&scale.raw().to_be_bytes());
                bytes.extend_from_slice(cancellation_proof.as_array());
            }
            WeightNormalization::Unsupported { rule_digest } => {
                bytes.push(2);
                bytes.extend_from_slice(rule_digest.as_array());
            }
        }
    }
    Ok(Digest32::of_bytes(&bytes))
}

pub fn resolve_weight_utility_context(
    source: &dyn WeightUtilityContextSource,
    expected_scope: &WeightObservationScope,
    expected_policy_digest: Digest32,
    now_micros: u64,
) -> Result<ResolvedWeightUtilityContext, WeightContextError> {
    let record = source.read_registered_context()?;
    validate_scope(&record.scope, expected_scope, now_micros)?;
    let profile = &record.profile;
    if profile.dimensions.is_empty()
        || profile.dimensions.len() > MAX_WEIGHT_AXES
        || profile.risk_ceilings.len() > MAX_WEIGHT_AXES
        || profile.resource_ceilings.len() > MAX_WEIGHT_AXES
        || profile.required_organs.organ_ids.is_empty()
        || profile.required_organs.organ_ids.len() > MAX_WEIGHT_OWNERS
        || record.candidate_id.as_str() == "abstain"
        || !profile
            .required_organs
            .organ_ids
            .contains(&record.quality_owner)
        || !profile
            .dimensions
            .iter()
            .any(|(axis, _)| axis == &record.quality_axis)
    {
        return Err(WeightContextError::Incomplete);
    }
    let registry_digest = weight_axis_registry_digest(&record.axis_registry)?;
    let normalization_digest =
        weight_normalization_digest(&record.normalizations, record.pricing.as_deref())?;
    if registry_digest != profile.axis_registry_digest
        || normalization_digest != profile.normalization_manifest_digest
    {
        return Err(WeightContextError::ContentDigestMismatch);
    }
    let measure = &record.quality_measure;
    let measure_bytes = encode_weight_measure(measure)
        .map_err(|_| WeightContextError::MeasurementBindingMismatch)?;
    if measure.metric != WeightMetricKind::GrossPolicyValueDelta
        || !matches!(
            measure.aggregation,
            WeightMeasureAggregation::UniformCohortRootMean { .. }
        )
        || measure.normalization_order != WeightNormalizationOrder::AggregateThenNormalize
        || measure.cost_placement != WeightQualityCostPlacement::AfterQualityNormalization
    {
        return Err(WeightContextError::UnsupportedMeasurement);
    }
    let quality_registration = record
        .axis_registry
        .iter()
        .find(|axis| axis.class == WeightAxisClass::Utility && axis.axis == record.quality_axis)
        .ok_or(WeightContextError::Incomplete)?;
    if measure.quality_axis != record.quality_axis
        || measure.source_unit != quality_registration.source_unit
        || measure.normalized_unit != quality_registration.normalized_unit
        || measure.axis_registry_digest != registry_digest
        || measure.normalization_manifest_digest != normalization_digest
    {
        return Err(WeightContextError::MeasurementBindingMismatch);
    }
    let mut expected = BTreeSet::new();
    for (axis, direction) in &profile.dimensions {
        expected.insert((WeightAxisClass::Utility, axis.clone()));
        check_registration(&record, WeightAxisClass::Utility, axis, Some(*direction))?;
    }
    for (class, limits) in [
        (WeightAxisClass::Risk, &profile.risk_ceilings),
        (WeightAxisClass::Resource, &profile.resource_ceilings),
    ] {
        for limit in limits {
            expected.insert((class, limit.axis.clone()));
            check_registration(&record, class, &limit.axis, /*direction*/ None)?;
        }
    }
    if record.axis_registry.len() != expected.len() || record.normalizations.len() != expected.len()
    {
        return Err(WeightContextError::Incomplete);
    }
    if let Some(prices) = &record.pricing {
        for price in prices {
            let normalization = record
                .normalizations
                .iter()
                .find(|row| row.class == WeightAxisClass::Utility && row.axis == price.utility_axis)
                .ok_or(WeightContextError::Incomplete)?;
            if !profile.required_organs.organ_ids.contains(&price.owner_id)
                || normalization.source_unit != price.utility_source_unit
            {
                return Err(WeightContextError::Incomplete);
            }
        }
    }
    // Sum is the initial proved cross-owner interval composition. Other
    // evaluator policies remain available elsewhere but are not approximated.
    for rules in [
        &record.policy.utility_rules,
        &record.policy.risk_rules,
        &record.policy.resource_rules,
        &record.policy.uncertainty_rules,
    ] {
        if rules
            .iter()
            .any(|rule| rule.operator != AggregationOperator::Sum)
        {
            return Err(WeightContextError::UnsupportedAggregation);
        }
    }
    let input = NduPlanningInputV1 {
        profile: record.profile.clone(),
        policy: record.policy.clone(),
        scalarization: record.scalarization.clone(),
        contributions: codex_hepta_ndu::ContributionSet {
            objective_digest: record.scope.objective_digest,
            generation: record.scope.generation,
            contributions: vec![],
        },
    };
    let policy_digest = canonical_ndu_planning_policy_digest(&input)
        .map_err(|_| WeightContextError::InvalidNduProfile)?;
    if expected_policy_digest.is_zero() || expected_policy_digest != policy_digest {
        return Err(WeightContextError::ContentDigestMismatch);
    }
    let contents_digest = Digest32::of_parts(&[
        b"hepta.weight.resolved-context.v2\0",
        &measure_bytes,
        registry_digest.as_array(),
        normalization_digest.as_array(),
        policy_digest.as_array(),
        record.scope.source_frontier_digest.as_array(),
        record.quality_owner.as_str().as_bytes(),
        &[0],
        record.quality_axis.as_str().as_bytes(),
        &[0],
        record.candidate_id.as_str().as_bytes(),
    ]);
    Ok(ResolvedWeightUtilityContext {
        record,
        policy_digest,
        contents_digest,
    })
}

fn check_registration(
    record: &WeightUtilityContextRecord,
    class: WeightAxisClass,
    axis: &StableId,
    direction: Option<AxisDirection>,
) -> Result<(), WeightContextError> {
    let registry = record
        .axis_registry
        .iter()
        .find(|row| row.class == class && &row.axis == axis)
        .ok_or(WeightContextError::Incomplete)?;
    let normalization = record
        .normalizations
        .iter()
        .find(|row| row.class == class && &row.axis == axis)
        .ok_or(WeightContextError::Incomplete)?;
    if !record
        .profile
        .required_organs
        .organ_ids
        .contains(&registry.offset_owner)
        || (axis == &record.quality_axis
            && class == WeightAxisClass::Utility
            && registry.offset_owner != record.quality_owner)
        || registry.direction != direction
        || registry.source_unit != normalization.source_unit
        || registry.normalized_unit != normalization.normalized_unit
    {
        return Err(WeightContextError::Incomplete);
    }
    match &normalization.rule {
        WeightNormalization::ClippedAffineAbsolute {
            scale,
            lower,
            upper,
            ..
        } => {
            if class != WeightAxisClass::Utility
                || axis != &record.quality_axis
                || scale.raw() < 0
                || lower > upper
            {
                return Err(WeightContextError::UnsupportedNormalization);
            }
        }
        WeightNormalization::AffineAbsolute { scale, offset } => {
            if scale.raw() < 0
                || (class != WeightAxisClass::Utility && (scale.raw() == 0 || offset.raw() != 0))
            {
                return Err(WeightContextError::UnsupportedNormalization);
            }
        }
        WeightNormalization::AffineRelative { .. } => {
            // V2 evidence carries a delta, not a registered absolute quality.
            // This adapter now requires both absolute bands even for affine rules.
            return Err(WeightContextError::UnsupportedNormalization);
        }
        WeightNormalization::Unsupported { .. } => {
            return Err(WeightContextError::UnsupportedNormalization);
        }
    }
    Ok(())
}

pub(crate) fn validate_scope(
    scope: &WeightObservationScope,
    expected: &WeightObservationScope,
    now: u64,
) -> Result<(), WeightContextError> {
    if scope != expected
        || scope.objective_digest.is_zero()
        || scope.source_frontier_digest.is_zero()
        || scope.observed_at_micros > now
        || scope.observed_at_micros >= scope.expires_at_micros
    {
        return Err(WeightContextError::InvalidScope);
    }
    if now >= scope.expires_at_micros {
        return Err(WeightContextError::Expired);
    }
    Ok(())
}

pub(crate) fn class_tag(class: WeightAxisClass) -> u8 {
    match class {
        WeightAxisClass::Utility => 0,
        WeightAxisClass::Risk => 1,
        WeightAxisClass::Resource => 2,
    }
}

pub(crate) fn text(bytes: &mut Vec<u8>, value: &str) {
    bytes.extend_from_slice(&(value.len() as u32).to_be_bytes());
    bytes.extend_from_slice(value.as_bytes());
}

fn ordered(
    previous: &mut Option<(WeightAxisClass, StableId)>,
    class: WeightAxisClass,
    axis: &StableId,
) -> Result<(), WeightContextError> {
    let key = (class, axis.clone());
    if previous.as_ref().is_some_and(|old| old >= &key) {
        return Err(WeightContextError::Incomplete);
    }
    *previous = Some(key);
    Ok(())
}
