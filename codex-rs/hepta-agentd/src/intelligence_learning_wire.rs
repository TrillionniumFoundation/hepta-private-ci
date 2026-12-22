//! Complete original signed payload codec; no evidence is refreshed here.
use super::AgentdIntelligenceDecisionAppendV1;
use super::AgentdIntelligenceLearningErrorV1;
use super::AgentdIntelligenceOutcomeAppendV1;
use super::Command;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::str::FromStr;

#[path = "intelligence_policy_wire.rs"]
mod policy;

fn parse_id(value: &str) -> Result<StableId, AgentdIntelligenceLearningErrorV1> {
    StableId::new(value.to_string()).map_err(|_| AgentdIntelligenceLearningErrorV1::Binding)
}

fn parse_digest(value: &str) -> Result<Digest32, AgentdIntelligenceLearningErrorV1> {
    let value =
        Digest32::from_str(value).map_err(|_| AgentdIntelligenceLearningErrorV1::Binding)?;
    if value.is_zero() {
        return Err(AgentdIntelligenceLearningErrorV1::Binding);
    }
    Ok(value)
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum LearningCommandWireV1 {
    PolicyDecision(policy::PolicyDecisionWireV1),
    Decision {
        expected_predecessor: String,
        run_id: String,
        run_snapshot_digest: String,
        decision_digest: String,
        decision: DecisionWireV1,
        evidence: EvidenceWireV1,
    },
    Outcome {
        expected_predecessor: String,
        run_id: String,
        run_snapshot_digest: String,
        decision_digest: String,
        selected_candidate_id: String,
        outcome: OutcomeWireV1,
        evidence: EvidenceWireV1,
    },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct DecisionWireV1 {
    record_id: String,
    episode_id: String,
    run_snapshot_digest: String,
    objective_digest: String,
    policy_digest: String,
    candidate_ids: Vec<String>,
    selected_candidate_id: String,
    selected_propensity: u64,
    completeness: CompletenessWireV1,
    support_digest: String,
}

impl From<&ProductionDecisionV2> for DecisionWireV1 {
    fn from(value: &ProductionDecisionV2) -> Self {
        Self {
            record_id: value.record_id.to_string(),
            episode_id: value.episode_id.to_string(),
            run_snapshot_digest: value.run_snapshot_digest.to_string(),
            objective_digest: value.objective_digest.to_string(),
            policy_digest: value.policy_digest.to_string(),
            candidate_ids: value
                .candidate_ids
                .iter()
                .map(ToString::to_string)
                .collect(),
            selected_candidate_id: value.selected_candidate_id.to_string(),
            selected_propensity: value.selected_propensity.raw(),
            completeness: CompletenessWireV1::from(&value.completeness),
            support_digest: value.support_digest.to_string(),
        }
    }
}

impl TryFrom<DecisionWireV1> for ProductionDecisionV2 {
    type Error = AgentdIntelligenceLearningErrorV1;

    fn try_from(value: DecisionWireV1) -> Result<Self, Self::Error> {
        Ok(Self {
            record_id: parse_id(&value.record_id)?,
            episode_id: parse_id(&value.episode_id)?,
            run_snapshot_digest: parse_digest(&value.run_snapshot_digest)?,
            objective_digest: parse_digest(&value.objective_digest)?,
            policy_digest: parse_digest(&value.policy_digest)?,
            candidate_ids: value
                .candidate_ids
                .iter()
                .map(|value| parse_id(value))
                .collect::<Result<Vec<_>, _>>()?,
            selected_candidate_id: parse_id(&value.selected_candidate_id)?,
            selected_propensity: ProbabilityQ32::from_raw(value.selected_propensity)
                .map_err(|_| AgentdIntelligenceLearningErrorV1::Binding)?,
            completeness: value.completeness.try_into()?,
            support_digest: parse_digest(&value.support_digest)?,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct CompletenessWireV1 {
    set_id: String,
    state_digest: String,
    generator_id: String,
    generator_code_digest: String,
    grammar_digest: String,
    hard_filter_digest: String,
    truncation_digest: String,
    candidates_digest: String,
    candidate_count: u32,
    omitted_count_bound: u32,
    canonical_order_digest: String,
    complete_for_generator: bool,
}

impl From<&CandidateSetCompletenessReceiptV1> for CompletenessWireV1 {
    fn from(value: &CandidateSetCompletenessReceiptV1) -> Self {
        Self {
            set_id: value.set_id.to_string(),
            state_digest: value.state_digest.to_string(),
            generator_id: value.generator_id.to_string(),
            generator_code_digest: value.generator_code_digest.to_string(),
            grammar_digest: value.grammar_digest.to_string(),
            hard_filter_digest: value.hard_filter_digest.to_string(),
            truncation_digest: value.truncation_digest.to_string(),
            candidates_digest: value.candidates_digest.to_string(),
            candidate_count: value.candidate_count,
            omitted_count_bound: value.omitted_count_bound,
            canonical_order_digest: value.canonical_order_digest.to_string(),
            complete_for_generator: value.complete_for_generator,
        }
    }
}

impl TryFrom<CompletenessWireV1> for CandidateSetCompletenessReceiptV1 {
    type Error = AgentdIntelligenceLearningErrorV1;

    fn try_from(value: CompletenessWireV1) -> Result<Self, Self::Error> {
        Ok(Self {
            set_id: parse_id(&value.set_id)?,
            state_digest: parse_digest(&value.state_digest)?,
            generator_id: parse_id(&value.generator_id)?,
            generator_code_digest: parse_digest(&value.generator_code_digest)?,
            grammar_digest: parse_digest(&value.grammar_digest)?,
            hard_filter_digest: parse_digest(&value.hard_filter_digest)?,
            truncation_digest: parse_digest(&value.truncation_digest)?,
            candidates_digest: parse_digest(&value.candidates_digest)?,
            candidate_count: value.candidate_count,
            omitted_count_bound: value.omitted_count_bound,
            canonical_order_digest: parse_digest(&value.canonical_order_digest)?,
            complete_for_generator: value.complete_for_generator,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct EvidenceWireV1 {
    evidence_id: String,
    principal_id: String,
    role: String,
    trust_digest: String,
    scope_digest: String,
    objective_digest: String,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: String,
    signature: Vec<u8>,
}

impl From<&SignedLearningEvidenceV1> for EvidenceWireV1 {
    fn from(value: &SignedLearningEvidenceV1) -> Self {
        Self {
            evidence_id: value.evidence_id.to_string(),
            principal_id: value.principal_id.to_string(),
            role: role_name(value.role).to_string(),
            trust_digest: value.trust_digest.to_string(),
            scope_digest: value.scope_digest.to_string(),
            objective_digest: value.objective_digest.to_string(),
            authority_epoch: value.authority_epoch,
            issued_at: value.issued_at,
            expires_at: value.expires_at,
            payload_digest: value.payload_digest.to_string(),
            signature: value.signature.to_vec(),
        }
    }
}

impl TryFrom<EvidenceWireV1> for SignedLearningEvidenceV1 {
    type Error = AgentdIntelligenceLearningErrorV1;

    fn try_from(value: EvidenceWireV1) -> Result<Self, Self::Error> {
        let signature: [u8; 64] = value
            .signature
            .try_into()
            .map_err(|_| AgentdIntelligenceLearningErrorV1::Binding)?;
        Ok(Self {
            evidence_id: parse_id(&value.evidence_id)?,
            principal_id: parse_id(&value.principal_id)?,
            role: parse_role(&value.role)?,
            trust_digest: parse_digest(&value.trust_digest)?,
            scope_digest: parse_digest(&value.scope_digest)?,
            objective_digest: parse_digest(&value.objective_digest)?,
            authority_epoch: value.authority_epoch,
            issued_at: value.issued_at,
            expires_at: value.expires_at,
            payload_digest: parse_digest(&value.payload_digest)?,
            signature,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct PrincipalWireV1 {
    principal_id: String,
    credential_chain_digest: String,
    signing_key_digest: String,
    scope_digest: String,
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
}

impl From<&AuthenticatedPrincipalV1> for PrincipalWireV1 {
    fn from(value: &AuthenticatedPrincipalV1) -> Self {
        Self {
            principal_id: value.principal_id.to_string(),
            credential_chain_digest: value.credential_chain_digest.to_string(),
            signing_key_digest: value.signing_key_digest.to_string(),
            scope_digest: value.scope_digest.to_string(),
            authority_epoch: value.authority_epoch,
            authenticated_at: value.authenticated_at,
            expires_at: value.expires_at,
        }
    }
}

impl TryFrom<PrincipalWireV1> for AuthenticatedPrincipalV1 {
    type Error = AgentdIntelligenceLearningErrorV1;

    fn try_from(value: PrincipalWireV1) -> Result<Self, Self::Error> {
        Ok(Self {
            principal_id: parse_id(&value.principal_id)?,
            credential_chain_digest: parse_digest(&value.credential_chain_digest)?,
            signing_key_digest: parse_digest(&value.signing_key_digest)?,
            scope_digest: parse_digest(&value.scope_digest)?,
            authority_epoch: value.authority_epoch,
            authenticated_at: value.authenticated_at,
            expires_at: value.expires_at,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct OutcomeWireV1 {
    record_id: String,
    outcome_id: String,
    episode_id: String,
    observer: PrincipalWireV1,
    observed_at: Option<u64>,
    value: Option<i64>,
    unit_profile_digest: String,
    support_digest: String,
    latest_observable_at: u64,
    expected_delay_profile_digest: String,
    terminality: String,
    censoring_reason: Option<String>,
    correction_predecessor: Option<String>,
    finalized_at: Option<u64>,
}

impl From<&AuthenticatedOutcomeV1> for OutcomeWireV1 {
    fn from(value: &AuthenticatedOutcomeV1) -> Self {
        Self {
            record_id: value.record_id.to_string(),
            outcome_id: value.outcome_id.to_string(),
            episode_id: value.episode_id.to_string(),
            observer: PrincipalWireV1::from(&value.observer),
            observed_at: value.observed_at,
            value: value.value.map(FixedQ32::raw),
            unit_profile_digest: value.unit_profile_digest.to_string(),
            support_digest: value.support_digest.to_string(),
            latest_observable_at: value.watermark.latest_observable_at,
            expected_delay_profile_digest: value
                .watermark
                .expected_delay_profile_digest
                .to_string(),
            terminality: match value.watermark.terminality {
                OutcomeTerminalityV1::Pending => "pending",
                OutcomeTerminalityV1::Censored => "censored",
                OutcomeTerminalityV1::Terminal => "terminal",
            }
            .to_string(),
            censoring_reason: value
                .watermark
                .censoring_reason
                .as_ref()
                .map(ToString::to_string),
            correction_predecessor: value
                .watermark
                .correction_predecessor
                .as_ref()
                .map(ToString::to_string),
            finalized_at: value.watermark.finalized_at,
        }
    }
}

impl TryFrom<OutcomeWireV1> for AuthenticatedOutcomeV1 {
    type Error = AgentdIntelligenceLearningErrorV1;

    fn try_from(value: OutcomeWireV1) -> Result<Self, Self::Error> {
        Ok(Self {
            record_id: parse_id(&value.record_id)?,
            outcome_id: parse_id(&value.outcome_id)?,
            episode_id: parse_id(&value.episode_id)?,
            observer: value.observer.try_into()?,
            observed_at: value.observed_at,
            value: value.value.map(FixedQ32::from_raw),
            unit_profile_digest: parse_digest(&value.unit_profile_digest)?,
            support_digest: parse_digest(&value.support_digest)?,
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: value.latest_observable_at,
                expected_delay_profile_digest: parse_digest(&value.expected_delay_profile_digest)?,
                terminality: match value.terminality.as_str() {
                    "pending" => OutcomeTerminalityV1::Pending,
                    "censored" => OutcomeTerminalityV1::Censored,
                    "terminal" => OutcomeTerminalityV1::Terminal,
                    _ => return Err(AgentdIntelligenceLearningErrorV1::Binding),
                },
                censoring_reason: value
                    .censoring_reason
                    .as_deref()
                    .map(parse_id)
                    .transpose()?,
                correction_predecessor: value
                    .correction_predecessor
                    .as_deref()
                    .map(parse_id)
                    .transpose()?,
                finalized_at: value.finalized_at,
            },
        })
    }
}

fn role_name(role: LearningEvidenceRoleV1) -> &'static str {
    match role {
        LearningEvidenceRoleV1::Generator => "generator",
        LearningEvidenceRoleV1::Observer => "observer",
        LearningEvidenceRoleV1::Evaluator => "evaluator",
        LearningEvidenceRoleV1::CreditAllocator => "credit_allocator",
        LearningEvidenceRoleV1::UnlearningAuthority => "unlearning_authority",
        LearningEvidenceRoleV1::Selector => "selector",
    }
}

fn parse_role(value: &str) -> Result<LearningEvidenceRoleV1, AgentdIntelligenceLearningErrorV1> {
    match value {
        "generator" => Ok(LearningEvidenceRoleV1::Generator),
        "observer" => Ok(LearningEvidenceRoleV1::Observer),
        "evaluator" => Ok(LearningEvidenceRoleV1::Evaluator),
        "credit_allocator" => Ok(LearningEvidenceRoleV1::CreditAllocator),
        "unlearning_authority" => Ok(LearningEvidenceRoleV1::UnlearningAuthority),
        "selector" => Ok(LearningEvidenceRoleV1::Selector),
        _ => Err(AgentdIntelligenceLearningErrorV1::Binding),
    }
}

impl From<&Command> for LearningCommandWireV1 {
    fn from(command: &Command) -> Self {
        match command {
            Command::PolicyDecision {
                request,
                prepared_digest,
            } => Self::PolicyDecision(policy::PolicyDecisionWireV1::from((
                request.as_ref(),
                *prepared_digest,
            ))),
            Command::Decision(r) => Self::Decision {
                expected_predecessor: r.expected_predecessor.to_string(),
                run_id: r.run_id.to_string(),
                run_snapshot_digest: r.run_snapshot_digest.to_string(),
                decision_digest: r.decision_digest.to_string(),
                decision: DecisionWireV1::from(&r.decision),
                evidence: EvidenceWireV1::from(&r.evidence),
            },
            Command::Outcome(r) => Self::Outcome {
                expected_predecessor: r.expected_predecessor.to_string(),
                run_id: r.run_id.to_string(),
                run_snapshot_digest: r.run_snapshot_digest.to_string(),
                decision_digest: r.decision_digest.to_string(),
                selected_candidate_id: r.selected_candidate_id.to_string(),
                outcome: OutcomeWireV1::from(&r.outcome),
                evidence: EvidenceWireV1::from(&r.evidence),
            },
        }
    }
}

impl TryFrom<LearningCommandWireV1> for Command {
    type Error = AgentdIntelligenceLearningErrorV1;
    fn try_from(value: LearningCommandWireV1) -> Result<Self, Self::Error> {
        match value {
            LearningCommandWireV1::PolicyDecision(value) => value.into_command(),
            LearningCommandWireV1::Decision {
                expected_predecessor,
                run_id,
                run_snapshot_digest,
                decision_digest,
                decision,
                evidence,
            } => Ok(Self::Decision(Box::new(
                AgentdIntelligenceDecisionAppendV1 {
                    expected_predecessor: parse_predecessor(&expected_predecessor)?,
                    run_id: parse_id(&run_id)?,
                    run_snapshot_digest: parse_digest(&run_snapshot_digest)?,
                    decision_digest: parse_digest(&decision_digest)?,
                    decision: decision.try_into()?,
                    evidence: evidence.try_into()?,
                },
            ))),
            LearningCommandWireV1::Outcome {
                expected_predecessor,
                run_id,
                run_snapshot_digest,
                decision_digest,
                selected_candidate_id,
                outcome,
                evidence,
            } => Ok(Self::Outcome(Box::new(AgentdIntelligenceOutcomeAppendV1 {
                expected_predecessor: parse_predecessor(&expected_predecessor)?,
                run_id: parse_id(&run_id)?,
                run_snapshot_digest: parse_digest(&run_snapshot_digest)?,
                decision_digest: parse_digest(&decision_digest)?,
                selected_candidate_id: parse_id(&selected_candidate_id)?,
                outcome: outcome.try_into()?,
                evidence: evidence.try_into()?,
            }))),
        }
    }
}

fn parse_predecessor(value: &str) -> Result<Digest32, AgentdIntelligenceLearningErrorV1> {
    Digest32::from_str(value).map_err(|_| AgentdIntelligenceLearningErrorV1::Binding)
}
