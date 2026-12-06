//! Canonical binding and validation for bounded shadow risk profiles.

use std::collections::BTreeSet;

use super::ActionRiskProfileV1;
use super::CovarianceMissingPolicyV1;
use super::Digest32;
use super::FixedQ32;
use super::MAX_ACTIONS_V1;
use super::MAX_COVARIANCE_EDGES_V1;
use super::ResourceCostBasisV1;
use super::ResourcePortfolioError;
use super::StableId;
use super::push_digest;
use super::push_id;

pub fn canonical_action_risk_profile_digest(profile: &ActionRiskProfileV1) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.action-risk-profile.v1\0".to_vec();
    push_id(&mut bytes, &profile.profile_id);
    push_digest(&mut bytes, profile.objective_digest);
    push_digest(&mut bytes, profile.state_digest);
    push_digest(&mut bytes, profile.model_tuple_digest);
    push_digest(&mut bytes, profile.candidate_set_digest);
    push_digest(&mut bytes, profile.pricing_batch_digest);
    push_id(&mut bytes, &profile.baseline_id);
    bytes.extend_from_slice(&profile.valid_until_unix_ms.to_be_bytes());
    bytes.extend_from_slice(&profile.policy.risk_aversion_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&profile.policy.downside_weight_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&profile.policy.max_abs_covariance_q32.raw().to_be_bytes());
    bytes.push(match profile.policy.missing_policy {
        CovarianceMissingPolicyV1::RejectMissing => 0,
    });
    bytes.push(match profile.policy.cost_basis {
        ResourceCostBasisV1::IncrementalOnly => 0,
    });
    for entry in &profile.entries {
        push_id(&mut bytes, &entry.action_id);
        bytes.extend_from_slice(&entry.variance_q32.raw().to_be_bytes());
        push_digest(&mut bytes, entry.support_digest);
    }
    for edge in &profile.covariance {
        push_id(&mut bytes, &edge.left_action_id);
        push_id(&mut bytes, &edge.right_action_id);
        bytes.extend_from_slice(&edge.covariance_q32.raw().to_be_bytes());
        push_digest(&mut bytes, edge.support_digest);
    }
    push_digest(&mut bytes, profile.source_evidence_digest);
    Digest32::of_bytes(&bytes)
}

pub fn validate_action_risk_profile_v1(
    profile: &ActionRiskProfileV1,
    now_unix_ms: u64,
) -> Result<(), ResourcePortfolioError> {
    if profile.valid_until_unix_ms <= now_unix_ms {
        return Err(ResourcePortfolioError::ProfileExpired);
    }
    for (name, digest) in [
        ("objective", profile.objective_digest),
        ("state", profile.state_digest),
        ("model tuple", profile.model_tuple_digest),
        ("candidate set", profile.candidate_set_digest),
        ("pricing batch", profile.pricing_batch_digest),
        ("source evidence", profile.source_evidence_digest),
        ("profile", profile.profile_digest),
    ] {
        if digest.is_zero() {
            return Err(ResourcePortfolioError::EmptyDigest(name));
        }
    }
    if profile.policy.risk_aversion_q32 < FixedQ32::ZERO
        || profile.policy.downside_weight_q32 < FixedQ32::ZERO
        || profile.policy.max_abs_covariance_q32 < FixedQ32::ZERO
    {
        return Err(ResourcePortfolioError::UnsupportedProfile);
    }
    if profile.entries.is_empty() || profile.entries.len() > MAX_ACTIONS_V1 {
        return Err(ResourcePortfolioError::CandidateLimitExceeded);
    }
    if profile.covariance.len() > MAX_COVARIANCE_EDGES_V1 {
        return Err(ResourcePortfolioError::CandidateLimitExceeded);
    }
    let mut previous: Option<&StableId> = None;
    let mut action_ids = BTreeSet::new();
    for entry in &profile.entries {
        if previous.is_some_and(|prior| prior >= &entry.action_id) {
            return Err(ResourcePortfolioError::DuplicateRiskEntry(
                entry.action_id.to_string(),
            ));
        }
        previous = Some(&entry.action_id);
        if !action_ids.insert(entry.action_id.clone()) {
            return Err(ResourcePortfolioError::DuplicateRiskEntry(
                entry.action_id.to_string(),
            ));
        }
        if entry.variance_q32 < FixedQ32::ZERO {
            return Err(ResourcePortfolioError::InvalidVariance(
                entry.action_id.to_string(),
            ));
        }
        if entry.support_digest.is_zero() {
            return Err(ResourcePortfolioError::InvalidSupport("risk entry"));
        }
    }
    let mut previous_edge: Option<(&StableId, &StableId)> = None;
    for edge in &profile.covariance {
        if edge.left_action_id >= edge.right_action_id {
            return Err(ResourcePortfolioError::NonCanonicalCovariance);
        }
        if !action_ids.contains(&edge.left_action_id) || !action_ids.contains(&edge.right_action_id)
        {
            return Err(ResourcePortfolioError::UnknownAction(format!(
                "{}:{}",
                edge.left_action_id, edge.right_action_id
            )));
        }
        let pair = (&edge.left_action_id, &edge.right_action_id);
        if previous_edge.is_some_and(|prior| prior >= pair) {
            return Err(ResourcePortfolioError::DuplicateCovariance(
                edge.left_action_id.to_string(),
                edge.right_action_id.to_string(),
            ));
        }
        previous_edge = Some(pair);
        if edge.covariance_q32.raw().unsigned_abs()
            > profile.policy.max_abs_covariance_q32.raw().unsigned_abs()
        {
            return Err(ResourcePortfolioError::InvalidCovariance(
                edge.left_action_id.to_string(),
                edge.right_action_id.to_string(),
            ));
        }
        if edge.support_digest.is_zero() {
            return Err(ResourcePortfolioError::InvalidSupport("covariance"));
        }
    }
    if canonical_action_risk_profile_digest(profile) != profile.profile_digest {
        return Err(ResourcePortfolioError::ProfileDigestMismatch);
    }
    Ok(())
}
