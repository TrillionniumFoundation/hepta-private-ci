//! Scripted wire tests only. These replies are fixtures, not a parity oracle.
//! No test here substitutes for the original Rust closure or admitted HIA.

use super::*;

type Row = (Vec<u8>, u64);

fn view(row: &Row) -> ParityRowInput<'_> {
    ParityRowInput {
        candidate_id: &row.0,
        probability_raw: row.1,
    }
}

fn selected(id: &[u8], probability: u64) -> ParityCanonicalInput<'_> {
    ParityCanonicalInput::ReadySelected {
        candidate_id: id,
        probability_raw: probability,
    }
}

#[derive(Clone, Copy)]
struct Step {
    operation: u64,
    phase: u64,
    consumed: u64,
    processed: u64,
    first: u64,
    reason: u64,
}

fn step(
    operation: u64,
    phase: u64,
    consumed: u64,
    processed: u64,
    first: u64,
    reason: u64,
) -> Step {
    Step {
        operation,
        phase,
        consumed,
        processed,
        first,
        reason,
    }
}

// Copy protocol identity fields; the script, not a Rust business predicate,
// supplies every decision and counter below.
fn render(source: &[u8], output: &mut [u8], item: Step) -> u32 {
    assert_eq!(word(source, 8).unwrap(), item.operation);
    output[..PREFIX].fill(0);
    if item.operation == 0 {
        put(output, 64, 1).unwrap();
        put(output, 80, word(source, 40).unwrap()).unwrap();
        put(output, 104, word(source, 48).unwrap()).unwrap();
        put(output, 112, word(source, 32).unwrap()).unwrap();
        output[192..PREFIX].copy_from_slice(&source[64..192]);
    } else {
        output[64..PREFIX].copy_from_slice(&source[64..PREFIX]);
    }
    for (offset, value) in [
        (0, 1),
        (8, item.operation),
        (16, item.phase),
        (24, item.consumed),
        (32, item.processed),
        (40, item.first),
        (48, item.reason),
        (72, item.phase),
        (88, item.processed),
        (96, item.first),
        (120, item.reason),
    ] {
        put(output, offset, value).unwrap();
    }
    let written = PREFIX + source.len();
    output[PREFIX..written].copy_from_slice(source);
    u32::try_from(written).unwrap()
}

fn run(
    canonical: ParityCanonicalInput<'_>,
    authenticated: ParityAuthenticatedInput<'_>,
    rows: &[Row],
    script: &[Step],
) -> (Result<ParityOutcome, ParityBoundaryError>, Vec<Vec<u8>>) {
    let mut inputs = Vec::new();
    let mut prior_state: Option<Vec<u8>> = None;
    let mut cursor = 0;
    let result = evaluate_with(
        canonical,
        authenticated,
        rows,
        view,
        |source, output, workspace| {
            assert!(workspace.is_empty());
            if let Some(previous) = &prior_state {
                assert_eq!(&source[64..PREFIX], previous.as_slice());
            }
            inputs.push(source.to_vec());
            let written = render(source, output, script[cursor]);
            cursor += 1;
            prior_state = Some(output[64..PREFIX].to_vec());
            Ok(written)
        },
    );
    assert_eq!(cursor, script.len());
    (result, inputs)
}

#[test]
fn original_slice_over_128_rows_uses_64_64_2_packets_and_one_private_chain() {
    let target = vec![b'a'; 128];
    let rows: Vec<Row> = (0..130)
        .map(|index| {
            (
                if index == 129 {
                    target.clone()
                } else {
                    b"other".to_vec()
                },
                Q32_ONE,
            )
        })
        .collect();
    let script = [
        step(0, 0, 0, 0, 0, 0),
        step(1, 0, 64, 64, 0, 0),
        step(1, 0, 64, 128, 0, 0),
        step(1, 0, 2, 130, 130, 0),
        step(2, 1, 0, 130, 130, 7),
    ];
    let (result, inputs) = run(
        selected(&target, Q32_ONE),
        ParityAuthenticatedInput::Selected {
            candidate_id: &target,
        },
        &rows,
        &script,
    );
    assert_eq!(result, Ok(ParityOutcome::Match));
    assert_eq!(word(&inputs[0], 40).unwrap(), 130);
    assert_eq!(word(&inputs[0], 32).unwrap(), 4_294_967_296);
    assert_eq!(word(&inputs[0], 48).unwrap(), 128);
    assert_eq!(&inputs[0][64..192], target.as_slice());
    assert_eq!(&inputs[0][192..320], target.as_slice());
    for (packet, count) in inputs[1..4].iter().zip([64, 64, 2]) {
        assert_eq!(word(packet, 16).unwrap(), count);
        assert_eq!(
            packet.len(),
            PREFIX + usize::try_from(count).unwrap() * ROW_BYTES
        );
        assert!(packet[32..64].iter().all(|byte| *byte == 0));
        for index in 0..usize::try_from(count).unwrap() {
            assert_eq!(
                word(packet, PREFIX + index * ROW_BYTES + 8).unwrap(),
                Q32_ONE
            );
        }
    }
    assert_eq!(word(&inputs[4], 24).unwrap(), 130);
}

#[test]
fn terminal_begin_does_not_project_any_row() {
    fn never(_: &u8) -> ParityRowInput<'_> {
        panic!("terminal BEGIN must not read rows")
    }
    let rows = vec![0_u8; 130];
    let mut calls = 0;
    let result = evaluate_with(
        ParityCanonicalInput::OuterSlowPath,
        ParityAuthenticatedInput::SlowPath,
        &rows,
        never,
        |source, output, workspace| {
            calls += 1;
            assert!(workspace.is_empty());
            assert_eq!(source.len(), PREFIX);
            Ok(render(source, output, step(0, 1, 0, 0, 0, 1)))
        },
    );
    assert_eq!(result, Ok(ParityOutcome::Match));
    assert_eq!(calls, 1);
}

#[test]
fn terminal_feed_does_not_project_or_request_a_later_packet() {
    fn bounded_view(index: &usize) -> ParityRowInput<'_> {
        assert!(
            *index < 64,
            "a later packet must not be projected after a terminal reply"
        );
        ParityRowInput {
            candidate_id: b"a",
            probability_raw: 0,
        }
    }
    let rows: Vec<usize> = (0..130).collect();
    let script = [step(0, 0, 0, 0, 0, 0), step(1, 2, 1, 1, 1, 5)];
    let mut cursor = 0;
    let result = evaluate_with(
        selected(b"a", 1),
        ParityAuthenticatedInput::Selected { candidate_id: b"a" },
        &rows,
        bounded_view,
        |source, output, _| {
            let written = render(source, output, script[cursor]);
            cursor += 1;
            Ok(written)
        },
    );
    assert_eq!(result, Ok(ParityOutcome::Mismatch));
    assert_eq!(cursor, 2);
}

#[test]
fn duplicate_across_packet_boundary_preserves_the_first_position() {
    let mut rows: Vec<Row> = (0..130).map(|_| (b"other".to_vec(), 0)).collect();
    rows[63] = (b"a".to_vec(), 1);
    rows[64] = (b"a".to_vec(), Q32_ONE);
    let script = [
        step(0, 0, 0, 0, 0, 0),
        step(1, 0, 64, 64, 64, 0),
        step(1, 2, 1, 65, 64, 6),
    ];
    let (result, inputs) = run(
        selected(b"a", 1),
        ParityAuthenticatedInput::Selected { candidate_id: b"a" },
        &rows,
        &script,
    );
    assert_eq!(result, Ok(ParityOutcome::Mismatch));
    assert_eq!(word(&inputs[2], 96).unwrap(), 64);
    // Serialization transports the duplicate's value without interpreting it.
    assert_eq!(word(&inputs[2], PREFIX + 8).unwrap(), Q32_ONE);
}

#[test]
fn an_empty_selected_slice_still_requires_finish() {
    let (result, inputs) = run(
        selected(b"a", 1),
        ParityAuthenticatedInput::Selected { candidate_id: b"a" },
        &[],
        &[step(0, 0, 0, 0, 0, 0), step(2, 2, 0, 0, 0, 8)],
    );
    assert_eq!(result, Ok(ParityOutcome::Mismatch));
    assert_eq!(inputs.len(), 2);
}

#[test]
fn no_probability_truncation_or_rust_row_probability_admission() {
    let rows = [(b"other".to_vec(), u64::MAX)];
    let (result, inputs) = run(
        selected(b"a", 1),
        ParityAuthenticatedInput::Selected { candidate_id: b"a" },
        &rows,
        &[
            step(0, 0, 0, 0, 0, 0),
            step(1, 0, 1, 1, 0, 0),
            step(2, 2, 0, 1, 0, 8),
        ],
    );
    assert_eq!(result, Ok(ParityOutcome::Mismatch));
    assert_eq!(word(&inputs[1], PREFIX + 8).unwrap(), u64::MAX);
    // Raw wire fixtures can express this value; real typed rows cannot.
    // HIA, not the transport, decides whether a visited value is relevant.
}

#[test]
fn malformed_extent_echo_guard_and_reflections_fail_closed() {
    for offset in [
        0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 120, 128, 191, 192, 319, 320,
        639, 640,
    ] {
        let result = evaluate_with(
            ParityCanonicalInput::OuterAbstained,
            ParityAuthenticatedInput::Abstained,
            &[] as &[Row],
            view,
            |source, output, _| {
                let written = render(source, output, step(0, 1, 0, 0, 0, 1));
                output[offset] ^= 1;
                Ok(written)
            },
        );
        assert!(
            matches!(result, Err(ParityBoundaryError::Reply(_))),
            "offset {offset}"
        );
    }
    for written in [0, 639, 641, u32::MAX] {
        let result = evaluate_with(
            ParityCanonicalInput::OuterAbstained,
            ParityAuthenticatedInput::Abstained,
            &[] as &[Row],
            view,
            |source, output, _| {
                render(source, output, step(0, 1, 0, 0, 0, 1));
                Ok(written)
            },
        );
        assert!(matches!(result, Err(ParityBoundaryError::Reply(_))));
    }
}

#[test]
fn all_abi_errors_propagate_and_output_mutation_on_error_is_rejected() {
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(9_999_999),
        NativeAbiError::BufferTooLarge {
            buffer: crate::NativeBuffer::Source,
            actual: MAX_INPUT + 1,
        },
    ] {
        let result = evaluate_with(
            ParityCanonicalInput::OuterAbstained,
            ParityAuthenticatedInput::Abstained,
            &[] as &[Row],
            view,
            |_, _, _| Err(error),
        );
        assert_eq!(result, Err(ParityBoundaryError::Native(error)));
        let changed = evaluate_with(
            ParityCanonicalInput::OuterAbstained,
            ParityAuthenticatedInput::Abstained,
            &[] as &[Row],
            view,
            |_, output, _| {
                output[0] = 0;
                Err(error)
            },
        );
        assert_eq!(
            changed,
            Err(ParityBoundaryError::Reply("output changed on ABI error"))
        );
    }
}

#[test]
fn invalid_begin_and_feed_and_finish_transitions_are_rejected() {
    for bad in [
        step(0, 0, 1, 0, 0, 0),
        step(0, 1, 0, 0, 0, 7),
        step(0, 2, 0, 0, 0, 8),
        step(0, 3, 0, 0, 0, 1),
    ] {
        let (result, _) = run(
            selected(b"a", 1),
            ParityAuthenticatedInput::Selected { candidate_id: b"a" },
            &[],
            &[bad],
        );
        assert!(matches!(result, Err(ParityBoundaryError::Reply(_))));
    }
    let rows = [(b"other".to_vec(), 0), (b"a".to_vec(), 1)];
    for bad in [
        step(1, 0, 0, 0, 0, 0),
        step(1, 0, 1, 1, 0, 0),
        step(1, 0, 2, 1, 0, 0),
        step(1, 2, 2, 2, 0, 6),
        step(1, 1, 2, 2, 2, 7),
    ] {
        let (result, _) = run(
            selected(b"a", 1),
            ParityAuthenticatedInput::Selected { candidate_id: b"a" },
            &rows,
            &[step(0, 0, 0, 0, 0, 0), bad],
        );
        assert!(matches!(result, Err(ParityBoundaryError::Reply(_))));
    }
    for bad in [
        step(2, 1, 1, 0, 0, 7),
        step(2, 1, 0, 0, 0, 7),
        step(2, 0, 0, 0, 0, 0),
    ] {
        let (result, _) = run(
            selected(b"a", 1),
            ParityAuthenticatedInput::Selected { candidate_id: b"a" },
            &[],
            &[step(0, 0, 0, 0, 0, 0), bad],
        );
        assert!(matches!(result, Err(ParityBoundaryError::Reply(_))));
    }
}

#[test]
fn forged_first_reset_between_packets_is_rejected() {
    let rows: Vec<Row> = (0..65).map(|_| (b"a".to_vec(), 1)).collect();
    let (result, _) = run(
        selected(b"a", 1),
        ParityAuthenticatedInput::Selected { candidate_id: b"a" },
        &rows,
        &[
            step(0, 0, 0, 0, 0, 0),
            step(1, 0, 64, 64, 1, 0),
            step(1, 0, 1, 65, 0, 0),
        ],
    );
    assert_eq!(
        result,
        Err(ParityBoundaryError::Reply(
            "invalid FEED progression or first reset"
        ))
    );
}

#[test]
fn id_transport_extent_is_1_through_128_not_a_redefinition_of_stable_id() {
    for length in [0, 129] {
        let invalid = vec![b'a'; length];
        let result = evaluate_with(
            selected(&invalid, 1),
            ParityAuthenticatedInput::Selected { candidate_id: b"a" },
            &[] as &[Row],
            view,
            |_, _, _| panic!("invalid transport extent must not invoke"),
        );
        assert_eq!(result, Err(ParityBoundaryError::InputView));
    }
}

#[test]
fn structural_success_is_not_an_independent_business_oracle() {
    let rows = [(b"unrelated".to_vec(), Q32_ONE)];
    // Deliberately self-consistent forged fixture: the host cannot prove that
    // first=1 names the target without implementing the business logic again.
    // This documents a limit, not a successful semantic/native test.
    let (result, _) = run(
        selected(b"a", Q32_ONE),
        ParityAuthenticatedInput::Selected { candidate_id: b"a" },
        &rows,
        &[
            step(0, 0, 0, 0, 0, 0),
            step(1, 0, 1, 1, 1, 0),
            step(2, 1, 0, 1, 1, 7),
        ],
    );
    assert_eq!(result, Ok(ParityOutcome::Match));
}
