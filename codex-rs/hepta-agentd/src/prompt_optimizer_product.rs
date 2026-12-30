//! Agentd-owned product composition for the sealed prompt optimizer.
//!
//! This path composes the context-bound prompt product protocol with the
//! current registry compiler and its required exact tokenizer.
//! It authenticates and seals enumeration, pricing and graph evidence before
//! selecting a portfolio, revalidates trust/graph context at exercise time,
//! compiles exact registry bytes and stages them for the existing Codex dispatch
//! boundary. Terminal delivery remains runtime-owned and is appended to the
//! learning ledger only after a terminal physical-provider observation exists.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1;
use codex_hepta_intelligence::PromptRegistryCompilationRequestV2;
use codex_hepta_kg::KnowledgeGenerationV2;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LearningLedger;
use codex_hepta_learning_ledger::PromptDeliveryLineageV1;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseActionV1;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptPortfolioRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptPricingPolicyV1;
use codex_hepta_prompt_optimizer::verified::product::PromptCompletenessEvidenceV2;
use codex_hepta_prompt_optimizer::verified::product::PromptExerciseContextV2;
use codex_hepta_prompt_optimizer::verified::product::PromptExercisePolicyAuditV2;
use codex_hepta_prompt_optimizer::verified::product::PromptExercisePolicyBindingV2;
use codex_hepta_prompt_optimizer::verified::product::PromptPairUtilityEvidenceV2;
use codex_hepta_prompt_optimizer::verified::product::PromptPricingBoundPairUtilityEvidenceV2;
use codex_hepta_prompt_optimizer::verified::product::PromptPricingEvidenceV2;
use codex_hepta_prompt_optimizer::verified::product::VerifiedEnumeratedPromptCandidatesV2;
use codex_hepta_prompt_optimizer::verified::product::VerifiedPromptError;
use codex_hepta_prompt_optimizer::verified::product::VerifiedPromptPolicyExerciseDecisionV2;
use codex_hepta_prompt_optimizer::verified::product::price_factors_verified_v2;
use codex_hepta_prompt_optimizer::verified::product::select_portfolio_pricing_bound_v2;
use codex_hepta_prompt_optimizer::verified::product::select_portfolio_verified_v2;
use codex_hepta_prompt_optimizer::verified::product::verify_exercise_context_v2;
use codex_hepta_prompt_optimizer::verified::product::verify_exercise_policy_context_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdPromptPipelineOwner;
use crate::AgentdPromptRuntimeOwner;
use crate::PromptRuntimeStageDisposition;

/// Dispatch identity, deadline and exact tokenizer for one prompt compilation.
pub struct AgentdPromptProductTarget<'a, T: codex_hepta_context_compiler::ExactTokenizerV2> {
    pub thread_id: &'a str,
    pub turn_id: &'a str,
    pub model: &'a str,
    pub requested_deadline_ms: u64,
    pub tokenizer: &'a T,
}

#[derive(Clone, Debug)]
pub struct AgentdPromptOptimizationRequestV2 {
    pub enumeration: PromptEnumerationRequestV1,
    pub completeness: PromptCompletenessEvidenceV2,
    pub pricing_evidence: Vec<PromptPricingEvidenceV2>,
    pub pricing_policy: PromptPricingPolicyV1,
    pub graph: KnowledgeGenerationV2,
    pub pair_evidence: Vec<PromptPairUtilityEvidenceV2>,
    pub portfolio: PromptPortfolioRequestV1,
    pub exercise: PromptExerciseRequestV1,
    pub compilation: PromptRegistryCompilationRequestV2,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdPromptProductDispositionV2 {
    Staged(PromptRuntimeStageDisposition),
    NoIntervention,
    Wait,
    RejectStale,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdPromptProductReceiptV2 {
    pub candidate_receipt_digest: Digest32,
    pub pricing_set_digest: Digest32,
    pub portfolio_receipt_digest: Digest32,
    pub exercise_receipt_digest: Digest32,
    pub portfolio_audit_digest: Digest32,
    pub compilation_binding_id: StableId,
    pub disposition: AgentdPromptProductDispositionV2,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl AgentdPromptProductReceiptV2 {
    pub fn validate(&self) -> Result<(), AgentdPromptProductErrorV2> {
        for digest in [
            self.candidate_receipt_digest,
            self.pricing_set_digest,
            self.portfolio_receipt_digest,
            self.exercise_receipt_digest,
            self.portfolio_audit_digest,
            self.receipt_digest,
        ] {
            if digest.is_zero() {
                return Err(AgentdPromptProductErrorV2::Integrity);
            }
        }
        if self.compilation_binding_id.as_str().is_empty()
            || self.authority.grants_any()
            || self.receipt_digest != self.compute_receipt_digest()
        {
            return Err(AgentdPromptProductErrorV2::Integrity);
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_receipt_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.agentd.prompt-product-receipt.v2".to_vec();
        for digest in [
            self.candidate_receipt_digest,
            self.pricing_set_digest,
            self.portfolio_receipt_digest,
            self.exercise_receipt_digest,
            self.portfolio_audit_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        let compilation_id = self.compilation_binding_id.as_str().as_bytes();
        bytes.extend_from_slice(
            &u64::try_from(compilation_id.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
        bytes.extend_from_slice(compilation_id);
        match self.disposition {
            AgentdPromptProductDispositionV2::Staged(stage) => {
                bytes.push(/*value*/ 0);
                bytes.push(match stage {
                    PromptRuntimeStageDisposition::Inserted => 0,
                    PromptRuntimeStageDisposition::Unchanged => 1,
                });
            }
            AgentdPromptProductDispositionV2::NoIntervention => bytes.push(/*value*/ 1),
            AgentdPromptProductDispositionV2::Wait => bytes.push(/*value*/ 2),
            AgentdPromptProductDispositionV2::RejectStale => bytes.push(/*value*/ 3),
        }
        Digest32::of_bytes(&bytes)
    }
}

/// Product receipt whose compilation identity includes the complete explicit
/// exercise-policy audit. Fields remain sealed after the owning pipeline returns.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdPromptPolicyProductReceiptV2 {
    product: AgentdPromptProductReceiptV2,
    exercise: VerifiedPromptPolicyExerciseDecisionV2,
}

impl AgentdPromptPolicyProductReceiptV2 {
    #[must_use]
    pub fn product(&self) -> &AgentdPromptProductReceiptV2 {
        &self.product
    }

    #[must_use]
    pub fn exercise_audit(&self) -> &PromptExercisePolicyAuditV2 {
        self.exercise.audit()
    }

    pub fn validate(&self) -> Result<(), AgentdPromptProductErrorV2> {
        self.product.validate()?;
        self.exercise
            .validate()
            .map_err(AgentdPromptProductErrorV2::Optimizer)?;
        if self.product.exercise_receipt_digest != self.exercise.verification_digest()
            || self.product.portfolio_receipt_digest
                != self.exercise.audit().portfolio_receipt_digest
            || self.product.portfolio_audit_digest != self.exercise.audit().portfolio_audit_digest
            || self.product.compilation_binding_id
                != prompt_verified_compilation_id_v2(
                    self.product.candidate_receipt_digest,
                    self.product.pricing_set_digest,
                    self.product.portfolio_receipt_digest,
                    self.product.exercise_receipt_digest,
                    self.product.portfolio_audit_digest,
                )?
        {
            return Err(AgentdPromptProductErrorV2::Integrity);
        }
        Ok(())
    }
}

#[derive(Debug)]
pub enum AgentdPromptProductErrorV2 {
    InvalidProductBinding(&'static str),
    Optimizer(VerifiedPromptError),
    Pipeline(String),
    Runtime(String),
    TerminalNotObserved,
    TerminalNotFinal,
    Ledger(String),
    Integrity,
}

impl fmt::Display for AgentdPromptProductErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for AgentdPromptProductErrorV2 {}

/// Execute the complete authenticated prompt product path and stage its exact
/// bytes for the existing runtime.codex provider boundary.
pub fn optimize_compile_and_stage_prompt_v2(
    pipeline: &AgentdPromptPipelineOwner,
    verifier: &LearningEvidenceVerifierV1,
    target: AgentdPromptProductTarget<'_, impl codex_hepta_context_compiler::ExactTokenizerV2>,
    request: AgentdPromptOptimizationRequestV2,
) -> Result<AgentdPromptProductReceiptV2, AgentdPromptProductErrorV2> {
    optimize_compile_and_stage_prompt_with_policy_binding_v2(
        pipeline, verifier, target, request, /*policy*/ None,
        /*pricing_bound_pairs*/ None,
    )
    .map(|(receipt, _)| receipt)
}

/// Compose the same owning pipeline with an explicit exercise policy. The
/// requested compilation identity must include the sealed policy verification
/// digest returned by verify_exercise_policy_context_v2.
/// The request's unbound pair slot must be empty. Supply pair evidence and its
/// matching signed pricing-set binding through the explicit final argument.
pub fn optimize_compile_and_stage_prompt_with_policy_v2(
    pipeline: &AgentdPromptPipelineOwner,
    verifier: &LearningEvidenceVerifierV1,
    target: AgentdPromptProductTarget<'_, impl codex_hepta_context_compiler::ExactTokenizerV2>,
    request: AgentdPromptOptimizationRequestV2,
    policy: PromptExercisePolicyBindingV2,
    pricing_bound_pairs: Vec<PromptPricingBoundPairUtilityEvidenceV2>,
) -> Result<AgentdPromptPolicyProductReceiptV2, AgentdPromptProductErrorV2> {
    if !request.pair_evidence.is_empty() {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "use pricing-bound pair evidence",
        ));
    }
    let (product, exercise) = optimize_compile_and_stage_prompt_with_policy_binding_v2(
        pipeline,
        verifier,
        target,
        request,
        Some(policy),
        Some(pricing_bound_pairs),
    )?;
    let receipt = AgentdPromptPolicyProductReceiptV2 {
        product,
        exercise: exercise.ok_or(AgentdPromptProductErrorV2::Integrity)?,
    };
    receipt.validate()?;
    Ok(receipt)
}

fn optimize_compile_and_stage_prompt_with_policy_binding_v2(
    pipeline: &AgentdPromptPipelineOwner,
    verifier: &LearningEvidenceVerifierV1,
    target: AgentdPromptProductTarget<'_, impl codex_hepta_context_compiler::ExactTokenizerV2>,
    request: AgentdPromptOptimizationRequestV2,
    policy: Option<PromptExercisePolicyBindingV2>,
    pricing_bound_pairs: Option<Vec<PromptPricingBoundPairUtilityEvidenceV2>>,
) -> Result<
    (
        AgentdPromptProductReceiptV2,
        Option<VerifiedPromptPolicyExerciseDecisionV2>,
    ),
    AgentdPromptProductErrorV2,
> {
    validate_product_request(&request)?;
    let candidates = pipeline
        .enumerate_candidates(request.enumeration)
        .map_err(|error| AgentdPromptProductErrorV2::Pipeline(error.to_string()))?;
    let candidates = VerifiedEnumeratedPromptCandidatesV2::try_from_v1(candidates)
        .map_err(AgentdPromptProductErrorV2::Optimizer)?;
    let candidate_receipt_digest = candidates.receipt.receipt_digest;
    let priced = price_factors_verified_v2(
        candidates,
        request.completeness,
        request.pricing_evidence,
        verifier,
        &request.pricing_policy,
        request.exercise.now_unix_ms,
    )
    .map_err(AgentdPromptProductErrorV2::Optimizer)?;
    let pricing_set_digest = priced.pricing_set_digest;
    let portfolio = match pricing_bound_pairs {
        Some(pairs) => select_portfolio_pricing_bound_v2(
            &priced,
            &request.graph,
            pairs,
            verifier,
            request.portfolio,
            request.exercise.now_unix_ms,
        ),
        None => select_portfolio_verified_v2(
            &priced,
            &request.graph,
            request.pair_evidence,
            verifier,
            request.portfolio,
            request.exercise.now_unix_ms,
        ),
    }
    .map_err(AgentdPromptProductErrorV2::Optimizer)?;
    let exercise_context = PromptExerciseContextV2 {
        request: request.exercise,
        current_graph_generation_digest: request.graph.generation_digest,
        current_trust_digest: verifier.trust_digest(),
        current_scope_digest: verifier.scope_digest(),
        current_objective_digest: verifier.objective_digest(),
        current_authority_epoch: verifier.authority_epoch(),
    };
    let (exercise, exercise_receipt_digest, policy_exercise) = match policy {
        Some(binding) => {
            let verified = verify_exercise_policy_context_v2(
                &portfolio,
                exercise_context.clone(),
                &request.graph,
                &binding,
            )
            .map_err(AgentdPromptProductErrorV2::Optimizer)?;
            (
                verified.as_decision().clone(),
                verified.verification_digest(),
                Some(verified),
            )
        }
        None => {
            let exercise = verify_exercise_context_v2(&portfolio, exercise_context.clone())
                .map_err(AgentdPromptProductErrorV2::Optimizer)?;
            let receipt_digest = exercise.receipt_digest;
            (exercise, receipt_digest, None)
        }
    };
    let compilation_binding_id = prompt_verified_compilation_id_v2(
        candidate_receipt_digest,
        pricing_set_digest,
        portfolio.receipt.receipt_digest,
        exercise_receipt_digest,
        exercise.portfolio_audit_digest(),
    )?;
    if request.compilation.compilation_id != compilation_binding_id {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "compilation identity",
        ));
    }
    let disposition = match exercise.decision {
        PromptExerciseActionV1::Exercise => {
            if request.compilation.token_budget
                < u64::from(portfolio.receipt.total_token_upper_bound)
            {
                return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
                    "compilation token budget",
                ));
            }
            let stage = pipeline
                .compile_and_stage(
                    target.thread_id,
                    target.turn_id,
                    target.model,
                    target.requested_deadline_ms,
                    portfolio.as_v1(),
                    &exercise_context.request,
                    request.compilation,
                    target.tokenizer,
                )
                .map_err(|error| AgentdPromptProductErrorV2::Pipeline(error.to_string()))?;
            AgentdPromptProductDispositionV2::Staged(stage)
        }
        PromptExerciseActionV1::NoIntervention => AgentdPromptProductDispositionV2::NoIntervention,
        PromptExerciseActionV1::Wait => AgentdPromptProductDispositionV2::Wait,
        PromptExerciseActionV1::RejectStale => AgentdPromptProductDispositionV2::RejectStale,
    };
    let mut receipt = AgentdPromptProductReceiptV2 {
        candidate_receipt_digest,
        pricing_set_digest,
        portfolio_receipt_digest: portfolio.receipt.receipt_digest,
        exercise_receipt_digest,
        portfolio_audit_digest: exercise.portfolio_audit_digest(),
        compilation_binding_id,
        disposition,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_receipt_digest();
    receipt.validate()?;
    Ok((receipt, policy_exercise))
}

/// Admit only a terminal runtime.codex delivery observation into learning.ledger.
/// A dispatch claim, missing terminal, NotDispatched or Indeterminate outcome is
/// never converted into exposure evidence.
pub fn append_prompt_terminal_to_learning_v2(
    runtime: &AgentdPromptRuntimeOwner,
    ledger: &mut LearningLedger,
    attempt_id: &str,
    expected_portfolio_receipt_digest: Digest32,
    lineage: PromptDeliveryLineageV1,
) -> Result<AppendReceipt, AgentdPromptProductErrorV2> {
    append_prompt_terminal_with_binding_to_learning_v2(
        runtime,
        ledger,
        attempt_id,
        expected_portfolio_receipt_digest,
        lineage,
        /*expected_compilation_id*/ None,
    )
}

/// Admit a terminal only for the exact product compilation that was staged.
/// The older portfolio-only entry remains available for existing callers.
pub fn append_prompt_terminal_for_product_to_learning_v2(
    runtime: &AgentdPromptRuntimeOwner,
    ledger: &mut LearningLedger,
    attempt_id: &str,
    product: &AgentdPromptProductReceiptV2,
    lineage: PromptDeliveryLineageV1,
) -> Result<AppendReceipt, AgentdPromptProductErrorV2> {
    product.validate()?;
    let expected_compilation_id = prompt_verified_compilation_id_v2(
        product.candidate_receipt_digest,
        product.pricing_set_digest,
        product.portfolio_receipt_digest,
        product.exercise_receipt_digest,
        product.portfolio_audit_digest,
    )?;
    if product.compilation_binding_id != expected_compilation_id
        || !matches!(
            product.disposition,
            AgentdPromptProductDispositionV2::Staged(_)
        )
    {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "product compilation identity",
        ));
    }
    append_prompt_terminal_with_binding_to_learning_v2(
        runtime,
        ledger,
        attempt_id,
        product.portfolio_receipt_digest,
        lineage,
        Some(&expected_compilation_id),
    )
}

fn append_prompt_terminal_with_binding_to_learning_v2(
    runtime: &AgentdPromptRuntimeOwner,
    ledger: &mut LearningLedger,
    attempt_id: &str,
    expected_portfolio_receipt_digest: Digest32,
    lineage: PromptDeliveryLineageV1,
    expected_compilation_id: Option<&StableId>,
) -> Result<AppendReceipt, AgentdPromptProductErrorV2> {
    if expected_portfolio_receipt_digest.is_zero()
        || lineage.portfolio_receipt_digest != expected_portfolio_receipt_digest
    {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "portfolio lineage",
        ));
    }
    let terminal = runtime
        .terminal_record(attempt_id)
        .map_err(|error| AgentdPromptProductErrorV2::Runtime(error.to_string()))?
        .ok_or(AgentdPromptProductErrorV2::TerminalNotObserved)?;
    terminal
        .validate()
        .map_err(|error| AgentdPromptProductErrorV2::Runtime(error.to_string()))?;
    if expected_compilation_id.is_some_and(|expected| expected != &terminal.compilation_id) {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "terminal compilation identity",
        ));
    }
    match terminal.outcome {
        PromptRuntimeTerminalOutcomeV1::Delivered | PromptRuntimeTerminalOutcomeV1::Rejected => {}
        PromptRuntimeTerminalOutcomeV1::NotDispatched
        | PromptRuntimeTerminalOutcomeV1::Indeterminate => {
            return Err(AgentdPromptProductErrorV2::TerminalNotFinal);
        }
    }
    let observation = terminal
        .delivery_observation
        .ok_or(AgentdPromptProductErrorV2::TerminalNotObserved)?;
    ledger
        .append_runtime_prompt_delivery_v1(lineage, observation)
        .map_err(|error| AgentdPromptProductErrorV2::Ledger(error.to_string()))
}

pub fn prompt_verified_compilation_id_v2(
    candidate_receipt_digest: Digest32,
    pricing_set_digest: Digest32,
    portfolio_receipt_digest: Digest32,
    exercise_receipt_digest: Digest32,
    portfolio_audit_digest: Digest32,
) -> Result<StableId, AgentdPromptProductErrorV2> {
    let mut bytes = b"hepta.agentd.prompt-verified-compilation.v2".to_vec();
    for digest in [
        candidate_receipt_digest,
        pricing_set_digest,
        portfolio_receipt_digest,
        exercise_receipt_digest,
        portfolio_audit_digest,
    ] {
        if digest.is_zero() {
            return Err(AgentdPromptProductErrorV2::Integrity);
        }
        bytes.extend_from_slice(digest.as_array());
    }
    StableId::new(format!("prompt-compilation:{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| AgentdPromptProductErrorV2::Integrity)
}

fn validate_product_request(
    request: &AgentdPromptOptimizationRequestV2,
) -> Result<(), AgentdPromptProductErrorV2> {
    if request.enumeration.now_unix_ms != request.exercise.now_unix_ms
        || request.compilation.now_unix_ms != request.exercise.now_unix_ms
    {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "time snapshot",
        ));
    }
    if request.enumeration.model_tuple != request.exercise.model_tuple
        || request.compilation.registry_model_tuple != request.exercise.model_tuple
    {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "model tuple",
        ));
    }
    if request.enumeration.objective_digest != request.completeness.context.objective_digest
        || request.enumeration.state_digest != request.completeness.receipt.state_digest
        || request.enumeration.state_digest != request.exercise.current_state_digest
        || request.enumeration.selection_grammar_digest
            != request.completeness.context.selection_grammar_digest
    {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "objective or state",
        ));
    }
    if request.enumeration.generation_vector_digest != request.graph.generation_vector_digest
        || request.enumeration.generation_vector_digest != request.exercise.generation_vector_digest
    {
        return Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "generation vector",
        ));
    }
    Ok(())
}
