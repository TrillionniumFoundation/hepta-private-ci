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

#[test]
fn native_full_width_final_step_keeps_the_exact_original_trace_and_error_extent() {
    const DIMENSIONS: usize = 64;
    const FULL_INPUT_BYTES: usize = 1056;
    const FULL_OUTPUT_BYTES: usize = 33856;
    const FULL_WORKSPACE_BYTES: usize = 34304;

    let eta = FixedQ32::from_raw(/* raw */ 1_i64 << 28);
    for sign in [-1_i64, 1] {
        for revision in [1_u64, u64::MAX - 64, u64::MAX - 63] {
            let values: Vec<_> = (0..DIMENSIONS)
                .map(|index| AxisValue {
                    axis: StableId::new(format!("axis-{index:02}")).expect("fixed valid axis"),
                    value: FixedQ32::ZERO,
                })
                .collect();
            let mut initial = super::PreferenceState::genesis(
                StableId::new("native-preference-full-trace").expect("fixed valid subject"),
                SubjectClass::Agent,
                values,
            )
            .expect("bounded original state");
            initial.revision = Revision::new(revision).expect("nonzero reference revision");
            initial.state_digest = super::digest_state(
                &initial.subject_id,
                initial.subject_class,
                initial.revision,
                initial.predecessor_digest,
                &initial.values,
            );
            let mut desired = initial.values.clone();
            desired[DIMENSIONS - 1].value = FixedQ32::from_raw(sign * 238_898);
            let expected = super::super::solve_normalized_reference(initial.clone(), &desired, eta);

            let mut exact_input = Vec::new();
            for word in [1_u64, DIMENSIONS as u64, eta.raw() as u64, revision] {
                exact_input.extend_from_slice(&word.to_le_bytes());
            }
            for (current, target) in initial.values.iter().zip(&desired) {
                exact_input.extend_from_slice(&current.value.raw().to_le_bytes());
                exact_input.extend_from_slice(&target.value.raw().to_le_bytes());
            }
            assert_eq!(exact_input.len(), FULL_INPUT_BYTES);

            let mut native_calls = 0_usize;
            let mut reply = Vec::new();
            let actual = solve_with(
                initial.clone(),
                &desired,
                eta,
                |source, output, workspace| {
                    native_calls += 1;
                    assert_eq!(source, exact_input);
                    assert_eq!(output.len(), FULL_OUTPUT_BYTES);
                    assert_eq!(workspace.len(), FULL_WORKSPACE_BYTES);
                    let written =
                        codex_utils_hia_native::ndu_preference(source, output, workspace)?;
                    assert_eq!(source, exact_input);
                    let extent = usize::try_from(written).expect("bounded native reply extent");
                    reply.extend_from_slice(
                        output
                            .get(..extent)
                            .expect("native reply is within its full output"),
                    );
                    assert!(output[extent..].iter().all(|byte| *byte == 0xa5));
                    Ok(written)
                },
            );
            assert_eq!(native_calls, 1);
            assert_eq!(
                actual, expected,
                "complete original state/receipt/error differs: sign={sign}, revision={revision}"
            );

            if revision == u64::MAX - 63 {
                assert_eq!(expected, Err(NduError::Arithmetic));
                // The original revision failure precedes step-64 convergence.
                // Private scratch may have changed, but no partial trace or
                // terminal state is published through the typed boundary.
                let expected_header: Vec<_> = [1_u64, DIMENSIONS as u64, 1, 0, 0, 0, 0, 0]
                    .into_iter()
                    .flat_map(u64::to_le_bytes)
                    .collect();
                assert_eq!(reply, expected_header);
                assert_eq!(reply.len(), 64);
                continue;
            }

            let (terminal, termination, receipts) =
                expected.expect("the original solver converges on its final permitted step");
            assert_eq!(termination.iterations, 64);
            assert_eq!(receipts.len(), 64);
            let initial_residual = super::super::maximum_residual(&initial.values, &desired)
                .expect("bounded residual");
            let mut expected_words = vec![
                1_u64,
                DIMENSIONS as u64,
                0,
                u64::from(termination.iterations),
                initial_residual as u64,
                termination.terminal_residual_raw as u64,
                termination.maximum_residual_raw as u64,
                u64::from(termination.projection_count),
            ];
            let mut projected = initial;
            for (index, expected_receipt) in receipts.iter().enumerate() {
                let iteration = u32::try_from(index + 1).expect("bounded original iteration");
                let (next, receipt) =
                    super::super::update_once(&projected, &desired, eta, iteration)
                        .expect("successful original step");
                assert_eq!(&receipt, expected_receipt);
                expected_words.push(receipt.residual_raw() as u64);
                expected_words.push(u64::from(receipt.projection_count()));
                expected_words.extend(next.values.iter().map(|value| value.value.raw() as u64));
                projected = next;
            }
            assert_eq!(projected, terminal);
            let expected_reply: Vec<_> = expected_words
                .into_iter()
                .flat_map(u64::to_le_bytes)
                .collect();
            assert_eq!(expected_reply.len(), FULL_OUTPUT_BYTES);
            assert_eq!(reply.len(), FULL_OUTPUT_BYTES);
            assert_eq!(reply, expected_reply);
        }
    }
}
