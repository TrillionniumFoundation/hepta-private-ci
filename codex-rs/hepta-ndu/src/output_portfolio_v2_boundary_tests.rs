use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[test]
fn covariance_risk_budget_bounds_fractional_weight() {
    let mut limits = budget(/*max_selected*/ 2);
    limits.risk_budget = q(/*percent*/ 20);
    let mut correlated = context(/*count*/ 2);
    correlated.semantic_covariance[3] = q(/*percent*/ 80);
    let receipt = select_output_portfolio_v2(
        &correlated,
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "variance", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
            ),
        ],
    )
    .expect("PSD risk-bounded selection");
    assert!(receipt.total_risk <= limits.risk_budget);
    let active = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("variance"))
        .expect("partial covariance-aware direction");
    assert!(active.weight >= q(/*percent*/ 49));
    assert!(active.weight <= q(/*percent*/ 50));
}

#[test]
fn hard_slot_and_atomic_protocol_constraints_survive_fractional_optimization() {
    let mut limits = budget(/*max_selected*/ 1);
    limits.resource_budget = q(/*percent*/ 2);
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "partial", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
            ),
        ],
    )
    .expect("no hidden slot for residual baseline");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV2::NoChange);

    limits.max_selected = 2;
    let mut tool = candidate(
        "tool", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    tool.protocol = OutputProtocolV2::ToolAction;
    tool.resource_cost = q(/*percent*/ 10);
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            tool,
        ],
    )
    .expect("tool actions remain whole or skipped");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV2::NoChange);
}

#[test]
fn hard_semantic_risk_budget_is_independent_of_pricing() {
    // A zero risk aversion parameter only changes ranking; it must never
    // convert positive tail/failure/inconsistency risk into a free asset.
    for risk_component in 0..4 {
        let mut limits = budget(/*max_selected*/ 2);
        limits.risk_budget = q(/*percent*/ 10);
        limits.risk_aversion = FixedQ32::ZERO;
        limits.cvar_aversion = FixedQ32::ZERO;
        limits.failure_aversion = FixedQ32::ZERO;
        limits.inconsistency_aversion = FixedQ32::ZERO;
        let mut exposure = candidate(
            "risk-bearing",
            /*utility*/ 90,
            /*risk_value*/ 0,
            /*is_no_change*/ false,
        );
        match risk_component {
            0 => exposure.risk.mean_loss = q(/*percent*/ 50),
            1 => exposure.risk.cvar_loss = q(/*percent*/ 50),
            2 => exposure.risk.failure_probability = probability(/*percent*/ 50),
            _ => exposure.risk.cross_modal_inconsistency = q(/*percent*/ 50),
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
        .expect("hard risk bound must hold regardless of scoring prices");
        assert!(receipt.total_risk <= limits.risk_budget);
        assert!(receipt.total_risk > FixedQ32::ZERO);
        let active = receipt
            .allocations
            .iter()
            .find(|item| item.candidate_id == id("risk-bearing"))
            .expect("limited admissible allocation");
        // 10% hard risk / 50% candidate risk caps weight at about 20%.
        assert!(active.weight >= q(/*percent*/ 19));
        assert!(active.weight <= q(/*percent*/ 21));
        assert!(
            receipt.allocations.iter().any(|item| {
                item.candidate_id == id("baseline") && item.weight > FixedQ32::ZERO
            })
        );
    }
}

#[test]
fn optimization_risk_prices_still_affect_candidate_ranking() {
    let mut limits = budget(/*max_selected*/ 1);
    limits.risk_budget = q(/*percent*/ 100);
    limits.risk_aversion = FixedQ32::ZERO;
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 3),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "safer", /*utility*/ 60, /*risk_value*/ 10, /*is_no_change*/ false,
            ),
            candidate(
                "higher-utility",
                /*utility*/ 80,
                /*risk_value*/ 70,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("preference parameters are independent of hard limits");
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.allocations[0].candidate_id, id("higher-utility"));
    assert!(receipt.total_risk <= limits.risk_budget);
}

#[test]
fn standalone_frontier_includes_covariance_and_preserves_nondominance() {
    let mut correlated = context(/*count*/ 3);
    correlated.semantic_covariance[4] = q(/*percent*/ 40);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "high-upside",
            /*utility*/ 80,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
        candidate(
            "stable", /*utility*/ 70, /*risk_value*/ 20, /*is_no_change*/ false,
        ),
    ];
    // Ignoring the diagonal would incorrectly let high-upside dominate
    // stable: the former has 10% linear loss but 40% standalone variance.
    let points = output_efficient_frontier_v2(&correlated, &candidates)
        .expect("covariance-aware standalone frontier");
    let high = points
        .iter()
        .find(|point| point.candidate_id == id("high-upside"))
        .expect("higher-upside frontier point");
    let stable = points
        .iter()
        .find(|point| point.candidate_id == id("stable"))
        .expect("lower-variance frontier point");
    assert_eq!(
        high.semantic_risk,
        q(/*percent*/ 10)
            .checked_add(q(/*percent*/ 40))
            .expect("Q32 risk")
    );
    assert_eq!(stable.semantic_risk, q(/*percent*/ 20));

    let selected =
        select_output_portfolio_v2(&correlated, &budget(/*max_selected*/ 2), &candidates)
            .expect("advisory selection");
    assert_eq!(selected.frontier, points);
}

#[test]
fn standalone_frontier_rejects_nonzero_abstain_covariance() {
    let mut malformed = context(/*count*/ 2);
    malformed.semantic_covariance[0] = q(/*percent*/ 1);
    let error = output_efficient_frontier_v2(
        &malformed,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "direction",
                /*utility*/ 70,
                /*risk_value*/ 10,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect_err("no-change must remain zero relative covariance");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("no-change covariance")
    );
}

#[test]
fn standalone_frontier_denies_risk_overflow() {
    let mut correlated = context(/*count*/ 2);
    correlated.semantic_covariance[3] = q(/*percent*/ 1);
    let mut candidate_with_max_loss = candidate(
        "max-loss", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    candidate_with_max_loss.risk.mean_loss = FixedQ32::from_raw(i64::MAX);
    let error = output_efficient_frontier_v2(
        &correlated,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate_with_max_loss,
        ],
    )
    .expect_err("standalone variance must be added with checked arithmetic");
    assert_eq!(error, NduError::Arithmetic);
}

#[test]
fn portfolio_rejects_cross_generation_proposals_even_with_matching_feature_bytes() {
    let mut stale = candidate(
        "stale", /*utility*/ 90, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    stale.generation = Generation::new(/*value*/ 2).expect("successor generation");
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        stale,
    ];
    let ctx = context(/*count*/ 2);
    let error = select_output_portfolio_v2(&ctx, &budget(/*max_selected*/ 2), &candidates)
        .expect_err("a matching snapshot digest cannot authorize a different generation");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("portfolio candidate generation")
    );
    assert_eq!(
        output_efficient_frontier_v2(&ctx, &candidates)
            .expect_err("frontier must validate the same provenance"),
        error
    );

    let mut mismatched_baseline = candidate(
        "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
    );
    mismatched_baseline.generation = Generation::new(/*value*/ 2).expect("successor generation");
    let error = select_output_portfolio_v2(
        &ctx,
        &budget(/*max_selected*/ 2),
        &[
            mismatched_baseline,
            candidate(
                "fresh", /*utility*/ 90, /*risk_value*/ 0, /*is_no_change*/ false,
            ),
        ],
    )
    .expect_err("the baseline also belongs to the exact generation");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("portfolio candidate generation")
    );
}

#[test]
fn portfolio_rejects_cross_encoder_proposals_even_with_matching_feature_bytes() {
    let mut wrong_encoder = candidate(
        "wrong-encoder",
        /*utility*/ 90,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    wrong_encoder.encoder_digest = Digest32::of_bytes(b"another-encoder");
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        wrong_encoder,
    ];
    let ctx = context(/*count*/ 2);
    let error = select_output_portfolio_v2(&ctx, &budget(/*max_selected*/ 2), &candidates)
        .expect_err("an unrelated encoder cannot reuse this feature binding");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("portfolio candidate encoder")
    );
    assert_eq!(
        output_efficient_frontier_v2(&ctx, &candidates)
            .expect_err("the standalone frontier must also reject encoder drift"),
        error
    );
}

#[test]
fn covariance_pricing_prevents_harmful_full_weight_allocation() {
    let mut correlated = context(/*count*/ 2);
    correlated.semantic_covariance[3] = q(/*percent*/ 80);
    let receipt = select_output_portfolio_v2(
        &correlated,
        &budget(/*max_selected*/ 2),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "risky-direction",
                /*utility*/ 40,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("use a covariance-priced fractional direction");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    let active = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("risky-direction"))
        .expect("strictly positive marginal allocation");
    assert!(active.weight >= q(/*percent*/ 24));
    assert!(active.weight <= q(/*percent*/ 26));
    assert!(receipt.total_utility > receipt.total_risk);
    assert_eq!(receipt.allocations.len(), 2);

    // A one-slot receipt cannot hide the abstain residual.
    let single_slot = select_output_portfolio_v2(
        &correlated,
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "risky-direction",
                /*utility*/ 40,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("no slot to represent a positive and a baseline arm");
    assert_eq!(
        single_slot.disposition,
        OutputPortfolioDispositionV2::NoChange
    );
}

#[test]
fn positive_individual_scores_cannot_hide_negative_correlation_gain() {
    let mut correlated = context(/*count*/ 3);
    // Candidate b looks profitable alone but is redundant against candidate a.
    // This is symmetric diagonally dominant and therefore PSD.
    correlated.semantic_covariance[4] = q(/*percent*/ 50);
    correlated.semantic_covariance[5] = q(/*percent*/ 50);
    correlated.semantic_covariance[7] = q(/*percent*/ 50);
    correlated.semantic_covariance[8] = q(/*percent*/ 50);
    let mut first = candidate(
        "a", /*utility*/ 50, /*risk_value*/ 5, /*is_no_change*/ false,
    );
    let mut second = candidate(
        "b", /*utility*/ 50, /*risk_value*/ 5, /*is_no_change*/ false,
    );
    first.weight_cap = q(/*percent*/ 50);
    second.weight_cap = q(/*percent*/ 50);
    let receipt = select_output_portfolio_v2(
        &correlated,
        &budget(/*max_selected*/ 3),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            first,
            second,
        ],
    )
    .expect("prefer positive portfolio marginal utility");
    assert!(
        receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("a"))
    );
    assert!(
        !receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("b"))
    );
    assert!(
        receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("baseline"))
    );
    assert!(receipt.total_utility > receipt.total_risk);
}

#[test]
fn portfolio_receipt_replay_rejects_mutated_allocation_and_digest() {
    let original = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "direction",
            /*utility*/ 80,
            /*risk_value*/ 0,
            /*is_no_change*/ false,
        ),
    ];
    let ctx = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let receipt = select_output_portfolio_v2(&ctx, &limits, &original)
        .expect("canonical portfolio selection");

    verify_output_portfolio_receipt_v2(&ctx, &limits, &original, &receipt)
        .expect("exact receipt is replayable");
    // Input ordering is not authority: the binding must survive the same
    // canonical permutation used by the selection digest.
    let reordered = [original[1].clone(), original[0].clone()];
    verify_output_portfolio_receipt_v2(&ctx, &limits, &reordered, &receipt)
        .expect("canonical inputs replay identically");

    let mut altered_weight = receipt.clone();
    altered_weight.allocations[0].weight = FixedQ32::ZERO;
    assert_eq!(
        verify_output_portfolio_receipt_v2(&ctx, &limits, &original, &altered_weight),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );

    let mut altered_digest = receipt.clone();
    altered_digest.selection_digest = Digest32::of_bytes(b"forged-digest");
    assert_eq!(
        verify_output_portfolio_receipt_v2(&ctx, &limits, &original, &altered_digest),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );

    let mut altered_generation = receipt.clone();
    altered_generation.generation = Generation::new(/*value*/ 2).expect("nonzero generation");
    assert_eq!(
        verify_output_portfolio_receipt_v2(&ctx, &limits, &original, &altered_generation),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );
}

#[test]
fn negative_standalone_score_can_hedge_positive_portfolio_exposure() {
    // Independently this Cell loses utility, but with a negatively correlated
    // admitted direction its marginal covariance gain is strictly positive.
    let hedge = candidate(
        "hedge", /*utility*/ 1, /*risk_value*/ 3, /*is_no_change*/ false,
    );
    let alone = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            hedge.clone(),
        ],
    )
    .expect("an isolated negative-direction asset falls back to no change");
    assert_eq!(alone.disposition, OutputPortfolioDispositionV2::NoChange);

    let mut correlated = context(/*count*/ 3);
    // [baseline, anchor, hedge] is symmetric diagonally dominant (PSD).
    correlated.semantic_covariance[4] = q(/*percent*/ 50);
    correlated.semantic_covariance[5] = q(/*percent*/ -50);
    correlated.semantic_covariance[7] = q(/*percent*/ -50);
    correlated.semantic_covariance[8] = q(/*percent*/ 50);
    let mut anchor = candidate(
        "anchor", /*utility*/ 100, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    anchor.weight_cap = q(/*percent*/ 40);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        anchor,
        hedge,
    ];
    let limits = budget(/*max_selected*/ 3);
    let receipt = select_output_portfolio_v2(&correlated, &limits, &candidates)
        .expect("a covariance-positive hedge may enter an advisory portfolio");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert!(receipt.allocations.iter().any(|arm| {
        arm.candidate_id == id("anchor") && arm.weight == q(/*percent*/ 40)
    }));
    assert!(
        receipt
            .allocations
            .iter()
            .any(|arm| { arm.candidate_id == id("hedge") && arm.weight > FixedQ32::ZERO })
    );
    assert!(
        receipt
            .allocations
            .iter()
            .any(|arm| { arm.candidate_id == id("baseline") && arm.weight > FixedQ32::ZERO })
    );
    assert!(receipt.total_risk < q(/*percent*/ 10));
    assert!(receipt.total_utility > receipt.total_risk);
    verify_output_portfolio_receipt_v2(&correlated, &limits, &candidates, &receipt)
        .expect("hedged selection replays from immutable inputs");
}

#[test]
fn psd_covariance_roundoff_must_not_publish_negative_semantic_risk() {
    // Keep the historical PSD matrix and weights. Summing their signed terms
    // exactly before one ties-even rounding yields zero raw units, whereas
    // separately rounding the terms produced a spurious negative result.
    let sigma = FixedQ32::from_raw(/*raw*/ 15_267_966);
    let opposite = FixedQ32::from_raw(/*raw*/ -15_267_966);
    let covariance = [sigma, opposite, opposite, sigma];
    validate_covariance(&covariance, /*count*/ 2).expect("matrix is positive semidefinite");
    let weights = [
        FixedQ32::from_raw(/*raw*/ 916_018_598),
        FixedQ32::from_raw(/*raw*/ 916_348_498),
    ];
    assert_eq!(
        quadratic_risk(&weights, &[FixedQ32::ZERO; 2], &covariance),
        Ok(FixedQ32::ZERO)
    );
}

#[test]
fn digest_commits_to_complete_public_receipt_and_every_candidate_snapshot() {
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "advisory", /*utility*/ 80, /*risk_value*/ 10, /*is_no_change*/ false,
        ),
    ];
    let state = context(candidates.len());
    let limits = budget(/*max_selected*/ 2);
    let receipt =
        select_output_portfolio_v2(&state, &limits, &candidates).expect("advisory selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    let canonical = canonical_candidates(&state, &candidates).expect("canonical candidates");
    let covariance =
        canonical_covariance(&state, &candidates, &canonical).expect("canonical covariance");
    let digest = |value: &OutputPortfolioSelectionReceiptV2| {
        digest_selection(&state, &limits, &canonical, &covariance, value)
    };
    assert_eq!(digest(&receipt), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.objective_digest = Digest32::of_bytes(b"another objective");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.generation = Generation::new(/*value*/ 2).expect("new generation");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.encoder_digest = Digest32::of_bytes(b"another encoder");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.snapshot_digest = Digest32::of_bytes(b"another feature snapshot");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.disposition = OutputPortfolioDispositionV2::NoChange;
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.allocations[0].weight = FixedQ32::ZERO;
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.frontier[0].utility_delta = q(/*percent*/ 1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_risk = q(/*percent*/ 1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_utility = q(/*percent*/ 1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_resource = q(/*percent*/ 1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_latency = q(/*percent*/ 1);
    assert_ne!(digest(&changed), receipt.selection_digest);

    // A consumer checking a public digest (but not repeating all validation)
    // must still detect reuse of a candidate in a different feature binding.
    let mut altered_candidates = canonical.clone();
    altered_candidates[0].snapshot_digest = Digest32::of_bytes(b"foreign feature snapshot");
    assert_ne!(
        digest_selection(&state, &limits, &altered_candidates, &covariance, &receipt),
        receipt.selection_digest
    );
}
