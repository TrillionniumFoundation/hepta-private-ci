use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::*;
use pretty_assertions::assert_eq;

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

fn risk(mean: i64) -> SemanticRiskEstimateV2 {
    SemanticRiskEstimateV2 {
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
) -> OutputPortfolioCandidateV2 {
    OutputPortfolioCandidateV2 {
        candidate_id: id(name),
        candidate_digest: Digest32::of_bytes(name.as_bytes()),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        generation: Generation::new(/*value*/ 1).expect("candidate generation"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        composition_domain_digest: if is_no_change {
            Digest32::ZERO
        } else {
            Digest32::of_bytes(b"shared-output-space")
        },
        protocol: if is_no_change {
            OutputProtocolV2::NoChange
        } else {
            OutputProtocolV2::TextLogit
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

fn context(count: usize) -> OutputPortfolioContextV2 {
    OutputPortfolioContextV2 {
        objective_digest: Digest32::of_bytes(b"objective"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        future_window_digest: future_window(),
        semantic_covariance: vec![FixedQ32::ZERO; count * count],
    }
}

fn budget(max_selected: usize) -> OutputPortfolioBudgetV2 {
    OutputPortfolioBudgetV2 {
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
    let receipt = select_output_portfolio_v2(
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
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV2::NoChange);
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.total_utility, FixedQ32::ZERO);
}

#[test]
fn risk_adjusted_score_selects_the_lower_risk_direction() {
    let receipt = select_output_portfolio_v2(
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
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.allocations[0].candidate_id, id("stable"));
}

#[test]
fn covariance_dimension_and_snapshot_are_fail_closed() {
    let mut bad_context = context(/*count*/ 2);
    bad_context.semantic_covariance.pop();
    let error = select_output_portfolio_v2(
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
    let error = select_output_portfolio_v2(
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
    let error = select_output_portfolio_v2(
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
    let points = output_efficient_frontier_v2(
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

    let first = select_output_portfolio_v2(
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
    let second = select_output_portfolio_v2(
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
    let receipt = select_output_portfolio_v2(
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
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert!(receipt.total_risk > FixedQ32::ZERO);
}

#[test]
fn whole_candidate_protocol_requires_full_weight_cap() {
    let mut tool = candidate(
        "tool", /*utility*/ 80, /*risk_value*/ 1, /*is_no_change*/ false,
    );
    tool.protocol = OutputProtocolV2::ToolAction;
    tool.weight_cap = q(/*percent*/ 50);
    let error = select_output_portfolio_v2(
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
fn incompatible_generation_protocols_cannot_share_one_allocation() {
    let mut text = candidate(
        "text", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    text.weight_cap = q(/*percent*/ 40);
    let mut flow = candidate(
        "flow", /*utility*/ 70, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    flow.protocol = OutputProtocolV2::LatentFlow;
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 3),
        &budget(/*max_selected*/ 3),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            flow,
            text,
        ],
    )
    .expect("protocol-specific advisory selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert!(
        receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("text"))
    );
    assert!(
        receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("baseline"))
    );
    assert!(
        !receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("flow"))
    );
}

#[test]
fn incompatible_composition_domains_cannot_be_blended() {
    let mut first = candidate(
        "first", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    first.weight_cap = q(/*percent*/ 40);
    let mut different_space = candidate(
        "different-space",
        /*utility*/ 70,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    different_space.composition_domain_digest = Digest32::of_bytes(b"other-tokenizer");
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 3),
        &budget(/*max_selected*/ 3),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            first,
            different_space,
        ],
    )
    .expect("domain-aware advisory routing");
    assert!(
        receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("first"))
    );
    assert!(
        !receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("different-space"))
    );
    assert!(
        receipt
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("baseline"))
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

    let one_slot = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 1),
        &candidates,
    )
    .expect("a single slot cannot represent a fractional direction and the baseline");
    assert_eq!(one_slot.disposition, OutputPortfolioDispositionV2::NoChange);
    assert_eq!(one_slot.allocations.len(), 1);
    assert_eq!(one_slot.allocations[0].weight, FixedQ32::ONE);

    let two_slots = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &candidates,
    )
    .expect("bounded two-asset advisory allocation");
    assert_eq!(
        two_slots.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert_eq!(two_slots.allocations.len(), 2);
    // Q32 percentages truncate independently: q(/*percent*/ 40) + q(/*percent*/ 60) = ONE - 1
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

#[test]
fn missing_composition_domain_is_rejected() {
    let mut unbound = candidate(
        "unbound", /*utility*/ 70, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    unbound.composition_domain_digest = Digest32::ZERO;
    let error = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            unbound,
        ],
    )
    .expect_err("output geometry must be committed");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("composition domain digest")
    );
}

#[test]
fn masked_diffusion_unmask_plan_must_be_atomic() {
    let mut masked = candidate(
        "unmask", /*utility*/ 90, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    masked.protocol = OutputProtocolV2::MaskedDiffusion;
    masked.weight_cap = q(/*percent*/ 50);
    let error = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            masked,
        ],
    )
    .expect_err("discrete unmasking cannot be fractionally mixed");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("whole-candidate weight cap")
    );
}

#[test]
fn candidate_costs_must_not_be_negative() {
    for negative_resource in [true, false] {
        let mut target = candidate(
            "negative-cost",
            /*utility*/ 90,
            /*risk_value*/ 0,
            /*is_no_change*/ false,
        );
        if negative_resource {
            target.resource_cost = q(/*percent*/ -10);
        } else {
            target.latency_cost = q(/*percent*/ -10);
        }
        let error = select_output_portfolio_v2(
            &context(/*count*/ 2),
            &budget(/*max_selected*/ 2),
            &[
                candidate(
                    "baseline", /*utility*/ 0, /*risk_value*/ 0,
                    /*is_no_change*/ true,
                ),
                target,
            ],
        )
        .expect_err("negative costs cannot subsidize the portfolio");
        assert_eq!(
            error,
            NduError::InvalidSolverReceipt("negative portfolio cost")
        );
    }
}

#[test]
fn no_change_protocol_cannot_masquerade_as_a_second_positive_asset() {
    let mut disguised = candidate(
        "masquerading-baseline",
        /*utility*/ 90,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    disguised.protocol = OutputProtocolV2::NoChange;
    let error = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &budget(/*max_selected*/ 2),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            disguised,
        ],
    )
    .expect_err("unmarked NoChange asset must be rejected");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("unmarked no-change asset")
    );
}

#[test]
fn fractionally_admits_a_direction_to_honor_semantic_risk_budget() {
    let mut limits = budget(/*max_selected*/ 2);
    limits.risk_budget = q(/*percent*/ 8);
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "limited-by-risk",
                /*utility*/ 80,
                /*risk_value*/ 20,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("bounded fractional risk allocation");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV2::AdvisorySelection
    );
    assert!(receipt.total_risk <= limits.risk_budget);
    let active = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("limited-by-risk"))
        .expect("a feasible direction is retained");
    let abstain = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("baseline"))
        .expect("unused weight stays with no-change");
    assert!(active.weight >= q(/*percent*/ 39));
    assert!(active.weight <= q(/*percent*/ 40));
    assert_eq!(
        active
            .weight
            .checked_add(abstain.weight)
            .expect("weights sum"),
        FixedQ32::ONE
    );
}

#[test]
fn fractionally_admits_a_direction_to_honor_resource_and_latency_budgets() {
    let mut limits = budget(/*max_selected*/ 2);
    limits.resource_budget = q(/*percent*/ 5);
    limits.latency_budget = q(/*percent*/ 2);
    let receipt = select_output_portfolio_v2(
        &context(/*count*/ 2),
        &limits,
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "bounded", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
            ),
        ],
    )
    .expect("bounded fractional resource allocation");
    assert!(receipt.total_resource <= limits.resource_budget);
    assert!(receipt.total_latency <= limits.latency_budget);
    assert_eq!(receipt.allocations.len(), 2);
    let active = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("bounded"))
        .expect("direction admitted");
    assert!(active.weight >= q(/*percent*/ 39));
    assert!(active.weight <= q(/*percent*/ 40));
}

#[path = "output_portfolio_v2_boundary_tests.rs"]
mod boundary_tests;

#[path = "output_portfolio_v2_regression_tests.rs"]
mod regression_tests;
