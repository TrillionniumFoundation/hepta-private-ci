use pretty_assertions::assert_eq;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use super::PreferenceState;
use super::digest_state;
use super::normalize_preference_values;
use super::solve_normalized_reference;
use super::solve_preference_target;
use crate::AxisValue;
use crate::NduError;
use crate::SubjectClass;

fn values(raw: &[i64]) -> Vec<AxisValue> {
    raw.iter()
        .enumerate()
        .map(|(index, value)| AxisValue {
            axis: StableId::new(format!("axis-{index:02}"))
                .unwrap_or_else(|error| panic!("fixed valid axis: {error:?}")),
            value: FixedQ32::from_raw(*value),
        })
        .collect()
}

fn initial(raw: &[i64], revision: u64) -> PreferenceState {
    let mut state = PreferenceState::genesis(
        StableId::new("native-preference-subject")
            .unwrap_or_else(|error| panic!("fixed valid subject: {error:?}")),
        SubjectClass::Agent,
        values(raw),
    )
    .unwrap_or_else(|error| panic!("bounded reference state: {error:?}"));
    state.revision = Revision::new(revision)
        .unwrap_or_else(|error| panic!("nonzero reference revision: {error:?}"));
    state.state_digest = digest_state(
        &state.subject_id,
        state.subject_class,
        state.revision,
        state.predecessor_digest,
        &state.values,
    );
    state
}

fn compare(current: &[i64], desired: &[i64], eta: i64, revision: u64) {
    let state = initial(current, revision);
    let mut target = values(desired);
    normalize_preference_values(&mut target)
        .unwrap_or_else(|error| panic!("bounded canonical target: {error:?}"));
    let expected = solve_normalized_reference(state.clone(), &target, FixedQ32::from_raw(eta));
    // Exercise the original axis normalization before the complete HIA loop.
    target.reverse();
    let actual = solve_preference_target(state, target, FixedQ32::from_raw(eta));
    assert_eq!(
        actual, expected,
        "state, per-step revisions/digests, termination or domain error differ: eta={eta}, revision={revision}"
    );
}

#[test]
fn full_native_preference_matches_original_rust_states_receipts_and_errors() {
    let one = FixedQ32::ONE.raw();
    for eta in [1 << 28, (1 << 28) + 1, (1 << 30) - 1, 1 << 30] {
        for delta in [0, 1, 4095, 4096, 4097, 8192, one] {
            for sign in [-1, 1] {
                compare(&[0], &[sign * delta], eta, 1);
            }
        }
        compare(&[-one, one], &[one, -one], eta, 1);
        for dimensions in [1, 2, 3, 16, 63, 64] {
            let current: Vec<_> = (0..dimensions)
                .map(|i| if i % 2 == 0 { -one } else { one })
                .collect();
            let target: Vec<_> = current.iter().map(|value| -*value).collect();
            compare(&current, &target, eta, 1);
        }
    }
    compare(&[0; 5], &[4097, 2, 6, -2, -6], 1 << 30, 1);
    compare(&[0; 5], &[one, 8, 24, -8, -24], 1 << 28, 1);
    for revision in [
        u64::MAX,
        u64::MAX - 1,
        u64::MAX - 2,
        u64::MAX - 63,
        u64::MAX - 64,
    ] {
        for delta in [0, 4096, 4097, one] {
            compare(&[0], &[delta], 1 << 28, revision);
            compare(&[0], &[delta], 1 << 30, revision);
        }
    }
}

#[test]
fn native_preference_deterministic_vectors_keep_every_original_digest() {
    let one = FixedQ32::ONE.raw();
    let mut seed = 0x0048_4941_5052_4546_u64;
    let mut next = || {
        seed = seed.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1);
        seed
    };
    for case in 0..128 {
        let dimensions = [1, 2, 3, 8, 16, 32, 64][case % 7];
        let current: Vec<_> = (0..dimensions)
            .map(|_| (next() % (2 * one as u64 + 1)) as i64 - one)
            .collect();
        let target: Vec<_> = (0..dimensions)
            .map(|_| (next() % (2 * one as u64 + 1)) as i64 - one)
            .collect();
        let eta = match case % 3 {
            0 => 1 << 28,
            1 => 1 << 30,
            _ => (1 << 28) + (next() % ((1 << 30) - (1 << 28) + 1)) as i64,
        };
        let revision = if case % 5 == 0 {
            u64::MAX - next() % 65
        } else {
            1
        };
        compare(&current, &target, eta, revision);
    }
}

#[test]
fn native_preference_preserves_no_op_and_revision_overflow_precedence() {
    let already = initial(&[0], u64::MAX);
    let (same, termination, receipts) = solve_preference_target(
        already.clone(),
        values(&[4096]),
        FixedQ32::from_raw(1 << 30),
    )
    .expect("already converged state does not advance the revision");
    assert_eq!(same, already);
    assert_eq!(termination.iterations, 0);
    assert!(receipts.is_empty());
    assert_eq!(
        solve_preference_target(
            initial(&[0], u64::MAX),
            values(&[4097]),
            FixedQ32::from_raw(1 << 30),
        ),
        Err(NduError::Arithmetic),
        "revision overflow precedes the convergence of the first numerical step",
    );
    assert_eq!(
        solve_preference_target(
            initial(&[0], u64::MAX - 63),
            values(&[FixedQ32::ONE.raw()]),
            FixedQ32::from_raw(1 << 28),
        ),
        Err(NduError::Arithmetic),
        "revision overflow in step 64 precedes iteration exhaustion",
    );
}

#[test]
fn native_preference_final_step_matches_original_at_one_and_sixty_four_dimensions() {
    // The recorded one-dimensional original vector reaches convergence on the
    // final allowed step. Only the last component changes at either width;
    // every expected state and receipt still comes from the original solver.
    let eta = FixedQ32::from_raw(/* raw */ 1_i64 << 28);
    for dimensions in [1_usize, 64] {
        for sign in [-1_i64, 1] {
            for revision in [1_u64, u64::MAX - 64, u64::MAX - 63] {
                let current = vec![0_i64; dimensions];
                let mut desired = vec![0_i64; dimensions];
                desired[dimensions - 1] = sign * 238_898;
                let state = initial(&current, revision);
                let target = values(&desired);
                let expected = solve_normalized_reference(state.clone(), &target, eta);
                let actual = solve_preference_target(state, target, eta);
                assert_eq!(
                    actual, expected,
                    "complete original state/receipt/error differs: dimensions={dimensions}, sign={sign}, revision={revision}"
                );
                if revision == u64::MAX - 63 {
                    assert_eq!(actual, Err(NduError::Arithmetic));
                    continue;
                }
                let (terminal, termination, receipts) =
                    actual.expect("the original solver converges on its final permitted step");
                assert_eq!(termination.iterations, 64);
                assert_eq!(receipts.len(), 64);
                assert_eq!(terminal.revision.get(), revision + 64);
                assert!(receipts[62].residual_raw() > super::RESIDUAL_TOLERANCE_RAW);
                assert!(receipts[63].residual_raw() <= super::RESIDUAL_TOLERANCE_RAW);
                assert_eq!(termination.terminal_state_digest, terminal.state_digest);
                assert_eq!(receipts[63].state_digest(), terminal.state_digest);
                assert!(
                    terminal.values[..dimensions - 1]
                        .iter()
                        .all(|value| value.value == FixedQ32::ZERO)
                );
            }
        }
    }
}
