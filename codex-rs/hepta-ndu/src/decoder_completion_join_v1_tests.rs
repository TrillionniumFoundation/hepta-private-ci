//! Synthetic artifact vectors exercising the actual MP1 owner methods.
//! No encoder, decoder, provider, or durable artifact store is executed.
use super::*;
use pretty_assertions::assert_eq;

pub(super) const TEXT: &[u8] = b"ok";
pub(super) const AUDIO: &[u8] = &[0, 0, 1, 0];
pub(super) const IMAGE: &[u8] = &[1, 2, 3];
pub(super) const VIDEO: &[u8] = &[1, 2, 3, 4, 5, 6];

pub(super) fn d(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

pub(super) fn plan() -> ExpectedCompletion {
    let modalities = [
        Modality::Text,
        Modality::Audio,
        Modality::Image,
        Modality::Video,
    ];
    let layouts = [
        RawLayout::Utf8,
        RawLayout::PcmS16Le {
            frames: 2,
            channels: 1,
            sample_rate_hz: 16_000,
        },
        RawLayout::Rgb8 {
            width: 1,
            height: 1,
        },
        RawLayout::VideoRgb8 {
            width: 1,
            height: 1,
            frames: 2,
            fps_num: 25,
            fps_den: 1,
        },
    ];
    ExpectedCompletion {
        pending_kind: PendingKind::EmitAll,
        session_id: 7,
        pending_version: 3,
        state_digest: d(b"complete synthetic state"),
        request_digest: d(b"synthetic decoder request"),
        conditioning_digests: [d(b"text"), d(b"audio"), d(b"image"), d(b"video")],
        bindings: std::array::from_fn(|i| DecoderBinding {
            modality: modalities[i],
            backend: BackendIdentity::LocalPinned {
                model_digest: d(b"synthetic model id"),
                weights_digest: d(b"synthetic weights id"),
                runtime_digest: d(b"synthetic runtime id"),
                device_digest: d(b"synthetic device id"),
            },
            preprocessing_digest: d(b"synthetic preprocessor id"),
            conditioning_adapter_digest: d(b"synthetic adapter id"),
            postprocessor_digest: d(b"synthetic postprocessor id"),
            layout: layouts[i].clone(),
            maximum_output_bytes: 32,
            maximum_wire_bytes: 32,
        }),
        maximum_total_bytes: 15,
        maximum_total_wire_bytes: 15,
    }
}

pub(super) fn observations(expected: &ExpectedCompletion) -> Vec<DecoderObservation<'static>> {
    [TEXT, AUDIO, IMAGE, VIDEO]
        .into_iter()
        .enumerate()
        .map(|(slot, bytes)| DecoderObservation {
            session_id: expected.session_id,
            pending_version: expected.pending_version,
            state_digest: expected.state_digest,
            request_digest: expected.request_digest,
            conditioning_digest: expected.conditioning_digests[slot],
            binding: expected.bindings[slot].clone(),
            terminal: Terminal::Succeeded,
            terminal_observed: true,
            wire: WirePrefix {
                digest: d(bytes),
                bytes,
                complete: true,
            },
            output_digest: d(bytes),
            output_bytes: bytes,
        })
        .collect()
}

#[test]
fn joins_named_outputs_in_mp1_order_from_permuted_observations() {
    let expected = plan();
    let mut found = observations(&expected);
    found.rotate_left(1);
    found.reverse();
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Ok([d(TEXT), d(AUDIO), d(IMAGE), d(VIDEO)])
    );
}

#[test]
fn rejects_missing_completion_without_manufacturing_an_output() {
    let expected = plan();
    let found = observations(&expected);
    assert_eq!(
        join_decoder_completions(&expected, &found[..3]),
        Err(JoinError::IncompleteSet)
    );
}

#[test]
fn rejects_duplicate_modality_even_with_four_returned_records() {
    let expected = plan();
    let mut found = observations(&expected);
    found[2] = found[1].clone();
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::DuplicateModality)
    );
}

#[test]
fn rejects_stale_session_and_pending_version() {
    let expected = plan();
    for change_session in [true, false] {
        let mut found = observations(&expected);
        if change_session {
            found[0].session_id += 1;
        } else {
            found[0].pending_version += 1;
        }
        assert_eq!(
            join_decoder_completions(&expected, &found),
            Err(JoinError::StaleCompletion)
        );
    }
}

#[test]
fn rejects_changed_complete_state_or_request() {
    let expected = plan();
    for change_state in [true, false] {
        let mut found = observations(&expected);
        if change_state {
            found[0].state_digest = d(b"changed");
        } else {
            found[0].request_digest = d(b"changed");
        }
        assert_eq!(
            join_decoder_completions(&expected, &found),
            Err(JoinError::StaleCompletion)
        );
    }
}

#[test]
fn rejects_changed_conditioning_tensor_binding() {
    let expected = plan();
    let mut found = observations(&expected);
    found[1].conditioning_digest = d(b"other conditioning");
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::BindingMismatch)
    );
}

#[test]
fn rejects_changed_model_runtime_and_conditioning_adapter() {
    let expected = plan();
    for field in 0..3 {
        let mut found = observations(&expected);
        if field == 2 {
            found[0].binding.conditioning_adapter_digest = d(b"other adapter");
        } else if let BackendIdentity::LocalPinned {
            model_digest,
            runtime_digest,
            ..
        } = &mut found[0].binding.backend
        {
            if field == 0 {
                *model_digest = d(b"other model");
            } else {
                *runtime_digest = d(b"other runtime");
            }
        }
        assert_eq!(
            join_decoder_completions(&expected, &found),
            Err(JoinError::BindingMismatch)
        );
    }
}

#[test]
fn rejects_failed_cancelled_indeterminate_and_unobserved_terminality() {
    let expected = plan();
    for terminal in [
        Terminal::Failed,
        Terminal::Cancelled,
        Terminal::Indeterminate,
    ] {
        let mut found = observations(&expected);
        found[0].terminal = terminal;
        assert_eq!(
            join_decoder_completions(&expected, &found),
            Err(JoinError::NotSuccessful)
        );
    }
    let mut found = observations(&expected);
    found[0].terminal_observed = false;
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::NotSuccessful)
    );
}

#[test]
fn rejects_invalid_utf8_even_with_matching_digest() {
    let expected = plan();
    let mut found = observations(&expected);
    found[0].output_bytes = &[0xff];
    found[0].output_digest = d(found[0].output_bytes);
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::InvalidLayout)
    );
}

#[test]
fn rejects_wrong_pcm_sample_count_even_with_matching_digest() {
    let expected = plan();
    let mut found = observations(&expected);
    found[1].output_bytes = &[0, 0];
    found[1].output_digest = d(found[1].output_bytes);
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::InvalidLayout)
    );
}

#[test]
fn rejects_wrong_modality_layout_and_zero_video_rate() {
    let mut expected = plan();
    expected.bindings[3].layout = RawLayout::Utf8;
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidLayout)
    );
    expected.bindings[3].layout = RawLayout::VideoRgb8 {
        width: 1,
        height: 1,
        frames: 2,
        fps_num: 25,
        fps_den: 0,
    };
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidLayout)
    );
}

#[test]
fn rejects_output_bytes_that_disagree_with_returned_digest() {
    let expected = plan();
    let mut found = observations(&expected);
    found[1].output_bytes = &[2, 0, 1, 0];
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::OutputDigestMismatch)
    );
}

#[test]
fn enforces_per_modality_and_total_byte_limits() {
    let mut expected = plan();
    expected.maximum_total_bytes = 14;
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::OutputLimit)
    );
    expected.maximum_total_bytes = 15;
    expected.bindings[0].maximum_output_bytes = 1;
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::OutputLimit)
    );
}

#[test]
fn rejects_zero_identities_and_noncanonical_plan_order() {
    let mut expected = plan();
    expected.bindings[1].preprocessing_digest = Digest32::ZERO;
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidPlan)
    );
    let mut expected = plan();
    expected.bindings.swap(1, 2);
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidPlan)
    );
}

#[test]
fn failure_leaves_caller_plan_and_observation_bytes_unchanged() {
    let expected = plan();
    let original = expected.clone();
    let mut found = observations(&expected);
    found[2].terminal = Terminal::Indeterminate;
    let retained = found
        .iter()
        .map(|row| row.output_bytes.to_vec())
        .collect::<Vec<_>>();
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::NotSuccessful)
    );
    assert_eq!(expected, original);
    assert_eq!(
        found
            .iter()
            .map(|row| row.output_bytes.to_vec())
            .collect::<Vec<_>>(),
        retained
    );
}

#[test]
fn hosted_identity_does_not_fabricate_unobservable_weights() {
    let mut expected = plan();
    expected.bindings[0].backend = BackendIdentity::HostedOpaque {
        provider_binding_digest: d(b"synthetic admitted provider"),
        requested_model: "synthetic-hosted-alias".to_string(),
        client_source_digest: d(b"synthetic client source"),
    };
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Ok([d(TEXT), d(AUDIO), d(IMAGE), d(VIDEO)])
    );
    let mut found = observations(&expected);
    if let BackendIdentity::HostedOpaque {
        requested_model, ..
    } = &mut found[0].binding.backend
    {
        *requested_model = "substituted alias".to_string();
    }
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::BindingMismatch)
    );
}

#[test]
fn rejects_refinement_pending_as_four_output_completion() {
    let mut expected = plan();
    expected.pending_kind = PendingKind::Refine(Modality::Audio);
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidPlan)
    );
}

#[test]
fn validates_wire_completion_digest_and_both_wire_caps() {
    let mut expected = plan();
    let mut found = observations(&expected);
    found[0].wire.complete = false;
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::WireIncomplete)
    );
    found[0].wire.complete = true;
    found[0].wire.digest = d(b"not returned wire");
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::OutputDigestMismatch)
    );
    expected.maximum_total_wire_bytes = 14;
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::OutputLimit)
    );
    expected.maximum_total_wire_bytes = 15;
    expected.bindings[0].maximum_wire_bytes = 1;
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::OutputLimit)
    );
}

#[test]
fn checked_raw_lengths_reject_overflow_instead_of_wrapping() {
    let mut expected = plan();
    expected.bindings[1].layout = RawLayout::PcmS16Le {
        frames: u64::MAX,
        channels: 2,
        sample_rate_hz: 16_000,
    };
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidLayout)
    );
}

#[test]
fn bounded_audio_and_video_use_actual_returned_frame_counts() {
    let mut expected = plan();
    expected.bindings[1].layout = RawLayout::PcmS16LeUpTo {
        maximum_frames: 4,
        channels: 1,
        sample_rate_hz: 16_000,
    };
    expected.bindings[3].layout = RawLayout::VideoRgb8UpTo {
        width: 1,
        height: 1,
        maximum_frames: 5,
        fps_num: 25,
        fps_den: 1,
    };
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Ok([d(TEXT), d(AUDIO), d(IMAGE), d(VIDEO)])
    );
    let mut found = observations(&expected);
    found[1].output_bytes = &[0, 0, 1];
    found[1].output_digest = d(found[1].output_bytes);
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::InvalidLayout)
    );
    expected.bindings[3].layout = RawLayout::VideoRgb8UpTo {
        width: 1,
        height: 1,
        maximum_frames: 1,
        fps_num: 25,
        fps_den: 1,
    };
    assert_eq!(
        join_decoder_completions(&expected, &observations(&expected)),
        Err(JoinError::InvalidLayout)
    );
}

#[test]
fn complete_empty_wire_is_not_a_returned_artifact() {
    let expected = plan();
    let mut found = observations(&expected);
    found[0].wire.bytes = b"";
    found[0].wire.digest = d(b"");
    found[0].wire.complete = true;
    assert_eq!(
        join_decoder_completions(&expected, &found),
        Err(JoinError::WireIncomplete)
    );
}
