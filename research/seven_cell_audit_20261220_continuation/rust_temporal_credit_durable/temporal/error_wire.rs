use codex_hepta_head_candidate_research::HeadAdapterError;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::*;
use serde::Deserialize;
use serde::Serialize;

// The numeric tables are part of scalar-credit completion schema 1.
const CREDIT: [TemporalCreditError; 14] = [
    TemporalCreditError::InvalidContract,
    TemporalCreditError::InvalidAction,
    TemporalCreditError::InvalidFeedback,
    TemporalCreditError::DuplicateAction,
    TemporalCreditError::DuplicateFeedback,
    TemporalCreditError::UnknownAction,
    TemporalCreditError::FutureAction,
    TemporalCreditError::FutureFeedback,
    TemporalCreditError::FeedbackBeforeAction,
    TemporalCreditError::FrozenEvaluationLeak,
    TemporalCreditError::OwnerOrModelDrift,
    TemporalCreditError::SourceOrCheckpointDrift,
    TemporalCreditError::InvalidGroup,
    TemporalCreditError::Arithmetic,
];
const PROJECTION: [PlasticityError; 11] = [
    PlasticityError::HistoryCountOutOfRange,
    PlasticityError::EligibilityDimensionOutOfRange,
    PlasticityError::EligibilityDimensionMismatch,
    PlasticityError::EligibilityNormExceeded,
    PlasticityError::EmptyCheckpointDigest,
    PlasticityError::ModulatorDimensionOutOfRange,
    PlasticityError::InvalidModulator,
    PlasticityError::EmptyObservationReceipt,
    PlasticityError::GroupCountOutOfRange,
    PlasticityError::InvalidTrustRegion,
    PlasticityError::Arithmetic,
];
const ADAPTER: [HeadAdapterError; 10] = [
    HeadAdapterError::PayloadLimit,
    HeadAdapterError::PayloadPin,
    HeadAdapterError::PayloadVersion,
    HeadAdapterError::Truncated,
    HeadAdapterError::TrailingBytes,
    HeadAdapterError::Identity,
    HeadAdapterError::Profile,
    HeadAdapterError::Mask,
    HeadAdapterError::ParameterRange,
    HeadAdapterError::GenerationOverflow,
];
const HEAD: [CellHeadError; 14] = [
    CellHeadError::EmptyDigest("encoder"),
    CellHeadError::EmptyDigest("head"),
    CellHeadError::InvalidInputWidth,
    CellHeadError::InvalidActionWidth,
    CellHeadError::ParameterShapeMismatch,
    CellHeadError::ParameterDigestMismatch,
    CellHeadError::ParameterRangeViolation,
    CellHeadError::ThresholdRangeViolation,
    CellHeadError::EncoderBindingMismatch,
    CellHeadError::GenerationMismatch,
    CellHeadError::CellNotInBatch,
    CellHeadError::FeatureWidthMismatch,
    CellHeadError::ArithmeticOverflow,
    CellHeadError::OutputRangeViolation,
];
fn code<T: PartialEq>(table: &[T], value: &T) -> Result<u8, E> {
    table
        .iter()
        .position(|x| x == value)
        .and_then(|i| u8::try_from(i).ok())
        .ok_or(E::InvalidInput)
}
fn unit<T: Clone>(table: &[T], index: u8) -> Result<T, E> {
    table
        .get(usize::from(index))
        .cloned()
        .ok_or(E::InvalidInput)
}
#[derive(Serialize, Deserialize)]
struct ProjectionWire(u8, Option<String>);
impl ProjectionWire {
    fn from_error(error: &PlasticityError) -> Result<Self, E> {
        let named = match error {
            PlasticityError::DuplicateGroup(name) => Some((11, name)),
            PlasticityError::ProjectionDimensionMismatch(name) => Some((12, name)),
            PlasticityError::ProjectionNormExceeded(name) => Some((13, name)),
            _ => None,
        };
        if let Some((tag, name)) = named {
            if name.is_empty() || name.len() > 128 {
                return Err(E::InvalidInput);
            }
            return Ok(Self(tag, Some(name.clone())));
        }
        Ok(Self(code(&PROJECTION, error)?, None))
    }
    fn into_error(self) -> Result<PlasticityError, E> {
        match self {
            Self(tag, None) => unit(&PROJECTION, tag),
            Self(tag, Some(name)) if !name.is_empty() && name.len() <= 128 => match tag {
                11 => Ok(PlasticityError::DuplicateGroup(name)),
                12 => Ok(PlasticityError::ProjectionDimensionMismatch(name)),
                13 => Ok(PlasticityError::ProjectionNormExceeded(name)),
                _ => Err(E::InvalidInput),
            },
            _ => Err(E::InvalidInput),
        }
    }
}
#[derive(Serialize, Deserialize)]
pub(crate) struct CreditErrorWire(u8, Option<ProjectionWire>);
impl CreditErrorWire {
    pub(crate) fn from_error(error: &TemporalCreditError) -> Result<Self, E> {
        if let TemporalCreditError::Projection(p) = error {
            Ok(Self(14, Some(ProjectionWire::from_error(p)?)))
        } else {
            Ok(Self(code(&CREDIT, error)?, None))
        }
    }
    pub(crate) fn into_error(self) -> Result<TemporalCreditError, E> {
        match self {
            Self(14, Some(p)) => Ok(TemporalCreditError::Projection(p.into_error()?)),
            Self(tag, None) => unit(&CREDIT, tag),
            _ => Err(E::InvalidInput),
        }
    }
}
#[derive(Serialize, Deserialize)]
struct CoreHeadWire(u8, Option<u64>);
impl CoreHeadWire {
    fn from_error(error: &CellHeadError) -> Result<Self, E> {
        if let CellHeadError::ParameterLimitExceeded(n) = error {
            Ok(Self(
                14,
                Some(u64::try_from(*n).map_err(|_| E::InvalidInput)?),
            ))
        } else {
            Ok(Self(code(&HEAD, error)?, None))
        }
    }
    fn into_error(self) -> Result<CellHeadError, E> {
        match self {
            Self(14, Some(n)) => Ok(CellHeadError::ParameterLimitExceeded(
                usize::try_from(n).map_err(|_| E::InvalidInput)?,
            )),
            Self(tag, None) => unit(&HEAD, tag),
            _ => Err(E::InvalidInput),
        }
    }
}
#[derive(Serialize, Deserialize)]
pub(crate) struct HeadErrorWire(u8, Option<CoreHeadWire>);
impl HeadErrorWire {
    pub(crate) fn from_error(error: &HeadAdapterError) -> Result<Self, E> {
        if let HeadAdapterError::Head(h) = error {
            Ok(Self(10, Some(CoreHeadWire::from_error(h)?)))
        } else {
            Ok(Self(code(&ADAPTER, error)?, None))
        }
    }
    pub(crate) fn into_error(self) -> Result<HeadAdapterError, E> {
        match self {
            Self(10, Some(h)) => Ok(HeadAdapterError::Head(h.into_error()?)),
            Self(tag, None) => unit(&ADAPTER, tag),
            _ => Err(E::InvalidInput),
        }
    }
}
