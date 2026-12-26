//! Canonical historical attempted outcome, never a completed authorization.
use super::super::CellHeadTrainingErrorV1 as E;
use super::checks_wire;
use super::types::*;
use crate::CellExecutionError as L;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualNumericalObservationV1;
use crate::CellHeadDualUpdateAttemptReceiptV1;
use crate::CellHeadDualUpdateCandidateV1;
use crate::CellHeadDualUpdateOutcomeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
type Hash = [u8; 32];
type NumericalWire = ([Hash; 2], usize, [u64; 4], [u128; 3], i64);

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct CandidateWire {
    artifact: Hash,
    changed: Vec<u32>,
    steps: u64,
    elapsed_micros: u64,
    payload: u64,
}
#[derive(Serialize, Deserialize)]
enum ResultWire {
    NoUpdate,
    Candidate(CandidateWire),
    InvalidInput,
    DeadlineExceeded,
    CapacityExceeded,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct AttemptWire {
    hashes: [Hash; 3],
    fit_attempted: bool,
    fitter_nanos: u128,
    numerical: Option<NumericalWire>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    program: Option<crate::CellHeadGatedProgramObservationV1>,
    retention: [u32; 2],
    elapsed_nanos: u128,
    result: ResultWire,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct RecordWire {
    profile: String,
    model_entry: checks_wire::CheckedWire,
    before_fit: checks_wire::CurrentWire,
    attempt: Option<AttemptWire>,
    artifact: Option<String>,
    before_record: checks_wire::CurrentWire,
}
fn numerical(value: &CellHeadDualNumericalObservationV1) -> NumericalWire {
    (
        [
            value.training_digest.into_array(),
            value.plan_digest.into_array(),
        ],
        value.training_rows,
        [
            value.solver_payload_bytes_bound,
            value.solver_multiply_adds,
            value.condition_estimate_bits,
            value.maximum_relative_residual_bits,
        ],
        [
            value.fit_elapsed_nanos,
            value.solver_elapsed_nanos,
            value.freeze_elapsed_nanos,
        ],
        value.maximum_parameter_delta_q24,
    )
}
fn decode_numerical(w: NumericalWire) -> CellHeadDualNumericalObservationV1 {
    CellHeadDualNumericalObservationV1 {
        training_digest: Digest32::from_array(w.0[0]),
        plan_digest: Digest32::from_array(w.0[1]),
        training_rows: w.1,
        solver_payload_bytes_bound: w.2[0],
        solver_multiply_adds: w.2[1],
        condition_estimate_bits: w.2[2],
        maximum_relative_residual_bits: w.2[3],
        fit_elapsed_nanos: w.3[0],
        solver_elapsed_nanos: w.3[1],
        freeze_elapsed_nanos: w.3[2],
        maximum_parameter_delta_q24: w.4,
    }
}
fn attempt_wire(attempt: &CellHeadDualUpdateAttemptReceiptV1) -> Result<AttemptWire, E> {
    let result = match &attempt.result {
        Ok(CellHeadDualUpdateOutcomeV1::NoUpdate) => ResultWire::NoUpdate,
        Ok(CellHeadDualUpdateOutcomeV1::Candidate(candidate)) => {
            ResultWire::Candidate(CandidateWire {
                artifact: candidate.candidate_artifact_digest.into_array(),
                changed: candidate.changed_scalar_indices.clone(),
                steps: candidate.executed_steps,
                elapsed_micros: candidate.elapsed_micros,
                payload: candidate.internal_payload_bytes_bound,
            })
        }
        Err(L::InvalidInput) => ResultWire::InvalidInput,
        Err(L::DeadlineExceeded) => ResultWire::DeadlineExceeded,
        Err(L::CapacityExceeded) => ResultWire::CapacityExceeded,
        Err(_) => return Err(E::InvalidInput),
    };
    Ok(AttemptWire {
        hashes: [
            attempt.request_digest.into_array(),
            attempt.dataset_digest.into_array(),
            attempt.parent_head_digest.into_array(),
        ],
        fit_attempted: attempt.fit_attempted,
        fitter_nanos: attempt.fitter_call_elapsed_nanos,
        numerical: attempt.numerical.as_ref().map(numerical),
        program: attempt.program.clone(),
        retention: [
            attempt.parent_retention_evaluations_attempted,
            attempt.candidate_retention_evaluations_attempted,
        ],
        elapsed_nanos: attempt.elapsed_nanos,
        result,
    })
}
fn decode_attempt(
    w: AttemptWire,
    admission: &CellHeadDualTrainingAdmissionV1,
) -> Result<CellHeadDualUpdateAttemptReceiptV1, E> {
    let r = &admission.inputs.request;
    let result = match w.result {
        ResultWire::NoUpdate => Ok(CellHeadDualUpdateOutcomeV1::NoUpdate),
        ResultWire::Candidate(c) => Ok(CellHeadDualUpdateOutcomeV1::Candidate(Box::new(
            CellHeadDualUpdateCandidateV1 {
                request_digest: r.digest()?,
                dataset_digest: r.dataset_digest(),
                action_mask_digest: r.action_mask().digest(),
                candidate_generation: r.candidate_generation(),
                candidate_artifact_digest: Digest32::from_array(c.artifact),
                changed_scalar_indices: c.changed,
                executed_steps: c.steps,
                elapsed_micros: c.elapsed_micros,
                internal_payload_bytes_bound: c.payload,
                authority: AuthorityPosture::DENY_ALL,
            },
        ))),
        ResultWire::InvalidInput => Err(L::InvalidInput),
        ResultWire::DeadlineExceeded => Err(L::DeadlineExceeded),
        ResultWire::CapacityExceeded => Err(L::CapacityExceeded),
    };
    Ok(CellHeadDualUpdateAttemptReceiptV1 {
        request_digest: Digest32::from_array(w.hashes[0]),
        dataset_digest: Digest32::from_array(w.hashes[1]),
        parent_head_digest: Digest32::from_array(w.hashes[2]),
        fit_attempted: w.fit_attempted,
        fitter_call_elapsed_nanos: w.fitter_nanos,
        numerical: w.numerical.map(decode_numerical),
        program: w.program,
        parent_retention_evaluations_attempted: w.retention[0],
        candidate_retention_evaluations_attempted: w.retention[1],
        elapsed_nanos: w.elapsed_nanos,
        result,
        authority: AuthorityPosture::DENY_ALL,
    })
}
pub(super) fn encode(
    outcome: &CellHeadDualTrainingRecordedOutcomeV1,
    maximum: u64,
) -> Result<Vec<u8>, E> {
    let wire = RecordWire {
        profile: "hepta.cell-head-training.strict-dual-source.outcome-recorded.v1".into(),
        model_entry: checks_wire::checked(&outcome.model_entry)?,
        before_fit: checks_wire::current(&outcome.before_fit)?,
        attempt: outcome.attempt.as_ref().map(attempt_wire).transpose()?,
        artifact: outcome
            .artifact
            .as_ref()
            .map(|a| {
                String::from_utf8(a.to_bytes().map_err(|_| E::InvalidInput)?)
                    .map_err(|_| E::InvalidInput)
            })
            .transpose()?,
        before_record: checks_wire::current(&outcome.before_record)?,
    };
    super::codec::encode(&wire, maximum)
}
pub(super) fn decode(
    bytes: &[u8],
    owners: &CellHeadDualTrainingOwnerBindingV1,
    admission: &CellHeadDualTrainingAdmissionV1,
) -> Result<CellHeadDualTrainingRecordedOutcomeV1, E> {
    if bytes.len() as u64 > owners.budget.maximum_frame_payload_bytes {
        return Err(E::CapacityExceeded);
    }
    let w: RecordWire = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if w.profile != "hepta.cell-head-training.strict-dual-source.outcome-recorded.v1" {
        return Err(E::JournalCorrupt);
    }
    let outcome = CellHeadDualTrainingRecordedOutcomeV1 {
        model_entry: checks_wire::decode_checked(w.model_entry)?,
        before_fit: checks_wire::decode_current(w.before_fit)?,
        attempt: w
            .attempt
            .map(|a| decode_attempt(a, admission))
            .transpose()?,
        artifact: w
            .artifact
            .map(|a| CellHeadArtifactV1::from_bytes(a.as_bytes()).map_err(|_| E::JournalCorrupt))
            .transpose()?,
        before_record: checks_wire::decode_current(w.before_record)?,
    };
    super::outcome_validate::validate(owners, admission, &outcome)?;
    if encode(&outcome, owners.budget.maximum_frame_payload_bytes)? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok(outcome)
}
