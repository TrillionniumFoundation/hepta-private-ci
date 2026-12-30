//! Distinct durable dual evidence; cold data cannot rebuild a live fit object.

use super::*;
use crate::CellHeadActionOnlyCertificateV1;
use crate::CellHeadActionOnlyDualCostV1;
use crate::CellHeadActionOnlyDualFitV1;
use crate::CellHeadActionOnlyDualReceiptV1;
use crate::CellHeadArtifactV1;
use crate::CellUpdateOutcomeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

const PROFILE: &str = "hepta.cell-head-training.dual-completion.v1";
const EVIDENCE_PROFILE: &str = "hepta.cell-head-training.dual-numerical-evidence.v1";

/// Historical numerical proposal, including a proposal later refused by
/// retention/deadline. Receipt observations are data, never a live fit or grant.
#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadTrainingDualEvidenceV1 {
    artifact: CellHeadArtifactV1,
    receipt: CellHeadActionOnlyDualReceiptV1,
}

impl CellHeadTrainingDualEvidenceV1 {
    pub fn proposed_artifact(&self) -> &CellHeadArtifactV1 {
        &self.artifact
    }
    pub fn numerical_receipt(&self) -> &CellHeadActionOnlyDualReceiptV1 {
        &self.receipt
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub(super) fn from_live(fit: &CellHeadActionOnlyDualFitV1) -> Self {
        Self {
            artifact: fit.artifact().clone(),
            receipt: fit.receipt().clone(),
        }
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct EvidenceWire {
    profile: String,
    numerical_profile: String,
    certificate_profile: String,
    context: [u8; 32],
    plan: [u8; 32],
    parent: [u8; 32],
    candidate: [u8; 32],
    statistics: [u8; 32],
    cost: [u64; 8],
    /// Exact FP64 bit encodings, observed for K only. No primal-A diagnostic.
    kernel_diagnostics: [u64; 2],
    ridge_q24: u64,
    rows: usize,
    outputs: usize,
    gap: (u128, i32),
    certificate_products: [u64; 2],
    elapsed_nanos: [u128; 5],
    proposed_artifact: String,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Envelope {
    profile: String,
    original_attempt: String,
    numerical_evidence: Option<EvidenceWire>,
}

fn cost_wire(c: CellHeadActionOnlyDualCostV1) -> [u64; 8] {
    [
        c.fp_proposal_products,
        c.statistics_products,
        c.certificate_products,
        c.bound_squares,
        c.fp_payload_bytes,
        c.statistics_payload_bytes,
        c.certificate_payload_bytes,
        c.numerical_payload_bytes,
    ]
}

fn wire(e: &CellHeadTrainingDualEvidenceV1) -> Result<EvidenceWire, E> {
    let r = &e.receipt;
    let c = &r.certificate;
    if r.authority.grants_any() || c.authority.grants_any() {
        return Err(E::ContextMismatch);
    }
    Ok(EvidenceWire {
        profile: EVIDENCE_PROFILE.to_owned(),
        numerical_profile: r.profile.to_owned(),
        certificate_profile: c.profile.to_owned(),
        context: r.context_digest.into_array(),
        plan: r.plan_digest.into_array(),
        parent: r.parent_head_digest.into_array(),
        candidate: r.candidate_head_digest.into_array(),
        statistics: c.statistics_digest.into_array(),
        cost: cost_wire(r.cost),
        kernel_diagnostics: [
            r.kernel_condition_estimate.to_bits(),
            r.kernel_maximum_relative_residual.to_bits(),
        ],
        ridge_q24: c.ridge_q24,
        rows: c.training_rows,
        outputs: c.trained_outputs,
        gap: (
            c.gap_upper_bound.mantissa(),
            c.gap_upper_bound.binary_exponent(),
        ),
        certificate_products: [c.residual_product_count, c.bound_square_count],
        elapsed_nanos: [
            r.fp_proposal_elapsed_nanos,
            r.statistics_elapsed_nanos,
            r.certificate_elapsed_nanos,
            r.elapsed_nanos,
            c.certificate_elapsed_nanos,
        ],
        proposed_artifact: String::from_utf8(
            e.artifact.to_bytes().map_err(|_| E::ContextMismatch)?,
        )
        .map_err(|_| E::ContextMismatch)?,
    })
}

fn decode_evidence(
    w: EvidenceWire,
    a: &CellHeadTrainingAdmissionV1,
) -> Result<CellHeadTrainingDualEvidenceV1, E> {
    let input = &a.inputs;
    let m = super::dual_material::validate(input)?;
    let p = &m.plan.numerical;
    let parent = input.parent.head();
    let cost = m.plan.cost(
        m.training.len(),
        parent.input_width(),
        parent.action_width(),
    )?;
    let context = input.supervision.context_digest(
        &input.binding,
        &input.request.scope,
        &input.parent,
        crate::cell_head_ridge::TargetChannels::ActionOnlyOneHot,
    )?;
    let artifact = CellHeadArtifactV1::from_bytes(w.proposed_artifact.as_bytes())
        .map_err(|_| E::JournalCorrupt)?;
    let condition = f64::from_bits(w.kernel_diagnostics[0]);
    let residual = f64::from_bits(w.kernel_diagnostics[1]);
    let stages = w.elapsed_nanos[..3]
        .iter()
        .try_fold(
            /*init*/ 0_u128,
            |total, stage| total.checked_add(*stage),
        )
        .ok_or(E::JournalCorrupt)?;
    if w.profile != EVIDENCE_PROFILE
        || w.numerical_profile != crate::CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1
        || w.certificate_profile != crate::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1
        || w.context != context.into_array()
        || w.plan != p.digest().map_err(|_| E::JournalCorrupt)?.into_array()
        || w.parent != parent.head_digest().into_array()
        || w.candidate != artifact.head().head_digest().into_array()
        || w.cost != cost_wire(cost)
        || w.ridge_q24 != p.ridge_q24
        || w.rows != m.training.len()
        || w.outputs != parent.action_width()
        || !condition.is_finite()
        || condition <= 0.0
        || condition > 1e6
        || !residual.is_finite()
        || !(0.0..=1e-10).contains(&residual)
        || stages > w.elapsed_nanos[3]
        || w.elapsed_nanos[4] > w.elapsed_nanos[2]
        || w.certificate_products != [cost.certificate_products, cost.bound_squares]
        || artifact
            .head()
            .weights_q24()
            .iter()
            .zip(parent.weights_q24())
            .chain(artifact.head().bias_q24().iter().zip(parent.bias_q24()))
            .any(|(a, b)| a.abs_diff(*b) > p.maximum_parameter_delta_q24 as u64)
    {
        return Err(E::ContextMismatch);
    }
    let rows: Vec<_> = m
        .training
        .iter()
        .map(|r| crate::cell_head_ridge::HistoricalDualRow {
            row: Digest32::from_array(r.0),
            source: Digest32::from_array(r.1),
            input: Digest32::from_array(r.4),
            feature: Digest32::from_array(r.5),
            values: &r.6,
            targets: &r.7,
        })
        .collect();
    let (statistics, gap, products, squares) = crate::cell_head_ridge::verify_dual_history(
        &input.binding,
        &input.supervision,
        &input.request.scope,
        &input.parent,
        &rows,
        &artifact,
        p.ridge_q24,
    )
    .map_err(|_| E::ContextMismatch)?;
    if statistics.into_array() != w.statistics
        || (gap.mantissa(), gap.binary_exponent()) != w.gap
        || !gap.is_at_most(p.maximum_gap.mantissa(), p.maximum_gap.binary_exponent())
        || [products, squares] != w.certificate_products
    {
        return Err(E::ContextMismatch);
    }
    let certificate = CellHeadActionOnlyCertificateV1 {
        profile: crate::CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1,
        context_digest: context,
        parent_head_digest: parent.head_digest(),
        candidate_head_digest: artifact.head().head_digest(),
        statistics_digest: statistics,
        ridge_q24: p.ridge_q24,
        training_rows: m.training.len(),
        trained_outputs: w.outputs,
        gap_upper_bound: gap,
        residual_product_count: products,
        bound_square_count: squares,
        certificate_elapsed_nanos: w.elapsed_nanos[4],
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(CellHeadTrainingDualEvidenceV1 {
        artifact,
        receipt: CellHeadActionOnlyDualReceiptV1 {
            profile: crate::CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1,
            context_digest: context,
            plan_digest: p.digest().map_err(|_| E::ContextMismatch)?,
            parent_head_digest: parent.head_digest(),
            candidate_head_digest: certificate.candidate_head_digest,
            cost,
            kernel_condition_estimate: condition,
            kernel_maximum_relative_residual: residual,
            certificate,
            fp_proposal_elapsed_nanos: w.elapsed_nanos[0],
            statistics_elapsed_nanos: w.elapsed_nanos[1],
            certificate_elapsed_nanos: w.elapsed_nanos[2],
            elapsed_nanos: w.elapsed_nanos[3],
            authority: AuthorityPosture::DENY_ALL,
        },
    })
}

fn relation(
    c: &CellHeadTrainingCompletionV1,
    a: &CellHeadTrainingAdmissionV1,
    evidence: Option<&CellHeadTrainingDualEvidenceV1>,
) -> Result<(), E> {
    match (&c.attempt.result, evidence) {
        (Ok(_), None) => return Err(E::ContextMismatch),
        (Ok(CellUpdateOutcomeV1::Candidate(candidate)), Some(e)) => {
            let p = a.inputs.parent.head();
            let (steps, payload) = crate::cell_head_update::dual::owner_bounds(
                e.receipt.cost,
                c.attempt.parent_retention_evaluations_attempted as usize,
                p.input_width(),
                p.action_width(),
            );
            if c.artifact.as_ref() != Some(&e.artifact)
                || candidate.executed_steps != steps
                || candidate.peak_working_bytes != payload
            {
                return Err(E::ContextMismatch);
            }
        }
        (Ok(CellUpdateOutcomeV1::NoUpdate), Some(e)) => {
            let p = a.inputs.parent.head();
            if e.artifact.head().weights_q24() != p.weights_q24()
                || e.artifact.head().bias_q24() != p.bias_q24()
            {
                return Err(E::ContextMismatch);
            }
        }
        (Err(_), _) => {}
    }
    if let Some(e) = evidence
        && (!c.attempt.fit_attempted || e.receipt.elapsed_nanos > c.attempt.elapsed_nanos)
    {
        return Err(E::ContextMismatch);
    }
    Ok(())
}

pub(super) fn encode(
    c: &CellHeadTrainingCompletionV1,
    a: &CellHeadTrainingAdmissionV1,
    evidence: Option<&CellHeadTrainingDualEvidenceV1>,
) -> Result<Vec<u8>, E> {
    if !super::dual_material::is_dual(&a.inputs) {
        if evidence.is_some() {
            return Err(E::ContextMismatch);
        }
        return super::completion::encode(c);
    }
    relation(c, a, evidence)?;
    serde_json::to_vec(&Envelope {
        profile: PROFILE.to_owned(),
        original_attempt: String::from_utf8(super::completion::encode(c)?)
            .map_err(|_| E::InvalidInput)?,
        numerical_evidence: evidence.map(wire).transpose()?,
    })
    .map_err(|_| E::InvalidInput)
}

pub(super) fn decode(
    bytes: &[u8],
    a: &CellHeadTrainingAdmissionV1,
) -> Result<
    (
        CellHeadTrainingCompletionV1,
        Option<CellHeadTrainingDualEvidenceV1>,
    ),
    E,
> {
    if !super::dual_material::is_dual(&a.inputs) {
        return Ok((super::completion::decode(bytes, a)?, None));
    }
    if bytes.len() > super::codec::MAX_FRAME_BYTES {
        return Err(E::CapacityExceeded);
    }
    let w: Envelope = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if w.profile != PROFILE {
        return Err(E::JournalCorrupt);
    }
    let c = super::completion::decode(w.original_attempt.as_bytes(), a)?;
    let evidence = w
        .numerical_evidence
        .map(|w| decode_evidence(w, a))
        .transpose()?;
    relation(&c, a, evidence.as_ref())?;
    if encode(&c, a, evidence.as_ref())? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok((c, evidence))
}
