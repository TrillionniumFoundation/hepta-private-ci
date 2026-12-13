//! Proposal-only, legacy Plasticity split admission.
//!
//! [`CellSplitV1`](crate::CellSplitV1) describes topology and
//! state migration.  This module adds the role-side evidence join that is
//! required before a Plasticity candidate can be considered by an independent
//! evaluator. New role types must use [`crate::RoleSplitMetricAdmissionV1`],
//! which binds every metric dynamically instead of reusing the historical
//! retention/forgetting field names. It deliberately does not publish an
//! artifact, change a route, advance a generation, or install an online
//! update.

use std::error::Error as StdError;
use std::fmt;

use crate::AuthorityPosture;
use crate::CellRoleV1;
use crate::CellSplitV1;
use crate::Digest32;
use crate::Generation;
use crate::StableId;

use crate::cell_role_gates::CellRoleGateErrorV1;
use crate::cell_role_gates::CellRoleMetricKindV1;
use crate::cell_role_gates::CellRoleMetricProfileV1;
use crate::cell_role_gates::CellRoleMetricReceiptV1;

pub const ROLE_SPLIT_ADMISSION_SCHEMA_V1: &str = "hepta.cell-role.role-split-admission.v1";

/// Evidence required to bind a role-specific split to a candidate artifact
/// and to the independent role metrics.  All fields are digests or stable
/// identifiers owned by external artifact/evaluation owners; this value does
/// not claim that any of them has been durably published.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleSplitAdmissionEvidenceV1 {
    pub role: CellRoleV1,
    pub candidate_artifact_digest: Digest32,
    pub candidate_artifact_receipt_digest: Digest32,
    pub candidate_qualification_digest: Digest32,
    pub trust_region_digest: Digest32,
    pub rollback_predecessor_digest: Digest32,
    pub no_change_baseline_digest: Digest32,
    pub retention_receipt_digest: Digest32,
    pub forgetting_receipt_digest: Digest32,
    pub rollback_receipt_digest: Digest32,
    pub resource_receipt_digest: Digest32,
    pub future_window_digest: Digest32,
    pub metric_profile_digest: Digest32,
    pub metric_receipt_digest: Digest32,
    pub proposer_id: StableId,
    pub evaluator_id: StableId,
    pub authority: AuthorityPosture,
}

/// Authority-free result of role-specific split admission.  The receipt is a
/// replayable binding only.  Selection, canary, publication, route cutover,
/// retention, quarantine and rollback remain external owner operations.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleSplitAdmissionReceiptV1 {
    pub schema: &'static str,
    pub role: CellRoleV1,
    pub parent_cell_id: StableId,
    pub predecessor_generation: Generation,
    pub successor_generation: Generation,
    pub split_subject_digest: Digest32,
    pub evidence: RoleSplitAdmissionEvidenceV1,
    pub admission_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RoleSplitAdmissionErrorV1 {
    Split(crate::CellSplitContractErrorV1),
    Gate(CellRoleGateErrorV1),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    RoleMismatch,
    ProposerMismatch,
    EvaluatorMismatch,
    GenerationMismatch,
    CandidateEqualsParent,
    BaselineMismatch,
    FutureWindowMismatch,
    ProfileDigestMismatch,
    MetricReceiptDigestMismatch,
    MetricObservationMismatch(CellRoleMetricKindV1),
    RollbackMismatch,
    AuthorityGranted,
    AdmissionDigestMismatch,
}

impl fmt::Display for RoleSplitAdmissionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for RoleSplitAdmissionErrorV1 {}

impl From<crate::CellSplitContractErrorV1> for RoleSplitAdmissionErrorV1 {
    fn from(value: crate::CellSplitContractErrorV1) -> Self {
        Self::Split(value)
    }
}

impl From<CellRoleGateErrorV1> for RoleSplitAdmissionErrorV1 {
    fn from(value: CellRoleGateErrorV1) -> Self {
        Self::Gate(value)
    }
}

pub struct RoleSplitAdmissionV1;

impl RoleSplitAdmissionV1 {
    /// Join a complete semantic split and role metrics into an immutable
    /// admission receipt.  This is intentionally a preparation step: no
    /// artifact or state owner is called and no authority is returned.
    pub fn admit(
        split: &CellSplitV1,
        evidence: RoleSplitAdmissionEvidenceV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<RoleSplitAdmissionReceiptV1, RoleSplitAdmissionErrorV1> {
        split.validate()?;
        validate_evidence(split, &evidence, profile, metrics)?;
        let split_subject_digest = split.evaluation_subject_digest()?;
        let mut receipt = RoleSplitAdmissionReceiptV1 {
            schema: ROLE_SPLIT_ADMISSION_SCHEMA_V1,
            role: evidence.role,
            parent_cell_id: split.parent_cell_id.clone(),
            predecessor_generation: split.predecessor_generation,
            successor_generation: split.successor_generation,
            split_subject_digest,
            evidence,
            admission_digest: Digest32::ZERO,
        };
        receipt.admission_digest = digest_receipt(&receipt);
        Ok(receipt)
    }

    pub fn verify(
        split: &CellSplitV1,
        receipt: &RoleSplitAdmissionReceiptV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<(), RoleSplitAdmissionErrorV1> {
        split.validate()?;
        if receipt.schema != ROLE_SPLIT_ADMISSION_SCHEMA_V1
            || receipt.role != receipt.evidence.role
            || receipt.admission_digest.is_zero()
            || receipt.admission_digest != digest_receipt(receipt)
        {
            return Err(RoleSplitAdmissionErrorV1::AdmissionDigestMismatch);
        }
        if receipt.parent_cell_id != split.parent_cell_id
            || receipt.predecessor_generation != split.predecessor_generation
            || receipt.successor_generation != split.successor_generation
        {
            return Err(RoleSplitAdmissionErrorV1::GenerationMismatch);
        }
        if receipt.split_subject_digest != split.evaluation_subject_digest()? {
            return Err(RoleSplitAdmissionErrorV1::AdmissionDigestMismatch);
        }
        validate_evidence(split, &receipt.evidence, profile, metrics)
    }
}

fn validate_evidence(
    split: &CellSplitV1,
    evidence: &RoleSplitAdmissionEvidenceV1,
    profile: &CellRoleMetricProfileV1,
    metrics: &CellRoleMetricReceiptV1,
) -> Result<(), RoleSplitAdmissionErrorV1> {
    if evidence.role != CellRoleV1::Plasticity {
        return Err(RoleSplitAdmissionErrorV1::RoleMismatch);
    }
    for (label, id) in [
        ("proposer", &evidence.proposer_id),
        ("evaluator", &evidence.evaluator_id),
    ] {
        if id.as_str().is_empty() {
            return Err(RoleSplitAdmissionErrorV1::EmptyId(label));
        }
    }
    for (label, digest) in [
        ("candidate artifact", evidence.candidate_artifact_digest),
        (
            "candidate artifact receipt",
            evidence.candidate_artifact_receipt_digest,
        ),
        (
            "candidate qualification",
            evidence.candidate_qualification_digest,
        ),
        ("trust region", evidence.trust_region_digest),
        ("rollback predecessor", evidence.rollback_predecessor_digest),
        ("no-change baseline", evidence.no_change_baseline_digest),
        ("retention", evidence.retention_receipt_digest),
        ("forgetting", evidence.forgetting_receipt_digest),
        ("rollback", evidence.rollback_receipt_digest),
        ("resource", evidence.resource_receipt_digest),
        ("future window", evidence.future_window_digest),
        ("metric profile", evidence.metric_profile_digest),
        ("metric receipt", evidence.metric_receipt_digest),
    ] {
        if digest.is_zero() {
            return Err(RoleSplitAdmissionErrorV1::EmptyDigest(label));
        }
    }
    if evidence.authority.grants_any() {
        return Err(RoleSplitAdmissionErrorV1::AuthorityGranted);
    }
    if evidence.proposer_id != split.proposer_id {
        return Err(RoleSplitAdmissionErrorV1::ProposerMismatch);
    }
    if evidence.evaluator_id != split.evaluator_id
        || evidence.evaluator_id != split.evaluation.evaluator_id
    {
        return Err(RoleSplitAdmissionErrorV1::EvaluatorMismatch);
    }
    if evidence.proposer_id == evidence.evaluator_id {
        return Err(RoleSplitAdmissionErrorV1::EvaluatorMismatch);
    }
    if evidence.rollback_predecessor_digest != split.rollback_predecessor_digest {
        return Err(RoleSplitAdmissionErrorV1::RollbackMismatch);
    }
    if evidence.candidate_artifact_digest == split.parent_bundle_digest {
        return Err(RoleSplitAdmissionErrorV1::CandidateEqualsParent);
    }
    if profile.role != evidence.role || metrics.role != evidence.role {
        return Err(RoleSplitAdmissionErrorV1::RoleMismatch);
    }
    profile.validate()?;
    if evidence.metric_profile_digest != profile.content_digest()? {
        return Err(RoleSplitAdmissionErrorV1::ProfileDigestMismatch);
    }
    if evidence.no_change_baseline_digest != profile.no_change_baseline_digest {
        return Err(RoleSplitAdmissionErrorV1::BaselineMismatch);
    }
    if evidence.future_window_digest != profile.future_window_digest
        || metrics.evaluation_window_digest != evidence.future_window_digest
    {
        return Err(RoleSplitAdmissionErrorV1::FutureWindowMismatch);
    }
    if metrics.proposer_id != evidence.proposer_id || metrics.evaluator_id != evidence.evaluator_id
    {
        return Err(RoleSplitAdmissionErrorV1::EvaluatorMismatch);
    }
    if metrics.cell_id != split.parent_cell_id || metrics.generation != split.successor_generation {
        return Err(RoleSplitAdmissionErrorV1::GenerationMismatch);
    }
    if evidence.metric_receipt_digest != metrics.content_digest(profile)? {
        return Err(RoleSplitAdmissionErrorV1::MetricReceiptDigestMismatch);
    }
    let required = [
        (
            CellRoleMetricKindV1::PlasticityRetention,
            evidence.retention_receipt_digest,
        ),
        (
            CellRoleMetricKindV1::PlasticityForgetting,
            evidence.forgetting_receipt_digest,
        ),
        (
            CellRoleMetricKindV1::PlasticityRollback,
            evidence.rollback_receipt_digest,
        ),
        (
            CellRoleMetricKindV1::PlasticityResourceCost,
            evidence.resource_receipt_digest,
        ),
    ];
    for (kind, expected_observation) in required {
        let metric = metrics
            .metrics
            .iter()
            .find(|metric| metric.kind == kind)
            .ok_or(RoleSplitAdmissionErrorV1::Gate(
                CellRoleGateErrorV1::MissingMetric(kind),
            ))?;
        if metric.observation_digest != expected_observation {
            return Err(RoleSplitAdmissionErrorV1::MetricObservationMismatch(kind));
        }
    }
    Ok(())
}

fn digest_receipt(receipt: &RoleSplitAdmissionReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.cell-role.role-split-admission.v1".to_vec();
    bytes.push(receipt.role.tag());
    push_id(&mut bytes, &receipt.parent_cell_id);
    bytes.extend_from_slice(&receipt.predecessor_generation.get().to_be_bytes());
    bytes.extend_from_slice(&receipt.successor_generation.get().to_be_bytes());
    bytes.extend_from_slice(receipt.split_subject_digest.as_array());
    let evidence = &receipt.evidence;
    for digest in [
        evidence.candidate_artifact_digest,
        evidence.candidate_artifact_receipt_digest,
        evidence.candidate_qualification_digest,
        evidence.trust_region_digest,
        evidence.rollback_predecessor_digest,
        evidence.no_change_baseline_digest,
        evidence.retention_receipt_digest,
        evidence.forgetting_receipt_digest,
        evidence.rollback_receipt_digest,
        evidence.resource_receipt_digest,
        evidence.future_window_digest,
        evidence.metric_profile_digest,
        evidence.metric_receipt_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    push_id(&mut bytes, &evidence.proposer_id);
    push_id(&mut bytes, &evidence.evaluator_id);
    bytes.push(evidence.authority.flags().wire_mask());
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::CellRoleMetricV1;

    use crate::cell_split_tests::split;

    fn digest(seed: u8) -> Digest32 {
        Digest32::from_array([seed; 32])
    }

    fn profile() -> CellRoleMetricProfileV1 {
        CellRoleMetricProfileV1::standard_for_role(
            CellRoleV1::Plasticity,
            digest(150),
            digest(151),
            digest(152),
            digest(153),
        )
    }

    fn metrics(split: &CellSplitV1, profile: &CellRoleMetricProfileV1) -> CellRoleMetricReceiptV1 {
        CellRoleMetricReceiptV1 {
            cell_id: split.parent_cell_id.clone(),
            generation: split.successor_generation,
            role: CellRoleV1::Plasticity,
            proposer_id: split.proposer_id.clone(),
            evaluator_id: split.evaluator_id.clone(),
            profile_digest: profile.content_digest().expect("profile"),
            baseline_digest: profile.no_change_baseline_digest,
            evaluation_window_digest: profile.future_window_digest,
            metrics: profile
                .required_metrics
                .iter()
                .map(|kind| CellRoleMetricV1 {
                    kind: *kind,
                    unit: kind.unit(),
                    value: 1,
                    sample_count: 1,
                    observation_digest: digest(kind.tag()),
                })
                .collect(),
            evidence_digest: digest(154),
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    fn evidence(
        split: &CellSplitV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> RoleSplitAdmissionEvidenceV1 {
        let observation = |kind| {
            metrics
                .metrics
                .iter()
                .find(|metric| metric.kind == kind)
                .expect("metric")
                .observation_digest
        };
        RoleSplitAdmissionEvidenceV1 {
            role: CellRoleV1::Plasticity,
            candidate_artifact_digest: digest(160),
            candidate_artifact_receipt_digest: digest(161),
            candidate_qualification_digest: digest(162),
            trust_region_digest: digest(163),
            rollback_predecessor_digest: split.rollback_predecessor_digest,
            no_change_baseline_digest: profile.no_change_baseline_digest,
            retention_receipt_digest: observation(CellRoleMetricKindV1::PlasticityRetention),
            forgetting_receipt_digest: observation(CellRoleMetricKindV1::PlasticityForgetting),
            rollback_receipt_digest: observation(CellRoleMetricKindV1::PlasticityRollback),
            resource_receipt_digest: observation(CellRoleMetricKindV1::PlasticityResourceCost),
            future_window_digest: profile.future_window_digest,
            metric_profile_digest: profile.content_digest().expect("profile"),
            metric_receipt_digest: metrics.content_digest(profile).expect("metrics"),
            proposer_id: split.proposer_id.clone(),
            evaluator_id: split.evaluator_id.clone(),
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    #[test]
    fn admission_binds_candidate_artifact_and_role_metrics_without_activation() {
        let split = split();
        let profile = profile();
        let metrics = metrics(&split, &profile);
        let evidence = evidence(&split, &profile, &metrics);
        let receipt =
            RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics).expect("admission");
        RoleSplitAdmissionV1::verify(&split, &receipt, &profile, &metrics).expect("replay");
        assert_eq!(receipt.evidence.authority, AuthorityPosture::DENY_ALL);
        assert_ne!(
            receipt.evidence.candidate_artifact_digest,
            split.parent_bundle_digest
        );
    }

    #[test]
    fn admission_rejects_candidate_parent_reuse() {
        let split = split();
        let profile = profile();
        let metrics = metrics(&split, &profile);
        let mut evidence = evidence(&split, &profile, &metrics);
        evidence.candidate_artifact_digest = split.parent_bundle_digest;
        assert_eq!(
            RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics),
            Err(RoleSplitAdmissionErrorV1::CandidateEqualsParent)
        );
    }

    #[test]
    fn admission_rejects_future_window_mismatch() {
        let split = split();
        let profile = profile();
        let metrics = metrics(&split, &profile);
        let mut evidence = evidence(&split, &profile, &metrics);
        evidence.future_window_digest = digest(200);
        assert_eq!(
            RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics),
            Err(RoleSplitAdmissionErrorV1::FutureWindowMismatch)
        );
    }

    #[test]
    fn replay_rejects_incomplete_final_evaluation() {
        let mut split = split();
        let profile = profile();
        let metrics = metrics(&split, &profile);
        let evidence = evidence(&split, &profile, &metrics);
        let receipt =
            RoleSplitAdmissionV1::admit(&split, evidence, &profile, &metrics).expect("admission");
        split.evaluation.evaluation_receipt_digest = Digest32::ZERO;
        assert!(matches!(
            RoleSplitAdmissionV1::verify(&split, &receipt, &profile, &metrics),
            Err(RoleSplitAdmissionErrorV1::Split(_))
        ));
    }
}
