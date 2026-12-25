/// Explicit, canonical exercise policy for the sealed V2 prompt product.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptExercisePolicyV2 {
    pub policy_id: StableId,
    pub objective_digest: Digest32,
    pub scope_digest: Digest32,
    pub model_tuple_digest: Digest32,
    pub allowed_boundaries: Vec<PromptDecisionBoundaryV1>,
    pub minimum_exercise_margin_q32: FixedQ32,
    pub valid_from_unix_ms: u64,
    pub valid_until_unix_ms: u64,
}

impl PromptExercisePolicyV2 {
    pub fn digest(&self) -> Result<Digest32, VerifiedPromptError> {
        ensure_digest("exercise policy objective", self.objective_digest)?;
        ensure_digest("exercise policy scope", self.scope_digest)?;
        ensure_digest("exercise policy model tuple", self.model_tuple_digest)?;
        if self.allowed_boundaries.is_empty()
            || self.minimum_exercise_margin_q32 < FixedQ32::ZERO
            || self.valid_from_unix_ms == 0
            || self.valid_until_unix_ms <= self.valid_from_unix_ms
        {
            return Err(VerifiedPromptError::PortfolioIntegrity(
                "exercise policy shape",
            ));
        }
        let mut previous = None;
        for boundary in &self.allowed_boundaries {
            let code = boundary_code(*boundary);
            if previous.is_some_and(|value| value >= code) {
                return Err(VerifiedPromptError::PortfolioIntegrity(
                    "exercise policy order",
                ));
            }
            previous = Some(code);
        }
        let mut bytes = b"hepta.prompt-optimizer.exercise-policy.v2".to_vec();
        push_id(&mut bytes, &self.policy_id);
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

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptExercisePolicyBindingV2 {
    pub policy: PromptExercisePolicyV2,
    pub wait_value_evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptExercisePolicyAuditV2 {
    pub portfolio_receipt_digest: Digest32,
    pub portfolio_audit_digest: Digest32,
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

impl PromptExercisePolicyAuditV2 {
    #[must_use]
    pub fn compute_audit_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.prompt-optimizer.exercise-policy-audit.v2".to_vec();
        for digest in [
            self.portfolio_receipt_digest,
            self.portfolio_audit_digest,
            self.policy_digest,
            self.trust_digest,
            self.graph_generation_digest,
            self.graph_source_snapshot_digest,
            self.graph_profile_digest,
            self.wait_value_evidence_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.authority_epoch.to_be_bytes());
        bytes.extend_from_slice(&self.checked_at_unix_ms.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Sealed policy decision. Its verification digest binds both the original
/// exercise decision and the complete policy audit to downstream compilation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct VerifiedPromptPolicyExerciseDecisionV2 {
    decision: VerifiedPromptExerciseDecisionV2,
    audit: PromptExercisePolicyAuditV2,
    verification_digest: Digest32,
}

impl VerifiedPromptPolicyExerciseDecisionV2 {
    #[must_use]
    pub fn as_decision(&self) -> &VerifiedPromptExerciseDecisionV2 {
        &self.decision
    }

    #[must_use]
    pub fn audit(&self) -> &PromptExercisePolicyAuditV2 {
        &self.audit
    }

    #[must_use]
    pub fn verification_digest(&self) -> Digest32 {
        self.verification_digest
    }

    pub fn validate(&self) -> Result<(), VerifiedPromptError> {
        let decision = self.decision.as_v1();
        if decision.authority.grants_any()
            || self.decision.stale_reason().is_some()
            || decision.policy_digest != self.audit.policy_digest
            || self.decision.portfolio_audit_digest() != self.audit.portfolio_audit_digest
            || self.audit.authority_epoch == 0
            || self.audit.checked_at_unix_ms == 0
            || self.audit.wait_value_evidence_digest.is_zero()
            || self.audit.audit_digest != self.audit.compute_audit_digest()
            || decision.receipt_digest
                != digest_exercise_receipt_v2(ExerciseReceiptDigestInput {
                    portfolio_id: &decision.factor_or_portfolio_id,
                    boundary: decision.decision_boundary,
                    exercise_now: decision.exercise_now_value_q32,
                    wait: decision.wait_value_q32,
                    decision: decision.decision,
                    policy_digest: decision.policy_digest,
                    portfolio_digest: self.audit.portfolio_receipt_digest,
                    audit_digest: self.audit.portfolio_audit_digest,
                    stale_reason: None,
                })
            || self.verification_digest
                != policy_exercise_verification_digest(
                    decision.receipt_digest,
                    self.audit.audit_digest,
                )
        {
            return Err(VerifiedPromptError::Corrupt(
                "exercise policy decision seal".to_owned(),
            ));
        }
        Ok(())
    }
}

/// Revalidate an explicit policy against the exact sealed graph and portfolio.
/// The existing registry compiler still performs its final live owner check.
pub fn verify_exercise_policy_context_v2(
    portfolio: &VerifiedSelectedPromptPortfolioV2,
    context: PromptExerciseContextV2,
    graph: &KnowledgeGenerationV2,
    binding: &PromptExercisePolicyBindingV2,
) -> Result<VerifiedPromptPolicyExerciseDecisionV2, VerifiedPromptError> {
    graph
        .validate()
        .map_err(|error| VerifiedPromptError::Graph(format!("{error:?}")))?;
    for (name, digest) in [
        (
            "exercise graph source snapshot",
            graph.source_snapshot_digest,
        ),
        ("exercise graph profile", graph.graph_profile_digest),
        ("wait-value evidence", binding.wait_value_evidence_digest),
    ] {
        ensure_digest(name, digest)?;
    }
    if context.current_authority_epoch == 0 || context.request.now_unix_ms == 0 {
        return Err(VerifiedPromptError::PortfolioIntegrity(
            "exercise policy time or epoch",
        ));
    }
    if graph.generation_digest != context.current_graph_generation_digest
        || graph.generation_digest != portfolio.graph_generation_digest
        || graph.generation_vector_digest != context.request.generation_vector_digest
    {
        return Err(VerifiedPromptError::GraphDrift);
    }
    let policy_digest = binding.policy.digest()?;
    if context.request.policy_digest != policy_digest
        || context.request.now_unix_ms < binding.policy.valid_from_unix_ms
        || context.request.now_unix_ms >= binding.policy.valid_until_unix_ms
        || !binding
            .policy
            .allowed_boundaries
            .contains(&context.request.decision_boundary)
        || binding.policy.objective_digest != portfolio.objective_digest
        || binding.policy.scope_digest != portfolio.scope_digest()
        || binding.policy.model_tuple_digest != portfolio.model_tuple_digest
    {
        return Err(VerifiedPromptError::PortfolioIntegrity(
            "exercise policy binding",
        ));
    }
    let mut decision = verify_exercise_context_v2(portfolio, context.clone())?;
    if let Some(reason) = decision.stale_reason() {
        return Err(VerifiedPromptError::Stale(reason));
    }
    let threshold = context
        .request
        .wait_value_q32
        .checked_add(binding.policy.minimum_exercise_margin_q32)
        .map_err(|_| VerifiedPromptError::Arithmetic)?;
    if decision.decision == PromptExerciseActionV1::Exercise
        && decision.exercise_now_value_q32 <= threshold
    {
        decision.inner.decision = PromptExerciseActionV1::Wait;
        decision.inner.receipt_digest = digest_exercise_receipt_v2(ExerciseReceiptDigestInput {
            portfolio_id: &decision.factor_or_portfolio_id,
            boundary: decision.decision_boundary,
            exercise_now: decision.exercise_now_value_q32,
            wait: decision.wait_value_q32,
            decision: decision.decision,
            policy_digest,
            portfolio_digest: portfolio.receipt.receipt_digest,
            audit_digest: portfolio.audit().audit_digest,
            stale_reason: None,
        });
    }
    let mut audit = PromptExercisePolicyAuditV2 {
        portfolio_receipt_digest: portfolio.receipt.receipt_digest,
        portfolio_audit_digest: portfolio.audit().audit_digest,
        policy_digest,
        trust_digest: context.current_trust_digest,
        authority_epoch: context.current_authority_epoch,
        graph_generation_digest: graph.generation_digest,
        graph_source_snapshot_digest: graph.source_snapshot_digest,
        graph_profile_digest: graph.graph_profile_digest,
        wait_value_evidence_digest: binding.wait_value_evidence_digest,
        checked_at_unix_ms: context.request.now_unix_ms,
        audit_digest: Digest32::ZERO,
    };
    audit.audit_digest = audit.compute_audit_digest();
    let verification_digest =
        policy_exercise_verification_digest(decision.receipt_digest, audit.audit_digest);
    let result = VerifiedPromptPolicyExerciseDecisionV2 {
        decision,
        audit,
        verification_digest,
    };
    result.validate()?;
    Ok(result)
}

fn policy_exercise_verification_digest(
    receipt_digest: Digest32,
    audit_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.verified-policy-exercise.v2".to_vec();
    bytes.extend_from_slice(receipt_digest.as_array());
    bytes.extend_from_slice(audit_digest.as_array());
    Digest32::of_bytes(&bytes)
}
