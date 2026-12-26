use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid stable id")
}

fn q(percent: i64) -> FixedQ32 {
    FixedQ32::from_raw(percent * (1_i64 << 32) / 100)
}

fn future_window() -> Digest32 {
    Digest32::of_bytes(b"future-window")
}

fn probability(percent: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(percent * (1_u64 << 32) / 100).expect("valid probability")
}

fn risk(mean: i64) -> SemanticRiskEstimateV1 {
    SemanticRiskEstimateV1 {
        future_window_digest: future_window(),
        mean_loss: q(mean),
        cvar_loss: FixedQ32::ZERO,
        failure_probability: ProbabilityQ32::ZERO,
        cross_modal_inconsistency: FixedQ32::ZERO,
    }
}

fn candidate(
    name: &str,
    utility: i64,
    risk_value: i64,
    is_no_change: bool,
) -> OutputPortfolioCandidateV1 {
    OutputPortfolioCandidateV1 {
        candidate_id: id(name),
        candidate_digest: Digest32::of_bytes(name.as_bytes()),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        protocol: if is_no_change {
            OutputProtocolV1::NoChange
        } else {
            OutputProtocolV1::TextLogit
        },
        utility_delta: q(utility),
        risk: risk(risk_value),
        resource_cost: if is_no_change {
            FixedQ32::ZERO
        } else {
            q(/*percent*/ 10)
        },
        latency_cost: if is_no_change {
            FixedQ32::ZERO
        } else {
            q(/*percent*/ 5)
        },
        weight_cap: FixedQ32::ONE,
        is_no_change,
    }
}

fn context(count: usize) -> OutputPortfolioContextV1 {
    OutputPortfolioContextV1 {
        objective_digest: Digest32::of_bytes(b"objective"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        future_window_digest: future_window(),
        semantic_covariance: vec![FixedQ32::ZERO; count * count],
    }
}

fn budget(max_selected: usize) -> OutputPortfolioBudgetV1 {
    OutputPortfolioBudgetV1 {
        max_selected,
        risk_budget: q(/*percent*/ 100),
        resource_budget: q(/*percent*/ 100),
        latency_budget: q(/*percent*/ 100),
        risk_aversion: FixedQ32::ONE,
        cvar_aversion: FixedQ32::ONE,
        failure_aversion: FixedQ32::ONE,
        inconsistency_aversion: FixedQ32::ONE,
        resource_price: FixedQ32::ZERO,
        latency_price: FixedQ32::ZERO,
        switch_penalty: FixedQ32::ZERO,
    }
}

#[test]
fn negative_direction_falls_back_to_no_change() {
    let receipt = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "unsafe", /*utility*/ 10, /*risk_value*/ 30, /*is_no_change*/ false,
            ),
        ],
    )
    .expect("bounded selection");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.total_utility, FixedQ32::ZERO);
}

#[test]
fn risk_adjusted_score_selects_the_lower_risk_direction() {
    let receipt = select_output_portfolio_v1(
        &context(/*count*/ 3),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "high-risk",
                /*utility*/ 90,
                /*risk_value*/ 80,
                /*is_no_change*/ false,
            ),
            candidate(
                "stable", /*utility*/ 60, /*risk_value*/ 10, /*is_no_change*/ false,
            ),
        ],
    )
    .expect("bounded selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.allocations[0].candidate_id, id("stable"));
}

#[test]
fn covariance_dimension_and_snapshot_are_fail_closed() {
    let mut bad_context = context(/*count*/ 2);
    bad_context.semantic_covariance.pop();
    let error = select_output_portfolio_v1(
        &bad_context,
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "x", /*utility*/ 20, /*risk_value*/ 1, /*is_no_change*/ false,
            ),
        ],
    )
    .expect_err("dimension mismatch");
    assert_eq!(error, NduError::DimensionMismatch);

    let mut mismatched = candidate(
        "x", /*utility*/ 20, /*risk_value*/ 1, /*is_no_change*/ false,
    );
    mismatched.snapshot_digest = Digest32::of_bytes(b"other-snapshot");
    let error = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            mismatched,
        ],
    )
    .expect_err("snapshot mismatch");
    assert_eq!(error, NduError::StateDigestMismatch);

    let mut wrong_window = candidate(
        "window-drift",
        /*utility*/ 20,
        /*risk_value*/ 1,
        /*is_no_change*/ false,
    );
    wrong_window.risk.future_window_digest = Digest32::of_bytes(b"other-window");
    let error = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            wrong_window,
        ],
    )
    .expect_err("future-window mismatch");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("future-window digest")
    );
}

#[test]
fn frontier_is_deterministic_and_excludes_dominated_candidate() {
    let points = output_efficient_frontier_v1(
        &context(/*count*/ 4),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "good", /*utility*/ 50, /*risk_value*/ 10, /*is_no_change*/ false,
            ),
            candidate(
                "dominated",
                /*utility*/ 40,
                /*risk_value*/ 20,
                /*is_no_change*/ false,
            ),
            candidate(
                "risky-upside",
                /*utility*/ 90,
                /*risk_value*/ 60,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("frontier");
    assert!(points.iter().any(|point| point.candidate_id == id("good")));
    assert!(
        points
            .iter()
            .any(|point| point.candidate_id == id("risky-upside"))
    );
    assert!(
        !points
            .iter()
            .any(|point| point.candidate_id == id("dominated"))
    );

    let first = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "x", /*utility*/ 20, /*risk_value*/ 1, /*is_no_change*/ false,
            ),
        ],
    )
    .expect("receipt");
    let second = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "x", /*utility*/ 20, /*risk_value*/ 1, /*is_no_change*/ false,
            ),
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
        ],
    )
    .expect("receipt");
    assert_eq!(first.selection_digest, second.selection_digest);
}

#[test]
fn probability_is_represented_in_semantic_risk() {
    let mut risky = candidate(
        "probabilistic",
        /*utility*/ 80,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    risky.risk.failure_probability = probability(/*percent*/ 25);
    let receipt = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            risky,
        ],
    )
    .expect("bounded selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert!(receipt.total_risk > FixedQ32::ZERO);
}

#[test]
fn whole_candidate_protocol_requires_full_weight_cap() {
    let mut tool = candidate(
        "tool", /*utility*/ 80, /*risk_value*/ 1, /*is_no_change*/ false,
    );
    tool.protocol = OutputProtocolV1::ToolAction;
    tool.weight_cap = q(/*percent*/ 50);
    let error = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            tool,
        ],
    )
    .expect_err("tool action cannot be fractionally allocated");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("whole-candidate weight cap")
    );
}

#[test]
fn negative_costs_and_second_no_change_protocol_reject() {
    let baseline = candidate(
        "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
    );
    let mut invalid = candidate(
        "invalid", /*utility*/ 95, /*risk_value*/ 5, /*is_no_change*/ false,
    );
    invalid.resource_cost = q(/*percent*/ -1);
    let evaluate = |invalid| {
        select_output_portfolio_v1(
            &context(/*count*/ 2),
            &budget(/*max_selected*/ 1),
            &[baseline.clone(), invalid],
        )
    };
    assert_eq!(
        evaluate(invalid.clone()),
        Err(NduError::InvalidSolverReceipt("negative portfolio cost"))
    );
    invalid.resource_cost = q(/*percent*/ 5);
    invalid.latency_cost = q(/*percent*/ -1);
    assert_eq!(
        evaluate(invalid.clone()),
        Err(NduError::InvalidSolverReceipt("negative portfolio cost"))
    );
    invalid.latency_cost = q(/*percent*/ 5);
    invalid.protocol = OutputProtocolV1::NoChange;
    assert_eq!(
        evaluate(invalid),
        Err(NduError::InvalidSolverReceipt("invalid no-change asset"))
    );
}

#[test]
fn zero_risk_aversion_does_not_remove_the_hard_risk_budget() {
    let mut policy = budget(/*max_selected*/ 1);
    policy.risk_aversion = FixedQ32::ZERO;
    policy.risk_budget = q(/*percent*/ 10);
    let receipt = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &policy,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "over-budget",
                /*utility*/ 90,
                /*risk_value*/ 80,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("bounded selection");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
}

#[test]
fn covariance_is_rounded_after_canceling_signed_cross_terms() {
    let quarter = q(/*percent*/ 25);
    let weights = [quarter; 4];
    let covariance_unit = FixedQ32::from_raw(/*raw*/ 1);
    let mut covariance = [FixedQ32::ZERO; 16];
    for index in 0..4 {
        covariance[index * 4 + index] = covariance_unit;
    }
    covariance[1] = FixedQ32::from_raw(/*raw*/ -1);
    covariance[4] = FixedQ32::from_raw(/*raw*/ -1);

    assert_eq!(
        quadratic_risk(&weights, &[FixedQ32::ZERO; 4], &covariance),
        Ok(FixedQ32::ZERO)
    );
    // Three raw units on each diagonal and one reducing cross term give
    // 10/16 raw units in total. Per-product rounding would erase every term.
    for index in 0..4 {
        covariance[index * 4 + index] = FixedQ32::from_raw(/*raw*/ 3);
    }
    assert_eq!(
        quadratic_risk(&weights, &[FixedQ32::ZERO; 4], &covariance),
        Ok(covariance_unit)
    );
}

#[test]
fn fractional_portfolio_counts_the_no_change_residual_against_max_selected() {
    let mut fractional = candidate(
        "fractional",
        /*utility*/ 70,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    fractional.weight_cap = q(/*percent*/ 40);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        fractional,
    ];

    let one_slot = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &candidates,
    )
    .expect("a single slot cannot represent a fractional direction and the baseline");
    assert_eq!(one_slot.disposition, OutputPortfolioDispositionV1::NoChange);
    assert_eq!(one_slot.allocations.len(), 1);
    assert_eq!(one_slot.allocations[0].weight, FixedQ32::ONE);

    let two_slots = select_output_portfolio_v1(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &candidates,
    )
    .expect("bounded two-asset advisory allocation");
    assert_eq!(
        two_slots.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(two_slots.allocations.len(), 2);
    // Q32 percentages truncate independently: q(40) + q(60) = ONE - 1
    // least-significant unit. The NoChange allocation is the exact residual.
    let exact_no_change_residual = FixedQ32::ONE
        .checked_sub(q(/*percent*/ 40))
        .expect("Q32 complement must be representable");
    assert_eq!(
        q(/*percent*/ 40)
            .checked_add(exact_no_change_residual)
            .expect("bounded weights"),
        FixedQ32::ONE
    );
    assert!(two_slots.allocations.iter().any(|item| {
        item.candidate_id == id("fractional") && item.weight == q(/*percent*/ 40)
    }));
    assert!(two_slots.allocations.iter().any(|item| {
        item.candidate_id == id("baseline") && item.weight == exact_no_change_residual
    }));
}
