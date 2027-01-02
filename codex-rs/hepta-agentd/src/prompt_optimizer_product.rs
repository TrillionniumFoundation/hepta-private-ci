//! Named product entry for the source policy and current Agentd prompt owners.
//!
//! The sealed V3 selector and explicit exercise policy are checked before the
//! existing compiler stages exact tokenizer-checked bytes. Terminal facts retain
//! the source branch's caller-owned in-memory ledger adapter; that adapter does
//! not publish through Agentd's durable production writer.

use std::fmt;

use codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_intelligence::PromptRegistryCompilationRequestV2;
use codex_hepta_intelligence::compile_prompt_registry_v2;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LearningLedger;
use codex_hepta_learning_ledger::PromptDeliveryLineageV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_prompt_optimizer::canonical::KnowledgeGenerationV2;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseActionV1;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptPortfolioRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptPricingPolicyV1;
use codex_hepta_prompt_optimizer::verified::ContextBoundPromptPairUtilityEvidenceV3;
use codex_hepta_prompt_optimizer::verified::ContextBoundPromptPricingEvidenceV3;
use codex_hepta_prompt_optimizer::verified::PromptExercisePolicyRequestV2;
use codex_hepta_prompt_optimizer::verified::VerifiedAuditedPromptPortfolioV3;
use codex_hepta_prompt_optimizer::verified::VerifiedPromptExerciseDecisionV2;
use codex_hepta_prompt_optimizer::verified::exercise_audited_portfolio_with_policy_v3;
use codex_hepta_prompt_optimizer::verified::price_context_bound_factors_v3;
use codex_hepta_prompt_optimizer::verified::select_context_bound_portfolio_with_audit_v3;
use codex_hepta_prompt_optimizer::verified::verify_enumerated_prompt_candidates_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdPromptPipelineError;
use super::AgentdPromptPipelineOwner;
use super::AgentdPromptRuntimeError;
use super::PromptRuntimeStageDisposition;

#[derive(Clone, Debug)]
pub struct AgentdCanonicalPromptProductRequestV2 {
    pub thread_id: String,
    pub turn_id: String,
    pub model: String,
    pub requested_deadline_ms: u64,
    pub enumeration: PromptEnumerationRequestV1,
    pub completeness: CandidateSetCompletenessReceiptV1,
    pub completeness_evidence: SignedLearningEvidenceV1,
    pub pricing_evidence: Vec<ContextBoundPromptPricingEvidenceV3>,
    pub pricing_policy: PromptPricingPolicyV1,
    pub graph: KnowledgeGenerationV2,
    pub pair_evidence: Vec<ContextBoundPromptPairUtilityEvidenceV3>,
    pub portfolio_request: PromptPortfolioRequestV1,
    pub exercise_request: PromptExercisePolicyRequestV2,
    pub compilation_request: PromptRegistryCompilationRequestV2,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdCanonicalPromptPreparedV2 {
    portfolio: VerifiedAuditedPromptPortfolioV3,
    exercise_request: PromptExercisePolicyRequestV2,
    exercise_decision: VerifiedPromptExerciseDecisionV2,
    pub compilation_id: StableId,
    pub portfolio_receipt_digest: Digest32,
    pub portfolio_verification_digest: Digest32,
    pub solver_audit_digest: Digest32,
    pub exercise_policy_digest: Digest32,
    pub exercise_receipt_digest: Digest32,
    pub exercise_verification_digest: Digest32,
    pub staged: PromptRuntimeStageDisposition,
    pub product_receipt_digest: Digest32,
}

impl AgentdCanonicalPromptPreparedV2 {
    pub fn portfolio(&self) -> &VerifiedAuditedPromptPortfolioV3 {
        &self.portfolio
    }

    pub fn exercise_request(&self) -> &PromptExercisePolicyRequestV2 {
        &self.exercise_request
    }

    pub fn exercise_decision(&self) -> &VerifiedPromptExerciseDecisionV2 {
        &self.exercise_decision
    }

    pub fn validate(&self) -> Result<(), AgentdCanonicalPromptProductError> {
        self.portfolio
            .validate_seal()
            .map_err(|_| AgentdCanonicalPromptProductError::Integrity)?;
        self.exercise_decision
            .validate_seal()
            .map_err(|_| AgentdCanonicalPromptProductError::Integrity)?;
        if self.portfolio_receipt_digest != self.portfolio.canonical().receipt.receipt_digest
            || self.portfolio_verification_digest != self.portfolio.verification_digest()
            || self.solver_audit_digest != self.portfolio.audit().audit_digest
            || self.exercise_policy_digest
                != self
                    .exercise_request
                    .policy
                    .digest()
                    .map_err(|_| AgentdCanonicalPromptProductError::Integrity)?
            || self.exercise_policy_digest != self.exercise_decision.canonical().policy_digest
            || self.exercise_receipt_digest != self.exercise_decision.canonical().receipt_digest
            || self.exercise_verification_digest != self.exercise_decision.verification_digest()
            || self.exercise_decision.canonical().decision != PromptExerciseActionV1::Exercise
            || self.exercise_decision.canonical().factor_or_portfolio_id
                != self.portfolio.canonical().receipt.portfolio_id
            || self.product_receipt_digest != self.compute_product_receipt_digest()
        {
            return Err(AgentdCanonicalPromptProductError::Integrity);
        }
        Ok(())
    }

    fn compute_product_receipt_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.agentd.canonical-prompt-product.v2".to_vec();
        let compilation_id = self.compilation_id.as_str().as_bytes();
        bytes.extend_from_slice(
            &u64::try_from(compilation_id.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
        bytes.extend_from_slice(compilation_id);
        for digest in [
            self.portfolio_receipt_digest,
            self.portfolio_verification_digest,
            self.solver_audit_digest,
            self.exercise_policy_digest,
            self.exercise_receipt_digest,
            self.exercise_verification_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(match self.staged {
            PromptRuntimeStageDisposition::Inserted => 0,
            PromptRuntimeStageDisposition::Unchanged => 1,
        });
        Digest32::of_bytes(&bytes)
    }
}

pub fn run_canonical_prompt_product_v2(
    owner: &AgentdPromptPipelineOwner,
    verifier: &LearningEvidenceVerifierV1,
    request: AgentdCanonicalPromptProductRequestV2,
    tokenizer: &impl ExactTokenizerV2,
) -> Result<AgentdCanonicalPromptPreparedV2, AgentdCanonicalPromptProductError> {
    let candidates = owner
        .enumerate_candidates(request.enumeration)
        .map_err(AgentdCanonicalPromptProductError::Pipeline)?;
    let candidates = verify_enumerated_prompt_candidates_v2(candidates)
        .map_err(|error| AgentdCanonicalPromptProductError::Optimizer(error.to_string()))?;
    let priced = price_context_bound_factors_v3(
        candidates,
        &request.completeness,
        &request.completeness_evidence,
        request.pricing_evidence,
        verifier,
        &request.pricing_policy,
        request.exercise_request.now_unix_ms,
    )
    .map_err(|error| AgentdCanonicalPromptProductError::Optimizer(error.to_string()))?;
    let portfolio = select_context_bound_portfolio_with_audit_v3(
        &priced,
        &request.graph,
        request.pair_evidence,
        verifier,
        request.portfolio_request,
        request.exercise_request.now_unix_ms,
    )
    .map_err(|error| AgentdCanonicalPromptProductError::Optimizer(error.to_string()))?;
    let compilation_id = request.compilation_request.compilation_id.clone();

    // Policy exercise, compilation and the actual stage share the registry lock.
    // Only the sealed V3 decision can permit this bridge to the existing compiler.
    let (staged, exercise_decision) = {
        let registry = owner.registry.lock().map_err(|_| {
            AgentdCanonicalPromptProductError::Pipeline(AgentdPromptPipelineError::StatePoisoned)
        })?;
        let current = registry.registry().map_err(|error| {
            AgentdCanonicalPromptProductError::Pipeline(AgentdPromptPipelineError::CandidateSource(
                error.to_string(),
            ))
        })?;
        let decision = exercise_audited_portfolio_with_policy_v3(
            current,
            &portfolio,
            &request.graph,
            verifier,
            request.exercise_request.clone(),
        )
        .map_err(|error| AgentdCanonicalPromptProductError::Optimizer(error.to_string()))?;
        if decision.canonical().decision != PromptExerciseActionV1::Exercise {
            return Err(AgentdCanonicalPromptProductError::ExerciseDeferred(
                Box::new(decision),
            ));
        }
        let exercise_request = PromptExerciseRequestV1 {
            decision_boundary: request.exercise_request.decision_boundary,
            current_state_digest: request.exercise_request.current_state_digest,
            generation_vector_digest: request.exercise_request.generation_vector_digest,
            model_tuple: request.exercise_request.model_tuple.clone(),
            now_unix_ms: request.exercise_request.now_unix_ms,
            wait_value_q32: request.exercise_request.wait_value_q32,
            policy_digest: decision.canonical().policy_digest,
        };
        let compiled = compile_prompt_registry_v2(
            &registry,
            portfolio.canonical(),
            &exercise_request,
            request.compilation_request,
            tokenizer,
        )
        .map_err(|error| {
            AgentdCanonicalPromptProductError::Pipeline(AgentdPromptPipelineError::Compilation(
                error.to_string(),
            ))
        })?;
        if compiled.exercise_receipt_digest != decision.canonical().receipt_digest {
            return Err(AgentdCanonicalPromptProductError::Integrity);
        }
        let staged = owner
            .runtime
            .stage_compiled_prompt_context(
                &request.thread_id,
                &request.turn_id,
                &request.model,
                request.requested_deadline_ms,
                &compiled,
            )
            .map_err(AgentdCanonicalPromptProductError::Runtime)?;
        (staged, decision)
    };
    let mut result = AgentdCanonicalPromptPreparedV2 {
        portfolio_receipt_digest: portfolio.canonical().receipt.receipt_digest,
        portfolio_verification_digest: portfolio.verification_digest(),
        solver_audit_digest: portfolio.audit().audit_digest,
        exercise_policy_digest: exercise_decision.canonical().policy_digest,
        exercise_receipt_digest: exercise_decision.canonical().receipt_digest,
        exercise_verification_digest: exercise_decision.verification_digest(),
        portfolio,
        exercise_request: request.exercise_request,
        exercise_decision,
        compilation_id,
        staged,
        product_receipt_digest: Digest32::ZERO,
    };
    result.product_receipt_digest = result.compute_product_receipt_digest();
    result.validate()?;
    Ok(result)
}

/// Retain the source terminal-fact adapter for a caller-owned in-memory ledger.
/// This is not an append through the durable production LedgerWriter.
pub fn append_canonical_prompt_terminal_v2(
    owner: &AgentdPromptPipelineOwner,
    prepared: &AgentdCanonicalPromptPreparedV2,
    attempt_id: &str,
    mut lineage: PromptDeliveryLineageV1,
    ledger: &mut LearningLedger,
) -> Result<AppendReceipt, AgentdCanonicalPromptProductError> {
    prepared.validate()?;
    let terminal = owner
        .runtime_owner()
        .terminal_record(attempt_id)
        .map_err(AgentdCanonicalPromptProductError::Runtime)?
        .ok_or_else(|| {
            AgentdCanonicalPromptProductError::TerminalUnavailable(attempt_id.to_owned())
        })?;
    if terminal.compilation_id != prepared.compilation_id {
        return Err(AgentdCanonicalPromptProductError::Integrity);
    }
    match terminal.outcome {
        PromptRuntimeTerminalOutcomeV1::NotDispatched => {
            return Err(AgentdCanonicalPromptProductError::NotDispatched(
                attempt_id.to_owned(),
            ));
        }
        PromptRuntimeTerminalOutcomeV1::Indeterminate => {
            return Err(AgentdCanonicalPromptProductError::Indeterminate(
                attempt_id.to_owned(),
            ));
        }
        PromptRuntimeTerminalOutcomeV1::Delivered | PromptRuntimeTerminalOutcomeV1::Rejected => {}
    }
    let observation = terminal.delivery_observation.ok_or_else(|| {
        AgentdCanonicalPromptProductError::TerminalUnavailable(attempt_id.to_owned())
    })?;
    lineage.portfolio_receipt_digest = prepared.portfolio_receipt_digest;
    ledger
        .append_runtime_prompt_delivery_v1(lineage, observation)
        .map_err(|error| AgentdCanonicalPromptProductError::Ledger(error.to_string()))
}

#[derive(Debug)]
pub enum AgentdCanonicalPromptProductError {
    Pipeline(AgentdPromptPipelineError),
    Runtime(AgentdPromptRuntimeError),
    Optimizer(String),
    Ledger(String),
    ExerciseDeferred(Box<VerifiedPromptExerciseDecisionV2>),
    TerminalUnavailable(String),
    NotDispatched(String),
    Indeterminate(String),
    Integrity,
}

impl fmt::Display for AgentdCanonicalPromptProductError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for AgentdCanonicalPromptProductError {}

#[cfg(test)]
#[path = "prompt_optimizer_product_tests.rs"]
mod tests;
