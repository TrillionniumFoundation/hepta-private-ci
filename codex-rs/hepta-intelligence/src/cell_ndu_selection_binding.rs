//! Canonical advisory evidence binding for Cell NDU selection.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_ndu::CandidateRejectionReason;
use codex_hepta_ndu::CandidateUtility;
use codex_hepta_ndu::NduEvaluationReceiptV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::CellNduCandidateEvidenceV1;
use super::CellNduEvaluationReceiptV1;
use super::CellNduSelectionErrorV1;
use super::require_digest;

/// Validate the evaluator receipt against the exact NDU receipt consumed by
/// the selector.  The receipt is caller-visible data, so checking only its
/// authority posture or only the V2 digest is insufficient: roles, generation,
/// candidate coverage and the no-change claim must all agree before any
/// caller-supplied artifact digest is considered.
pub(super) fn validate_selector_binding(
    receipt: &CellNduEvaluationReceiptV1,
    ndu: &NduEvaluationReceiptV2,
) -> Result<(), CellNduSelectionErrorV1> {
    if receipt.authority != AuthorityPosture::DENY_ALL {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    if receipt.evaluator_id == receipt.selector_id
        || receipt.evaluator_id == receipt.executor_id
        || receipt.selector_id == receipt.executor_id
    {
        return Err(CellNduSelectionErrorV1::RoleCollision);
    }
    if receipt.generation.get() == 0 || ndu.base.generation.get() == 0 {
        return Err(CellNduSelectionErrorV1::InvalidGeneration);
    }
    if receipt.generation != ndu.base.generation {
        return Err(CellNduSelectionErrorV1::GenerationMismatch);
    }
    if receipt.ndu_evaluation_digest.is_zero()
        || ndu.base.objective_digest.is_zero()
        || ndu.base.utility_profile_digest.is_zero()
        || ndu.base.evaluation_digest.is_zero()
        || ndu.evaluation_policy_digest.is_zero()
        || ndu.evaluation_digest_v2.is_zero()
        || receipt.ndu_evaluation_digest != ndu.evaluation_digest_v2
        || receipt.candidate_set_digest.is_zero()
    {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    require_digest(receipt.baseline_artifact_digest, "baseline artifact")?;

    let ndu_ids: BTreeSet<_> = ndu
        .base
        .evaluated_candidates
        .iter()
        .map(|candidate| candidate.candidate_id.clone())
        .collect();
    if ndu
        .base
        .evaluated_candidates
        .iter()
        .any(|candidate| candidate.support_digest.is_zero())
    {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    let mut ndu_rejected_ids = BTreeSet::new();
    for rejected in &ndu.base.rejected_candidates {
        if rejected.reasons.is_empty()
            || !ndu_rejected_ids.insert(rejected.candidate_id.clone())
            || ndu_ids.contains(&rejected.candidate_id)
        {
            return Err(CellNduSelectionErrorV1::NduBinding);
        }
    }
    let all_ndu_ids = ndu_ids
        .union(&ndu_rejected_ids)
        .cloned()
        .collect::<BTreeSet<_>>();
    if ndu_ids.len() != ndu.base.evaluated_candidates.len()
        || receipt.candidate_artifact_digests.len() != all_ndu_ids.len()
        || receipt.candidate_evidence.len() != all_ndu_ids.len()
        || all_ndu_ids.iter().any(|candidate_id| {
            !receipt
                .candidate_artifact_digests
                .contains_key(candidate_id)
                || !receipt.candidate_evidence.contains_key(candidate_id)
        })
    {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    if receipt
        .candidate_artifact_digests
        .iter()
        .any(|(_, digest)| digest.is_zero())
    {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    if receipt.candidate_artifact_digests.get(&receipt.baseline_id)
        != Some(&receipt.baseline_artifact_digest)
        || ndu_rejected_ids.contains(&receipt.baseline_id)
    {
        return Err(CellNduSelectionErrorV1::BaselineBinding);
    }

    for (candidate_id, evidence) in &receipt.candidate_evidence {
        if &evidence.candidate_id != candidate_id
            || receipt.candidate_artifact_digests.get(candidate_id)
                != Some(&evidence.artifact_digest)
            || evidence.future_window_digest.is_zero()
            || evidence.resource_cost_q32 < 0
            || evidence.negative_migration_q32 < 0
        {
            return Err(CellNduSelectionErrorV1::NduBinding);
        }
    }

    let eligible: BTreeSet<_> = receipt.eligible_candidate_ids.iter().cloned().collect();
    let rejected: BTreeSet<_> = receipt.rejected_candidate_ids.iter().cloned().collect();
    if eligible.len() != receipt.eligible_candidate_ids.len()
        || rejected.len() != receipt.rejected_candidate_ids.len()
        || eligible.intersection(&rejected).next().is_some()
        || eligible.union(&rejected).cloned().collect::<BTreeSet<_>>() != all_ndu_ids
        || !eligible.contains(&receipt.baseline_id)
    {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    let expected_no_change_only = ndu
        .base
        .advisory_recommendation
        .as_ref()
        .is_none_or(|candidate_id| candidate_id == &receipt.baseline_id);
    if receipt.no_change_only != expected_no_change_only {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    let expected_digest = canonical_candidate_set_digest(
        ndu,
        &receipt.baseline_id,
        receipt.baseline_artifact_digest,
        receipt.generation,
        &receipt.candidate_evidence,
        &receipt.eligible_candidate_ids,
        &receipt.rejected_candidate_ids,
    );
    if expected_digest != receipt.candidate_set_digest {
        return Err(CellNduSelectionErrorV1::NduBinding);
    }
    Ok(())
}

/// Produce a deterministic binding over the exact NDU recommendation, all
/// measured candidate evidence, and the evaluator's complete partition.  The
/// selector recomputes this digest from its inputs, so changing a recommendation
/// while retaining the same NDU evaluation digest cannot silently alter the
/// selected Cell.
pub(super) fn canonical_candidate_set_digest(
    ndu: &NduEvaluationReceiptV2,
    baseline_id: &StableId,
    baseline_artifact_digest: Digest32,
    generation: Generation,
    evidence: &BTreeMap<StableId, CellNduCandidateEvidenceV1>,
    eligible: &[StableId],
    rejected: &[StableId],
) -> Digest32 {
    let mut bytes = b"hepta.intelligence.cell-ndu-evaluation.v2\0".to_vec();
    bytes.extend_from_slice(&generation.get().to_be_bytes());
    push_id(&mut bytes, baseline_id);
    bytes.extend_from_slice(baseline_artifact_digest.as_array());
    bytes.extend_from_slice(ndu.base.objective_digest.as_array());
    bytes.extend_from_slice(&ndu.base.generation.get().to_be_bytes());
    bytes.extend_from_slice(ndu.base.utility_profile_digest.as_array());
    match ndu.base.scalarization_profile_digest {
        Some(digest) => {
            bytes.push(1);
            bytes.extend_from_slice(digest.as_array());
        }
        None => bytes.push(0),
    }
    bytes.extend_from_slice(ndu.base.evaluation_digest.as_array());
    bytes.extend_from_slice(ndu.evaluation_policy_digest.as_array());
    bytes.extend_from_slice(ndu.evaluation_digest_v2.as_array());
    match ndu.base.advisory_recommendation.as_ref() {
        Some(id) => {
            bytes.push(1);
            push_id(&mut bytes, id);
        }
        None => bytes.push(0),
    }
    bytes.push(match ndu.base.disposition {
        codex_hepta_ndu::EvaluationDisposition::InfeasibleExplicitAbstain => 0,
        codex_hepta_ndu::EvaluationDisposition::UniqueParetoRecommendation => 1,
        codex_hepta_ndu::EvaluationDisposition::ParetoSetRequiresSlowPath => 2,
        codex_hepta_ndu::EvaluationDisposition::ScalarizedRecommendation => 3,
        codex_hepta_ndu::EvaluationDisposition::ScalarizationTieRequiresSlowPath => 4,
    });
    let mut evaluated = ndu.base.evaluated_candidates.iter().collect::<Vec<_>>();
    evaluated.sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    bytes.extend_from_slice(&(evaluated.len() as u32).to_be_bytes());
    for candidate in evaluated {
        push_candidate_utility(&mut bytes, candidate);
    }
    let mut pareto = ndu.base.pareto_frontier.iter().collect::<Vec<_>>();
    pareto.sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    bytes.extend_from_slice(&(pareto.len() as u32).to_be_bytes());
    for candidate in pareto {
        push_candidate_utility(&mut bytes, candidate);
    }
    let mut ndu_rejected = ndu.base.rejected_candidates.iter().collect::<Vec<_>>();
    ndu_rejected.sort_by(|left, right| left.candidate_id.cmp(&right.candidate_id));
    bytes.extend_from_slice(&(ndu_rejected.len() as u32).to_be_bytes());
    for candidate in ndu_rejected {
        push_id(&mut bytes, &candidate.candidate_id);
        bytes.extend_from_slice(&(candidate.reasons.len() as u32).to_be_bytes());
        for reason in &candidate.reasons {
            bytes.push(match reason {
                CandidateRejectionReason::HardConstraintViolation => 0,
                CandidateRejectionReason::RiskCeilingExceeded => 1,
                CandidateRejectionReason::ResourceCeilingExceeded => 2,
            });
        }
    }
    bytes.extend_from_slice(&(evidence.len() as u32).to_be_bytes());
    for (candidate_id, candidate) in evidence {
        push_id(&mut bytes, candidate_id);
        bytes.extend_from_slice(candidate.artifact_digest.as_array());
        bytes.extend_from_slice(candidate.future_window_digest.as_array());
        bytes.extend_from_slice(&candidate.utility_delta_q32.to_be_bytes());
        bytes.extend_from_slice(&candidate.resource_cost_q32.to_be_bytes());
        bytes.extend_from_slice(&candidate.negative_migration_q32.to_be_bytes());
    }
    push_ids(&mut bytes, eligible);
    push_ids(&mut bytes, rejected);
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let value = value.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u32).to_be_bytes());
    bytes.extend_from_slice(value);
}

fn push_ids(bytes: &mut Vec<u8>, values: &[StableId]) {
    bytes.extend_from_slice(&(values.len() as u32).to_be_bytes());
    for value in values {
        push_id(bytes, value);
    }
}

fn push_axis_values(bytes: &mut Vec<u8>, values: &[codex_hepta_ndu::AxisValue]) {
    bytes.extend_from_slice(&(values.len() as u32).to_be_bytes());
    for value in values {
        push_id(bytes, &value.axis);
        bytes.extend_from_slice(&value.value.raw().to_be_bytes());
    }
}

fn push_candidate_utility(bytes: &mut Vec<u8>, candidate: &CandidateUtility) {
    push_id(bytes, &candidate.candidate_id);
    bytes.extend_from_slice(candidate.support_digest.as_array());
    push_axis_values(bytes, &candidate.utility);
    push_axis_values(bytes, &candidate.risk);
    push_axis_values(bytes, &candidate.resource);
    push_axis_values(bytes, &candidate.uncertainty);
    match candidate.scalar_score {
        Some(value) => {
            bytes.push(1);
            bytes.extend_from_slice(&value.raw().to_be_bytes());
        }
        None => bytes.push(0),
    }
}

