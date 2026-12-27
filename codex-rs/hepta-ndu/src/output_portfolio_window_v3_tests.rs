use crate::NduError;
use crate::OutputPortfolioBudgetV2;
use crate::OutputPortfolioCandidateV2;
use crate::OutputPortfolioContextV2;
use crate::OutputPortfolioDispositionV2;
use crate::OutputPortfolioObjectiveCandidateV2;
use crate::OutputProtocolV2;
use crate::SemanticRiskEstimateV2;
use crate::select_objective_bound_portfolio_v2;
use crate::select_window_bound_portfolio_v3;
use crate::verify_window_bound_portfolio_receipt_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn fixture() -> (
    OutputPortfolioContextV2,
    OutputPortfolioBudgetV2,
    Vec<OutputPortfolioObjectiveCandidateV2>,
) {
    let context = OutputPortfolioContextV2 {
        objective_digest: Digest32::of_bytes(b"window-receipt-objective"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        future_window_digest: Digest32::of_bytes(b"future-window"),
        semantic_covariance: vec![FixedQ32::ZERO; 4],
    };
    let budget = OutputPortfolioBudgetV2 {
        max_selected: 1,
        risk_budget: FixedQ32::ONE,
        resource_budget: FixedQ32::ONE,
        latency_budget: FixedQ32::ONE,
        risk_aversion: FixedQ32::ONE,
        cvar_aversion: FixedQ32::ONE,
        failure_aversion: FixedQ32::ONE,
        inconsistency_aversion: FixedQ32::ONE,
        resource_price: FixedQ32::ZERO,
        latency_price: FixedQ32::ZERO,
        switch_penalty: FixedQ32::ZERO,
    };
    let baseline = OutputPortfolioCandidateV2 {
        candidate_id: StableId::new("baseline").expect("baseline id"),
        candidate_digest: Digest32::of_bytes(b"baseline-proposal"),
        snapshot_digest: context.snapshot_digest,
        generation: context.generation,
        encoder_digest: context.encoder_digest,
        composition_domain_digest: Digest32::ZERO,
        protocol: OutputProtocolV2::NoChange,
        utility_delta: FixedQ32::ZERO,
        risk: SemanticRiskEstimateV2 {
            future_window_digest: context.future_window_digest,
            mean_loss: FixedQ32::ZERO,
            cvar_loss: FixedQ32::ZERO,
            failure_probability: ProbabilityQ32::ZERO,
            cross_modal_inconsistency: FixedQ32::ZERO,
        },
        resource_cost: FixedQ32::ZERO,
        latency_cost: FixedQ32::ZERO,
        weight_cap: FixedQ32::ONE,
        is_no_change: true,
    };
    let direction = OutputPortfolioCandidateV2 {
        candidate_id: StableId::new("direction").expect("direction id"),
        candidate_digest: Digest32::of_bytes(b"direction-proposal"),
        composition_domain_digest: Digest32::of_bytes(b"shared-output-space"),
        protocol: OutputProtocolV2::TextLogit,
        utility_delta: FixedQ32::ONE,
        is_no_change: false,
        ..baseline.clone()
    };
    let candidates = vec![
        OutputPortfolioObjectiveCandidateV2 {
            objective_digest: context.objective_digest,
            candidate: baseline,
        },
        OutputPortfolioObjectiveCandidateV2 {
            objective_digest: context.objective_digest,
            candidate: direction,
        },
    ];
    (context, budget, candidates)
}

#[test]
fn public_selector_preserves_the_complete_v2_decision() {
    let (context, budget, candidates) = fixture();
    let expected = select_objective_bound_portfolio_v2(&context, &budget, &candidates)
        .expect("existing objective-bound decision");
    let receipt = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("explicit window receipt");
    assert_eq!(receipt.decision, expected);
    assert_eq!(receipt.future_window_digest, context.future_window_digest);
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &receipt),
        Ok(())
    );
}

#[test]
fn public_window_tampering_is_rejected() {
    let (context, budget, candidates) = fixture();
    let mut receipt = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("explicit window receipt");
    receipt.future_window_digest = Digest32::of_bytes(b"different-window");
    assert_ne!(
        super::digest_window_receipt(&receipt),
        receipt.window_receipt_digest
    );
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &receipt),
        Err(NduError::InvalidSolverReceipt(
            "portfolio receipt future window"
        ))
    );
}

#[test]
fn changed_inner_decision_cannot_hide_behind_an_unchanged_outer_digest() {
    let (context, budget, candidates) = fixture();
    let original = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("explicit window receipt");
    let mut forged = original.clone();
    forged.decision.total_utility = FixedQ32::ZERO;
    assert_ne!(forged.decision, original.decision);
    assert_eq!(forged.window_receipt_digest, original.window_receipt_digest);
    assert_eq!(
        forged.decision.selection_digest,
        original.decision.selection_digest
    );
    assert_eq!(
        super::digest_window_receipt(&forged),
        forged.window_receipt_digest
    );
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &forged),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );
}

#[test]
fn outer_digest_tampering_is_rejected_after_valid_v2_replay() {
    let (context, budget, candidates) = fixture();
    let mut receipt = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("explicit window receipt");
    receipt.window_receipt_digest = Digest32::of_bytes(b"forged-window-receipt");
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &receipt),
        Err(NduError::InvalidSolverReceipt(
            "portfolio window receipt digest"
        ))
    );
}

#[test]
fn a_different_valid_window_changes_both_receipt_digests() {
    let (mut context, budget, mut candidates) = fixture();
    let original = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("original window receipt");
    context.future_window_digest = Digest32::of_bytes(b"next-independent-window");
    for candidate in &mut candidates {
        candidate.candidate.risk.future_window_digest = context.future_window_digest;
    }
    let changed = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("new window receipt");
    assert_eq!(changed.future_window_digest, context.future_window_digest);
    assert_ne!(
        changed.decision.selection_digest,
        original.decision.selection_digest
    );
    assert_ne!(
        changed.window_receipt_digest,
        original.window_receipt_digest
    );
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &changed),
        Ok(())
    );
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &original),
        Err(NduError::InvalidSolverReceipt("portfolio receipt replay"))
    );
}

#[test]
fn zero_window_obeys_the_existing_v2_rejection() {
    let (mut context, budget, mut candidates) = fixture();
    let original = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("nonzero window receipt");
    context.future_window_digest = Digest32::ZERO;
    for candidate in &mut candidates {
        candidate.candidate.risk.future_window_digest = Digest32::ZERO;
    }
    let expected = NduError::InvalidSolverReceipt("portfolio context digest");
    assert_eq!(
        select_objective_bound_portfolio_v2(&context, &budget, &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        select_window_bound_portfolio_v3(&context, &budget, &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &original),
        Err(expected)
    );
}

#[test]
fn candidate_window_mismatch_obeys_the_existing_v2_rejection() {
    let (context, budget, mut candidates) = fixture();
    candidates[1].candidate.risk.future_window_digest =
        Digest32::of_bytes(b"unrelated-risk-window");
    let expected = NduError::InvalidSolverReceipt("future-window digest");
    assert_eq!(
        select_objective_bound_portfolio_v2(&context, &budget, &candidates),
        Err(expected.clone())
    );
    assert_eq!(
        select_window_bound_portfolio_v3(&context, &budget, &candidates),
        Err(expected)
    );
}

#[test]
fn candidate_objectives_are_not_inferred_from_context() {
    let (context, budget, candidates) = fixture();
    for index in 0..candidates.len() {
        let mut changed = candidates.clone();
        changed[index].objective_digest = Digest32::of_bytes(b"unrelated-objective");
        assert_eq!(
            select_window_bound_portfolio_v3(&context, &budget, &changed),
            Err(NduError::InvalidSolverReceipt(
                "portfolio candidate objective"
            ))
        );
    }
}

#[test]
fn no_change_retains_an_explicit_replayable_window() {
    let (mut context, budget, mut candidates) = fixture();
    candidates.truncate(/*len*/ 1);
    context.semantic_covariance = vec![FixedQ32::ZERO];
    let expected = select_objective_bound_portfolio_v2(&context, &budget, &candidates)
        .expect("existing no-change decision");
    let receipt = select_window_bound_portfolio_v3(&context, &budget, &candidates)
        .expect("no-change window receipt");
    assert_eq!(receipt.decision, expected);
    assert_eq!(
        receipt.decision.disposition,
        OutputPortfolioDispositionV2::NoChange
    );
    assert_eq!(receipt.future_window_digest, context.future_window_digest);
    assert_eq!(
        verify_window_bound_portfolio_receipt_v3(&context, &budget, &candidates, &receipt),
        Ok(())
    );
}
