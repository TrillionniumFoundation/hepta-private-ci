//! Immutable joint-model counts to the existing terminal-cost Riccati service.
//! No owner transition, population-law admission, or outcome-as-reward addition.

use std::error::Error;
use std::fmt;
use std::mem::size_of;

use crate::episode_work::EpisodePredictionAccountingV2;
use codex_hepta_bellman_operator::JointSampleSourceV1;
use codex_hepta_bellman_operator::JointTransitionAtomV1;
use codex_hepta_bellman_operator::JointWorldModelPredictionV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::borrow_joint_transition_v2;
use codex_hepta_bellman_operator::joint_transition_pair_count_v2;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::CountedRiccatiAtomV1;
use super::CountedRiccatiContextV1;
use super::CountedRiccatiReceiptV1;
use super::CountedRiccatiServiceV1;
use super::RICCATI_COUNTED_MAX_ATOMS_V1;
use super::RICCATI_COUNTED_MAX_SAMPLES_V1;
use super::RiccatiErrorV1;
use super::RiccatiIntervalV1;
use super::evaluate_counted_riccati_v1;

// StableId's existing constructor admits at most 128 UTF-8 bytes.
const ID_BYTES: u64 = 128;
/// Conservative copied-payload admission before the original predict call.
/// These are charged structural units, not measured CPU instructions or time.
pub const JOINT_COUNTED_PREDICTION_COPY_WORK_V1: u64 = RICCATI_COUNTED_MAX_SAMPLES_V1 as u64
    * (size_of::<JointSampleSourceV1>() as u64 + ID_BYTES)
    + RICCATI_COUNTED_MAX_ATOMS_V1 as u64 * (size_of::<JointTransitionAtomV1>() as u64 + ID_BYTES)
    + size_of::<JointWorldModelPredictionV1>() as u64
    + 2 * size_of::<StableId>() as u64
    + 5 * ID_BYTES;

/// A caller-declared continuation for one exact observed joint atom.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointCountedContinuationV1 {
    pub next_state_id: StableId,
    pub outcome: FixedQ32,
    pub value: RiccatiIntervalV1,
    pub child_clock: u8,
    pub child_accumulated_cost_q32: FixedQ32,
    pub evidence_digest: Digest32,
}

/// Expected model identity and one common-clock conditional evaluation.
/// context.source_counts_digest must be the immutable model's model_digest;
/// context.conditional_law_digest must be its exact state/action estimate_digest.
/// Continuations must be in the model's canonical (next_state, outcome) order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointCountedRequestV1 {
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub state_id: StableId,
    pub action_id: StableId,
    pub context: CountedRiccatiContextV1,
    pub duration: u8,
    pub terminal_fee_q32: FixedQ32,
    pub continuations: Vec<JointCountedContinuationV1>,
}

/// Prediction and service are retained inspection values, not admission tokens.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointCountedReceiptV1 {
    pub prediction: JointWorldModelPredictionV1,
    pub service: CountedRiccatiServiceV1,
    pub numeric: CountedRiccatiReceiptV1,
    pub charged_work_units: u64,
    pub cumulative_work_units: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum JointCountedErrorV1 {
    Work(WorkControlError),
    Episode(crate::episode_work::EpisodeWorkFailureV1),
    Model(WorldModelError),
    ModelBinding,
    ContinuationMapping,
    MissingEvidence,
    Arithmetic,
    Numeric(RiccatiErrorV1),
    NumericPort(crate::RiccatiNumericPortErrorV1),
}

impl fmt::Display for JointCountedErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for JointCountedErrorV1 {}

/// Always predicts from the immutable model; detached predictions are not input.
/// The caller retains one cumulative work counter across related calls. Charges
/// are monotonic, made before the covered work, and never refunded on errors.
/// A deadline/cancellation during an indivisible bounded clone is checked again
/// immediately after it. Values must already include complete terminal fees.
pub fn evaluate_joint_counted_riccati_v1(
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
) -> Result<JointCountedReceiptV1, JointCountedErrorV1> {
    let mut meter = crate::episode_work_meter::LocalWorkMeter::new(control);
    evaluate_joint_counted_riccati_metered_v1(model, request, &mut meter, cumulative_work)
}

pub(crate) fn evaluate_joint_counted_riccati_metered_v1(
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
    meter: &mut dyn crate::episode_work_meter::WorkMeter,
    cumulative_work: &mut u64,
) -> Result<JointCountedReceiptV1, JointCountedErrorV1> {
    let initial_work = *cumulative_work;
    charge(meter, cumulative_work, /*units*/ 1)?;
    if request.continuations.is_empty()
        || request.continuations.len() > RICCATI_COUNTED_MAX_ATOMS_V1
    {
        return Err(JointCountedErrorV1::ContinuationMapping);
    }
    let prediction = match meter.prediction_accounting() {
        EpisodePredictionAccountingV2::MaximumCloneV1 => {
            charge(
                meter,
                cumulative_work,
                JOINT_COUNTED_PREDICTION_COPY_WORK_V1,
            )?;
            let prediction = predict_joint_transition(model, &request.state_id, &request.action_id)
                .map_err(JointCountedErrorV1::Model)?;
            meter.checkpoint(*cumulative_work).map_err(meter_error)?;
            prediction
        }
        EpisodePredictionAccountingV2::TrustedShapeOwnedV2 => {
            predict_trusted_shape_owned_v2(model, request, meter, cumulative_work)?
        }
    };
    if prediction.model_id != request.model_id
        || prediction.dataset_digest != request.dataset_digest
        || prediction.model_digest != request.context.source_counts_digest
        || prediction.estimate_digest != request.context.conditional_law_digest
        || prediction.state_id != request.state_id
        || prediction.action_id != request.action_id
        || !prediction.synthetic
        || prediction.authority != AuthorityPosture::DENY_ALL
    {
        return Err(JointCountedErrorV1::ModelBinding);
    }
    if prediction.sample_count == 0
        || prediction.sample_count > RICCATI_COUNTED_MAX_SAMPLES_V1
        || prediction.atoms.len() != request.continuations.len()
    {
        return Err(JointCountedErrorV1::ContinuationMapping);
    }
    let atom_work =
        u64::try_from(prediction.atoms.len()).map_err(|_| JointCountedErrorV1::Arithmetic)?;
    charge(meter, cumulative_work, 256 * atom_work)?;
    let mut children = Vec::with_capacity(prediction.atoms.len());
    let mut mass = 0_u32;
    for (atom, continuation) in prediction.atoms.iter().zip(&request.continuations) {
        let sources =
            u64::try_from(atom.sources.len()).map_err(|_| JointCountedErrorV1::Arithmetic)?;
        if sources > u64::from(prediction.sample_count) {
            return Err(JointCountedErrorV1::ContinuationMapping);
        }
        charge(meter, cumulative_work, 512 + (ID_BYTES + 36) * sources)?;
        if atom.next_state_id != continuation.next_state_id
            || atom.outcome != continuation.outcome
            || atom.count == 0
            || sources != u64::from(atom.count)
        {
            return Err(JointCountedErrorV1::ContinuationMapping);
        }
        if continuation.evidence_digest.is_zero() {
            return Err(JointCountedErrorV1::MissingEvidence);
        }
        mass = mass
            .checked_add(atom.count)
            .ok_or(JointCountedErrorV1::Arithmetic)?;
        let mut bytes = b"hepta.ndu.joint-counted-atom.v1\0".to_vec();
        bytes.extend_from_slice(prediction.model_digest.as_array());
        bytes.extend_from_slice(prediction.estimate_digest.as_array());
        append_id(&mut bytes, &atom.next_state_id);
        bytes.extend_from_slice(&atom.outcome.raw().to_be_bytes());
        let atom_digest = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(&atom.count.to_be_bytes());
        for source in &atom.sources {
            append_id(&mut bytes, &source.sample_id);
            bytes.extend_from_slice(source.evidence_digest.as_array());
        }
        bytes.extend_from_slice(continuation.evidence_digest.as_array());
        children.push(CountedRiccatiAtomV1 {
            atom_digest,
            evidence_digest: Digest32::of_bytes(&bytes),
            count: atom.count,
            value: continuation.value,
            child_clock: continuation.child_clock,
            child_accumulated_cost_q32: continuation.child_accumulated_cost_q32,
        });
    }
    if mass != prediction.sample_count {
        return Err(JointCountedErrorV1::ContinuationMapping);
    }
    let service = CountedRiccatiServiceV1 {
        duration: request.duration,
        terminal_fee_q32: request.terminal_fee_q32,
        sample_count: prediction.sample_count,
        children,
    };
    // Covers bounded numeric serialization and the existing 40-term kernel.
    // This structural charge is not a hardware instruction or wall-time claim.
    charge(meter, cumulative_work, 4096 + 256 * atom_work)?;
    let numeric = evaluate_counted_riccati_v1(&request.context, &service)
        .map_err(JointCountedErrorV1::Numeric)?;
    meter.checkpoint(*cumulative_work).map_err(meter_error)?;
    Ok(JointCountedReceiptV1 {
        prediction,
        service,
        numeric,
        charged_work_units: *cumulative_work - initial_work,
        cumulative_work_units: *cumulative_work,
    })
}

fn predict_trusted_shape_owned_v2(
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
    meter: &mut dyn crate::episode_work_meter::WorkMeter,
    cumulative_work: &mut u64,
) -> Result<JointWorldModelPredictionV1, JointCountedErrorV1> {
    // Covers fixed-size group/shape metadata reads and bound checks.
    charge(meter, cumulative_work, /*units*/ 1)?;
    let groups = u64::try_from(joint_transition_pair_count_v2(model))
        .map_err(|_| JointCountedErrorV1::Arithmetic)?;
    if groups == 0 || groups > u64::from(RICCATI_COUNTED_MAX_SAMPLES_V1) {
        return Err(JointCountedErrorV1::ModelBinding);
    }
    let id_size =
        u64::try_from(size_of::<StableId>()).map_err(|_| JointCountedErrorV1::Arithmetic)?;
    let source_size = u64::try_from(size_of::<JointSampleSourceV1>())
        .map_err(|_| JointCountedErrorV1::Arithmetic)?;
    let atom_size = u64::try_from(size_of::<JointTransitionAtomV1>())
        .map_err(|_| JointCountedErrorV1::Arithmetic)?;
    let prediction_size = u64::try_from(size_of::<JointWorldModelPredictionV1>())
        .map_err(|_| JointCountedErrorV1::Arithmetic)?;

    // Same one-unit-per-covered-byte convention as the existing copy allowance.
    // This additional lookup allowance is a structural tariff, not CPU timing.
    // Two <=128-byte IDs per possible stored-key comparison; full G is charged
    // even though the ordered-map lookup normally inspects far fewer keys.
    let lookup_comparison = (2 * ID_BYTES)
        .checked_mul(groups)
        .ok_or(JointCountedErrorV1::Arithmetic)?;
    let lookup_copy = id_size
        .checked_add(ID_BYTES)
        .and_then(|v| v.checked_mul(2))
        .ok_or(JointCountedErrorV1::Arithmetic)?;
    let lookup_work = lookup_copy
        .checked_add(lookup_comparison)
        .ok_or(JointCountedErrorV1::Arithmetic)?;
    charge(meter, cumulative_work, lookup_work)?;
    let view = borrow_joint_transition_v2(model, &request.state_id, &request.action_id)
        .map_err(JointCountedErrorV1::Model)?;
    meter.checkpoint(*cumulative_work).map_err(meter_error)?;

    let samples = u64::from(view.sample_count());
    let atoms = u64::try_from(view.atom_count()).map_err(|_| JointCountedErrorV1::Arithmetic)?;
    if samples == 0
        || samples > u64::from(RICCATI_COUNTED_MAX_SAMPLES_V1)
        || atoms == 0
        || atoms > RICCATI_COUNTED_MAX_ATOMS_V1 as u64
    {
        return Err(JointCountedErrorV1::ModelBinding);
    }

    // The lookup already paid 2*(size_of(StableId)+128).
    // Only its remaining exact original per-item copy allowance is paid here.
    let source_work = source_size
        .checked_add(ID_BYTES)
        .and_then(|v| v.checked_mul(samples))
        .ok_or(JointCountedErrorV1::Arithmetic)?;
    let atom_work = atom_size
        .checked_add(ID_BYTES)
        .and_then(|v| v.checked_mul(atoms))
        .ok_or(JointCountedErrorV1::Arithmetic)?;
    let body_work = source_work
        .checked_add(atom_work)
        .and_then(|v| v.checked_add(prediction_size))
        .and_then(|v| v.checked_add(3 * ID_BYTES))
        .ok_or(JointCountedErrorV1::Arithmetic)?;
    charge(meter, cumulative_work, body_work)?;
    let prediction = view.into_owned_prediction();
    meter.checkpoint(*cumulative_work).map_err(meter_error)?;
    Ok(prediction)
}

fn charge(
    meter: &mut dyn crate::episode_work_meter::WorkMeter,
    cumulative_work: &mut u64,
    units: u64,
) -> Result<(), JointCountedErrorV1> {
    meter.charge(cumulative_work, units).map_err(meter_error)
}

fn meter_error(error: crate::episode_work_meter::WorkMeterError) -> JointCountedErrorV1 {
    use crate::episode_work_meter::WorkMeterError;
    match error {
        WorkMeterError::Control(error) => JointCountedErrorV1::Work(error),
        WorkMeterError::Arithmetic => JointCountedErrorV1::Arithmetic,
        WorkMeterError::Episode(error) => JointCountedErrorV1::Episode(error),
    }
}

fn append_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    // StableId's private representation preserves its 128-byte constructor cap.
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "riccati_joint_model_tests.rs"]
mod tests;
