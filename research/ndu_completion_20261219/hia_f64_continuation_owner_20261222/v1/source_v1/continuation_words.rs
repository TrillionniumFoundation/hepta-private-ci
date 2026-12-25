// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Thin host transport into the existing Native V3 public target constructor.
//! No HIA floating evaluation, FFI decoder, Bellman solver, or authority grant.
use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointEntropicError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub const MAX_WORD_ENTRIES: usize = 16_384;

#[derive(Clone, Debug, PartialEq)]
pub enum WordTargetError {
    EmptyOrExcessive,
    InvalidEtaWord,
    InvalidContinuationWord,
    NoncanonicalOrder,
    MissingOrNonzeroTerminal,
    InvalidIdentifier,
    Target(JointEntropicError),
}

/// Caller binds this source, the complete state-ID order, eta word, contract and
/// model/owner generation in its durable request. An entry is an IEEE binary64
/// BIT pattern, not an integer value to cast to f64.
pub fn freeze_continuation_words_v1(
    id: StableId,
    reward_contract: Digest32,
    eta_word: u64,
    rows: Vec<(StableId, u64)>,
) -> Result<FrozenJointEntropicTargetV1, WordTargetError> {
    if rows.is_empty() || rows.len() > MAX_WORD_ENTRIES {
        return Err(WordTargetError::EmptyOrExcessive);
    }
    let eta = f64::from_bits(eta_word);
    if !eta.is_finite() || eta <= 0.0 {
        return Err(WordTargetError::InvalidEtaWord);
    }
    let terminal = StableId::new("mp1.terminal")
        .map_err(|_| WordTargetError::InvalidIdentifier)?;
    let mut previous: Option<StableId> = None;
    let mut terminal_seen = false;
    let mut entries = Vec::with_capacity(rows.len());
    for (state, word) in rows {
        if previous.as_ref().is_some_and(|old| old >= &state) {
            return Err(WordTargetError::NoncanonicalOrder);
        }
        let value = f64::from_bits(word);
        if !value.is_finite() {
            return Err(WordTargetError::InvalidContinuationWord);
        }
        if state == terminal {
            // Canonical +0; Native's original constructor allows either sign.
            if word != 0 {
                return Err(WordTargetError::MissingOrNonzeroTerminal);
            }
            terminal_seen = true;
        }
        previous = Some(state.clone());
        entries.push((state, value));
    }
    if !terminal_seen {
        return Err(WordTargetError::MissingOrNonzeroTerminal);
    }
    FrozenJointEntropicTargetV1::new(id, reward_contract, eta, entries)
        .map_err(WordTargetError::Target)
}

// The caller supplies the returned target unchanged to
// JointPortfolioHostV1::new(config, context, joint_model, target, states, control).
// Its complete legal menu, net paid-Emit rewards, WorkControl and actual joint
// feedback checks remain the unchanged ca4bf Native implementation. This module
// creates no model law, MAC estimate, numerical/population bound or receipt.

#[cfg(test)]
#[path = "../qualification_v1/continuation_words_tests.rs"]
mod tests;
