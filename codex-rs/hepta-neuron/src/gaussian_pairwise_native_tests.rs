use pretty_assertions::assert_eq;

use super::*;
use crate::GaussianPairwiseObservationV1;

const MODEL: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t1.bin");
const LAST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t64.bin");
const CONTROL: usize = 32 + 1_712;
const STATE: usize = CONTROL + 128;

fn execute(
    request: &GaussianPairwiseRequestV1,
    purpose: GaussianPairwiseLocalPurposeV1,
) -> GaussianPairwiseFrameV1 {
    let attempt = request.execute_local_native(purpose);
    assert_eq!(attempt.cost.purpose, purpose);
    assert_eq!(
        attempt.cost.request_digest,
        Digest32::of_bytes(request.as_bytes())
    );
    let frame = attempt.result.unwrap();
    println!(
        "packed_native_return cursor={} purpose={purpose:?} request={:?} frame={:?} elapsed_nanos={}",
        frame.cursor(),
        attempt.cost.request_digest,
        frame.digest(),
        attempt.cost.elapsed_nanos
    );
    frame
}

fn same_numeric_capture(actual: &GaussianPairwiseFrameV1, original: &[u8]) {
    assert_eq!(actual.as_bytes().len(), original.len());
    // The packed profile replaces the old request nonce with the complete
    // previous captured-frame digest. Every other original byte must agree.
    assert_eq!(&actual.as_bytes()[..88], &original[..88]);
    assert_eq!(&actual.as_bytes()[120..], &original[120..]);
}

#[test]
fn linked_native_history_consumes_only_its_previous_captured_output() {
    let original_seed = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let seed_request = GaussianPairwiseRequestV1::seed(MODEL, original_seed.generation()).unwrap();
    let mut current = execute(
        &seed_request,
        GaussianPairwiseLocalPurposeV1::FreshTransition,
    );
    assert_eq!(current.as_bytes(), SEED);
    for cursor in 1..=64 {
        let request = GaussianPairwiseRequestV1::step(
            MODEL,
            &current,
            GaussianPairwiseObservationV1::Negative,
        )
        .unwrap();
        assert_eq!(&request.as_bytes()[STATE..], current.as_bytes());
        let previous_digest = current.digest();
        let next = execute(&request, GaussianPairwiseLocalPurposeV1::FreshTransition);
        assert_eq!(next.cursor(), cursor);
        assert_eq!(next.sequence(), cursor);
        assert_eq!(&next.as_bytes()[88..120], previous_digest.as_array());
        if cursor == 1 {
            same_numeric_capture(&next, FIRST);
        }
        current = next;
    }
    same_numeric_capture(&current, LAST);
    assert_eq!(
        GaussianPairwiseRequestV1::step(MODEL, &current, GaussianPairwiseObservationV1::Positive,),
        Err(GaussianPairwiseFrameErrorV1::Exhausted)
    );
    // 65 actual statically linked calls. No prior oracle frame was a state input.
}

#[test]
fn linked_native_input_numeric_and_terminal_rejections_preserve_output() {
    let valid = GaussianPairwiseRequestV1::seed(MODEL, 7).unwrap();
    let mut reserved = valid.as_bytes().to_vec();
    reserved[24] = 1;
    let mut invalid_number = valid.as_bytes().to_vec();
    invalid_number[160..168].copy_from_slice(&0x7ff8_0000_0000_0000_u64.to_le_bytes());
    let mut terminal = valid.as_bytes().to_vec();
    terminal[16..24].copy_from_slice(&1_u64.to_le_bytes());
    terminal[CONTROL + 16..CONTROL + 24].copy_from_slice(&64_u64.to_le_bytes());
    terminal[CONTROL + 24..CONTROL + 32].copy_from_slice(&0_u64.to_le_bytes());
    terminal[CONTROL + 40..CONTROL + 48].copy_from_slice(&64_u64.to_le_bytes());
    terminal[CONTROL + 80..CONTROL + 112].copy_from_slice(Digest32::of_bytes(LAST).as_array());
    terminal.extend_from_slice(LAST);
    for (label, input) in [
        ("truncated", valid.as_bytes()[..STATE - 1].to_vec()),
        ("reserved", reserved),
        ("numeric", invalid_number),
        ("terminal", terminal),
    ] {
        let before_input = input.clone();
        let mut output = vec![0xa5; GAUSSIAN_PAIRWISE_FRAME_BYTES_V1];
        let before_output = output.clone();
        let result = codex_utils_hia_native::gaussian_pairwise_frame(&input, &mut output, &mut []);
        assert!(result.is_err(), "{label}");
        assert_eq!(input, before_input);
        assert_eq!(output, before_output);
        println!("packed_native_rejected case={label} result={result:?}");
    }
}

#[test]
fn linked_native_replay_is_a_new_local_call_with_separate_cost() {
    let seed_request = GaussianPairwiseRequestV1::seed(MODEL, 7).unwrap();
    let seed = execute(
        &seed_request,
        GaussianPairwiseLocalPurposeV1::FreshTransition,
    );
    let request =
        GaussianPairwiseRequestV1::step(MODEL, &seed, GaussianPairwiseObservationV1::Negative)
            .unwrap();
    let first = execute(&request, GaussianPairwiseLocalPurposeV1::FreshTransition);
    let replay = execute(
        &request,
        GaussianPairwiseLocalPurposeV1::DeterministicReplay,
    );
    assert_eq!(first, replay);
    same_numeric_capture(&replay, FIRST);
}
