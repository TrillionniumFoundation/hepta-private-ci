//! Separate observed physical work and registered utility pricing.
//! A declared zero edit scalar never constructs a calibrated cost observation.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::wsp_context::MAX_WEIGHT_AXES;
use crate::wsp_context::MAX_WEIGHT_OWNERS;
use crate::wsp_context::ResolvedWeightUtilityContext;
use crate::wsp_context::WeightAxisClass;
use crate::wsp_context::WeightContextError;
use crate::wsp_context::text;
use crate::wsp_context::validate_scope;
use crate::wsp_evidence::VerifiedWspEvidence;
use crate::wsp_evidence::WeightObservationScope;
use crate::wsp_fixed::WeightF64Interval;
use crate::wsp_fixed::WeightQ32Interval;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightCostBasis {
    Inference,
    Dispatch,
    OneTimeAmortized { comparisons: u32 },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightPriceAuthority {
    DeclaredScenario { declaration_digest: Digest32 },
    CalibratedInterval { calibration_digest: Digest32 },
    ProvenZeroRegisteredPricing { registration_digest: Digest32 },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightPriceRegistration {
    pub accounting_id: StableId,
    pub owner_id: StableId,
    pub utility_axis: StableId,
    pub physical_unit: StableId,
    pub utility_source_unit: StableId,
    pub price_per_unit: WeightQ32Interval,
    pub basis: WeightCostBasis,
    pub authority: WeightPriceAuthority,
}

#[derive(Clone, Debug, PartialEq)]
pub struct WeightAxisObservation {
    pub axis: StableId,
    pub source_unit: StableId,
    pub value: WeightF64Interval,
}

#[derive(Clone, Debug, PartialEq)]
pub struct WeightPhysicalCostObservation {
    pub accounting_id: StableId,
    pub physical_unit: StableId,
    pub quantity: WeightF64Interval,
    pub support_digest: Digest32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct WeightOwnerCostObservation {
    pub scope: WeightObservationScope,
    pub candidate_id: StableId,
    /// Additive observed raw utility components. The semantic owner's quality
    /// axis is absent here and is supplied exclusively by VerifiedWspEvidence.
    pub utility: Vec<WeightAxisObservation>,
    /// Absolute resource/risk components, including explicit observed baseline
    /// quantities. Relative utility does not authorize zeroing resources.
    pub risk: Vec<WeightAxisObservation>,
    pub resource: Vec<WeightAxisObservation>,
    pub priced_work: Vec<WeightPhysicalCostObservation>,
    pub support_digest: Digest32,
}

/// Host-local capability that reads already authenticated owner observations.
/// It cannot be implemented by deserializing caller supplied assertions.
pub trait WeightCostObservationSource {
    fn read_cost_observations(&self)
    -> Result<Vec<WeightOwnerCostObservation>, WeightContextError>;
}

#[derive(Clone, Debug)]
pub struct VerifiedWeightCostObservations {
    pub(crate) rows: Vec<WeightOwnerCostObservation>,
    pub(crate) context_digest: Digest32,
    pub(crate) evidence_digest: Digest32,
    pub(crate) digest: Digest32,
    pub(crate) conditional: bool,
}

impl VerifiedWeightCostObservations {
    pub fn observation_digest(&self) -> Digest32 {
        self.digest
    }
    pub fn declared_scenario(&self) -> bool {
        self.conditional
    }
}

pub fn weight_accounting_id_digest(id: &StableId) -> Digest32 {
    Digest32::of_parts(&[b"hepta.weight.accounting.v1\0", id.as_str().as_bytes()])
}

pub(crate) fn pricing_bytes(
    pricing: Option<&[WeightPriceRegistration]>,
) -> Result<Vec<u8>, WeightContextError> {
    let Some(prices) = pricing else {
        return Ok(vec![0]);
    };
    if prices.is_empty() || prices.len() > 32 {
        return Err(WeightContextError::Incomplete);
    }
    let mut bytes = vec![1];
    bytes.extend_from_slice(&(prices.len() as u32).to_be_bytes());
    let mut previous: Option<&StableId> = None;
    let mut categories = [false; 3];
    for price in prices {
        if previous.is_some_and(|id| id >= &price.accounting_id)
            || price.price_per_unit.lower().raw() < 0
        {
            return Err(WeightContextError::Incomplete);
        }
        previous = Some(&price.accounting_id);
        for id in [
            &price.accounting_id,
            &price.owner_id,
            &price.utility_axis,
            &price.physical_unit,
            &price.utility_source_unit,
        ] {
            text(&mut bytes, id.as_str());
        }
        bytes.extend_from_slice(&price.price_per_unit.lower().raw().to_be_bytes());
        bytes.extend_from_slice(&price.price_per_unit.upper().raw().to_be_bytes());
        match price.basis {
            WeightCostBasis::Inference => {
                categories[0] = true;
                bytes.push(0);
            }
            WeightCostBasis::Dispatch => {
                categories[1] = true;
                bytes.push(1);
            }
            WeightCostBasis::OneTimeAmortized { comparisons } => {
                if comparisons == 0 {
                    return Err(WeightContextError::Incomplete);
                }
                categories[2] = true;
                bytes.push(2);
                bytes.extend_from_slice(&comparisons.to_be_bytes());
            }
        }
        let (tag, digest) = match &price.authority {
            WeightPriceAuthority::DeclaredScenario { declaration_digest } => {
                (0, declaration_digest)
            }
            WeightPriceAuthority::CalibratedInterval { calibration_digest } => {
                (1, calibration_digest)
            }
            WeightPriceAuthority::ProvenZeroRegisteredPricing {
                registration_digest,
            } => {
                if price.price_per_unit.lower() != FixedQ32::ZERO
                    || price.price_per_unit.upper() != FixedQ32::ZERO
                {
                    return Err(WeightContextError::Incomplete);
                }
                (2, registration_digest)
            }
        };
        if digest.is_zero() {
            return Err(WeightContextError::Incomplete);
        }
        bytes.push(tag);
        bytes.extend_from_slice(digest.as_array());
    }
    // The initial comparison requires an explicit accounting position for all
    // three cost classes, including registered zero coefficients when valid.
    if categories != [true; 3] {
        return Err(WeightContextError::Incomplete);
    }
    Ok(bytes)
}

pub fn verify_weight_cost_observations(
    source: &dyn WeightCostObservationSource,
    evidence: &VerifiedWspEvidence,
    context: &ResolvedWeightUtilityContext,
    now_micros: u64,
) -> Result<VerifiedWeightCostObservations, WeightContextError> {
    let prices = context
        .record
        .pricing
        .as_ref()
        .ok_or(WeightContextError::Incomplete)?;
    let rows = source.read_cost_observations()?;
    let owners = &context.record.profile.required_organs.organ_ids;
    if rows.len() != owners.len() * 2 || rows.len() > MAX_WEIGHT_OWNERS * 2 {
        return Err(WeightContextError::Incomplete);
    }
    let mut seen = BTreeSet::new();
    let mut bytes = b"hepta.weight.verified-cost-observations.v1\0".to_vec();
    bytes.extend_from_slice(context.contents_digest.as_array());
    bytes.extend_from_slice(evidence.record_digest().as_array());
    bytes.extend_from_slice(&(rows.len() as u32).to_be_bytes());
    for row in &rows {
        if !owners.contains(&row.scope.owner_id)
            || !(row.candidate_id.as_str() == "abstain"
                || &row.candidate_id == context.candidate_id())
            || !seen.insert((row.scope.owner_id.clone(), row.candidate_id.clone()))
            || row.scope.objective_digest != evidence.scope().objective_digest
            || row.scope.generation != evidence.scope().generation
            || row.support_digest.is_zero()
        {
            return Err(WeightContextError::InvalidScope);
        }
        validate_scope(&row.scope, &row.scope, now_micros)?;
        if row.scope.owner_id == context.record.quality_owner && &row.scope != evidence.scope() {
            return Err(WeightContextError::InvalidScope);
        }
        text(&mut bytes, row.scope.owner_id.as_str());
        text(&mut bytes, row.candidate_id.as_str());
        bytes.extend_from_slice(row.scope.objective_digest.as_array());
        bytes.extend_from_slice(&row.scope.generation.get().to_be_bytes());
        bytes.extend_from_slice(&row.scope.observed_at_micros.to_be_bytes());
        bytes.extend_from_slice(&row.scope.expires_at_micros.to_be_bytes());
        bytes.extend_from_slice(row.scope.source_frontier_digest.as_array());
        bytes.extend_from_slice(row.support_digest.as_array());
        for (class, observations) in [
            (WeightAxisClass::Utility, &row.utility),
            (WeightAxisClass::Risk, &row.risk),
            (WeightAxisClass::Resource, &row.resource),
        ] {
            if observations.len() > MAX_WEIGHT_AXES {
                return Err(WeightContextError::LimitExceeded);
            }
            let expected: BTreeSet<_> = context
                .record
                .axis_registry
                .iter()
                .filter(|axis| axis.class == class)
                .filter(|axis| {
                    !(class == WeightAxisClass::Utility
                        && row.scope.owner_id == context.record.quality_owner
                        && axis.axis == context.record.quality_axis)
                })
                .map(|axis| axis.axis.clone())
                .collect();
            let mut actual = BTreeSet::new();
            bytes.push(crate::wsp_context::class_tag(class));
            bytes.extend_from_slice(&(observations.len() as u32).to_be_bytes());
            for observed in observations {
                if !actual.insert(observed.axis.clone()) {
                    return Err(WeightContextError::Incomplete);
                }
                let registered = context
                    .record
                    .axis_registry
                    .iter()
                    .find(|axis| axis.class == class && axis.axis == observed.axis)
                    .ok_or(WeightContextError::Incomplete)?;
                if registered.source_unit != observed.source_unit
                    || (class != WeightAxisClass::Utility && observed.value.lower() < 0.0)
                {
                    return Err(WeightContextError::Incomplete);
                }
                text(&mut bytes, observed.axis.as_str());
                text(&mut bytes, observed.source_unit.as_str());
                for word in observed.value.words() {
                    bytes.extend_from_slice(&word.to_be_bytes());
                }
            }
            if actual != expected {
                return Err(WeightContextError::Incomplete);
            }
        }
        if row.priced_work.len() > 32 {
            return Err(WeightContextError::LimitExceeded);
        }
        let expected: BTreeSet<_> = prices
            .iter()
            .filter(|price| price.owner_id == row.scope.owner_id)
            .map(|price| price.accounting_id.clone())
            .collect();
        let mut actual = BTreeSet::new();
        bytes.extend_from_slice(&(row.priced_work.len() as u32).to_be_bytes());
        for observed in &row.priced_work {
            if !actual.insert(observed.accounting_id.clone())
                || observed.quantity.lower() < 0.0
                || observed.support_digest.is_zero()
                || evidence
                    .already_subtracted_accounting_ids()
                    .contains(&weight_accounting_id_digest(&observed.accounting_id))
            {
                return Err(WeightContextError::Incomplete);
            }
            let price = prices
                .iter()
                .find(|price| {
                    price.owner_id == row.scope.owner_id
                        && price.accounting_id == observed.accounting_id
                })
                .ok_or(WeightContextError::Incomplete)?;
            if price.physical_unit != observed.physical_unit {
                return Err(WeightContextError::Incomplete);
            }
            text(&mut bytes, observed.accounting_id.as_str());
            text(&mut bytes, observed.physical_unit.as_str());
            for word in observed.quantity.words() {
                bytes.extend_from_slice(&word.to_be_bytes());
            }
            bytes.extend_from_slice(observed.support_digest.as_array());
        }
        if expected != actual {
            return Err(WeightContextError::Incomplete);
        }
    }
    Ok(VerifiedWeightCostObservations {
        rows,
        context_digest: context.contents_digest,
        evidence_digest: evidence.record_digest(),
        digest: Digest32::of_bytes(&bytes),
        conditional: prices.iter().any(|price| {
            matches!(
                price.authority,
                WeightPriceAuthority::DeclaredScenario { .. }
            )
        }),
    })
}
