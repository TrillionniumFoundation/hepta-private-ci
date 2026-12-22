use super::Action;
use super::Observation;
use super::Operation;
use super::Request;
use super::decode;

fn frame(phase: u64, action: u64, next: u64, value: u64) -> ([u8; 64], Vec<u8>) {
    let request = Request {
        operation: Operation::Finish,
        plan_mode: true,
        phase,
        observed: Observation::default(),
    }
    .encode();
    let mut reply = request.to_vec();
    for word in [action, next, value, 0] {
        reply.extend_from_slice(&word.to_le_bytes());
    }
    (request, reply)
}

#[test]
fn rejects_full_width_failure_status_before_decoding() {
    let (source, output) = frame(
        /*phase*/ 0, /*action*/ 2, /*next*/ 1, /*value*/ 0,
    );
    for returned in [
        0,
        95,
        97,
        u32::MAX as u64,
        u32::MAX as u64 - 1,
        (1_u64 << 32) | 96,
        u64::MAX,
    ] {
        assert!(decode(&source, returned, &output).is_err(), "{returned}");
    }
    assert!(matches!(
        decode(&source, /*returned*/ 96, &output),
        Ok(reply) if reply.action == Action::CitationFinish
    ));
}

#[test]
fn binds_every_input_word_and_the_exact_reply_extent() {
    let (source, output) = frame(
        /*phase*/ 0, /*action*/ 2, /*next*/ 1, /*value*/ 0,
    );
    for index in 0..64 {
        let mut changed = output.clone();
        changed[index] ^= 1;
        assert!(
            decode(&source, /*returned*/ 96, &changed).is_err(),
            "{index}"
        );
    }
    for length in 0..96 {
        assert!(
            decode(&source, /*returned*/ 96, &output[..length]).is_err(),
            "{length}"
        );
    }
    let mut extra = output.clone();
    extra.push(0);
    assert!(decode(&source, /*returned*/ 96, &extra).is_err());
    let mut reserved = output;
    reserved[88] = 1;
    assert!(decode(&source, /*returned*/ 96, &reserved).is_err());
}

#[test]
fn rejects_unknown_commands_values_and_nonprogressing_phases() {
    for (phase, action, next, value) in [
        (0, 0, 1, 0),
        (0, 10, 1, 0),
        (0, u64::MAX, 1, 0),
        (0, 2, 1, 1),
        (0, 9, 4, 2),
        (1, 2, 1, 0),
        (0, 2, 0, 0),
        (0, 2, 5, 0),
        (0, 2, 2, 0),
        (2, 4, 2, 0),
        (3, 6, 3, 0),
    ] {
        let (source, output) = frame(phase, action, next, value);
        assert!(
            decode(&source, /*returned*/ 96, &output).is_err(),
            "{phase}/{action}/{next}/{value}"
        );
    }
    let (source, output) = frame(
        /*phase*/ 3, /*action*/ 7, /*next*/ 4, /*value*/ 0,
    );
    assert!(matches!(
        decode(&source, /*returned*/ 96, &output),
        Ok(reply) if reply.action == Action::ReturnPlanWithTail
    ));
}
