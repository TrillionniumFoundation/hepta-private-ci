use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::NduError;
use super::OutputPortfolioBudgetV1;
use super::OutputPortfolioCandidateV1;
use super::OutputPortfolioContextV1;
use super::OutputPortfolioDispositionV1;
use super::OutputPortfolioFrontierPointV1;
use super::OutputPortfolioSelectionReceiptV1;
use super::OutputProtocolV1;
use super::Q64_SCALE;
use super::SemanticRiskEstimateV1;
use super::canonical_candidates;
use super::canonical_covariance;
use super::digest_selection;
use super::output_efficient_frontier_v1;
use super::portfolio_risk_raw;
use super::quadratic_risk;
use super::round_portfolio_metric;
use super::select_output_portfolio_v1;
use super::validate_covariance;
use super::verify_output_portfolio_receipt_v1;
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
        objective_digest: Digest32::of_bytes(b"objective"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        generation: Generation::new(/*value*/ 1).expect("candidate generation"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        composition_domain_digest: if is_no_change {
            Digest32::ZERO
        } else {
            Digest32::of_bytes(b"shared-output-space")
        },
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
        Err(NduError::InvalidSolverReceipt("unmarked no-change asset"))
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

    let risk = portfolio_risk_raw(&weights, &[FixedQ32::ZERO; 4], &covariance)
        .expect("exact portfolio risk");
    assert_eq!(risk, Q64_SCALE / 8);
    assert_eq!(round_portfolio_metric(risk, Q64_SCALE), Ok(FixedQ32::ZERO));
    // Three raw units on each diagonal and one reducing cross term give
    // 10/16 raw units in total. Per-product rounding would erase every term.
    for index in 0..4 {
        covariance[index * 4 + index] = FixedQ32::from_raw(/*raw*/ 3);
    }
    let risk = portfolio_risk_raw(&weights, &[FixedQ32::ZERO; 4], &covariance)
        .expect("exact portfolio risk");
    assert_eq!(risk, 5 * Q64_SCALE / 8);
    assert_eq!(round_portfolio_metric(risk, Q64_SCALE), Ok(covariance_unit));
}

#[test]
fn subunit_coordinate_costs_cannot_evade_hard_budgets() {
    let one_unit = FixedQ32::from_raw(/*raw*/ 1);
    let mut first = candidate(
        "first", /*utility*/ 30, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    first.weight_cap = q(/*percent*/ 50);
    first.resource_cost = one_unit;
    first.latency_cost = one_unit;
    first.risk.mean_loss = one_unit;
    let mut second = first.clone();
    second.candidate_id = id("second");
    second.candidate_digest = Digest32::of_bytes(b"second");
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        first,
        second,
    ];
    let context = context(candidates.len());
    let mut constraints = budget(/*max_selected*/ 2);
    constraints.resource_budget = FixedQ32::ZERO;
    constraints.latency_budget = one_unit;
    constraints.risk_budget = one_unit;
    let resource_limited = select_output_portfolio_v1(&context, &constraints, &candidates)
        .expect("resource-limited selection");
    constraints.resource_budget = one_unit;
    constraints.latency_budget = FixedQ32::ZERO;
    let latency_limited = select_output_portfolio_v1(&context, &constraints, &candidates)
        .expect("latency-limited selection");
    constraints.latency_budget = one_unit;
    constraints.risk_budget = FixedQ32::ZERO;
    let risk_limited = select_output_portfolio_v1(&context, &constraints, &candidates)
        .expect("risk-limited selection");
    for receipt in [resource_limited, latency_limited, risk_limited] {
        assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
    }

    constraints.risk_budget = one_unit;
    let exact_fit =
        select_output_portfolio_v1(&context, &constraints, &candidates).expect("exact fit");
    assert_eq!(
        exact_fit.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(exact_fit.allocations.len(), 2);
    assert_eq!(
        (
            exact_fit.total_resource,
            exact_fit.total_latency,
            exact_fit.total_risk
        ),
        (one_unit, one_unit, one_unit)
    );
}

#[test]
fn subunit_covariance_counts_against_zero_risk_budget() {
    let mut direction = candidate(
        "direction",
        /*utility*/ 30,
        /*risk_value*/ 0,
        /*is_no_change*/ false,
    );
    direction.weight_cap = q(/*percent*/ 50);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        direction,
    ];
    let mut context = context(candidates.len());
    context.semantic_covariance[3] = FixedQ32::from_raw(/*raw*/ 2);
    let mut constraints = budget(/*max_selected*/ 1);
    constraints.risk_budget = FixedQ32::ZERO;
    let receipt =
        select_output_portfolio_v1(&context, &constraints, &candidates).expect("bounded selection");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
}

#[test]
fn incompatible_generation_protocols_cannot_share_one_allocation() {
    let mut text = candidate("text", 80, 0, false);
    text.weight_cap = q(40);
    let mut flow = candidate("flow", 70, 0, false);
    flow.protocol = OutputProtocolV1::LatentFlow;
    let receipt = select_output_portfolio_v1(
        &context(3),
        &budget(3),
        &[candidate("baseline", 0, 0, true), flow, text],
    )
    .expect("protocol-specific advisory selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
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
    let mut first = candidate("first", 80, 0, false);
    first.weight_cap = q(40);
    let mut different_space = candidate("different-space", 70, 0, false);
    different_space.composition_domain_digest = Digest32::of_bytes(b"other-tokenizer");
    let receipt = select_output_portfolio_v1(
        &context(3),
        &budget(3),
        &[candidate("baseline", 0, 0, true), first, different_space],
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
fn missing_composition_domain_is_rejected() {
    let mut unbound = candidate("unbound", 70, 0, false);
    unbound.composition_domain_digest = Digest32::ZERO;
    let error = select_output_portfolio_v1(
        &context(2),
        &budget(2),
        &[candidate("baseline", 0, 0, true), unbound],
    )
    .expect_err("output geometry must be committed");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("composition domain digest")
    );
}

#[test]
fn masked_diffusion_unmask_plan_must_be_atomic() {
    let mut masked = candidate("unmask", 90, 0, false);
    masked.protocol = OutputProtocolV1::MaskedDiffusion;
    masked.weight_cap = q(50);
    let error = select_output_portfolio_v1(
        &context(2),
        &budget(2),
        &[candidate("baseline", 0, 0, true), masked],
    )
    .expect_err("discrete unmasking cannot be fractionally mixed");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("whole-candidate weight cap")
    );
}

#[test]
fn selection_receipt_binds_the_composition_domain() {
    let mut candidates = [
        candidate("baseline", 0, 0, true),
        candidate("direction", 80, 0, false),
    ];
    let context = context(candidates.len());
    let budget = budget(1);
    let first = select_output_portfolio_v1(&context, &budget, &candidates)
        .expect("first composition domain");
    candidates[1].composition_domain_digest = Digest32::of_bytes(b"different-output-space");
    let second = select_output_portfolio_v1(&context, &budget, &candidates)
        .expect("second composition domain");
    assert_eq!(first.allocations, second.allocations);
    assert_ne!(first.selection_digest, second.selection_digest);
}

#[test]
fn fractional_portfolio_counts_the_no_change_residual_against_max_selected() {
    let mut fractional = candidate("fractional", 70, 0, false);
    fractional.weight_cap = q(40);
    let candidates = [candidate("baseline", 0, 0, true), fractional];

    let one_slot = select_output_portfolio_v1(&context(2), &budget(1), &candidates)
        .expect("a single slot cannot represent a fractional direction and the baseline");
    assert_eq!(one_slot.disposition, OutputPortfolioDispositionV1::NoChange);
    assert_eq!(one_slot.allocations.len(), 1);
    assert_eq!(one_slot.allocations[0].weight, FixedQ32::ONE);

    let two_slots = select_output_portfolio_v1(&context(2), &budget(2), &candidates)
        .expect("bounded two-asset advisory allocation");
    assert_eq!(
        two_slots.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(two_slots.allocations.len(), 2);
    // Q32 percentages truncate independently: q(40) + q(60) = ONE - 1
    // least-significant unit. The NoChange allocation is the exact residual.
    let exact_no_change_residual = FixedQ32::ONE
        .checked_sub(q(40))
        .expect("Q32 complement must be representable");
    assert_eq!(
        q(40)
            .checked_add(exact_no_change_residual)
            .expect("bounded weights"),
        FixedQ32::ONE
    );
    assert!(
        two_slots
            .allocations
            .iter()
            .any(|item| { item.candidate_id == id("fractional") && item.weight == q(40) })
    );
    assert!(two_slots.allocations.iter().any(|item| {
        item.candidate_id == id("baseline") && item.weight == exact_no_change_residual
    }));
}

#[test]
fn candidate_costs_must_not_be_negative() {
    for negative_resource in [true, false] {
        let mut target = candidate("negative-cost", 90, 0, false);
        if negative_resource {
            target.resource_cost = q(-10);
        } else {
            target.latency_cost = q(-10);
        }
        let error = select_output_portfolio_v1(
            &context(2),
            &budget(2),
            &[candidate("baseline", 0, 0, true), target],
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
    let mut disguised = candidate("masquerading-baseline", 90, 0, false);
    disguised.protocol = OutputProtocolV1::NoChange;
    let error = select_output_portfolio_v1(
        &context(2),
        &budget(2),
        &[candidate("baseline", 0, 0, true), disguised],
    )
    .expect_err("unmarked NoChange asset must be rejected");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("unmarked no-change asset")
    );
}

#[test]
fn fractionally_admits_a_direction_to_honor_semantic_risk_budget() {
    let mut limits = budget(2);
    limits.risk_budget = q(8);
    let receipt = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("limited-by-risk", 80, 20, false),
        ],
    )
    .expect("bounded fractional risk allocation");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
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
    assert!(active.weight >= q(39));
    assert!(active.weight <= q(40));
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
    let mut limits = budget(2);
    limits.resource_budget = q(5);
    limits.latency_budget = q(2);
    let receipt = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("bounded", 80, 0, false),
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
    assert!(active.weight >= q(39));
    assert!(active.weight <= q(40));
}

#[test]
fn covariance_risk_budget_bounds_fractional_weight() {
    let mut limits = budget(2);
    limits.risk_budget = q(20);
    let mut correlated = context(2);
    correlated.semantic_covariance[3] = q(80);
    let receipt = select_output_portfolio_v1(
        &correlated,
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("variance", 80, 0, false),
        ],
    )
    .expect("PSD risk-bounded selection");
    assert!(receipt.total_risk <= limits.risk_budget);
    let active = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("variance"))
        .expect("partial covariance-aware direction");
    assert!(active.weight >= q(49));
    assert!(active.weight <= q(50));
}

#[test]
fn hard_slot_and_atomic_protocol_constraints_survive_fractional_optimization() {
    let mut limits = budget(1);
    limits.resource_budget = q(2);
    let receipt = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("partial", 80, 0, false),
        ],
    )
    .expect("no hidden slot for residual baseline");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);

    limits.max_selected = 2;
    let mut tool = candidate("tool", 80, 0, false);
    tool.protocol = OutputProtocolV1::ToolAction;
    tool.resource_cost = q(10);
    let receipt = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[candidate("baseline", 0, 0, true), tool],
    )
    .expect("tool actions remain whole or skipped");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
}

#[test]
fn hard_semantic_risk_budget_is_independent_of_pricing() {
    // A zero risk aversion parameter only changes ranking; it must never
    // convert positive tail/failure/inconsistency risk into a free asset.
    for risk_component in 0..4 {
        let mut limits = budget(2);
        limits.risk_budget = q(10);
        limits.risk_aversion = FixedQ32::ZERO;
        limits.cvar_aversion = FixedQ32::ZERO;
        limits.failure_aversion = FixedQ32::ZERO;
        limits.inconsistency_aversion = FixedQ32::ZERO;
        let mut exposure = candidate("risk-bearing", 90, 0, false);
        match risk_component {
            0 => exposure.risk.mean_loss = q(50),
            1 => exposure.risk.cvar_loss = q(50),
            2 => exposure.risk.failure_probability = probability(50),
            _ => exposure.risk.cross_modal_inconsistency = q(50),
        }
        let receipt = select_output_portfolio_v1(
            &context(2),
            &limits,
            &[candidate("baseline", 0, 0, true), exposure],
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
        assert!(active.weight >= q(19));
        assert!(active.weight <= q(21));
        assert!(
            receipt.allocations.iter().any(|item| {
                item.candidate_id == id("baseline") && item.weight > FixedQ32::ZERO
            })
        );
    }
}

#[test]
fn optimization_risk_prices_still_affect_candidate_ranking() {
    let mut limits = budget(1);
    limits.risk_budget = q(100);
    limits.risk_aversion = FixedQ32::ZERO;
    let receipt = select_output_portfolio_v1(
        &context(3),
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("safer", 60, 10, false),
            candidate("higher-utility", 80, 70, false),
        ],
    )
    .expect("preference parameters are independent of hard limits");
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.allocations[0].candidate_id, id("higher-utility"));
    assert!(receipt.total_risk <= limits.risk_budget);
}

#[test]
fn standalone_frontier_includes_covariance_and_preserves_nondominance() {
    let mut correlated = context(3);
    correlated.semantic_covariance[4] = q(40);
    let candidates = [
        candidate("baseline", 0, 0, true),
        candidate("high-upside", 80, 10, false),
        candidate("stable", 70, 20, false),
    ];
    // Ignoring the diagonal would incorrectly let high-upside dominate
    // stable: the former has 10% linear loss but 40% standalone variance.
    let points = output_efficient_frontier_v1(&correlated, &candidates)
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
        q(10).checked_add(q(40)).expect("Q32 risk")
    );
    assert_eq!(stable.semantic_risk, q(20));

    let selected = select_output_portfolio_v1(&correlated, &budget(2), &candidates)
        .expect("advisory selection");
    assert_eq!(selected.frontier, points);
}

#[test]
fn standalone_frontier_rejects_nonzero_abstain_covariance() {
    let mut malformed = context(2);
    malformed.semantic_covariance[0] = q(1);
    let error = output_efficient_frontier_v1(
        &malformed,
        &[
            candidate("baseline", 0, 0, true),
            candidate("direction", 70, 10, false),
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
    let mut correlated = context(2);
    correlated.semantic_covariance[3] = q(1);
    let mut candidate_with_max_loss = candidate("max-loss", 80, 0, false);
    candidate_with_max_loss.risk.mean_loss = FixedQ32::from_raw(i64::MAX);
    let error = output_efficient_frontier_v1(
        &correlated,
        &[candidate("baseline", 0, 0, true), candidate_with_max_loss],
    )
    .expect_err("standalone variance must be added with checked arithmetic");
    assert_eq!(error, NduError::Arithmetic);
}

#[test]
fn portfolio_rejects_cross_generation_proposals_even_with_matching_feature_bytes() {
    let mut stale = candidate("stale", 90, 0, false);
    stale.generation = Generation::new(2).expect("successor generation");
    let candidates = [candidate("baseline", 0, 0, true), stale];
    let ctx = context(2);
    let error = select_output_portfolio_v1(&ctx, &budget(2), &candidates)
        .expect_err("a matching snapshot digest cannot authorize a different generation");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("portfolio candidate generation")
    );
    assert_eq!(
        output_efficient_frontier_v1(&ctx, &candidates)
            .expect_err("frontier must validate the same provenance"),
        error
    );

    let mut mismatched_baseline = candidate("baseline", 0, 0, true);
    mismatched_baseline.generation = Generation::new(2).expect("successor generation");
    let error = select_output_portfolio_v1(
        &ctx,
        &budget(2),
        &[mismatched_baseline, candidate("fresh", 90, 0, false)],
    )
    .expect_err("the baseline also belongs to the exact generation");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("portfolio candidate generation")
    );
}

#[test]
fn portfolio_rejects_cross_encoder_proposals_even_with_matching_feature_bytes() {
    let mut wrong_encoder = candidate("wrong-encoder", 90, 0, false);
    wrong_encoder.encoder_digest = Digest32::of_bytes(b"another-encoder");
    let candidates = [candidate("baseline", 0, 0, true), wrong_encoder];
    let ctx = context(2);
    let error = select_output_portfolio_v1(&ctx, &budget(2), &candidates)
        .expect_err("an unrelated encoder cannot reuse this feature binding");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("portfolio candidate encoder")
    );
    assert_eq!(
        output_efficient_frontier_v1(&ctx, &candidates)
            .expect_err("the standalone frontier must also reject encoder drift"),
        error
    );
}

#[test]
fn covariance_pricing_prevents_harmful_full_weight_allocation() {
    let mut correlated = context(2);
    correlated.semantic_covariance[3] = q(80);
    let receipt = select_output_portfolio_v1(
        &correlated,
        &budget(2),
        &[
            candidate("baseline", 0, 0, true),
            candidate("risky-direction", 40, 0, false),
        ],
    )
    .expect("use a covariance-priced fractional direction");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    let active = receipt
        .allocations
        .iter()
        .find(|item| item.candidate_id == id("risky-direction"))
        .expect("strictly positive marginal allocation");
    assert!(active.weight >= q(24));
    assert!(active.weight <= q(26));
    assert!(receipt.total_utility > receipt.total_risk);
    assert_eq!(receipt.allocations.len(), 2);

    // A one-slot receipt cannot hide the abstain residual.
    let single_slot = select_output_portfolio_v1(
        &correlated,
        &budget(1),
        &[
            candidate("baseline", 0, 0, true),
            candidate("risky-direction", 40, 0, false),
        ],
    )
    .expect("no slot to represent a positive and a baseline arm");
    assert_eq!(
        single_slot.disposition,
        OutputPortfolioDispositionV1::NoChange
    );
}

#[test]
fn positive_individual_scores_cannot_hide_negative_correlation_gain() {
    let mut correlated = context(3);
    // Candidate b looks profitable alone but is redundant against candidate a.
    // This is symmetric diagonally dominant and therefore PSD.
    correlated.semantic_covariance[4] = q(50);
    correlated.semantic_covariance[5] = q(50);
    correlated.semantic_covariance[7] = q(50);
    correlated.semantic_covariance[8] = q(50);
    let mut first = candidate("a", 50, 5, false);
    let mut second = candidate("b", 50, 5, false);
    first.weight_cap = q(50);
    second.weight_cap = q(50);
    let receipt = select_output_portfolio_v1(
        &correlated,
        &budget(3),
        &[candidate("baseline", 0, 0, true), first, second],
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
        candidate("baseline", 0, 0, true),
        candidate("direction", 80, 0, false),
    ];
    let ctx = context(2);
    let limits = budget(2);
    let receipt = select_output_portfolio_v1(&ctx, &limits, &original)
        .expect("canonical portfolio selection");

    verify_output_portfolio_receipt_v1(&ctx, &limits, &original, &receipt)
        .expect("exact receipt is replayable");
    // Input ordering is not authority: the binding must survive the same
    // canonical permutation used by the selection digest.
    let reordered = [original[1].clone(), original[0].clone()];
    verify_output_portfolio_receipt_v1(&ctx, &limits, &reordered, &receipt)
        .expect("canonical inputs replay identically");

    let mut altered_weight = receipt.clone();
    altered_weight.allocations[0].weight = FixedQ32::ZERO;
    assert_eq!(
        verify_output_portfolio_receipt_v1(&ctx, &limits, &original, &altered_weight),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );

    let mut altered_digest = receipt.clone();
    altered_digest.selection_digest = Digest32::of_bytes(b"forged-digest");
    assert_eq!(
        verify_output_portfolio_receipt_v1(&ctx, &limits, &original, &altered_digest),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );

    let mut altered_generation = receipt.clone();
    altered_generation.generation = Generation::new(2).expect("nonzero generation");
    assert_eq!(
        verify_output_portfolio_receipt_v1(&ctx, &limits, &original, &altered_generation),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );

    assert_eq!(receipt.future_window_digest, ctx.future_window_digest);
    let mut altered_window = receipt;
    altered_window.future_window_digest = Digest32::of_bytes(b"forged-future-window");
    assert_eq!(
        verify_output_portfolio_receipt_v1(&ctx, &limits, &original, &altered_window),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );
}

#[test]
fn negative_standalone_score_can_hedge_positive_portfolio_exposure() {
    // Independently this Cell loses utility, but with a negatively correlated
    // admitted direction its marginal covariance gain is strictly positive.
    let hedge = candidate("hedge", 1, 3, false);
    let alone = select_output_portfolio_v1(
        &context(2),
        &budget(2),
        &[candidate("baseline", 0, 0, true), hedge.clone()],
    )
    .expect("an isolated negative-direction asset falls back to no change");
    assert_eq!(alone.disposition, OutputPortfolioDispositionV1::NoChange);

    let mut correlated = context(3);
    // [baseline, anchor, hedge] is symmetric diagonally dominant (PSD).
    correlated.semantic_covariance[4] = q(50);
    correlated.semantic_covariance[5] = q(-50);
    correlated.semantic_covariance[7] = q(-50);
    correlated.semantic_covariance[8] = q(50);
    let mut anchor = candidate("anchor", 100, 0, false);
    anchor.weight_cap = q(40);
    let candidates = [candidate("baseline", 0, 0, true), anchor, hedge];
    let limits = budget(3);
    let receipt = select_output_portfolio_v1(&correlated, &limits, &candidates)
        .expect("a covariance-positive hedge may enter an advisory portfolio");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert!(
        receipt
            .allocations
            .iter()
            .any(|arm| { arm.candidate_id == id("anchor") && arm.weight == q(40) })
    );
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
    assert!(receipt.total_risk < q(10));
    assert!(receipt.total_utility > receipt.total_risk);
    verify_output_portfolio_receipt_v1(&correlated, &limits, &candidates, &receipt)
        .expect("hedged selection replays from immutable inputs");
}

#[test]
fn psd_covariance_roundoff_must_not_publish_negative_semantic_risk() {
    // Symmetric diagonally dominant covariance is PSD. Independent Q32
    // rounding previously produced -1 raw unit for this valid pair. Exact
    // accumulation retains the positive sub-unit risk and rounds it to zero;
    // no negative risk is advertised and the valid PSD input remains usable.
    let sigma = FixedQ32::from_raw(15_267_966);
    let opposite = FixedQ32::from_raw(-15_267_966);
    let covariance = [sigma, opposite, opposite, sigma];
    validate_covariance(&covariance, 2).expect("matrix is positive semidefinite");
    let weights = [
        FixedQ32::from_raw(916_018_598),
        FixedQ32::from_raw(916_348_498),
    ];
    assert_eq!(
        quadratic_risk(&weights, &[FixedQ32::ZERO; 2], &covariance),
        Ok(FixedQ32::ZERO)
    );
}

#[test]
fn digest_commits_to_complete_public_receipt_and_every_candidate_snapshot() {
    let candidates = [
        candidate("baseline", 0, 0, true),
        candidate("advisory", 80, 10, false),
    ];
    let state = context(candidates.len());
    let limits = budget(2);
    let receipt =
        select_output_portfolio_v1(&state, &limits, &candidates).expect("advisory selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    let canonical = canonical_candidates(&state, &candidates).expect("canonical candidates");
    let covariance =
        canonical_covariance(&state, &candidates, &canonical).expect("canonical covariance");
    let digest = |value: &OutputPortfolioSelectionReceiptV1| {
        digest_selection(&state, &limits, &canonical, &covariance, value)
    };
    assert_eq!(digest(&receipt), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.objective_digest = Digest32::of_bytes(b"another objective");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.generation = Generation::new(2).expect("new generation");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.encoder_digest = Digest32::of_bytes(b"another encoder");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.snapshot_digest = Digest32::of_bytes(b"another feature snapshot");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.future_window_digest = Digest32::of_bytes(b"another future window");
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.disposition = OutputPortfolioDispositionV1::NoChange;
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.allocations[0].weight = FixedQ32::ZERO;
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.frontier[0].utility_delta = q(1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_risk = q(1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_utility = q(1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_resource = q(1);
    assert_ne!(digest(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_latency = q(1);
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

#[test]
fn fixed_switch_cost_cannot_be_amortized_by_fractional_weight() {
    let mut limits = budget(2);
    limits.switch_penalty = q(30);
    let mut partial = candidate("partial-switch", 80, 0, false);
    partial.weight_cap = q(10);
    let denied = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[candidate("baseline", 0, 0, true), partial],
    )
    .expect("risk-free baseline remains feasible");
    assert_eq!(denied.disposition, OutputPortfolioDispositionV1::NoChange);
    assert_eq!(denied.allocations.len(), 1);

    // The same fixed charge is affordable when the full positive gain
    // is realized by a whole candidate, not diluted across a small share.
    let admitted = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("whole-switch", 80, 0, false),
        ],
    )
    .expect("full-weight admission");
    assert_eq!(
        admitted.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(admitted.allocations.len(), 1);
    assert_eq!(admitted.allocations[0].weight, FixedQ32::ONE);
}

#[test]
fn covariance_pricing_does_not_hide_fixed_switch_cost() {
    let mut limits = budget(2);
    limits.switch_penalty = q(45);
    let mut measured = context(2);
    measured.semantic_covariance[3] = q(50);
    // Gross utility 0.8*w minus 0.5*w^2 peaks at w=0.8:
    // the maximum gross gain is 0.32, below the fixed 0.45 cost.
    let receipt = select_output_portfolio_v1(
        &measured,
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("covariant-switch", 80, 0, false),
        ],
    )
    .expect("negative net gain selects no change");
    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
    assert_eq!(receipt.total_risk, FixedQ32::ZERO);
}

#[test]
fn duplicate_cell_proposal_digest_cannot_masquerade_as_diversified_assets() {
    let first = candidate("first", 60, 10, false);
    let mut disguised = candidate("second-id", 55, 5, false);
    disguised.candidate_digest = first.candidate_digest;
    disguised.weight_cap = q(50);
    let candidates = [candidate("baseline", 0, 0, true), first, disguised];
    let expected = NduError::InvalidSolverReceipt("duplicate portfolio candidate digest");
    assert_eq!(
        select_output_portfolio_v1(&context(3), &budget(3), &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        output_efficient_frontier_v1(&context(3), &candidates),
        Err(expected.clone())
    );

    // Reordering both candidates and their zero covariance input cannot
    // turn a duplicated immutable proposal into two distinct assets.
    let reordered = [
        candidates[2].clone(),
        candidates[0].clone(),
        candidates[1].clone(),
    ];
    assert_eq!(
        select_output_portfolio_v1(&context(3), &budget(3), &reordered),
        Err(expected)
    );
}

#[test]
fn relabelled_no_change_payload_cannot_become_risky_second_asset() {
    let baseline = candidate("baseline", 0, 0, true);
    let mut disguised = candidate("second", 95, 0, false);
    disguised.candidate_digest = baseline.candidate_digest;
    let candidates = [baseline, disguised];
    assert_eq!(
        select_output_portfolio_v1(&context(2), &budget(2), &candidates),
        Err(NduError::InvalidSolverReceipt(
            "duplicate portfolio candidate digest"
        ))
    );
}

#[test]
fn hard_zero_resource_and_latency_budgets_reject_rounded_positive_costs() {
    // 40% of one Q32 least-significant cost unit rounds to zero.
    // A hard zero budget must reject that exposure before weighted totals.
    for resource_cost in [true, false] {
        let mut limits = budget(2);
        let mut exposure = candidate("tiny-positive-cost", 80, 0, false);
        exposure.weight_cap = q(40);
        if resource_cost {
            limits.resource_budget = FixedQ32::ZERO;
            exposure.resource_cost = FixedQ32::from_raw(1);
        } else {
            limits.latency_budget = FixedQ32::ZERO;
            exposure.latency_cost = FixedQ32::from_raw(1);
        }
        let receipt = select_output_portfolio_v1(
            &context(2),
            &limits,
            &[candidate("baseline", 0, 0, true), exposure],
        )
        .expect("a positive cost must never fit a hard-zero limit");
        assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
        assert_eq!(receipt.allocations.len(), 1);
        assert_eq!(receipt.allocations[0].candidate_id, id("baseline"));
    }

    // The hard-zero gate must still admit a genuinely free, riskless
    // fractional direction and preserve its exact NoChange residual.
    let mut limits = budget(2);
    limits.resource_budget = FixedQ32::ZERO;
    limits.latency_budget = FixedQ32::ZERO;
    let mut free = candidate("free-direction", 80, 0, false);
    free.resource_cost = FixedQ32::ZERO;
    free.latency_cost = FixedQ32::ZERO;
    free.weight_cap = q(40);
    let receipt = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[candidate("baseline", 0, 0, true), free],
    )
    .expect("genuinely zero-cost directions remain admissible");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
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
    assert_eq!(active.weight, q(40));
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
    let mut limits = budget(2);
    limits.risk_budget = FixedQ32::ZERO;

    for covariance_only in [false, true] {
        let mut ctx = context(2);
        let mut exposure = candidate("one-ulp-exposure", 80, 0, false);
        if covariance_only {
            ctx.semantic_covariance[3] = FixedQ32::from_raw(1);
        } else {
            exposure.risk.mean_loss = FixedQ32::from_raw(1);
        }
        let receipt = select_output_portfolio_v1(
            &ctx,
            &limits,
            &[candidate("baseline", 0, 0, true), exposure],
        )
        .expect("a positive-risk direction cannot bypass a zero budget");
        assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
        assert_eq!(receipt.allocations.len(), 1);
        assert_eq!(receipt.allocations[0].candidate_id, id("baseline"));
        assert_eq!(receipt.allocations[0].weight, FixedQ32::ONE);
        assert_eq!(receipt.total_risk, FixedQ32::ZERO);
    }

    // Zero budget must not ban a genuinely risk-free relative direction.
    let allowed = select_output_portfolio_v1(
        &context(2),
        &limits,
        &[
            candidate("baseline", 0, 0, true),
            candidate("actually-zero-risk", 80, 0, false),
        ],
    )
    .expect("the zero-risk feasible direction remains available");
    assert_eq!(
        allowed.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(allowed.total_risk, FixedQ32::ZERO);
}

#[test]
fn receipt_integrity_replay_rejects_tampered_fields() {
    let source = [
        candidate("baseline", 0, 0, true),
        candidate("direction", 80, 1, false),
    ];
    let state = context(source.len());
    let limits = budget(2);
    let receipt = select_output_portfolio_v1(&state, &limits, &source)
        .expect("deterministic advisory receipt");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    verify_output_portfolio_receipt_v1(&state, &limits, &source, &receipt)
        .expect("untampered receipt must replay exactly");

    let mut tampered_resource = receipt.clone();
    tampered_resource.total_resource = FixedQ32::ZERO;
    let mut tampered_latency = receipt.clone();
    tampered_latency.total_latency = FixedQ32::ZERO;
    let mut tampered_disposition = receipt.clone();
    tampered_disposition.disposition = OutputPortfolioDispositionV1::NoChange;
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
            verify_output_portfolio_receipt_v1(&state, &limits, &source, &forged)
                .expect_err("a forged advisory receipt must fail closed"),
            NduError::InvalidSolverReceipt("portfolio receipt replay")
        );
    }
}

#[test]
fn selection_digest_binds_every_displayed_advisory_component() {
    let source = [
        candidate("baseline", 0, 0, true),
        candidate("direction", 80, 1, false),
    ];
    let state = context(source.len());
    let limits = budget(2);
    let receipt = select_output_portfolio_v1(&state, &limits, &source)
        .expect("deterministic advisory receipt");
    let canonical = canonical_candidates(&state, &source).expect("canonical candidates");
    let covariance =
        canonical_covariance(&state, &source, &canonical).expect("canonical covariance");
    let fingerprint = |disposition: OutputPortfolioDispositionV1,
                       frontier: &[OutputPortfolioFrontierPointV1],
                       resource: FixedQ32,
                       latency: FixedQ32| {
        let mut changed = receipt.clone();
        changed.disposition = disposition;
        changed.frontier = frontier.to_vec();
        changed.total_resource = resource;
        changed.total_latency = latency;
        digest_selection(&state, &limits, &canonical, &covariance, &changed)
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
            OutputPortfolioDispositionV1::NoChange,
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

#[test]
fn selection_digest_binds_emitted_identity_and_candidate_snapshot_without_replay() {
    let candidates = [
        candidate("baseline", 0, 0, true),
        candidate("private-head", 60, 10, false),
    ];
    let state = context(candidates.len());
    let limits = budget(2);
    let receipt =
        select_output_portfolio_v1(&state, &limits, &candidates).expect("advisory receipt");
    let canonical = canonical_candidates(&state, &candidates).expect("canonical candidates");
    let covariance =
        canonical_covariance(&state, &candidates, &canonical).expect("canonical covariance");
    let digest_of = |value: &OutputPortfolioSelectionReceiptV1| {
        digest_selection(&state, &limits, &canonical, &covariance, value)
    };
    assert_eq!(digest_of(&receipt), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.objective_digest = Digest32::of_bytes(b"another objective");
    assert_ne!(digest_of(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.generation = Generation::new(2).expect("successor generation");
    assert_ne!(digest_of(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.encoder_digest = Digest32::of_bytes(b"another encoder");
    assert_ne!(digest_of(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.snapshot_digest = Digest32::of_bytes(b"another snapshot");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut tampered_candidates = canonical.clone();
    tampered_candidates[0].snapshot_digest = Digest32::of_bytes(b"foreign candidate snapshot");
    assert_ne!(
        digest_selection(&state, &limits, &tampered_candidates, &covariance, &receipt),
        receipt.selection_digest
    );
    let mut changed = receipt.clone();
    changed.total_risk = changed
        .total_risk
        .checked_add(FixedQ32::from_raw(1))
        .expect("risk range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);
    let mut changed = receipt.clone();
    changed.total_utility = changed
        .total_utility
        .checked_add(FixedQ32::from_raw(1))
        .expect("utility range");
    assert_ne!(digest_of(&changed), receipt.selection_digest);
}

#[test]
fn objective_bound_candidate_rejects_cross_objective_replay() {
    let state = context(2);
    let limits = budget(2);
    let mut foreign = candidate("same-feature-different-objective", 90, 0, false);
    foreign.objective_digest = Digest32::of_bytes(b"foreign-objective");
    let candidates = [candidate("baseline", 0, 0, true), foreign];
    assert_eq!(
        select_output_portfolio_v1(&state, &limits, &candidates)
            .expect_err("a Cell utility estimate belongs to exactly one objective"),
        NduError::InvalidSolverReceipt("portfolio candidate objective")
    );
    assert_eq!(
        output_efficient_frontier_v1(&state, &candidates)
            .expect_err("a frontier cannot contain cross-objective utility estimates"),
        NduError::InvalidSolverReceipt("portfolio candidate objective")
    );

    let mut changed_context = state;
    changed_context.objective_digest = Digest32::of_bytes(b"foreign-objective");
    assert_eq!(
        select_output_portfolio_v1(&changed_context, &limits, &candidates)
            .expect_err("switching the objective must not make the original baseline valid"),
        NduError::InvalidSolverReceipt("portfolio candidate objective")
    );
}

#[test]
fn negative_standalone_score_can_hedge_a_positive_cell_portfolio() {
    let mut measured = context(3);
    // Symmetric diagonally dominant covariance with a zero NoChange row.
    // The second direction has negative standalone value but positive
    // marginal gain after the first direction is admitted.
    measured.semantic_covariance[4] = q(50);
    measured.semantic_covariance[5] = q(-40);
    measured.semantic_covariance[7] = q(-40);
    measured.semantic_covariance[8] = q(40);
    let mut primary = candidate("a-primary", 60, 0, false);
    primary.weight_cap = q(50);
    let hedge = candidate("b-hedge", 0, 5, false);
    let isolated = select_output_portfolio_v1(
        &context(2),
        &budget(2),
        &[candidate("baseline", 0, 0, true), hedge.clone()],
    )
    .expect("reject isolated negative-value Cell");
    assert_eq!(isolated.disposition, OutputPortfolioDispositionV1::NoChange);

    let candidates = [candidate("baseline", 0, 0, true), primary, hedge];
    let limits = budget(3);
    let receipt = select_output_portfolio_v1(&measured, &limits, &candidates)
        .expect("admit a beneficial joint hedge");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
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
    assert!(receipt.total_risk < q(12));
    assert_eq!(receipt.allocations.len(), 3);
    verify_output_portfolio_receipt_v1(&measured, &limits, &candidates, &receipt)
        .expect("exact replay of covariance-dependent hedge");
}

#[test]
fn selection_digest_binds_all_published_receipt_fields_without_replay() {
    let context = context(2);
    let budget = budget(2);
    let candidates = [
        candidate("baseline", 0, 0, true),
        candidate("private-head", 60, 10, false),
    ];
    let receipt =
        select_output_portfolio_v1(&context, &budget, &candidates).expect("bounded receipt");
    let canonical = canonical_candidates(&context, &candidates).expect("canonical candidates");
    let covariance =
        canonical_covariance(&context, &candidates, &canonical).expect("canonical covariance");
    let digest_of = |value: &OutputPortfolioSelectionReceiptV1| {
        digest_selection(&context, &budget, &canonical, &covariance, value)
    };
    assert_eq!(digest_of(&receipt), receipt.selection_digest);
    assert_eq!(
        verify_output_portfolio_receipt_v1(&context, &budget, &candidates, &receipt),
        Ok(())
    );
    assert!(!receipt.frontier.is_empty());
    assert!(!receipt.allocations.is_empty());

    let mut changed = receipt.clone();
    changed.objective_digest = Digest32::of_bytes(b"other-objective");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.generation = Generation::new(2).expect("successor generation");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.encoder_digest = Digest32::of_bytes(b"other-encoder");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let mut changed = receipt.clone();
    changed.snapshot_digest = Digest32::of_bytes(b"other-snapshot");
    assert_ne!(digest_of(&changed), receipt.selection_digest);

    let one_ulp = FixedQ32::from_raw(1);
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
    changed.disposition = OutputPortfolioDispositionV1::NoChange;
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
        verify_output_portfolio_receipt_v1(&context, &budget, &candidates, &changed),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );
}

#[test]
fn selection_digest_rejects_forged_candidate_snapshot_without_full_replay() {
    let candidates = [
        candidate("baseline", 0, 0, true),
        candidate("private-head", 60, 10, false),
    ];
    let context = context(candidates.len());
    let budget = budget(2);
    let receipt =
        select_output_portfolio_v1(&context, &budget, &candidates).expect("advisory receipt");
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
    let first = candidate("first", 60, 10, false);
    let mut relabelled = candidate("second-id", 55, 5, false);
    // Different IDs, utilities and alleged risk estimates are not two
    // independent investments when the signed payload identity is the same.
    relabelled.candidate_digest = first.candidate_digest;
    relabelled.weight_cap = q(50);
    let candidates = [candidate("baseline", 0, 0, true), first, relabelled];
    let ctx = context(candidates.len());
    let expected = NduError::InvalidSolverReceipt("duplicate portfolio candidate digest");

    assert_eq!(
        select_output_portfolio_v1(&ctx, &budget(3), &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        output_efficient_frontier_v1(&ctx, &candidates),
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
        select_output_portfolio_v1(&context(3), &budget(3), &reordered),
        Err(expected)
    );
}

#[test]
fn a_relabelled_baseline_digest_cannot_be_a_risky_second_asset() {
    let baseline = candidate("baseline", 0, 0, true);
    let mut duplicate = candidate("new-id", 95, 0, false);
    duplicate.candidate_digest = baseline.candidate_digest;
    let candidates = [baseline, duplicate];
    assert_eq!(
        select_output_portfolio_v1(&context(2), &budget(2), &candidates),
        Err(NduError::InvalidSolverReceipt(
            "duplicate portfolio candidate digest"
        ))
    );
}

#[test]
fn portfolio_rejects_cross_objective_proposals_with_matching_snapshot_bytes() {
    let mut other_goal = candidate("other-goal", 95, 0, false);
    other_goal.objective_digest = Digest32::of_bytes(b"different-objective");
    let candidates = [candidate("baseline", 0, 0, true), other_goal];
    let ctx = context(candidates.len());
    let expected = NduError::InvalidSolverReceipt("portfolio candidate objective");

    assert_eq!(
        select_output_portfolio_v1(&ctx, &budget(2), &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        output_efficient_frontier_v1(&ctx, &candidates),
        Err(expected)
    );

    // Replaying with matching output bytes must not launder another
    // objective's future utility into the current control decision.
    let original = [
        candidate("baseline", 0, 0, true),
        candidate("same-snapshot", 30, 1, false),
    ];
    let receipt = select_output_portfolio_v1(&ctx, &budget(2), &original)
        .expect("original objective-bound advice");
    assert_eq!(
        verify_output_portfolio_receipt_v1(&ctx, &budget(2), &candidates, &receipt),
        Err(NduError::InvalidSolverReceipt(
            "portfolio candidate objective"
        ))
    );
}

#[path = "output_portfolio_original_replay_tests.rs"]
mod original_replay;
