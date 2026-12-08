//! Shadow-only NDU/Merton resource portfolio adapter.
//!
//! This module consumes already priced prompt candidates and a separately
//! bound action-risk profile. It performs a deterministic long-only selection
//! with resource limits and pairwise covariance penalties. It does not widen
//! the registered Prompt V1 receipts, authenticate an evaluator, dispatch a
//! model, or grant activation authority.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::canonical::PricedPromptCandidatesV1;

#[path = "resource_portfolio_profile.rs"]
mod profile;
pub use profile::canonical_action_risk_profile_digest;
pub use profile::validate_action_risk_profile_v1;

pub const MAX_ACTIONS_V1: usize = 32;
pub const MAX_COVARIANCE_EDGES_V1: usize = (MAX_ACTIONS_V1 * (MAX_ACTIONS_V1 - 1)) / 2;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CovarianceMissingPolicyV1 {
    RejectMissing,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResourceCostBasisV1 {
    /// Prompt pricing has already charged registered token/latency costs. The
    /// resource vector is used for incremental budget admission only.
    IncrementalOnly,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ActionRiskPolicyV1 {
    pub risk_aversion_q32: FixedQ32,
    pub downside_weight_q32: FixedQ32,
    pub max_abs_covariance_q32: FixedQ32,
    pub missing_policy: CovarianceMissingPolicyV1,
    pub cost_basis: ResourceCostBasisV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ActionRiskEntryV1 {
    pub action_id: StableId,
    pub variance_q32: FixedQ32,
    pub support_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ActionCovarianceEntryV1 {
    pub left_action_id: StableId,
    pub right_action_id: StableId,
    pub covariance_q32: FixedQ32,
    pub support_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ActionRiskProfileV1 {
    pub profile_id: StableId,
    pub objective_digest: Digest32,
    pub state_digest: Digest32,
    pub model_tuple_digest: Digest32,
    pub candidate_set_digest: Digest32,
    pub pricing_batch_digest: Digest32,
    pub baseline_id: StableId,
    pub valid_until_unix_ms: u64,
    pub policy: ActionRiskPolicyV1,
    pub entries: Vec<ActionRiskEntryV1>,
    pub covariance: Vec<ActionCovarianceEntryV1>,
    pub source_evidence_digest: Digest32,
    pub profile_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ResourceVectorV1 {
    pub tokens: u64,
    pub latency_micros: u64,
    pub cpu_micros: u64,
    pub gpu_micros: u64,
    pub memory_bytes: u64,
    pub io_bytes: u64,
}

impl ResourceVectorV1 {
    fn checked_add(self, other: Self) -> Result<Self, ResourcePortfolioError> {
        Ok(Self {
            tokens: self
                .tokens
                .checked_add(other.tokens)
                .ok_or(ResourcePortfolioError::Arithmetic)?,
            latency_micros: self
                .latency_micros
                .checked_add(other.latency_micros)
                .ok_or(ResourcePortfolioError::Arithmetic)?,
            cpu_micros: self
                .cpu_micros
                .checked_add(other.cpu_micros)
                .ok_or(ResourcePortfolioError::Arithmetic)?,
            gpu_micros: self
                .gpu_micros
                .checked_add(other.gpu_micros)
                .ok_or(ResourcePortfolioError::Arithmetic)?,
            memory_bytes: self
                .memory_bytes
                .checked_add(other.memory_bytes)
                .ok_or(ResourcePortfolioError::Arithmetic)?,
            io_bytes: self
                .io_bytes
                .checked_add(other.io_bytes)
                .ok_or(ResourcePortfolioError::Arithmetic)?,
        })
    }

    fn within(self, limit: Self) -> bool {
        self.tokens <= limit.tokens
            && self.latency_micros <= limit.latency_micros
            && self.cpu_micros <= limit.cpu_micros
            && self.gpu_micros <= limit.gpu_micros
            && self.memory_bytes <= limit.memory_bytes
            && self.io_bytes <= limit.io_bytes
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResourceBudgetV1 {
    pub budget_id: StableId,
    pub limits: ResourceVectorV1,
    pub maximum_selected: usize,
    pub valid_until_unix_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResourceActionSpecV1 {
    pub action_id: StableId,
    pub factor_id: StableId,
    pub resources: ResourceVectorV1,
    pub admitted: bool,
    pub legal: bool,
    pub support_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResourcePortfolioInputV1 {
    pub objective_digest: Digest32,
    pub state_digest: Digest32,
    pub model_tuple_digest: Digest32,
    pub candidate_set_digest: Digest32,
    pub profile: ActionRiskProfileV1,
    pub pricing_batch_digest: Digest32,
    pub priced_candidates: PricedPromptCandidatesV1,
    pub actions: Vec<ResourceActionSpecV1>,
    pub budget: ResourceBudgetV1,
    pub now_unix_ms: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResourcePortfolioDispositionV1 {
    NoChange,
    Selected,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResourcePortfolioShadowProposalV1 {
    pub profile_digest: Digest32,
    pub budget_id: StableId,
    pub baseline_id: StableId,
    pub selected_action_ids: Vec<StableId>,
    pub aggregate_resources: ResourceVectorV1,
    pub covariance_risk_q32: FixedQ32,
    pub risk_adjusted_utility_q32: FixedQ32,
    pub disposition: ResourcePortfolioDispositionV1,
    pub proposal_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ResourcePortfolioError {
    UnsupportedProfile,
    EmptyDigest(&'static str),
    ProfileDigestMismatch,
    ProfileExpired,
    BudgetExpired,
    ScopeMismatch(&'static str),
    CandidateLimitExceeded,
    SelectionLimitExceeded,
    DuplicateAction(String),
    DuplicateRiskEntry(String),
    DuplicateCovariance(String, String),
    NonCanonicalCovariance,
    MissingRiskEntry(String),
    MissingCovariance(String, String),
    UnknownAction(String),
    UnknownFactor(String),
    PricingBatchMismatch,
    InvalidVariance(String),
    InvalidDownside(String),
    InvalidCovariance(String, String),
    InvalidSupport(&'static str),
    ResourceBudgetExceeded(String),
    Arithmetic,
}

impl fmt::Display for ResourcePortfolioError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ResourcePortfolioError {}

pub fn select_resource_portfolio_shadow_v1(
    input: ResourcePortfolioInputV1,
) -> Result<ResourcePortfolioShadowProposalV1, ResourcePortfolioError> {
    validate_action_risk_profile_v1(&input.profile, input.now_unix_ms)?;
    if input.budget.valid_until_unix_ms <= input.now_unix_ms {
        return Err(ResourcePortfolioError::BudgetExpired);
    }
    if input.budget.maximum_selected == 0 || input.budget.maximum_selected > MAX_ACTIONS_V1 {
        return Err(ResourcePortfolioError::SelectionLimitExceeded);
    }
    if input.objective_digest != input.profile.objective_digest {
        return Err(ResourcePortfolioError::ScopeMismatch("objective"));
    }
    if input.state_digest != input.profile.state_digest {
        return Err(ResourcePortfolioError::ScopeMismatch("state"));
    }
    if input.model_tuple_digest != input.profile.model_tuple_digest {
        return Err(ResourcePortfolioError::ScopeMismatch("model tuple"));
    }
    if input.priced_candidates.authority.grants_any() {
        return Err(ResourcePortfolioError::UnsupportedProfile);
    }
    if input.candidate_set_digest != input.profile.candidate_set_digest
        || input.pricing_batch_digest != input.profile.pricing_batch_digest
        || input.priced_candidates.pricing_set_digest != input.profile.pricing_batch_digest
        || input.priced_candidates.candidates.candidates_digest
            != input.profile.candidate_set_digest
        || input.priced_candidates.candidates.receipt.state_digest != input.state_digest
        || input.priced_candidates.candidates.model_tuple.digest() != input.model_tuple_digest
    {
        return Err(ResourcePortfolioError::PricingBatchMismatch);
    }
    if input.actions.is_empty() || input.actions.len() > MAX_ACTIONS_V1 {
        return Err(ResourcePortfolioError::CandidateLimitExceeded);
    }

    let mut actions = BTreeMap::new();
    for action in input.actions {
        if action.support_digest.is_zero() {
            return Err(ResourcePortfolioError::InvalidSupport("action"));
        }
        let action_id = action.action_id.clone();
        if actions.insert(action_id.clone(), action).is_some() {
            return Err(ResourcePortfolioError::DuplicateAction(
                action_id.to_string(),
            ));
        }
    }
    let mut prices = BTreeMap::new();
    for row in input.priced_candidates.rows {
        let price = row.pricing;
        if price.state_digest != input.state_digest {
            return Err(ResourcePortfolioError::ScopeMismatch("pricing state"));
        }
        if prices.insert(price.factor_id.clone(), price).is_some() {
            return Err(ResourcePortfolioError::UnknownFactor(
                "duplicate pricing factor".to_string(),
            ));
        }
    }
    if prices.len() != actions.len()
        || actions
            .values()
            .any(|action| !prices.contains_key(&action.factor_id))
    {
        return Err(ResourcePortfolioError::PricingBatchMismatch);
    }

    let variances: BTreeMap<StableId, FixedQ32> = input
        .profile
        .entries
        .iter()
        .map(|entry| (entry.action_id.clone(), entry.variance_q32))
        .collect();
    let covariance: BTreeMap<(StableId, StableId), FixedQ32> = input
        .profile
        .covariance
        .iter()
        .map(|edge| {
            (
                (edge.left_action_id.clone(), edge.right_action_id.clone()),
                edge.covariance_q32,
            )
        })
        .collect();
    for action in actions.values() {
        if !variances.contains_key(&action.action_id) {
            return Err(ResourcePortfolioError::MissingRiskEntry(
                action.action_id.to_string(),
            ));
        }
        if !prices.contains_key(&action.factor_id) {
            return Err(ResourcePortfolioError::UnknownFactor(
                action.factor_id.to_string(),
            ));
        }
    }
    if input.profile.policy.missing_policy == CovarianceMissingPolicyV1::RejectMissing {
        for left in actions.keys() {
            for right in actions.keys() {
                if left >= right {
                    continue;
                }
                if !covariance.contains_key(&(left.clone(), right.clone())) {
                    return Err(ResourcePortfolioError::MissingCovariance(
                        left.to_string(),
                        right.to_string(),
                    ));
                }
            }
        }
    }

    let risk_aversion = input.profile.policy.risk_aversion_q32;
    let downside_weight = input.profile.policy.downside_weight_q32;
    let mut ranked = Vec::with_capacity(actions.len());
    for action in actions.values() {
        let price = prices
            .get(&action.factor_id)
            .ok_or_else(|| ResourcePortfolioError::UnknownFactor(action.factor_id.to_string()))?;
        let variance = *variances.get(&action.action_id).ok_or_else(|| {
            ResourcePortfolioError::MissingRiskEntry(action.action_id.to_string())
        })?;
        let downside = downside_weight
            .checked_mul(price.downside_q32)
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        let risk = risk_aversion
            .checked_mul(variance)
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        let net = price
            .expected_utility_q32
            .checked_sub(downside)
            .and_then(|value| value.checked_sub(risk))
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        ranked.push((action.action_id.clone(), net));
    }
    ranked.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));

    let mut selected: Vec<StableId> = Vec::new();
    let mut aggregate = ResourceVectorV1::default();
    let mut variance_risk = FixedQ32::ZERO;
    let mut utility = FixedQ32::ZERO;
    for (action_id, base_net) in ranked {
        let action = actions
            .get(&action_id)
            .ok_or_else(|| ResourcePortfolioError::UnknownAction(action_id.to_string()))?;
        if !action.admitted || !action.legal || base_net <= FixedQ32::ZERO {
            continue;
        }
        if selected.len() >= input.budget.maximum_selected {
            break;
        }
        let next_resources = aggregate.checked_add(action.resources)?;
        if !next_resources.within(input.budget.limits) {
            continue;
        }
        let mut pair_covariance = FixedQ32::ZERO;
        for selected_id in &selected {
            let pair = if selected_id < &action_id {
                (selected_id.clone(), action_id.clone())
            } else {
                (action_id.clone(), selected_id.clone())
            };
            let pair_value = covariance.get(&pair).copied().ok_or_else(|| {
                ResourcePortfolioError::MissingCovariance(pair.0.to_string(), pair.1.to_string())
            })?;
            pair_covariance = pair_covariance
                .checked_add(pair_value)
                .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        }
        // The multiplier is a Q32 value; raw=2 would be sub-unit and erase the penalty.
        let pair_penalty = risk_aversion
            .checked_mul(pair_covariance)
            .and_then(|value| value.checked_mul(FixedQ32::from_raw(/*raw*/ 2_i64 << 32)))
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        let incremental = base_net
            .checked_sub(pair_penalty)
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        if incremental <= FixedQ32::ZERO {
            continue;
        }
        aggregate = next_resources;
        let covariance_increment = pair_covariance
            .checked_mul(FixedQ32::from_raw(/*raw*/ 2_i64 << 32))
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        variance_risk =
            variance_risk
                .checked_add(*variances.get(&action_id).ok_or_else(|| {
                    ResourcePortfolioError::MissingRiskEntry(action_id.to_string())
                })?)
                .and_then(|value| value.checked_add(covariance_increment))
                .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        utility = utility
            .checked_add(incremental)
            .map_err(|_| ResourcePortfolioError::Arithmetic)?;
        selected.push(action_id);
    }

    let disposition = if selected.is_empty() {
        ResourcePortfolioDispositionV1::NoChange
    } else {
        ResourcePortfolioDispositionV1::Selected
    };
    let proposal_digest = digest_proposal(
        &input.profile,
        &input.budget,
        &selected,
        aggregate,
        variance_risk,
        utility,
        disposition,
    );
    Ok(ResourcePortfolioShadowProposalV1 {
        profile_digest: input.profile.profile_digest,
        budget_id: input.budget.budget_id,
        baseline_id: input.profile.baseline_id,
        selected_action_ids: selected,
        aggregate_resources: aggregate,
        covariance_risk_q32: variance_risk,
        risk_adjusted_utility_q32: utility,
        disposition,
        proposal_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn digest_proposal(
    profile: &ActionRiskProfileV1,
    budget: &ResourceBudgetV1,
    selected: &[StableId],
    resources: ResourceVectorV1,
    covariance_risk: FixedQ32,
    utility: FixedQ32,
    disposition: ResourcePortfolioDispositionV1,
) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.resource-portfolio-shadow.v1\0".to_vec();
    push_digest(&mut bytes, profile.profile_digest);
    push_id(&mut bytes, &budget.budget_id);
    for id in selected {
        push_id(&mut bytes, id);
    }
    for value in [
        resources.tokens,
        resources.latency_micros,
        resources.cpu_micros,
        resources.gpu_micros,
        resources.memory_bytes,
        resources.io_bytes,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&covariance_risk.raw().to_be_bytes());
    bytes.extend_from_slice(&utility.raw().to_be_bytes());
    bytes.push(match disposition {
        ResourcePortfolioDispositionV1::NoChange => 0,
        ResourcePortfolioDispositionV1::Selected => 1,
    });
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

fn push_digest(bytes: &mut Vec<u8>, value: Digest32) {
    bytes.extend_from_slice(value.as_array());
}

#[cfg(test)]
#[path = "resource_portfolio_tests.rs"]
mod tests;
