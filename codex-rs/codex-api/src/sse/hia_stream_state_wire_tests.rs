use super::Action;
use super::Evidence;
use super::Observation;
use super::Phase;
use super::Reply;
use super::State;
use super::wire::RESULT_BYTES;
use super::wire::SOURCE_BYTES;
use super::wire::decode;
use super::wire::encode;
use pretty_assertions::assert_eq;

fn reply(
    source: &[u8; SOURCE_BYTES],
    action: u64,
    phase: u64,
    retained: u64,
) -> [u8; RESULT_BYTES] {
    let mut output = [0_u8; RESULT_BYTES];
    output[..SOURCE_BYTES].copy_from_slice(source);
    for (chunk, value) in output[SOURCE_BYTES..]
        .chunks_exact_mut(8)
        .zip([action, phase, retained, 0])
    {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    output
}

fn saved_eof() -> (State, [u8; SOURCE_BYTES], [u8; RESULT_BYTES]) {
    let state = State {
        phase: Phase::Poll,
        retained_error: true,
    };
    let source = encode(
        state,
        Observation::PollEof,
        Evidence {
            saved_error: true,
            input: false,
            pending_send: false,
        },
    );
    let output = reply(
        &source, /*action*/ 2, /*phase*/ 5, /*retained*/ 0,
    );
    (state, source, output)
}

#[test]
fn encoding_keeps_state_observation_and_all_ownership_evidence() {
    let state = State {
        phase: Phase::AwaitEventSend,
        retained_error: true,
    };
    for flags in 0_u64..8 {
        let source = encode(
            state,
            Observation::SendSucceeded,
            Evidence {
                saved_error: flags & 1 != 0,
                input: flags & 2 != 0,
                pending_send: flags & 4 != 0,
            },
        );
        let mut expected = [0_u8; SOURCE_BYTES];
        for (chunk, word) in expected
            .chunks_exact_mut(8)
            .zip([1_u64, 3, 1, 9, flags, 0, 0, 0])
        {
            chunk.copy_from_slice(&word.to_le_bytes());
        }
        assert_eq!(source, expected);
    }
}

#[test]
fn every_echo_and_reserved_bit_is_bound() {
    let (state, source, valid) = saved_eof();
    assert_eq!(
        decode(
            state,
            Observation::PollEof,
            &source,
            /*returned*/ 96,
            &valid
        ),
        Ok(Reply {
            action: Action::SendSavedError,
            state: State {
                phase: Phase::AwaitTerminalSend,
                retained_error: false
            },
        })
    );
    for offset in (0..64).chain(88..96) {
        for bit in 0..8 {
            let mut output = valid;
            output[offset] ^= 1 << bit;
            assert!(
                decode(
                    state,
                    Observation::PollEof,
                    &source,
                    /*returned*/ 96,
                    &output
                )
                .is_err()
            );
        }
    }
}

#[test]
fn exact_extent_and_full_return_value_are_required() {
    let (state, source, valid) = saved_eof();
    for returned in [0, 95, 97, 0xFFFF_FFFE, 0xFFFF_FFFF, u64::MAX] {
        assert!(decode(state, Observation::PollEof, &source, returned, &valid).is_err());
    }
    for bit in 32..64 {
        assert!(
            decode(
                state,
                Observation::PollEof,
                &source,
                (1_u64 << bit) | 96,
                &valid
            )
            .is_err()
        );
    }
    assert!(
        decode(
            state,
            Observation::PollEof,
            &source,
            /*returned*/ 96,
            &valid[..95]
        )
        .is_err()
    );
    let mut oversized = valid.to_vec();
    oversized.push(0);
    assert!(
        decode(
            state,
            Observation::PollEof,
            &source,
            /*returned*/ 96,
            &oversized
        )
        .is_err()
    );
}

#[test]
fn action_phase_and_retained_words_are_not_narrowed() {
    let (state, source, valid) = saved_eof();
    for offset in [64, 72, 80] {
        for bit in 32..64 {
            let mut output = valid;
            output[offset + bit / 8] |= 1 << (bit % 8);
            assert!(
                decode(
                    state,
                    Observation::PollEof,
                    &source,
                    /*returned*/ 96,
                    &output
                )
                .is_err()
            );
        }
    }
    for (offset, word) in [(64, 12_u64), (72, 7), (80, 2), (80, u64::MAX)] {
        let mut output = valid;
        output[offset..offset + 8].copy_from_slice(&word.to_le_bytes());
        assert!(
            decode(
                state,
                Observation::PollEof,
                &source,
                /*returned*/ 96,
                &output
            )
            .is_err()
        );
    }
}

#[test]
fn commands_cannot_claim_an_incompatible_next_state() {
    let (state, source, _) = saved_eof();
    for phase in 0..=6 {
        for retained in 0..=1 {
            let output = reply(&source, /*action*/ 2, phase, retained);
            assert_eq!(
                decode(
                    state,
                    Observation::PollEof,
                    &source,
                    /*returned*/ 96,
                    &output
                )
                .is_ok(),
                phase == 5 && retained == 0
            );
        }
    }
    for action in [0, 5, 6, 7, 8, 9, 10, 11] {
        let output = reply(&source, action, /*phase*/ 5, /*retained*/ 0);
        assert!(
            decode(
                state,
                Observation::PollEof,
                &source,
                /*returned*/ 96,
                &output
            )
            .is_err()
        );
    }
}

#[test]
fn saved_error_commands_require_the_corresponding_slot_domain() {
    let (state, source, _) = saved_eof();
    let missing = reply(
        &source, /*action*/ 3, /*phase*/ 5, /*retained*/ 0,
    );
    assert!(
        decode(
            state,
            Observation::PollEof,
            &source,
            /*returned*/ 96,
            &missing
        )
        .is_err()
    );
    let empty = State::default();
    let source = encode(empty, Observation::PollEof, Evidence::default());
    let saved = reply(
        &source, /*action*/ 2, /*phase*/ 5, /*retained*/ 0,
    );
    assert!(
        decode(
            empty,
            Observation::PollEof,
            &source,
            /*returned*/ 96,
            &saved
        )
        .is_err()
    );
}

#[test]
fn store_and_failed_send_commands_update_the_error_slot_domain() {
    let frame = State {
        phase: Phase::Frame,
        retained_error: false,
    };
    let source = encode(
        frame,
        Observation::SaveError,
        Evidence {
            saved_error: false,
            input: true,
            pending_send: false,
        },
    );
    let output = reply(
        &source, /*action*/ 6, /*phase*/ 0, /*retained*/ 1,
    );
    assert_eq!(
        decode(
            frame,
            Observation::SaveError,
            &source,
            /*returned*/ 96,
            &output
        ),
        Ok(Reply {
            action: Action::StoreLatestError,
            state: State {
                phase: Phase::Poll,
                retained_error: true
            },
        })
    );
    let awaiting = State {
        phase: Phase::AwaitMetadataSend,
        retained_error: true,
    };
    let source = encode(
        awaiting,
        Observation::SendFailed,
        Evidence {
            saved_error: true,
            input: false,
            pending_send: true,
        },
    );
    let output = reply(
        &source, /*action*/ 11, /*phase*/ 6, /*retained*/ 0,
    );
    assert_eq!(
        decode(
            awaiting,
            Observation::SendFailed,
            &source,
            /*returned*/ 96,
            &output
        ),
        Ok(Reply {
            action: Action::Stop,
            state: State {
                phase: Phase::Terminal,
                retained_error: false
            },
        })
    );
}

#[test]
fn correctly_echoed_timeout_cannot_choose_an_eof_effect() {
    let state = State::default();
    let source = encode(state, Observation::PollTimeout, Evidence::default());
    let forged = reply(
        &source, /*action*/ 3, /*phase*/ 5, /*retained*/ 0,
    );
    assert!(
        decode(
            state,
            Observation::PollTimeout,
            &source,
            /*returned*/ 96,
            &forged
        )
        .is_err()
    );
    let legitimate = reply(
        &source, /*action*/ 4, /*phase*/ 5, /*retained*/ 0,
    );
    assert_eq!(
        decode(
            state,
            Observation::PollTimeout,
            &source,
            /*returned*/ 96,
            &legitimate
        ),
        Ok(Reply {
            action: Action::SendIdleTimeout,
            state: State {
                phase: Phase::AwaitTerminalSend,
                retained_error: false
            },
        })
    );
}

#[test]
fn completed_send_acknowledgement_cannot_resume_polling() {
    let state = State {
        phase: Phase::AwaitCompletedSend,
        retained_error: false,
    };
    let source = encode(
        state,
        Observation::SendSucceeded,
        Evidence {
            saved_error: false,
            input: false,
            pending_send: true,
        },
    );
    let forged = reply(
        &source, /*action*/ 5, /*phase*/ 0, /*retained*/ 0,
    );
    assert!(
        decode(
            state,
            Observation::SendSucceeded,
            &source,
            /*returned*/ 96,
            &forged
        )
        .is_err()
    );
    let legitimate = reply(
        &source, /*action*/ 11, /*phase*/ 6, /*retained*/ 0,
    );
    assert_eq!(
        decode(
            state,
            Observation::SendSucceeded,
            &source,
            /*returned*/ 96,
            &legitimate
        ),
        Ok(Reply {
            action: Action::Stop,
            state: State {
                phase: Phase::Terminal,
                retained_error: false
            },
        })
    );
}

#[test]
fn completed_payload_cannot_be_sent_as_an_ordinary_event() {
    let state = State {
        phase: Phase::Frame,
        retained_error: false,
    };
    let source = encode(
        state,
        Observation::SendCompleted,
        Evidence {
            saved_error: false,
            input: true,
            pending_send: false,
        },
    );
    let forged = reply(
        &source, /*action*/ 8, /*phase*/ 3, /*retained*/ 0,
    );
    assert!(
        decode(
            state,
            Observation::SendCompleted,
            &source,
            /*returned*/ 96,
            &forged
        )
        .is_err()
    );
}

#[test]
fn terminal_state_cannot_authorize_any_new_effect() {
    let state = State {
        phase: Phase::Terminal,
        retained_error: false,
    };
    for observation in [
        Observation::PollFrame,
        Observation::PollTransportError,
        Observation::PollEof,
        Observation::PollTimeout,
        Observation::SkipFrame,
        Observation::SaveError,
        Observation::SendMetadata,
        Observation::SendEvent,
        Observation::SendCompleted,
        Observation::SendSucceeded,
        Observation::SendFailed,
    ] {
        for flags in 0..8 {
            let source = encode(
                state,
                observation,
                Evidence {
                    saved_error: flags & 1 != 0,
                    input: flags & 2 != 0,
                    pending_send: flags & 4 != 0,
                },
            );
            for (action, phase, retained) in [
                (0, 1, 0),
                (1, 5, 0),
                (2, 5, 0),
                (3, 5, 0),
                (4, 5, 0),
                (5, 0, 0),
                (6, 0, 1),
                (7, 2, 0),
                (8, 3, 0),
                (9, 4, 0),
                (10, 1, 0),
                (11, 6, 0),
            ] {
                let forged = reply(&source, action, phase, retained);
                assert!(decode(state, observation, &source, /*returned*/ 96, &forged).is_err());
            }
        }
    }
}

#[test]
fn contradictory_payload_evidence_cannot_be_admitted_by_a_forged_success() {
    let cases = [
        (
            State {
                phase: Phase::Poll,
                retained_error: true,
            },
            Observation::PollEof,
            Evidence::default(),
            2,
            5,
        ),
        (
            State {
                phase: Phase::AwaitCompletedSend,
                retained_error: false,
            },
            Observation::SendSucceeded,
            Evidence::default(),
            11,
            6,
        ),
        (
            State {
                phase: Phase::Frame,
                retained_error: false,
            },
            Observation::SendMetadata,
            Evidence::default(),
            7,
            2,
        ),
        (
            State {
                phase: Phase::Frame,
                retained_error: false,
            },
            Observation::SkipFrame,
            Evidence {
                saved_error: false,
                input: true,
                pending_send: false,
            },
            5,
            0,
        ),
        (
            State {
                phase: Phase::AwaitTerminalSend,
                retained_error: true,
            },
            Observation::SendSucceeded,
            Evidence {
                saved_error: true,
                input: false,
                pending_send: true,
            },
            11,
            6,
        ),
    ];
    for (state, observation, evidence, action, phase) in cases {
        let source = encode(state, observation, evidence);
        let forged = reply(&source, action, phase, /*retained*/ 0);
        assert!(decode(state, observation, &source, /*returned*/ 96, &forged).is_err());
    }
}

#[test]
fn echoed_noncanonical_request_words_do_not_make_a_success_valid() {
    let (state, original, _) = saved_eof();
    for offset in [0, 8, 16, 24, 32, 40, 48, 56] {
        let mut source = original;
        source[offset + 7] ^= 0x80;
        let forged = reply(
            &source, /*action*/ 2, /*phase*/ 5, /*retained*/ 0,
        );
        assert!(
            decode(
                state,
                Observation::PollEof,
                &source,
                /*returned*/ 96,
                &forged
            )
            .is_err()
        );
    }
}
