//! Canonical original attempt readback through the ordinary dense-artifact codec.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::CellHeadTrainingErrorV1 as E;
use super::*;
use crate::CellExecutionError;
use crate::CellHeadArtifactV1;
use crate::CellHeadUpdateAttemptReceiptV1;
use crate::CellUpdateCandidateV1;
use crate::CellUpdateOutcomeV1;
use crate::cell_head_update::request;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct CandidateWire {
    artifact_digest: [u8; 32],
    changed_parameters: Vec<String>,
    executed_steps: u64,
    elapsed_micros: u64,
    peak_working_bytes: u64,
}

#[derive(Serialize, Deserialize)]
enum OutcomeWire {
    NoUpdate,
    Candidate(CandidateWire),
    InvalidInput,
    DeadlineExceeded,
    CapacityExceeded,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct CompletionWire {
    profile: String,
    request_digest: [u8; 32],
    dataset_digest: [u8; 32],
    parent_head_digest: [u8; 32],
    fit_attempted: bool,
    parent_retention: u32,
    candidate_retention: u32,
    elapsed_nanos: u128,
    result: OutcomeWire,
    artifact: Option<String>,
}

pub(super) fn encode(c: &CellHeadTrainingCompletionV1, maximum: u64) -> Result<Vec<u8>, E> {
    if maximum == 0 || maximum > super::budget::MAX_FRAME_BYTES as u64 {
        return Err(E::CapacityExceeded);
    }
    encode_for(
        "hepta.cell-head-training.budgeted-raw.completion.v1",
        c,
        maximum,
    )
}

pub(super) fn encode_for(
    profile: &str,
    c: &CellHeadTrainingCompletionV1,
    maximum: u64,
) -> Result<Vec<u8>, E> {
    if maximum == 0 || maximum > 64 * 1_048_576 {
        return Err(E::CapacityExceeded);
    }
    let a = &c.attempt;
    let result = match &a.result {
        Ok(CellUpdateOutcomeV1::NoUpdate) => OutcomeWire::NoUpdate,
        Ok(CellUpdateOutcomeV1::Candidate(c)) => OutcomeWire::Candidate(CandidateWire {
            artifact_digest: c.candidate_artifact_digest.into_array(),
            changed_parameters: c
                .changed_parameters
                .iter()
                .map(|p| p.as_str().to_owned())
                .collect(),
            executed_steps: c.executed_steps,
            elapsed_micros: c.elapsed_micros,
            peak_working_bytes: c.peak_working_bytes,
        }),
        Err(CellExecutionError::InvalidInput) => OutcomeWire::InvalidInput,
        Err(CellExecutionError::DeadlineExceeded) => OutcomeWire::DeadlineExceeded,
        Err(CellExecutionError::CapacityExceeded) => OutcomeWire::CapacityExceeded,
        Err(_) => return Err(E::InvalidInput),
    };
    let artifact = c
        .artifact
        .as_ref()
        .map(|artifact| {
            String::from_utf8(artifact.to_bytes().map_err(|_| E::InvalidInput)?)
                .map_err(|_| E::InvalidInput)
        })
        .transpose()?;
    crate::cell_head_update::observations::encode_json(
        &CompletionWire {
            profile: profile.to_owned(),
            request_digest: a.request_digest.into_array(),
            dataset_digest: a.dataset_digest.into_array(),
            parent_head_digest: a.parent_head_digest.into_array(),
            fit_attempted: a.fit_attempted,
            parent_retention: a.parent_retention_evaluations_attempted,
            candidate_retention: a.candidate_retention_evaluations_attempted,
            elapsed_nanos: a.elapsed_nanos,
            result,
            artifact,
        },
        usize::try_from(maximum).map_err(|_| E::CapacityExceeded)?,
    )
    .map_err(|error| match error {
        CellExecutionError::CapacityExceeded => E::CapacityExceeded,
        _ => E::InvalidInput,
    })
}

pub(super) fn decode(
    bytes: &[u8],
    admission: &CellHeadTrainingAdmissionV1,
) -> Result<CellHeadTrainingCompletionV1, E> {
    admission.inputs.owner_budget.validate()?;
    if bytes.len() as u64 > admission.inputs.owner_budget.maximum_frame_payload_bytes {
        return Err(E::CapacityExceeded);
    }
    let rows = super::material::validate(&admission.inputs)?;
    decode_for(
        "hepta.cell-head-training.budgeted-raw.completion.v1",
        bytes,
        &admission.inputs.request,
        &admission.inputs.parent,
        rows,
        admission.inputs.owner_budget.maximum_frame_payload_bytes,
    )
}

pub(super) fn decode_for(
    profile: &str,
    bytes: &[u8],
    r: &crate::CellUpdateRequestV1,
    parent: &CellHeadArtifactV1,
    rows: usize,
    maximum: u64,
) -> Result<CellHeadTrainingCompletionV1, E> {
    if bytes.len() as u64 > maximum {
        return Err(E::CapacityExceeded);
    }
    let w: CompletionWire = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if w.profile != profile {
        return Err(E::JournalCorrupt);
    }
    let result = match w.result {
        OutcomeWire::NoUpdate => Ok(CellUpdateOutcomeV1::NoUpdate),
        OutcomeWire::Candidate(c) => Ok(CellUpdateOutcomeV1::Candidate(Box::new(
            CellUpdateCandidateV1 {
                proposal_id: r.proposal_id.clone(),
                base_bundle_digest: r.base_bundle_digest,
                dataset_digest: r.dataset_digest,
                credit_profile_digest: r.credit_profile_digest,
                trainable_mask_digest: r.trainable_mask_digest,
                candidate_generation: r.candidate_generation,
                candidate_artifact_digest: Digest32::from_array(c.artifact_digest),
                changed_parameters: c
                    .changed_parameters
                    .into_iter()
                    .map(|s| StableId::new(s).map_err(|_| E::JournalCorrupt))
                    .collect::<Result<_, _>>()?,
                executed_steps: c.executed_steps,
                elapsed_micros: c.elapsed_micros,
                peak_working_bytes: c.peak_working_bytes,
                authority: AuthorityPosture::DENY_ALL,
            },
        ))),
        OutcomeWire::InvalidInput => Err(CellExecutionError::InvalidInput),
        OutcomeWire::DeadlineExceeded => Err(CellExecutionError::DeadlineExceeded),
        OutcomeWire::CapacityExceeded => Err(CellExecutionError::CapacityExceeded),
    };
    let artifact = w
        .artifact
        .map(|bytes| {
            CellHeadArtifactV1::from_bytes(bytes.as_bytes()).map_err(|_| E::JournalCorrupt)
        })
        .transpose()?;
    let c = CellHeadTrainingCompletionV1 {
        attempt: CellHeadUpdateAttemptReceiptV1 {
            request_digest: Digest32::from_array(w.request_digest),
            dataset_digest: Digest32::from_array(w.dataset_digest),
            parent_head_digest: Digest32::from_array(w.parent_head_digest),
            fit_attempted: w.fit_attempted,
            parent_retention_evaluations_attempted: w.parent_retention,
            candidate_retention_evaluations_attempted: w.candidate_retention,
            elapsed_nanos: w.elapsed_nanos,
            result,
            authority: AuthorityPosture::DENY_ALL,
        },
        artifact,
    };
    validate_bound(&c, r, parent, rows)?;
    if encode_for(profile, &c, maximum)? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok(c)
}

pub(super) fn validate(
    c: &CellHeadTrainingCompletionV1,
    a: &CellHeadTrainingAdmissionV1,
) -> Result<(), E> {
    let rows = super::material::validate(&a.inputs)?;
    validate_bound(c, &a.inputs.request, &a.inputs.parent, rows)
}

pub(super) fn validate_bound(
    c: &CellHeadTrainingCompletionV1,
    r: &crate::CellUpdateRequestV1,
    artifact: &CellHeadArtifactV1,
    rows: usize,
) -> Result<(), E> {
    let parent = artifact.head();
    let attempt = &c.attempt;
    let rows = u32::try_from(rows).map_err(|_| E::ContextMismatch)?;
    let before = attempt.parent_retention_evaluations_attempted;
    let after = attempt.candidate_retention_evaluations_attempted;
    if attempt.authority.grants_any()
        || attempt.request_digest != Digest32::of_bytes(&request::encode(r)?)
        || attempt.dataset_digest != r.dataset_digest
        || attempt.parent_head_digest != parent.head_digest()
        || before > rows
        || after > before
        || before - after > 1
        || (!attempt.fit_attempted && (before != 0 || after != 0))
        || (!attempt.fit_attempted
            && !matches!(
                &attempt.result,
                Err(CellExecutionError::DeadlineExceeded | CellExecutionError::CapacityExceeded)
            ))
        || (attempt.result.is_ok() && (!attempt.fit_attempted || before != rows || after != rows))
    {
        return Err(E::ContextMismatch);
    }
    let candidate = match (&attempt.result, &c.artifact) {
        (Ok(CellUpdateOutcomeV1::Candidate(candidate)), Some(_)) => candidate,
        (Ok(CellUpdateOutcomeV1::NoUpdate), None) | (Err(_), None) => return Ok(()),
        _ => return Err(E::ContextMismatch),
    };
    let artifact = c.artifact.as_ref().ok_or(E::ContextMismatch)?;
    let bytes = artifact.to_bytes().map_err(|_| E::ContextMismatch)?;
    let head = artifact.head();
    let frozen_weights = parent.action_width() * parent.input_width();
    if candidate.proposal_id != r.proposal_id
        || candidate.base_bundle_digest != r.base_bundle_digest
        || candidate.dataset_digest != r.dataset_digest
        || candidate.credit_profile_digest != r.credit_profile_digest
        || candidate.trainable_mask_digest != r.trainable_mask_digest
        || candidate.candidate_generation != r.candidate_generation
        || candidate.candidate_artifact_digest != Digest32::of_bytes(&bytes)
        || candidate.authority.grants_any()
        || candidate.executed_steps == 0
        || candidate.executed_steps > r.budget.maximum_steps
        || candidate.elapsed_micros > r.budget.maximum_elapsed_micros
        || candidate.peak_working_bytes > r.budget.maximum_working_bytes
        || attempt.elapsed_nanos < u128::from(candidate.elapsed_micros) * 1_000
        || head.cell_id() != parent.cell_id()
        || head.encoder_digest() != parent.encoder_digest()
        || head.generation() != r.candidate_generation
        || head.input_width() != parent.input_width()
        || head.action_width() != parent.action_width()
        || head.abstain_threshold_q24() != parent.abstain_threshold_q24()
        || head.weights_q24()[frozen_weights..] != parent.weights_q24()[frozen_weights..]
        || head.bias_q24()[parent.action_width()..] != parent.bias_q24()[parent.action_width()..]
    {
        return Err(E::ContextMismatch);
    }
    let mut changed = Vec::new();
    let d = parent.input_width();
    for row in 0..parent.action_width() {
        for column in 0..d {
            if head.weights_q24()[row * d + column] != parent.weights_q24()[row * d + column] {
                changed.push(r.trainable_parameters[row * (d + 1) + column].clone());
            }
        }
        if head.bias_q24()[row] != parent.bias_q24()[row] {
            changed.push(r.trainable_parameters[row * (d + 1) + d].clone());
        }
    }
    if changed.is_empty() || candidate.changed_parameters != changed {
        return Err(E::ContextMismatch);
    }
    // Exercise the same public cold codec before any durable completion is made.
    if CellHeadArtifactV1::from_bytes(&bytes).map_err(|_| E::ContextMismatch)? != *artifact {
        return Err(E::ContextMismatch);
    }
    Ok(())
}
