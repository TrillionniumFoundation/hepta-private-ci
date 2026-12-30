#[test]
fn exercise_policy_digest_binds_policy_semantics() {
    let base = PromptExercisePolicyV2 {
        policy_id: id("policy:exercise"),
        objective_digest: digest("objective"),
        scope_digest: digest("scope"),
        model_tuple_digest: digest("model-tuple"),
        allowed_boundaries: vec![PromptDecisionBoundaryV1::BeforeModelOrToolDispatch],
        minimum_exercise_margin_q32: FixedQ32::from_raw(/*raw*/ 1),
        valid_from_unix_ms: 1,
        valid_until_unix_ms: 10_000,
    };
    let mut changed = base.clone();
    changed.minimum_exercise_margin_q32 = FixedQ32::from_raw(/*raw*/ 2);
    assert_ne!(
        base.digest()
            .unwrap_or_else(|error| panic!("base policy: {error}")),
        changed
            .digest()
            .unwrap_or_else(|error| panic!("changed policy: {error}"))
    );
}

#[test]
fn exercise_policy_rejects_noncanonical_boundary_order() {
    let policy = PromptExercisePolicyV2 {
        policy_id: id("policy:exercise"),
        objective_digest: digest("objective"),
        scope_digest: digest("scope"),
        model_tuple_digest: digest("model-tuple"),
        allowed_boundaries: vec![
            PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
            PromptDecisionBoundaryV1::BeforePlanning,
        ],
        minimum_exercise_margin_q32: FixedQ32::ZERO,
        valid_from_unix_ms: 1,
        valid_until_unix_ms: 10_000,
    };
    assert!(policy.digest().is_err());
}
