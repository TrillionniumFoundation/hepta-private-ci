//! Typed scientific measurement and registered utility mapping.
//! A byte digest binds a declared unit definition; only the host-owned source
//! authenticates that definition and the semantic-profile-to-unit mapping.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub const MAX_WEIGHT_MEASURE_BYTES: usize = 2048;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightMetricKind {
    GrossPolicyValueDelta,
    EpisodeSuccessProbabilityDelta,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightEvaluatedLaw {
    RawNativeBranchWeights,
    RowNormalizedStoredLaw,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightMeasureAggregation {
    UniformCohortRootMean { world_count: u16 },
    AllDecisionStates { state_count: u32 },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightNormalizationOrder {
    AggregateThenNormalize,
    NormalizeEachRootThenAggregate,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightQualityCostPlacement {
    AfterQualityNormalization,
    BeforeQualityNormalization,
}

/// The evidence owner and registered utility owner must independently provide
/// the same complete mapping. Similar names, nonzero hashes, or positive deltas
/// alone never authorize conversion into a utility axis.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightMeasureBinding {
    pub semantic_profile: Digest32,
    pub metric: WeightMetricKind,
    pub law: WeightEvaluatedLaw,
    pub aggregation: WeightMeasureAggregation,
    pub normalization_order: WeightNormalizationOrder,
    pub cost_placement: WeightQualityCostPlacement,
    pub source_unit: StableId,
    pub source_unit_definition: Digest32,
    pub quality_axis: StableId,
    pub normalized_unit: StableId,
    pub axis_registry_digest: Digest32,
    pub normalization_manifest_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightMeasureError {
    InvalidEncoding,
    InvalidBinding,
    LimitExceeded,
}

impl fmt::Display for WeightMeasureError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for WeightMeasureError {}

pub fn encode_weight_measure(value: &WeightMeasureBinding) -> Result<Vec<u8>, WeightMeasureError> {
    if [
        value.semantic_profile,
        value.source_unit_definition,
        value.axis_registry_digest,
        value.normalization_manifest_digest,
    ]
    .iter()
    .copied()
    .any(Digest32::is_zero)
    {
        return Err(WeightMeasureError::InvalidBinding);
    }
    let mut bytes = b"HWPSME02".to_vec();
    bytes.extend_from_slice(value.semantic_profile.as_array());
    bytes.push(match value.metric {
        WeightMetricKind::GrossPolicyValueDelta => 0,
        WeightMetricKind::EpisodeSuccessProbabilityDelta => 1,
    });
    bytes.push(match value.law {
        WeightEvaluatedLaw::RawNativeBranchWeights => 0,
        WeightEvaluatedLaw::RowNormalizedStoredLaw => 1,
    });
    match value.aggregation {
        WeightMeasureAggregation::UniformCohortRootMean { world_count } => {
            if world_count == 0 || world_count > 128 {
                return Err(WeightMeasureError::InvalidBinding);
            }
            bytes.push(0);
            bytes.extend_from_slice(&u32::from(world_count).to_be_bytes());
        }
        WeightMeasureAggregation::AllDecisionStates { state_count } => {
            if state_count == 0 || state_count > 100_000 {
                return Err(WeightMeasureError::InvalidBinding);
            }
            bytes.push(1);
            bytes.extend_from_slice(&state_count.to_be_bytes());
        }
    }
    bytes.push(match value.normalization_order {
        WeightNormalizationOrder::AggregateThenNormalize => 0,
        WeightNormalizationOrder::NormalizeEachRootThenAggregate => 1,
    });
    bytes.push(match value.cost_placement {
        WeightQualityCostPlacement::AfterQualityNormalization => 0,
        WeightQualityCostPlacement::BeforeQualityNormalization => 1,
    });
    for id in [
        &value.source_unit,
        &value.quality_axis,
        &value.normalized_unit,
    ] {
        if id.as_str().len() > 256 {
            return Err(WeightMeasureError::LimitExceeded);
        }
        bytes.extend_from_slice(&(id.as_str().len() as u16).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    for digest in [
        value.source_unit_definition,
        value.axis_registry_digest,
        value.normalization_manifest_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    if bytes.len() > MAX_WEIGHT_MEASURE_BYTES {
        return Err(WeightMeasureError::LimitExceeded);
    }
    Ok(bytes)
}

pub fn decode_weight_measure(bytes: &[u8]) -> Result<WeightMeasureBinding, WeightMeasureError> {
    if bytes.len() > MAX_WEIGHT_MEASURE_BYTES {
        return Err(WeightMeasureError::LimitExceeded);
    }
    let mut reader = Reader { bytes, offset: 0 };
    if reader.take::<8>()? != *b"HWPSME02" {
        return Err(WeightMeasureError::InvalidEncoding);
    }
    let semantic_profile = Digest32::from_array(reader.take()?);
    let metric = match reader.take::<1>()?[0] {
        0 => WeightMetricKind::GrossPolicyValueDelta,
        1 => WeightMetricKind::EpisodeSuccessProbabilityDelta,
        _ => return Err(WeightMeasureError::InvalidEncoding),
    };
    let law = match reader.take::<1>()?[0] {
        0 => WeightEvaluatedLaw::RawNativeBranchWeights,
        1 => WeightEvaluatedLaw::RowNormalizedStoredLaw,
        _ => return Err(WeightMeasureError::InvalidEncoding),
    };
    let aggregation_tag = reader.take::<1>()?[0];
    let count = u32::from_be_bytes(reader.take()?);
    let aggregation = match aggregation_tag {
        0 => WeightMeasureAggregation::UniformCohortRootMean {
            world_count: u16::try_from(count).map_err(|_| WeightMeasureError::InvalidBinding)?,
        },
        1 => WeightMeasureAggregation::AllDecisionStates { state_count: count },
        _ => return Err(WeightMeasureError::InvalidEncoding),
    };
    let normalization_order = match reader.take::<1>()?[0] {
        0 => WeightNormalizationOrder::AggregateThenNormalize,
        1 => WeightNormalizationOrder::NormalizeEachRootThenAggregate,
        _ => return Err(WeightMeasureError::InvalidEncoding),
    };
    let cost_placement = match reader.take::<1>()?[0] {
        0 => WeightQualityCostPlacement::AfterQualityNormalization,
        1 => WeightQualityCostPlacement::BeforeQualityNormalization,
        _ => return Err(WeightMeasureError::InvalidEncoding),
    };
    let value = WeightMeasureBinding {
        semantic_profile,
        metric,
        law,
        aggregation,
        normalization_order,
        cost_placement,
        source_unit: reader.id()?,
        quality_axis: reader.id()?,
        normalized_unit: reader.id()?,
        source_unit_definition: Digest32::from_array(reader.take()?),
        axis_registry_digest: Digest32::from_array(reader.take()?),
        normalization_manifest_digest: Digest32::from_array(reader.take()?),
    };
    if reader.offset != bytes.len() || encode_weight_measure(&value)? != bytes {
        return Err(WeightMeasureError::InvalidEncoding);
    }
    Ok(value)
}

struct Reader<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl Reader<'_> {
    fn slice(&mut self, count: usize) -> Result<&[u8], WeightMeasureError> {
        let end = self
            .offset
            .checked_add(count)
            .ok_or(WeightMeasureError::InvalidEncoding)?;
        let result = self
            .bytes
            .get(self.offset..end)
            .ok_or(WeightMeasureError::InvalidEncoding)?;
        self.offset = end;
        Ok(result)
    }
    fn take<const N: usize>(&mut self) -> Result<[u8; N], WeightMeasureError> {
        self.slice(N)?
            .try_into()
            .map_err(|_| WeightMeasureError::InvalidEncoding)
    }
    fn id(&mut self) -> Result<StableId, WeightMeasureError> {
        let count = usize::from(u16::from_be_bytes(self.take()?));
        if count == 0 || count > 256 {
            return Err(WeightMeasureError::LimitExceeded);
        }
        let value = std::str::from_utf8(self.slice(count)?)
            .map_err(|_| WeightMeasureError::InvalidEncoding)?;
        StableId::new(value).map_err(|_| WeightMeasureError::InvalidEncoding)
    }
}
