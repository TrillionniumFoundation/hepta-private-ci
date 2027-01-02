//! Original portfolio regressions retained from the seven reviewed source histories.
//! They run against current canonical arithmetic and the complete V2 receipt digest.

use crate::replay_verify_output_portfolio_selection_v1;
use crate::verify_output_portfolio_selection_v1;
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn replay_verifier_accepts_exact_candidate_and_rejects_receipt_mutations() {
    let ctx = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let proposals = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "direction",
            /*utility*/ 80,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
    ];
    let receipt = select_output_portfolio_v1(&ctx, &limits, &proposals)
        .expect("deterministic advisory selection");
    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    verify_output_portfolio_selection_v1(&ctx, &limits, &proposals, &receipt)
        .expect("same candidate and evidence replay");

    let expected_failure = NduError::InvalidSolverReceipt("portfolio selection receipt mismatch");
    let mut wrong_digest = receipt.clone();
    wrong_digest.selection_digest = Digest32::ZERO;
    assert_eq!(
        verify_output_portfolio_selection_v1(&ctx, &limits, &proposals, &wrong_digest)
            .expect_err("digest mutation cannot be replayed"),
        expected_failure
    );

    let mut forged_disposition = receipt.clone();
    forged_disposition.disposition = OutputPortfolioDispositionV1::NoChange;
    assert_eq!(
        verify_output_portfolio_selection_v1(&ctx, &limits, &proposals, &forged_disposition)
            .expect_err("advisory cannot masquerade as abstention"),
        expected_failure
    );

    let mut forged_weight = receipt.clone();
    forged_weight.allocations[0].weight = q(/*percent*/ 99);
    assert_eq!(
        verify_output_portfolio_selection_v1(&ctx, &limits, &proposals, &forged_weight)
            .expect_err("allocation tampering cannot be replayed"),
        expected_failure
    );

    let mut forged_frontier = receipt;
    forged_frontier.frontier.clear();
    assert_eq!(
        verify_output_portfolio_selection_v1(&ctx, &limits, &proposals, &forged_frontier)
            .expect_err("frontier omission cannot be replayed"),
        expected_failure
    );
}

#[test]
fn replay_verifier_refuses_repricing_and_covariance_substitution() {
    let ctx = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let proposals = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "direction",
            /*utility*/ 80,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
    ];
    let receipt = select_output_portfolio_v1(&ctx, &limits, &proposals)
        .expect("deterministic advisory selection");

    let mut repriced = limits.clone();
    repriced.risk_aversion = q(/*percent*/ 50);
    assert_eq!(
        verify_output_portfolio_selection_v1(&ctx, &repriced, &proposals, &receipt)
            .expect_err("different risk pricing cannot reuse receipt"),
        NduError::InvalidSolverReceipt("portfolio selection receipt mismatch")
    );

    let mut altered_covariance = ctx.clone();
    altered_covariance.semantic_covariance[3] = q(/*percent*/ 5);
    assert_eq!(
        verify_output_portfolio_selection_v1(&altered_covariance, &limits, &proposals, &receipt,)
            .expect_err("different loss covariance cannot reuse receipt"),
        NduError::InvalidSolverReceipt("portfolio selection receipt mismatch")
    );

    let mut stale = proposals[1].clone();
    stale.generation = Generation::new(/*value*/ 2).expect("generation");
    assert_eq!(
        verify_output_portfolio_selection_v1(
            &ctx,
            &limits,
            &[proposals[0].clone(), stale],
            &receipt,
        )
        .expect_err("replay cannot admit a stale generation"),
        NduError::InvalidSolverReceipt("portfolio candidate generation")
    );
}

#[test]
fn replay_rejects_altered_portfolio_receipt_even_when_digest_is_unchanged() {
    let ctx = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let inputs = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "candidate",
            /*utility*/ 80,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
    ];
    let genuine = select_output_portfolio_v1(&ctx, &limits, &inputs).expect("construct advisory");
    replay_verify_output_portfolio_selection_v1(&ctx, &limits, &inputs, &genuine)
        .expect("original receipt replays");

    let reordered = [inputs[1].clone(), inputs[0].clone()];
    replay_verify_output_portfolio_selection_v1(&ctx, &limits, &reordered, &genuine)
        .expect("canonical permutation replays");

    let rejected = |changed: OutputPortfolioSelectionReceiptV1| {
        assert_eq!(
            replay_verify_output_portfolio_selection_v1(&ctx, &limits, &inputs, &changed)
                .expect_err("no mutated receipt may replay"),
            NduError::InvalidSolverReceipt("portfolio receipt replay mismatch")
        );
    };
    let mut changed = genuine.clone();
    changed.total_resource = q(/*percent*/ 77);
    rejected(changed);
    let mut changed = genuine.clone();
    changed.total_latency = q(/*percent*/ 77);
    rejected(changed);
    let mut changed = genuine.clone();
    changed.total_risk = q(/*percent*/ 77);
    rejected(changed);
    let mut changed = genuine.clone();
    changed.frontier[0].semantic_risk = q(/*percent*/ 77);
    rejected(changed);
    let mut changed = genuine.clone();
    changed.allocations[0].weight = q(/*percent*/ 50);
    rejected(changed);
    let mut changed = genuine.clone();
    changed.disposition = OutputPortfolioDispositionV1::NoChange;
    rejected(changed);
    let mut changed = genuine;
    changed.selection_digest = Digest32::of_bytes(b"forged-receipt");
    rejected(changed);
}

#[test]
fn receipt_digest_commits_resource_latency_and_frontier_outputs() {
    let ctx = context(/*count*/ 2);
    let limits = budget(/*max_selected*/ 2);
    let inputs = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "direction",
            /*utility*/ 80,
            /*risk_value*/ 10,
            /*is_no_change*/ false,
        ),
    ];
    let genuine = select_output_portfolio_v1(&ctx, &limits, &inputs).expect("construct advisory");
    let sorted = canonical_candidates(&ctx, &inputs).expect("canonical candidates");
    let covariance = canonical_covariance(&ctx, &inputs, &sorted).expect("canonical covariance");
    let calculate =
        |frontier: &[OutputPortfolioFrontierPointV1], resource: FixedQ32, latency: FixedQ32| {
            let mut complete = genuine.clone();
            complete.frontier = frontier.to_vec();
            complete.total_resource = resource;
            complete.total_latency = latency;
            digest_selection(&ctx, &limits, &sorted, &covariance, &complete)
        };
    assert_eq!(
        genuine.selection_digest,
        calculate(
            &genuine.frontier,
            genuine.total_resource,
            genuine.total_latency,
        )
    );
    assert_ne!(
        genuine.selection_digest,
        calculate(&genuine.frontier, q(/*percent*/ 77), genuine.total_latency)
    );
    assert_ne!(
        genuine.selection_digest,
        calculate(&genuine.frontier, genuine.total_resource, q(/*percent*/ 77))
    );
    let mut altered_frontier = genuine.frontier.clone();
    altered_frontier[0].semantic_risk = q(/*percent*/ 77);
    assert_ne!(
        genuine.selection_digest,
        calculate(
            &altered_frontier,
            genuine.total_resource,
            genuine.total_latency,
        )
    );
}

#[test]
fn frontier_rejects_nonzero_no_change_covariance() {
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        candidate(
            "asset", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
        ),
    ];
    let mut bad = context(/*count*/ 2);
    bad.semantic_covariance[0] = q(/*percent*/ 10);
    let error = output_efficient_frontier_v1(&bad, &candidates)
        .expect_err("a corrupted no-change covariance cannot enter the frontier");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("no-change covariance")
    );
    let error = select_output_portfolio_v1(&bad, &budget(/*max_selected*/ 2), &candidates)
        .expect_err("selection and frontier must enforce identical covariance bounds");
    assert_eq!(
        error,
        NduError::InvalidSolverReceipt("no-change covariance")
    );
}

#[test]
fn multiple_partial_directions_never_hide_the_residual_no_change_slot() {
    let mut a = candidate(
        "first", /*utility*/ 80, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    a.weight_cap = q(/*percent*/ 30);
    let mut b = candidate(
        "second", /*utility*/ 70, /*risk_value*/ 0, /*is_no_change*/ false,
    );
    b.weight_cap = q(/*percent*/ 30);
    let candidates = [
        candidate(
            "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
        ),
        a,
        b,
    ];

    let two_slots = select_output_portfolio_v1(
        &context(/*count*/ 3),
        &budget(/*max_selected*/ 2),
        &candidates,
    )
    .expect("at most one continuous head plus no-change");
    assert_eq!(two_slots.allocations.len(), 2);
    assert!(
        !two_slots
            .allocations
            .iter()
            .any(|item| item.candidate_id == id("second"))
    );

    let three_slots = select_output_portfolio_v1(
        &context(/*count*/ 3),
        &budget(/*max_selected*/ 3),
        &candidates,
    )
    .expect("two heads plus an explicit no-change remainder");
    assert_eq!(three_slots.allocations.len(), 3);
    assert_eq!(
        three_slots
            .allocations
            .iter()
            .map(|item| item.weight)
            .try_fold(FixedQ32::ZERO, codex_hepta_types::FixedQ32::checked_add)
            .expect("checked portfolio weight sum"),
        FixedQ32::ONE
    );
}

#[test]
fn frontier_rejects_a_nonzero_risk_free_baseline_covariance() {
    let candidates = [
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
    // Both matrices are symmetric, nonnegative and diagonally dominant,
    // so covariance validation alone cannot enforce the risk-free asset.
    for matrix in [
        [
            q(/*percent*/ 1),
            FixedQ32::ZERO,
            FixedQ32::ZERO,
            q(/*percent*/ 1),
        ],
        [
            q(/*percent*/ 1),
            q(/*percent*/ 1),
            q(/*percent*/ 1),
            q(/*percent*/ 1),
        ],
    ] {
        let mut invalid = context(/*count*/ 2);
        invalid.semantic_covariance = matrix.to_vec();
        let error = output_efficient_frontier_v1(&invalid, &candidates)
            .expect_err("risk-free baseline covariance must fail closed");
        assert_eq!(
            error,
            NduError::InvalidSolverReceipt("no-change covariance")
        );
        let error = select_output_portfolio_v1(&invalid, &budget(/*max_selected*/ 2), &candidates)
            .expect_err("selection and frontier must reject the same risk context");
        assert_eq!(
            error,
            NduError::InvalidSolverReceipt("no-change covariance")
        );
    }
}

#[test]
fn covariance_can_make_a_locally_positive_cell_worse_than_no_change() {
    let mut shared_context = context(/*count*/ 2);
    // The candidate has 40% estimated utility and no standalone mean loss,
    // but 60% covariance risk; this must not be an advisory promotion.
    shared_context.semantic_covariance[3] = q(/*percent*/ 60);
    let receipt = select_output_portfolio_v1(
        &shared_context,
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "high-covariance",
                /*utility*/ 40,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("covariance-aware no-change fallback");

    assert_eq!(receipt.disposition, OutputPortfolioDispositionV1::NoChange);
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(receipt.allocations[0].candidate_id, id("baseline"));
    assert_eq!(receipt.allocations[0].weight, FixedQ32::ONE);
    assert_eq!(receipt.total_utility, FixedQ32::ZERO);
    assert_eq!(receipt.total_risk, FixedQ32::ZERO);
    assert_eq!(receipt.total_resource, FixedQ32::ZERO);
}

#[test]
fn covariance_risk_below_net_utility_allows_advisory_selection() {
    let mut shared_context = context(/*count*/ 2);
    shared_context.semantic_covariance[3] = q(/*percent*/ 5);
    let receipt = select_output_portfolio_v1(
        &shared_context,
        &budget(/*max_selected*/ 1),
        &[
            candidate(
                "baseline", /*utility*/ 0, /*risk_value*/ 0, /*is_no_change*/ true,
            ),
            candidate(
                "measured-improvement",
                /*utility*/ 40,
                /*risk_value*/ 0,
                /*is_no_change*/ false,
            ),
        ],
    )
    .expect("bounded covariance-aware selection");

    assert_eq!(
        receipt.disposition,
        OutputPortfolioDispositionV1::AdvisorySelection
    );
    assert_eq!(receipt.allocations.len(), 1);
    assert_eq!(
        receipt.allocations[0].candidate_id,
        id("measured-improvement")
    );
    assert_eq!(receipt.total_risk, q(/*percent*/ 5));
    assert_eq!(receipt.total_utility, q(/*percent*/ 40));
}
