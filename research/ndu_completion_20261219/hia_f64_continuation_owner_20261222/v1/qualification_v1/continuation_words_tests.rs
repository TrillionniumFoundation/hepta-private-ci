// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Planned isolated tests of this adapter; no Native backend or HIA invocation.
use super::*;

fn state(name: &str) -> StableId {
    StableId::new(name).unwrap()
}
fn target(rows: Vec<(StableId, u64)>) -> Result<FrozenJointEntropicTargetV1, WordTargetError> {
    freeze_continuation_words_v1(state("fixture"), Digest32::of_bytes(b"fixture-contract"),
                                1.0_f64.to_bits(), rows)
}

#[test]
fn exact_words_preserve_nonterminal_negative_zero() {
    let value = target(vec![(state("a"), (-0.0_f64).to_bits()),
                            (state("mp1.terminal"), 0)]).unwrap();
    assert_eq!(value.continuation_value(&state("a")).unwrap().to_bits(),
               (-0.0_f64).to_bits());
    assert_eq!(value.continuation_value(&state("mp1.terminal")), Some(0.0));
}

#[test]
fn terminal_is_present_and_canonical_positive_zero() {
    assert!(matches!(target(vec![(state("a"), 0)]),
                     Err(WordTargetError::MissingOrNonzeroTerminal)));
    assert!(matches!(target(vec![(state("mp1.terminal"), (-0.0_f64).to_bits())]),
                     Err(WordTargetError::MissingOrNonzeroTerminal)));
}

#[test]
fn nonfinite_word_and_nonpositive_eta_reject() {
    for word in [f64::INFINITY.to_bits(), f64::NAN.to_bits()] {
        assert!(matches!(target(vec![(state("a"), word), (state("mp1.terminal"), 0)]),
                         Err(WordTargetError::InvalidContinuationWord)));
    }
    for eta in [0.0_f64, -1.0, f64::INFINITY] {
        assert!(matches!(freeze_continuation_words_v1(state("fixture"),
            Digest32::of_bytes(b"fixture-contract"), eta.to_bits(),
            vec![(state("mp1.terminal"), 0)]), Err(WordTargetError::InvalidEtaWord)));
    }
}

#[test]
fn duplicate_and_noncanonical_order_reject() {
    for rows in [vec![(state("a"), 0), (state("a"), 0), (state("mp1.terminal"), 0)],
                 vec![(state("mp1.terminal"), 0), (state("a"), 0)]] {
        assert!(matches!(target(rows), Err(WordTargetError::NoncanonicalOrder)));
    }
}
