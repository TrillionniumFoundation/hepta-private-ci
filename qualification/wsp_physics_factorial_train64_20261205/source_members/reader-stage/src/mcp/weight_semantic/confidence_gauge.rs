// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Fixed arithmetic for an immutable-body confidence-gauge control extension.

use super::*;

pub const PROFILE: &str = "hepta.joint-renewal.confidence-gauge.normalized-policy-delta-guard.v1";
pub const WORDS: usize = 4373;
pub const ARITHMETIC: &str = "hepta.confidence-gauge.f64-nearest-even.v1";

pub(super) struct Scores {
    pub scores: [f64; 6],
    pub new_logit: f64,
    pub old_belief: f64,
    pub new_belief: f64,
    pub old_confidence: f64,
    pub new_confidence: f64,
    pub shift: f64,
}

pub(super) fn scores(encoded: &EncodedPrediction, head: &[f64; 49]) -> Result<Scores> {
    ensure!(
        encoded.hidden.len() == 48 && encoded.out.len() == 4,
        "confidence-gauge source geometry"
    );
    let old_belief = sigmoid(encoded.out[3]);
    // Match the original readout: 48 separate multiply/add steps, then the bias.
    let new_logit = dot(&head[..48], &encoded.hidden) + head[48];
    let new_belief = sigmoid(new_logit);
    let old_terminals = [1. - 2. * old_belief, 2. * old_belief - 1.];
    let new_terminals = [1. - 2. * new_belief, 2. * new_belief - 1.];
    ensure!(
        old_terminals[0] == -old_terminals[1] && new_terminals[0] == -new_terminals[1],
        "terminal numerical antisymmetry"
    );
    let old_confidence = old_terminals[0].max(old_terminals[1]);
    let new_confidence = new_terminals[0].max(new_terminals[1]);
    let shift = new_confidence - old_confidence;
    let scores = [
        0. + shift,
        encoded.out[0] + shift,
        encoded.out[1] + shift,
        encoded.out[2] + shift,
        new_terminals[0],
        new_terminals[1],
    ];
    ensure!(
        new_logit.is_finite() && scores.iter().all(|x| x.is_finite()),
        "nonfinite confidence-gauge result"
    );
    Ok(Scores {
        scores,
        new_logit,
        old_belief,
        new_belief,
        old_confidence,
        new_confidence,
        shift,
    })
}

#[derive(Serialize)]
pub struct AuditRow {
    pub state: State,
    pub state_key_hex: String,
    pub state_sha256: String,
    pub hidden_f64_le_hex: String,
    pub base_head_f64_le_hex: String,
    pub new_b_logit_f64_le_hex: String,
    pub baseline_scores_f64_le_hex: String,
    pub candidate_scores_f64_le_hex: String,
    pub confidences_and_shift_f64_le_hex: String,
    pub beliefs_f64_le_hex: String,
    pub legal: [bool; 6],
    pub baseline_action: usize,
    pub candidate_action: usize,
    pub native_body_call_indicator: u8,
    pub native_appended_head_call_indicator: u8,
}

fn words(values: &[f64]) -> String {
    hex(&values
        .iter()
        .flat_map(|x| x.to_le_bytes())
        .collect::<Vec<_>>())
}

pub(super) fn audit_row(
    state: &State,
    encoded: &EncodedPrediction,
    baseline: [f64; 6],
    details: &Scores,
    legal: [bool; 6],
    actions: [usize; 2],
) -> Result<AuditRow> {
    let key = b49::full_key(state)?;
    let mut hidden = encoded.hidden.clone();
    hidden.push(1.);
    // This row is emitted only after the one base encoder call and appended-head
    // call have returned. No terminal shortcut or cached-score path precedes it.
    Ok(AuditRow {
        state: state.clone(),
        state_key_hex: hex(&key),
        state_sha256: sha(&key),
        hidden_f64_le_hex: words(&hidden),
        base_head_f64_le_hex: words(&encoded.out),
        new_b_logit_f64_le_hex: words(&[details.new_logit]),
        baseline_scores_f64_le_hex: words(&baseline),
        candidate_scores_f64_le_hex: words(&details.scores),
        confidences_and_shift_f64_le_hex: words(&[
            details.old_confidence,
            details.new_confidence,
            details.shift,
        ]),
        beliefs_f64_le_hex: words(&[details.old_belief, details.new_belief]),
        legal,
        baseline_action: actions[0],
        candidate_action: actions[1],
        native_body_call_indicator: 1,
        native_appended_head_call_indicator: 1,
    })
}

#[cfg(test)]
#[path = "confidence_gauge_tests.rs"]
mod tests;
