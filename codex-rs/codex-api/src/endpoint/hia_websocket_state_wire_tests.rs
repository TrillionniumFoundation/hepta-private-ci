use super::Action;
use super::Evidence;
use super::Observation;
use super::Phase;
use super::Reply;
use super::WrappedFields;
use super::wire;
use pretty_assertions::assert_eq;

fn evidence(phase: Phase, observation: Observation) -> Evidence {
    Evidence {
        input: observation.has_input(),
        pending_send: phase.pending(),
    }
}

fn put(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn response(source: &[u8; wire::SOURCE_BYTES], action: Action) -> [u8; wire::RESULT_BYTES] {
    let mut output = [0_u8; wire::RESULT_BYTES];
    output[..wire::SOURCE_BYTES].copy_from_slice(source);
    put(&mut output, /*offset*/ 192, action as u64);
    put(&mut output, /*offset*/ 200, action.phase() as u64);
    put(
        &mut output,
        /*offset*/ 208,
        u64::from(action.phase().pending()),
    );
    output
}

fn fields(code: Option<&str>, status: Option<u16>) -> WrappedFields<'_> {
    WrappedFields {
        kind: "error",
        status,
        error: code.is_some(),
        code,
    }
}

#[test]
fn encoding_keeps_full_lengths_and_does_not_validate_utf8_fragments() {
    let kind = format!("{}中tail", "x".repeat(47));
    let code = format!("{}错tail", "y".repeat(47));
    let wrapped = WrappedFields {
        kind: &kind,
        status: Some(503),
        error: true,
        code: Some(&code),
    };
    let source = wire::encode(
        Phase::Text,
        Observation::WrappedDecoded,
        evidence(Phase::Text, Observation::WrappedDecoded),
        Some(wrapped),
    );
    assert_eq!(&source[48..56], &(kind.len() as u64).to_le_bytes());
    assert_eq!(&source[56..64], &(code.len() as u64).to_le_bytes());
    assert_eq!(&source[64..112], &kind.as_bytes()[..48]);
    assert_eq!(&source[112..160], &code.as_bytes()[..48]);
    let reply = wire::call(
        Phase::Text,
        Observation::WrappedDecoded,
        evidence(Phase::Text, Observation::WrappedDecoded),
        Some(wrapped),
    )
    .expect("valid long strings must not be rejected");
    assert_eq!(
        reply,
        Reply {
            action: Action::DecodeResponse,
            phase: Phase::DecodeResponse,
            pending: false
        }
    );
}

#[test]
fn every_echo_and_reserved_byte_is_checked() {
    let source = wire::encode(
        Phase::Ready,
        Observation::BeginRequest,
        evidence(Phase::Ready, Observation::BeginRequest),
        /*wrapped*/ None,
    );
    let original = response(&source, Action::SendRequest);
    for index in (0..wire::SOURCE_BYTES).chain(216..224) {
        let mut changed = original;
        changed[index] ^= 1;
        assert!(
            wire::decode(
                Phase::Ready,
                Observation::BeginRequest,
                &source,
                /*returned*/ 224,
                &changed
            )
            .is_err(),
            "byte {index}"
        );
    }
}

#[test]
fn returned_u64_and_exact_result_extent_are_required() {
    let source = wire::encode(
        Phase::Ready,
        Observation::BeginRequest,
        evidence(Phase::Ready, Observation::BeginRequest),
        /*wrapped*/ None,
    );
    let output = response(&source, Action::SendRequest);
    for returned in [
        0,
        223,
        225,
        u64::from(u32::MAX),
        (1_u64 << 32) | 224,
        u64::MAX,
    ] {
        assert!(
            wire::decode(
                Phase::Ready,
                Observation::BeginRequest,
                &source,
                returned,
                &output
            )
            .is_err()
        );
    }
    assert!(
        wire::decode(
            Phase::Ready,
            Observation::BeginRequest,
            &source,
            /*returned*/ 224,
            &output[..223]
        )
        .is_err()
    );
    let mut extended = output.to_vec();
    extended.push(0);
    assert!(
        wire::decode(
            Phase::Ready,
            Observation::BeginRequest,
            &source,
            /*returned*/ 224,
            &extended
        )
        .is_err()
    );
}

#[test]
fn complete_phase_observation_action_domain_rejects_forged_effects() {
    let phases = [
        Phase::Ready,
        Phase::AwaitRequestSend,
        Phase::Poll,
        Phase::Text,
        Phase::DecodeResponse,
        Phase::Frame,
        Phase::AwaitIgnoredMetadata,
        Phase::AwaitCheckedMetadata,
        Phase::AwaitEvent,
        Phase::AwaitCompleted,
        Phase::AwaitRunError,
        Phase::AwaitRunSuccess,
        Phase::Kept,
        Phase::Retired,
    ];
    let observations = [
        Observation::BeginRequest,
        Observation::RequestSent,
        Observation::RequestFailed,
        Observation::PollText,
        Observation::PollTransportError,
        Observation::PollEof,
        Observation::PollTimeout,
        Observation::PollBinary,
        Observation::PollClose,
        Observation::PollFrame,
        Observation::PollPing,
        Observation::PollPong,
        Observation::WrappedDecoded,
        Observation::WrappedUndecodable,
        Observation::ResponseDecoded,
        Observation::ResponseUndecodable,
        Observation::SendIgnoredMetadata,
        Observation::SendCheckedMetadata,
        Observation::SkipFrame,
        Observation::SendEvent,
        Observation::SendCompleted,
        Observation::ResponseError,
        Observation::SendSucceeded,
        Observation::SendFailed,
        Observation::RunSucceeded,
        Observation::RunFailed,
        Observation::ConsumerClosed,
    ];
    let actions = [
        Action::SendRequest,
        Action::PollNext,
        Action::ProcessText,
        Action::DecodeResponse,
        Action::ProcessFrame,
        Action::ReturnError,
        Action::ReturnMissingCompleted,
        Action::ReturnBinary,
        Action::ReturnClose,
        Action::WrappedRetryConnectionLimit,
        Action::WrappedRetryPreviousNotFound,
        Action::WrappedHttp,
        Action::SendIgnoredMetadata,
        Action::SendCheckedMetadata,
        Action::ResumeFrame,
        Action::SendEvent,
        Action::SendCompleted,
        Action::ReturnConsumerDropped,
        Action::RunSuccess,
        Action::KeepConnection,
        Action::RetireConnection,
    ];
    for phase in phases {
        for observation in observations {
            let wrapped = (observation == Observation::WrappedDecoded)
                .then_some(fields(Some("unknown"), Some(503)));
            let input = evidence(phase, observation);
            let source = wire::encode(phase, observation, input, wrapped);
            let native = wire::call(phase, observation, input, wrapped).ok();
            for action in actions {
                // Every forged reply has a full valid echo and an internally
                // valid next state. Only the source/effect relation differs.
                let output = response(&source, action);
                let decoded =
                    wire::decode(phase, observation, &source, /*returned*/ 224, &output);
                if native.is_some_and(|reply| reply.action == action) {
                    assert_eq!(decoded.ok(), native, "{phase:?}/{observation:?}/{action:?}");
                } else {
                    assert!(decoded.is_err(), "{phase:?}/{observation:?}/{action:?}");
                }
            }
        }
    }
}

#[test]
fn corrupt_next_state_and_pending_u64_never_commit() {
    let source = wire::encode(
        Phase::AwaitCompleted,
        Observation::SendFailed,
        evidence(Phase::AwaitCompleted, Observation::SendFailed),
        /*wrapped*/ None,
    );
    for (offset, value) in [
        (192, 1_u64 << 32),
        (200, 2),
        (200, 1_u64 << 32),
        (208, 1),
        (208, 2),
        (208, 1_u64 << 32),
        (208, u64::MAX),
    ] {
        let mut output = response(&source, Action::RunSuccess);
        put(&mut output, offset, value);
        assert!(
            wire::decode(
                Phase::AwaitCompleted,
                Observation::SendFailed,
                &source,
                /*returned*/ 224,
                &output
            )
            .is_err()
        );
    }
}

#[test]
fn full_echo_cannot_legitimize_payload_and_pending_contradictions() {
    for phase in [
        Phase::Ready,
        Phase::AwaitRequestSend,
        Phase::AwaitIgnoredMetadata,
        Phase::AwaitCheckedMetadata,
        Phase::AwaitEvent,
        Phase::AwaitCompleted,
    ] {
        let (observation, action) = match phase {
            Phase::Ready => (Observation::BeginRequest, Action::SendRequest),
            Phase::AwaitRequestSend => (Observation::RequestSent, Action::PollNext),
            Phase::AwaitIgnoredMetadata | Phase::AwaitCheckedMetadata => {
                (Observation::SendSucceeded, Action::ResumeFrame)
            }
            Phase::AwaitEvent => (Observation::SendFailed, Action::PollNext),
            Phase::AwaitCompleted => (Observation::SendFailed, Action::RunSuccess),
            _ => unreachable!(),
        };
        let source = wire::encode(
            phase,
            observation,
            evidence(phase, observation),
            /*wrapped*/ None,
        );
        for bit in [1, 2, 4, 1_u64 << 32, 1_u64 << 63] {
            let mut changed = source;
            let current = u64::from_le_bytes(changed[24..32].try_into().expect("evidence word"));
            put(&mut changed, /*offset*/ 24, current ^ bit);
            let output = response(&changed, action);
            assert!(wire::decode(phase, observation, &changed, /*returned*/ 224, &output).is_err());
        }
    }
}

#[test]
fn unused_fields_and_reserved_bytes_are_rejected_even_with_a_complete_echo() {
    let source = wire::encode(
        Phase::Ready,
        Observation::BeginRequest,
        evidence(Phase::Ready, Observation::BeginRequest),
        /*wrapped*/ None,
    );
    for offset in 32..192 {
        let mut changed = source;
        changed[offset] = 1;
        let output = response(&changed, Action::SendRequest);
        assert!(
            wire::decode(
                Phase::Ready,
                Observation::BeginRequest,
                &changed,
                /*returned*/ 224,
                &output
            )
            .is_err(),
            "offset {offset}"
        );
    }
}

#[test]
fn wrapped_prefix_padding_and_option_ownership_are_checked() {
    let source = wire::encode(
        Phase::Text,
        Observation::WrappedDecoded,
        evidence(Phase::Text, Observation::WrappedDecoded),
        Some(fields(Some("x"), Some(503))),
    );
    for offset in (69..112).chain(113..160) {
        let mut changed = source;
        changed[offset] = 1;
        let output = response(&changed, Action::WrappedHttp);
        assert!(
            wire::decode(
                Phase::Text,
                Observation::WrappedDecoded,
                &changed,
                /*returned*/ 224,
                &output
            )
            .is_err()
        );
    }
    for (offset, value) in [(32, 5), (32, 8), (40, 65536)] {
        let mut changed = source;
        put(&mut changed, offset, value);
        let output = response(&changed, Action::WrappedHttp);
        assert!(
            wire::decode(
                Phase::Text,
                Observation::WrappedDecoded,
                &changed,
                /*returned*/ 224,
                &output
            )
            .is_err()
        );
    }
}

#[test]
fn special_code_commands_require_exact_full_length_and_priority() {
    for code in [
        super::super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE,
        super::super::PREVIOUS_RESPONSE_NOT_FOUND_CODE,
    ] {
        let source = wire::encode(
            Phase::Text,
            Observation::WrappedDecoded,
            evidence(Phase::Text, Observation::WrappedDecoded),
            Some(fields(Some(code), Some(503))),
        );
        let wrong_http = response(&source, Action::WrappedHttp);
        assert!(
            wire::decode(
                Phase::Text,
                Observation::WrappedDecoded,
                &source,
                /*returned*/ 224,
                &wrong_http
            )
            .is_err()
        );
        for length in [code.len() as u64 + 1, 1_u64 << 32, 1_u64 << 63, u64::MAX] {
            let mut changed = source;
            put(&mut changed, /*offset*/ 56, length);
            for action in [
                Action::WrappedRetryConnectionLimit,
                Action::WrappedRetryPreviousNotFound,
            ] {
                let output = response(&changed, action);
                assert!(
                    wire::decode(
                        Phase::Text,
                        Observation::WrappedDecoded,
                        &changed,
                        /*returned*/ 224,
                        &output
                    )
                    .is_err()
                );
            }
            let http = response(&changed, Action::WrappedHttp);
            assert_eq!(
                wire::decode(
                    Phase::Text,
                    Observation::WrappedDecoded,
                    &changed,
                    /*returned*/ 224,
                    &http
                )
                .expect("long unknown code remains valid")
                .action,
                Action::WrappedHttp
            );
        }
    }
}
