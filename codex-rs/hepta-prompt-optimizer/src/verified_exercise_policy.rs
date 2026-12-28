//! Explicit exercise policy over the existing V2 admission surface.

use codex_hepta_kg::KnowledgeGenerationV2;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_prompt_registry::PromptModelTupleV2;
use codex_hepta_prompt_registry::PromptRegistry;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::canonical::PromptDecisionBoundaryV1;
use crate::canonical::PromptExerciseActionV1;
use crate::canonical::PromptExerciseDecisionV1;
use crate::canonical::PromptExerciseRequestV1;

use super::VerifiedAuditedPromptPortfolioV3;
use super::VerifiedPromptErrorV2;
use super::VerifiedSelectedPromptPortfolioV2;
use super::exercise_admitted_portfolio;
use super::require_digest;
use super::validate_selected;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptExercisePolicyV1 {
    pub policy_id: StableId,
    pub objective_digest: Digest32,
    pub scope_digest: Digest32,
    pub model_tuple_digest: Digest32,
    pub allowed_boundaries: Vec<PromptDecisionBoundaryV1>,
    pub minimum_exercise_margin_q32: FixedQ32,
    pub valid_from_unix_ms: u64,
    pub valid_until_unix_ms: u64,
}

impl PromptExercisePolicyV1 {
    pub fn digest(&self) -> Result<Digest32, VerifiedPromptErrorV2> {
        require_digest("exercise policy objective", self.objective_digest)?;
        require_digest("exercise policy scope", self.scope_digest)?;
        require_digest("exercise policy model tuple", self.model_tuple_digest)?;
        if self.allowed_boundaries.is_empty()
            || self.minimum_exercise_margin_q32 < FixedQ32::ZERO
            || self.valid_from_unix_ms == 0
            || self.valid_until_unix_ms <= self.valid_from_unix_ms
        {
            return Err(VerifiedPromptErrorV2::Corrupt(
                "invalid exercise policy".to_owned(),
            ));
        }
        let mut previous = None;
        for boundary in &self.allowed_boundaries {
            let code = boundary_code(*boundary);
            if previous.is_some_and(|value| value >= code) {
                return Err(VerifiedPromptErrorV2::NonCanonicalOrder(
                    "exercise policy boundaries",
                ));
            }
            previous = Some(code);
        }
        let mut bytes = b"hepta.prompt-optimizer.exercise-policy.v2".to_vec();
        let policy_id = self.policy_id.as_str().as_bytes();
        bytes.extend_from_slice(
            &u64::try_from(policy_id.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
        bytes.extend_from_slice(policy_id);
        for digest in [
            self.objective_digest,
            self.scope_digest,
            self.model_tuple_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(
            &u64::try_from(self.allowed_boundaries.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
        for boundary in &self.allowed_boundaries {
            bytes.push(boundary_code(*boundary));
        }
        bytes.extend_from_slice(&self.minimum_exercise_margin_q32.raw().to_be_bytes());
        bytes.extend_from_slice(&self.valid_from_unix_ms.to_be_bytes());
        bytes.extend_from_slice(&self.valid_until_unix_ms.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// The live graph and trust context come from their owners, not request digests.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptExercisePolicyRequestV2 {
    pub decision_boundary: PromptDecisionBoundaryV1,
    pub current_state_digest: Digest32,
    pub generation_vector_digest: Digest32,
    pub model_tuple: PromptModelTupleV2,
    pub now_unix_ms: u64,
    pub wait_value_q32: FixedQ32,
    pub wait_value_evidence_digest: Digest32,
    pub policy: PromptExercisePolicyV1,
}

/// Policy and currentness evidence; this record grants no execution authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptExerciseAuditV2 {
    pub portfolio_verification_digest: Digest32,
    pub policy_digest: Digest32,
    pub trust_digest: Digest32,
    pub authority_epoch: u64,
    pub graph_generation_digest: Digest32,
    pub graph_source_snapshot_digest: Digest32,
    pub graph_profile_digest: Digest32,
    pub wait_value_evidence_digest: Digest32,
    pub checked_at_unix_ms: u64,
    pub audit_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerifiedPromptExerciseDecisionV2 {
    value: PromptExerciseDecisionV1,
    audit: PromptExerciseAuditV2,
    portfolio_receipt_digest: Digest32,
    verification_digest: Digest32,
}

impl VerifiedPromptExerciseDecisionV2 {
    #[must_use]
    pub fn canonical(&self) -> &PromptExerciseDecisionV1 {
        &self.value
    }

    #[must_use]
    pub fn audit(&self) -> &PromptExerciseAuditV2 {
        &self.audit
    }

    #[must_use]
    pub const fn verification_digest(&self) -> Digest32 {
        self.verification_digest
    }

    pub fn validate_seal(&self) -> Result<(), VerifiedPromptErrorV2> {
        if self.value.authority.grants_any() {
            return Err(VerifiedPromptErrorV2::AuthorityEscalation);
        }
        if self.value.policy_digest != self.audit.policy_digest
            || self.value.receipt_digest
                != crate::canonical::digest_exercise_receipt(
                    &self.value.factor_or_portfolio_id,
                    self.value.decision_boundary,
                    self.value.exercise_now_value_q32,
                    self.value.wait_value_q32,
                    self.value.decision,
                    self.value.policy_digest,
                    self.portfolio_receipt_digest,
                )
            || self.audit.audit_digest != exercise_audit_digest(&self.audit)
            || self.verification_digest
                != exercise_verification_digest(self.value.receipt_digest, self.audit.audit_digest)
        {
            return Err(VerifiedPromptErrorV2::DigestMismatch(
                "exercise policy seal",
            ));
        }
        Ok(())
    }
}

/// Apply the explicit policy after preserving every current V2 admission check.
/// The returned canonical receipt keeps its existing V1 transport format.
pub fn exercise_verified_portfolio_with_policy_v2(
    registry: &PromptRegistry,
    portfolio: &VerifiedSelectedPromptPortfolioV2,
    graph: &KnowledgeGenerationV2,
    verifier: &LearningEvidenceVerifierV1,
    request: PromptExercisePolicyRequestV2,
) -> Result<VerifiedPromptExerciseDecisionV2, VerifiedPromptErrorV2> {
    exercise_portfolio_with_policy(
        registry,
        PolicyPortfolio::Default(portfolio),
        graph,
        verifier,
        request,
    )
}

/// Apply the same current-owner checks to the independently sealed source policy.
pub fn exercise_audited_portfolio_with_policy_v3(
    registry: &PromptRegistry,
    portfolio: &VerifiedAuditedPromptPortfolioV3,
    graph: &KnowledgeGenerationV2,
    verifier: &LearningEvidenceVerifierV1,
    request: PromptExercisePolicyRequestV2,
) -> Result<VerifiedPromptExerciseDecisionV2, VerifiedPromptErrorV2> {
    exercise_portfolio_with_policy(
        registry,
        PolicyPortfolio::Source(portfolio),
        graph,
        verifier,
        request,
    )
}

#[derive(Clone, Copy)]
enum PolicyPortfolio<'a> {
    Default(&'a VerifiedSelectedPromptPortfolioV2),
    Source(&'a VerifiedAuditedPromptPortfolioV3),
}

fn exercise_portfolio_with_policy(
    registry: &PromptRegistry,
    portfolio: PolicyPortfolio<'_>,
    graph: &KnowledgeGenerationV2,
    verifier: &LearningEvidenceVerifierV1,
    request: PromptExercisePolicyRequestV2,
) -> Result<VerifiedPromptExerciseDecisionV2, VerifiedPromptErrorV2> {
    let policy_digest = request.policy.digest()?;
    require_digest("wait-value evidence", request.wait_value_evidence_digest)?;
    let (selected, context) = match portfolio {
        PolicyPortfolio::Default(value) => (value.canonical(), value.context()),
        PolicyPortfolio::Source(value) => (value.canonical(), value.context()),
    };
    if request.now_unix_ms < request.policy.valid_from_unix_ms
        || request.now_unix_ms >= request.policy.valid_until_unix_ms
        || !request
            .policy
            .allowed_boundaries
            .contains(&request.decision_boundary)
        || request.policy.objective_digest != context.objective_digest
        || request.policy.scope_digest != context.scope_digest
        || request.policy.model_tuple_digest != context.model_tuple_digest
        || request.current_state_digest != context.state_digest
        || request.generation_vector_digest != context.generation_vector_digest
        || request.model_tuple != selected.model_tuple
        || request.model_tuple.digest() != context.model_tuple_digest
    {
        return Err(VerifiedPromptErrorV2::Stale);
    }
    let exercise_threshold = request
        .wait_value_q32
        .checked_add(request.policy.minimum_exercise_margin_q32)
        .map_err(|_| VerifiedPromptErrorV2::Arithmetic)?;
    match portfolio {
        PolicyPortfolio::Default(value) => validate_selected(value.canonical(), value.context())?,
        PolicyPortfolio::Source(value) => value.validate_seal()?,
    }
    let mut value = exercise_admitted_portfolio(
        registry,
        selected,
        context,
        graph,
        verifier,
        PromptExerciseRequestV1 {
            decision_boundary: request.decision_boundary,
            current_state_digest: request.current_state_digest,
            generation_vector_digest: request.generation_vector_digest,
            model_tuple: request.model_tuple,
            now_unix_ms: request.now_unix_ms,
            wait_value_q32: request.wait_value_q32,
            policy_digest,
        },
    )?;
    if value.decision == PromptExerciseActionV1::Exercise
        && value.exercise_now_value_q32 <= exercise_threshold
    {
        value.decision = PromptExerciseActionV1::Wait;
        value.receipt_digest = crate::canonical::digest_exercise_receipt(
            &value.factor_or_portfolio_id,
            value.decision_boundary,
            value.exercise_now_value_q32,
            value.wait_value_q32,
            value.decision,
            value.policy_digest,
            selected.receipt.receipt_digest,
        );
    }
    let mut context_bytes = b"hepta.prompt-optimizer.exercise-portfolio-context.v2".to_vec();
    for digest in [
        context.selected_portfolio_digest,
        context.candidate_set_digest,
        context.pricing_set_digest,
        context.registry_snapshot_digest,
        context.generation_vector_digest,
        context.model_tuple_digest,
        context.graph_generation_digest,
        context.objective_digest,
        context.state_digest,
        context.scope_digest,
        context.trust_digest,
        context.evidence_lineage_digest,
    ] {
        context_bytes.extend_from_slice(digest.as_array());
    }
    context_bytes.extend_from_slice(&context.authority_epoch.to_be_bytes());
    context_bytes.extend_from_slice(&context.valid_until_unix_ms.to_be_bytes());
    let mut audit = PromptExerciseAuditV2 {
        portfolio_verification_digest: Digest32::of_bytes(&context_bytes),
        policy_digest,
        trust_digest: verifier.trust_digest(),
        authority_epoch: verifier.authority_epoch(),
        graph_generation_digest: graph.generation_digest,
        graph_source_snapshot_digest: graph.source_snapshot_digest,
        graph_profile_digest: graph.graph_profile_digest,
        wait_value_evidence_digest: request.wait_value_evidence_digest,
        checked_at_unix_ms: request.now_unix_ms,
        audit_digest: Digest32::ZERO,
    };
    audit.audit_digest = exercise_audit_digest(&audit);
    let result = VerifiedPromptExerciseDecisionV2 {
        verification_digest: exercise_verification_digest(value.receipt_digest, audit.audit_digest),
        value,
        audit,
        portfolio_receipt_digest: selected.receipt.receipt_digest,
    };
    result.validate_seal()?;
    Ok(result)
}

fn exercise_audit_digest(audit: &PromptExerciseAuditV2) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.exercise-audit.v2".to_vec();
    for digest in [
        audit.portfolio_verification_digest,
        audit.policy_digest,
        audit.trust_digest,
        audit.graph_generation_digest,
        audit.graph_source_snapshot_digest,
        audit.graph_profile_digest,
        audit.wait_value_evidence_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&audit.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&audit.checked_at_unix_ms.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn exercise_verification_digest(receipt_digest: Digest32, audit_digest: Digest32) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.verified-exercise.v2".to_vec();
    bytes.extend_from_slice(receipt_digest.as_array());
    bytes.extend_from_slice(audit_digest.as_array());
    Digest32::of_bytes(&bytes)
}

const fn boundary_code(value: PromptDecisionBoundaryV1) -> u8 {
    match value {
        PromptDecisionBoundaryV1::RequestAccepted => 0,
        PromptDecisionBoundaryV1::ObjectiveCompiled => 1,
        PromptDecisionBoundaryV1::BeforePlanning => 2,
        PromptDecisionBoundaryV1::BeforeCandidateGeneration => 3,
        PromptDecisionBoundaryV1::BeforeModelOrToolDispatch => 4,
        PromptDecisionBoundaryV1::AfterObservation => 5,
        PromptDecisionBoundaryV1::AfterFailureOrUncertaintySpike => 6,
        PromptDecisionBoundaryV1::BeforeIrreversibleMutation => 7,
        PromptDecisionBoundaryV1::BeforeVerification => 8,
        PromptDecisionBoundaryV1::BeforeFinalResponse => 9,
        PromptDecisionBoundaryV1::BeforeCompactOrHandoff => 10,
    }
}
