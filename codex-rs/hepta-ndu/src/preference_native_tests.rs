use pretty_assertions::assert_eq;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use super::decode_reply;
use super::solve_with;
use crate::AxisValue;
use crate::NduError;
use crate::SubjectClass;

fn state() -> super::PreferenceState {
    super::PreferenceState::genesis(
        StableId::new("native-boundary-subject").expect("fixed valid subject"),
        SubjectClass::Agent,
        vec![AxisValue {
            axis: StableId::new("axis").expect("fixed valid axis"),
            value: FixedQ32::ZERO,
        }],
    )
    .expect("bounded input")
}

fn target() -> Vec<AxisValue> {
    vec![AxisValue {
        axis: StableId::new("axis").expect("fixed valid axis"),
        value: FixedQ32::from_raw(4097),
    }]
}

fn successful_words() -> Vec<u64> {
    // One nearest-even quarter step: 4097 * 1/4 rounds to 1024.
    vec![1, 1, 0, 1, 4097, 3073, 4097, 0, 3073, 0, 1024]
}

#[test]
fn native_reply_preserves_the_original_revision_and_digest_chain() {
    let initial = state();
    let expected = super::super::solve_normalized_reference(
        initial.clone(),
        &target(),
        FixedQ32::from_raw(1 << 30),
    );
    assert_eq!(decode_reply(initial, &successful_words()), expected);
}

#[test]
fn native_boundary_rejects_malformed_success_and_error_frames() {
    let good = successful_words();
    for (position, value) in [
        (0, 2),
        (1, 2),
        (2, 3),
        (3, 65),
        (4, 4096),
        (5, 4097),
        (6, 4098),
        (7, 1),
        (8, 4098),
        (9, 2),
        (10, FixedQ32::ONE.raw() as u64 + 1),
    ] {
        let mut bad = good.clone();
        bad[position] = value;
        assert!(
            matches!(
                decode_reply(state(), &bad),
                Err(NduError::NativeBoundary(_))
            ),
            "malformed word {position} was admitted"
        );
    }
    for bad in [
        vec![],
        good[..7].to_vec(),
        good[..8].to_vec(),
        [good.clone(), vec![0]].concat(),
        vec![1, 1, 1, 0, 0, 0, 0, 0],
        vec![1, 1, 2, 64, 4097, 3073, 4097, 0],
        vec![
            1, 1, 0, 2, 4097, 2000, 4097, 0, 3073, 0, 1024, 2000, 0, 2097,
        ],
    ] {
        assert!(matches!(
            decode_reply(state(), &bad),
            Err(NduError::NativeBoundary(_))
        ));
    }
}

#[test]
fn arithmetic_error_is_distinct_from_success_past_the_revision_limit() {
    let mut initial = state();
    initial.revision = Revision::new(u64::MAX).expect("nonzero maximum revision");
    initial.state_digest = super::digest_state(
        &initial.subject_id,
        initial.subject_class,
        initial.revision,
        initial.predecessor_digest,
        &initial.values,
    );
    assert_eq!(
        decode_reply(initial.clone(), &[1, 1, 1, 0, 0, 0, 0, 0]),
        Err(NduError::Arithmetic)
    );
    assert!(matches!(
        decode_reply(initial, &successful_words()),
        Err(NduError::NativeBoundary(_))
    ));
}

#[test]
fn native_transport_errors_have_no_rust_solver_fallback() {
    let result = solve_with(
        state(),
        &target(),
        FixedQ32::from_raw(1 << 30),
        |source, output, workspace| {
            let mut expected = Vec::new();
            for word in [1_u64, 1, 1 << 30, 1, 0, 4097] {
                expected.extend_from_slice(&word.to_le_bytes());
            }
            assert_eq!(source, expected);
            assert_eq!(output.len(), 1600);
            assert_eq!(workspace.len(), 1544);
            Err(NativeAbiError::InvalidRequest)
        },
    );
    assert!(matches!(result, Err(NduError::NativeBoundary(_))));
    for length in [0, 63, 65, u32::MAX] {
        let result = solve_with(
            state(),
            &target(),
            FixedQ32::from_raw(1 << 30),
            |_, _, _| Ok(length),
        );
        assert!(matches!(result, Err(NduError::NativeBoundary(_))));
    }
}
