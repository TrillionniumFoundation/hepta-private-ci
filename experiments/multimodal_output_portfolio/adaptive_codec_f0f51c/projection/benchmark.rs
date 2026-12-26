//! Source-level replay against the unmodified frozen Q32 portfolio selector.
//! Use a temporary working tree containing the pinned input modules.
#![forbid(unsafe_code)]

mod error;
mod fixed;
mod output_portfolio;
mod output_portfolio_types;

use codex_hepta_types::{Digest32, FixedQ32 as Q, Generation, ProbabilityQ32, StableId};
use error::NduError;
use output_portfolio::{select_output_portfolio_v1, verify_output_portfolio_receipt_v1};
use output_portfolio_types::{
    OutputPortfolioBudgetV1, OutputPortfolioCandidateV1, OutputPortfolioContextV1,
    OutputProtocolV1, SemanticRiskEstimateV1,
};

fn sample(
    x: &OutputPortfolioContextV1,
    name: &str,
    ticks: i64,
    base: bool,
) -> OutputPortfolioCandidateV1 {
    let mut binding = name.as_bytes().to_vec();
    binding.extend_from_slice(&ticks.to_le_bytes());
    OutputPortfolioCandidateV1 {
        candidate_id: StableId::new(name).unwrap(),
        candidate_digest: Digest32::of_bytes(&binding),
        objective_digest: x.objective_digest,
        generation: x.generation,
        encoder_digest: x.encoder_digest,
        snapshot_digest: x.snapshot_digest,
        composition_domain_digest: if base {
            Digest32::ZERO
        } else {
            Digest32::of_bytes(b"shared-logits")
        },
        protocol: if base {
            OutputProtocolV1::NoChange
        } else {
            OutputProtocolV1::TextLogit
        },
        utility_delta: Q::from_raw(ticks << 27),
        risk: SemanticRiskEstimateV1 {
            future_window_digest: x.future_window_digest,
            mean_loss: Q::ZERO,
            cvar_loss: Q::ZERO,
            failure_probability: ProbabilityQ32::ZERO,
            cross_modal_inconsistency: Q::ZERO,
        },
        resource_cost: Q::ZERO,
        latency_cost: Q::ZERO,
        weight_cap: Q::ONE,
        is_no_change: base,
    }
}

fn main() {
    let mut covariance = vec![Q::ZERO; 9];
    covariance[4] = Q::from_raw(1_i64 << 31);
    covariance[8] = Q::from_raw(1_i64 << 31);
    let x = OutputPortfolioContextV1 {
        objective_digest: Digest32::of_bytes(b"quadratic"),
        generation: Generation::new(1).unwrap(),
        encoder_digest: Digest32::of_bytes(b"same encoder"),
        snapshot_digest: Digest32::of_bytes(b"same sample"),
        future_window_digest: Digest32::of_bytes(b"fixture only"),
        semantic_covariance: covariance,
    };
    let b = OutputPortfolioBudgetV1 {
        max_selected: 3,
        risk_budget: Q::ONE,
        resource_budget: Q::ONE,
        latency_budget: Q::ONE,
        risk_aversion: Q::ONE,
        cvar_aversion: Q::ONE,
        failure_aversion: Q::ONE,
        inconsistency_aversion: Q::ONE,
        resource_price: Q::ZERO,
        latency_price: Q::ZERO,
        switch_penalty: Q::ZERO,
    };
    for i in 0..=32 {
        for j in 0..=32 {
            let choices = [
                sample(&x, "base", 0, true),
                sample(&x, "first", i, false),
                sample(&x, "second", j, false),
            ];
            let r = select_output_portfolio_v1(&x, &b, &choices).expect("selector");
            verify_output_portfolio_receipt_v1(&x, &b, &choices, &r).expect("round trip");
            let mut w = [0_i64; 3];
            for a in &r.allocations {
                let index = choices
                    .iter()
                    .position(|c| c.candidate_id == a.candidate_id)
                    .unwrap();
                w[index] = a.weight.raw();
            }
            let utility = r.total_utility.raw();
            let risk = r.total_risk.raw();
            let [rest, left, right] = w;
            println!("{i} {j} {rest} {left} {right} {utility} {risk}");
        }
    }
}
