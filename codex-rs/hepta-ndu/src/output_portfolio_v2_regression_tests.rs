use super::*;
use pretty_assertions::assert_eq;

fn objective_candidate(
    name: &str,
    utility: i64,
    risk_value: i64,
    is_no_change: bool,
) -> OutputPortfolioObjectiveCandidateV2 {
    OutputPortfolioObjectiveCandidateV2 {
        objective_digest: Digest32::of_bytes(b"objective"),
        candidate: candidate(name, utility, risk_value, is_no_change),
    }
}

#[test]
fn hard_zero_resource_and_latency_budgets_reject_rounded_positive_costs() {
    // 40% of one Q32 least-significant cost unit rounds to zero.
    // A hard zero budget must reject that exposure before weighted totals.
    for resource_cost in [true, false] {
        let mut limits = budget(/*max_selected*/ 2);
        let mut exposure = candidate(
            "tiny-positive-cost",
            /*utility*/ 80,
            /*risk_value*/ 0,
            /*is_no_change*/ false,
        );
        exposure.weight_cap = q(/*percent*/ 40);
        if resource_cost {
            limits.resource_budget = FixedQ32::ZERO;
            exposure.resource_cost = FixedQ32::from_raw(/*raw*/ 1);
        } else {
            limits.latency_budget = FixedQ32::ZERO;
            exposure.latency_cost = FixedQ32::from_raw(/*raw*/ 1);
        }
        let receipt = select_output_portfolio_v2(
            &context(/*count*/ 2),
            &limits,
            &[
                candidate(
                    "baseline", /*utility*/ 0, /*risk_value*/ 0,
                    /*is_no_change*/ true,
                ),
                exposure,
            ],
        )
        .expect("a positive cost must never fit a hard-zero limit");
        assert_eq!(receipt.disposition, OutputPortfolioDispositionV2::NoChange);
        assert_eq!(receipt.allocations.len(), 1);
        assert_eq!(receipt.allocations[0].candidate_id, id("baseline"));
    }

    // The hard-zero gate must still admit a genuinely free, riskless
    // fractional direction and preserve its exact NoChange residual.
    let mut limits = budget(/*max_selected*/ 2);
    limits.resource_budget = FixedQ32::ZERO;
    limits.latency_budget = FixedQ32::ZERO;
    let mut free = candidate(
        "free-direction",
        /*utility*/ 80,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    free.resource_cost = FixedQ32::ZERO;
    free.latency_cost = FixedQ32::ZERO;
    free.weight_cap = q(/*percent*/ 40);
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            free,
        ],
    )
    .expect("genuinely zero-cost directions remain admissible");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert_eq!(receipt.total_resource, FixedQ32::ZERO);
    assert_eq!(receipt.total_latency, FixedQ32::ZERO);
    let active = receipt
        .allocations
        .iter()
        .find(|allocation| allocation.candidate_id == id("free-direction"))
        .expect("zero-cost direction admitted");
    let baseline = receipt
        .allocations
        .iter()
        .find(|allocation| allocation.candidate_id == id("baseline"))
        .expect("unspent weight stays with NoChange");
    assert_eq!(active.weight, q(/*percent*/ 40));
    assert_eq!(
        active
            .weight
            .checked_add(baseline.weight)
            .expect("exact Q32 complement"),
        FixedQ32::ONE
    );
}

#[test]
fn hard_zero_risk_budget_rejects_positive_loss_hidden_by_q32_rounding() {
    // A 1-ULP Q32 risk can be rounded to zero at a large fractional weight:
    // 50% * 1 ULP = 0.5 ULP and ties-to-even reports zero. Likewise, a
    // quadratic variance of 1 ULP rounds to zero for a 50% allocation.
    // Hard-zero risk must reject those directions before solving.
    let mut limits = budget(/*max_selected*/ 2);
    limits.risk_budget = FixedQ32::ZERO;

    for covariance_only in [false, true] {
        let mut ctx = context(/*count*/ 2);
        let mut exposure = candidate(
            "one-ulp-exposure",
            /*utility*/ 80,
            /*risk_value*/ 0,
            /*is_no_change*/ false,
        );
        if covariance_only {
            ctx.semantic_covariance[3] = FixedQ32::from_raw(/*raw*/ 1);
        } else {
            exposure.risk.mean_loss = FixedQ32::from_raw(/*raw*/ 1);
        }
        let receipt = select_output_portfolio_v2(
            &ctx,
            &limits,
            &[
                candidate(
                    "baseline", /*utility*/ 0, /*risk_value*/ 0,
                    /*is_no_change*/ true,
                ),
                exposure,
            ],
        )
        .expect("a positive-risk direction cannot bypass a zero budget");
        assert_eq!(receipt.disposition, OutputPortfolioDispositionV2::NoChange);
        assert_eq!(receipt.allocations.len(), 1);
        assert_eq!(receipt.allocations[0].candidate_id, id("baseline"));
        assert_eq!(receipt.allocations[0].weight, FixedQ32::ONE);
        assert_eq!(receipt.total_risk, FixedQ32::ZERO);
    }

    // Zero budget must not ban a genuinely risk-free relative direction.
    let allowed = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "actually-zero-risk",
                /*utility*/ 80,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("the zero-risk feasible direction remains available");
    assert_eq!(
        allowed.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert_eq!(allowed.total_risk, FixedQ32::ZERO);
}

#[test]
fn negative_standalone_score_can_hedge_a_positive_cell_portfolio() {
    let mut measured = context(/*count*/ 3);
    // Symmetric diagonally dominant covariance with a zero NoChange row.
    // The second direction has negative standalone value but positive
    // marginal gain after the first direction is admitted.
    measured.semantic_covariance[4] = q(/*percent*/ 50);
    measured.semantic_covariance[5] = q(/*percent*/ -40);
    measured.semantic_covariance[7] = q(/*percent*/ -40);
    measured.semantic_covariance[8] = q(/*percent*/ 40);
    let mut primary = candidate(
        "a-primary",
        /*utility*/ 60,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    primary.weight_cap = q(/*percent*/ 50);
    let hedge = candidate(
        "b-hedge", /*utility*/ 0, /*risk_value*/ 5, /*is_no_change*/ false,
    );
    let isolated = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            hedge.clone(),
        ],
    )
    .expect("reject isolated negative-value Cell");
    assert_eq!(isolated.disposition, OutputPortfolioDispositionV2::NoChange);

    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        primary,
        hedge,
    ];
    let limits = budget(/*max_selected*/ 3);
    let receipt = select_output_portfolio_v2(&measured, &limits, &candidates)
        .expect("admit a beneficial joint hedge");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    for name in ["a-primary", "b-hedge", "baseline"] {
        assert!(
            receipt
                .allocations
                .iter()
                .any(|allocation| allocation.candidate_id == id(name))
        );
    }
    // The joint loss is less than the 50%-weight primary alone (0.125).
    assert!(receipt.total_risk < q(/*percent*/ 12));
    assert_eq!(receipt.allocations.len(), 3);
    verify_output_portfolio_receipt_v2(&measured, &limits, &candidates, &receipt)
        .expect("exact replay of covariance-dependent hedge");
}

#[test]
fn fixed_switch_cost_cannot_be_amortized_by_fractional_weight() {
    let mut limits = budget(/*max_selected*/ 2);
    limits.switch_penalty = q(/*percent*/ 30);
    let mut partial = candidate(
        "partial-switch",
        /*utility*/ 80,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    partial.weight_cap = q(/*percent*/ 10);
    let denied = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            partial,
        ],
    )
    .expect("risk-free baseline remains feasible");
    assert_eq!(denied.disposition, OutputPortfolioDispositionV2::NoChange);
    assert_eq!(denied.allocations.len(), 1);

    // The same fixed charge is affordable when the full positive gain
    // is realized by a whole candidate, not diluted across a small share.
    let admitted = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "whole-switch",
                /*utility*/ 80,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("full-weight admission");
    assert_eq!(
        admitted.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert_eq!(admitted.allocations.len(), 1);
    assert_eq!(admitted.allocations[0].weight, FixedQ32::ONE);
}

#[test]
fn covariance_pricing_does_not_hide_fixed_switch_cost() {
    let mut limits = budget(/*max_selected*/ 2);
    limits.switch_penalty = q(/*percent*/ 45);
    let mut measured = context(/*count*/ 2);
    measured.semantic_covariance[3] = q(/*percent*/ 50);
    // Gross utility 0.8*w minus 0.5*w^2 peaks at w=0.8:
    // the maximum gross gain is 0.32, below the fixed 0.45 cost.
    let receipt = select_output_portfolio_v2(
        &measured,
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "covariant-switch",
                /*utility*/ 80,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("negative net gain selects no change");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV2::NoChange);
    assert_eq!(receipt.total_risk, FixedQ32::ZERO);
}

#[test]
fn objective_bound_candidate_rejects_cross_objective_replay() {
    let state = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let mut foreign = objective_candidate(
        "same-feature-different-objective",
        /*utility*/ 90,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    foreign.objective_digest = Digest32::of_bytes(b"foreign-objective");
    let candidates = [
        objective_candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        foreign,
    ];
    assert_eq!(
        select_objective_bound_portfolio_v2(&state, &limits, &candidates)
            .expect_err("a Cell utility estimate belongs to exactly one objective"),
        NduError::InvalidSolverReceipt("portfolio candidate objective")
    );
    assert_eq!(
        output_objective_bound_efficient_frontier_v2(&state, &candidates)
            .expect_err("a frontier cannot contain cross-objective utility estimates"),
        NduError::InvalidSolverReceipt("portfolio candidate objective")
    );

    let mut changed_context = state;
    changed_context.objective_digest = Digest32::of_bytes(b"foreign-objective");
    assert_eq!(
        select_objective_bound_portfolio_v2(&changed_context, &limits, &candidates)
            .expect_err("switching the objective must not make the original baseline valid"),
        NduError::InvalidSolverReceipt("portfolio candidate objective")
    );
}

#[test]
fn selection_digest_binds_all_published_receipt_fields_without_replay() {
    let context = context(/*count*/ 2);
    let budget = budget(/*max_selected*/ 2);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "private-head",
            /*utility*/ 60,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
    ];
    let receipt =
        select_output_portfolio_v2(&context, &budget, &candidates).expect("bounded receipt");
    let canonical = canonical_candidates(&context, &candidates).expect("canonical candidates");
    let covariance =
        canonical_covariance(&context, &candidates, &canonical).expect("canonical covariance");
    let digest_of = |value: &OutputPortfolioSelectionReceiptV2| {
        digest_selection(&context, &budget, &canonical, &covariance, value)
    };
    assert_eq!(digest_of(&receipt), receipt.selection_digest);
    assert_eq!(
        verify_output_portfolio_receipt_v2(&context, &budget, &candidates, &receipt),
        Ok(())
    );
    assert!(!receipt.frontier.is_empty());
    assert!(!receipt.allocations.is_empty());

    let mut changed = receipt.clone();
    changed.objective_digest = Digest32::of_bytes(b"other-objective");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.generation = Generation::new(/*value*/ 2).expect("successor generation");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.encoder_digest = Digest32::of_bytes(b"other-encoder");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.snapshot_digest = Digest32::of_bytes(b"other-snapshot");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let one_ulp = FixedQ32::from_raw(/*raw*/ 1);
    let mut changed = receipt.clone();
    changed.total_resource = changed
        .total_resource
        .checked_add(one_ulp)
        .expect("cost range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.total_latency = changed
        .total_latency
        .checked_add(one_ulp)
        .expect("latency range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.total_risk = changed.total_risk.checked_add(one_ulp).expect("risk range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.total_utility = changed
        .total_utility
        .checked_add(one_ulp)
        .expect("utility range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.disposition = OutputPortfolioDispositionV2::NoChange;
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.frontier[0].resource_cost = changed.frontier[0]
        .resource_cost
        .checked_add(one_ulp)
        .expect("frontier resource range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.frontier.pop();
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.allocations[0].adjusted_score = changed.allocations[0]
        .adjusted_score
        .checked_add(one_ulp)
        .expect("allocation score range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    assert_eq!(
        verify_output_portfolio_receipt_v2(&context, &budget, &candidates, &changed),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );
}

#[test]
fn selection_digest_rejects_forged_candidate_snapshot_without_full_replay() {
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "private-head",
            /*utility*/ 60,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
    ];
    let context = context(candidates.len());
    let budget = budget(/*max_selected*/ 2);
    let receipt =
        select_output_portfolio_v2(&context, &budget, &candidates).expect("advisory receipt");
    let canonical = canonical_candidates(&context, &candidates).expect("canonical candidates");
    let covariance =
        canonical_covariance(&context, &candidates, &canonical).expect("canonical covariance");
    assert_eq!(
        digest_selection(&context, &budget, &canonical, &covariance, &receipt),
        receipt.selection_digest
    );
    // This is an intentionally invalid input for digest-only consumers:
    // complete replay would reject it, but the advertised selection hash
    // must also change to prevent acceptance without full replay.
    let mut foreign = canonical;
    foreign[0].snapshot_digest = Digest32::of_bytes(b"foreign-candidate-snapshot");
    assert_ne!(
        digest_selection(&context, &budget, &foreign, &covariance, &receipt),
        receipt.selection_digest
    );
}

#[test]
fn duplicated_candidate_digest_is_not_an_independent_diversification_asset() {
    let first = candidate(
        "first", /*utility*/ 60, /*risk_value*/ 10, /*is_no_change*/ false,
    );
    let mut relabelled = candidate(
        "second-id",
        /*utility*/ 55,
        /*risk_value*/ 5,
        /*is_no_change*/ false,
    );
    // Different IDs, utilities and alleged risk estimates are not two
    // independent investments when the signed payload identity is the same.
    relabelled.candidate_digest = first.candidate_digest;
    relabelled.weight_cap = q(/*percent*/ 50);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        first,
        relabelled,
    ];
    let ctx = context(candidates.len());
    let expected = NduError::InvalidSolverReceipt("duplicate portfolio candidate digest");

    assert_eq!(
        select_output_portfolio_v2(&ctx, &budget(/*max_selected*/ 3), &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        output_efficient_frontier_v2(&ctx, &candidates),
        Err(expected.clone())
    );

    // Input ordering and associated covariance positions cannot launder
    // a reused proposal into the portfolio selector.
    let reordered = [
        candidates[2].clone(),
        candidates[0].clone(),
        candidates[1].clone(),
    ];
    assert_eq!(
        select_output_portfolio_v2(
            &context(/*count*/ 3),
            &budget(/*max_selected*/ 3),
            &reordered
        ),
        Err(expected)
    );
}

#[test]
fn a_relabelled_baseline_digest_cannot_be_a_risky_second_asset() {
    let baseline = candidate(
        "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
    );
    let mut duplicate = candidate(
        "new-id", /*utility*/ 95, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    duplicate.candidate_digest = baseline.candidate_digest;
    let candidates = [baseline, duplicate];
    assert_eq!(
        select_output_portfolio_v2(
            &context(/*count*/ 2),
            &budget(/*max_selected*/ 2),
            &candidates
        ),
        Err(NduError::InvalidSolverReceipt(
            "duplicate portfolio candidate digest"
        ))
    );
}

#[test]
fn objective_bound_entry_points_preserve_the_v2_decision() {
    let state = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let candidates = [
        objective_candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        objective_candidate(
            "positive", /*utility*/ 60, /*risk_value*/ 10, /*is_no_change*/ false,
        ),
    ];
    let unbound = [
        candidates[0].candidate.clone(),
        candidates[1].candidate.clone(),
    ];
    let receipt = select_objective_bound_portfolio_v2(&state, &limits, &candidates)
        .expect("matching explicit objective binding");
    assert_eq!(
        select_output_portfolio_v2(&state, &limits, &unbound),
        Ok(receipt.clone())
    );
    assert_eq!(
        output_objective_bound_efficient_frontier_v2(&state, &candidates),
        output_efficient_frontier_v2(&state, &unbound)
    );
    assert_eq!(
        verify_objective_bound_portfolio_receipt_v2(&state, &limits, &candidates, &receipt),
        Ok(())
    );
    let mut foreign = candidates;
    foreign[0].objective_digest = Digest32::of_bytes(b"foreign-objective");
    assert_eq!(
        verify_objective_bound_portfolio_receipt_v2(&state, &limits, &foreign, &receipt),
        Err(NduError::InvalidSolverReceipt(
            "portfolio candidate objective"
        ))
    );
}

#[test]
fn objective_bound_inputs_keep_the_existing_candidate_bound() {
    let state = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    assert_eq!(
        select_objective_bound_portfolio_v2(&state, &limits, &[]),
        Err(NduError::CandidateLimitExceeded)
    );
    let too_many = vec![
        objective_candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true
        );
        MAX_PORTFOLIO_CANDIDATES + 1
    ];
    assert_eq!(
        output_objective_bound_efficient_frontier_v2(&state, &too_many),
        Err(NduError::CandidateLimitExceeded)
    );
}

#[test]
fn receipt_integrity_replay_rejects_tampered_fields() {
    let source = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "direction",
            /*utility*/ 80,
            /*risk_value*/ 1,
            /*is_no_change*/ false,
        ),
    ];
    let state = context(source.len());
    let limits = budget(/*max_selected*/ 2);
    let receipt = select_output_portfolio_v2(&state, &limits, &source)
        .expect("deterministic advisory receipt");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    verify_output_portfolio_receipt_v2(&state, &limits, &source, &receipt)
        .expect("untampered receipt must replay exactly");

    let mut tampered_resource = receipt.clone();
    tampered_resource.total_resource = FixedQ32::ZERO;
    let mut tampered_latency = receipt.clone();
    tampered_latency.total_latency = FixedQ32::ZERO;
    let mut tampered_disposition = receipt.clone();
    tampered_disposition.disposition = OutputPortfolioDispositionV2::NoChange;
    let mut tampered_frontier = receipt.clone();
    tampered_frontier.frontier.clear();
    let mut tampered_allocation = receipt.clone();
    tampered_allocation.allocations[0].weight = FixedQ32::ZERO;
    let mut tampered_digest = receipt;
    tampered_digest.selection_digest = Digest32::ZERO;

    for forged in [
        tampered_resource,
        tampered_latency,
        tampered_disposition,
        tampered_frontier,
        tampered_allocation,
        tampered_digest,
    ] {
        assert_eq!(
            verify_output_portfolio_receipt_v2(&state, &limits, &source, &forged)
                .expect_err("a forged advisory receipt must fail closed"),
            NduError::InvalidSolverReceipt("portfolio receipt replay")
        );
    }
}

#[test]
fn selection_digest_binds_every_displayed_advisory_component() {
    let source = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "direction",
            /*utility*/ 80,
            /*risk_value*/ 1,
            /*is_no_change*/ false,
        ),
    ];
    let state = context(source.len());
    let limits = budget(/*max_selected*/ 2);
    let receipt = select_output_portfolio_v2(&state, &limits, &source)
        .expect("deterministic advisory receipt");
    let canonical = canonical_candidates(&state, &source).expect("canonical candidates");
    let covariance =
        canonical_covariance(&state, &source, &canonical).expect("canonical covariance");
    let fingerprint = |disposition: OutputPortfolioDispositionV2,
                       frontier: &[OutputPortfolioFrontierPointV2],
                       resource: FixedQ32,
                       latency: FixedQ32| {
        let mut displayed = receipt.clone();
        displayed.disposition = disposition;
        displayed.frontier = frontier.to_vec();
        displayed.total_resource = resource;
        displayed.total_latency = latency;
        digest_selection(&state, &limits, &canonical, &covariance, &displayed)
    };
    let original = fingerprint(
        receipt.disposition,
        &receipt.frontier,
        receipt.total_resource,
        receipt.total_latency,
    );
    assert_eq!(original, receipt.selection_digest);
    assert_ne!(
        original,
        fingerprint(
            OutputPortfolioDispositionV2::NoChange,
            &receipt.frontier,
            receipt.total_resource,
            receipt.total_latency,
        )
    );
    assert_ne!(
        original,
        fingerprint(
            receipt.disposition,
            &[],
            receipt.total_resource,
            receipt.total_latency,
        )
    );
    assert_ne!(
        original,
        fingerprint(
            receipt.disposition,
            &receipt.frontier,
            FixedQ32::ZERO,
            receipt.total_latency,
        )
    );
    assert_ne!(
        original,
        fingerprint(
            receipt.disposition,
            &receipt.frontier,
            receipt.total_resource,
            FixedQ32::ZERO,
        )
    );
}
