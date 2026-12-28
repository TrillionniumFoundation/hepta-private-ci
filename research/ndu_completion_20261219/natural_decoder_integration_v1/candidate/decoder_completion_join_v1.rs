//! Source-only completion join for the existing MP1 external-decoder boundary.
//! This module does not execute a model, attest provider honesty, issue authority,
//! produce conditioning tensors, or mutate the MP1 owner. The caller retains
//! partial observations and invokes MP1 EMITTED only after this join succeeds.

use codex_hepta_types::Digest32;

const MAX_TEXT_BYTES: usize = 1_048_576;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Modality {
    Text,
    Audio,
    Image,
    Video,
}

impl Modality {
    pub(crate) const fn slot(self) -> usize {
        match self {
            Self::Text => 0,
            Self::Audio => 1,
            Self::Image => 2,
            Self::Video => 3,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum RawLayout {
    Utf8,
    PcmS16Le {
        frames: u64,
        channels: u32,
        sample_rate_hz: u32,
    },
    Rgb8 {
        width: u32,
        height: u32,
    },
    VideoRgb8 {
        width: u32,
        height: u32,
        frames: u32,
        fps_num: u32,
        fps_den: u32,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum BackendIdentity {
    LocalPinned {
        model_digest: Digest32,
        weights_digest: Digest32,
        runtime_digest: Digest32,
        device_digest: Digest32,
    },
    // Binds a requested hosted API model, not inaccessible server weights.
    // Mutable/unknown server revisions cannot inherit a fixed-model guarantee.
    HostedOpaque {
        provider_binding_digest: Digest32,
        requested_model: String,
        client_source_digest: Digest32,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct DecoderBinding {
    pub modality: Modality,
    pub backend: BackendIdentity,
    pub preprocessing_digest: Digest32,
    pub conditioning_adapter_digest: Digest32,
    pub postprocessor_digest: Digest32,
    pub layout: RawLayout,
    pub maximum_output_bytes: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum PendingKind {
    EmitAll,
    Refine(Modality),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct ExpectedCompletion {
    // Obtained from the current MP1 owner, which must be AwaitOutputs.
    pub pending_kind: PendingKind,
    pub session_id: u64,
    pub pending_version: u64,
    // Full state identity includes budget, counts, phase and model/target versions.
    // This is distinct from MP1's latent-only joint_digest.
    pub state_digest: Digest32,
    pub request_digest: Digest32,
    pub conditioning_digests: [Digest32; 4],
    pub bindings: [DecoderBinding; 4],
    pub maximum_total_bytes: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Terminal {
    Succeeded,
    Failed,
    Cancelled,
    Indeterminate,
}

#[derive(Clone, Debug)]
pub(crate) struct DecoderObservation<'a> {
    // These fields must come from the existing admitted driver/owner observation.
    // Matching strings or hashes alone are not evidence of a physical model call.
    pub session_id: u64,
    pub pending_version: u64,
    pub state_digest: Digest32,
    pub request_digest: Digest32,
    pub conditioning_digest: Digest32,
    pub binding: DecoderBinding,
    pub terminal: Terminal,
    pub terminal_observed: bool,
    pub output_digest: Digest32,
    pub output_bytes: &'a [u8],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum JoinError {
    InvalidPlan,
    IncompleteSet,
    DuplicateModality,
    StaleCompletion,
    BindingMismatch,
    NotSuccessful,
    InvalidLayout,
    OutputLimit,
    OutputDigestMismatch,
}

fn nonzero_binding(binding: &DecoderBinding) -> bool {
    let backend_valid = match &binding.backend {
        BackendIdentity::LocalPinned {
            model_digest, weights_digest, runtime_digest, device_digest,
        } => [model_digest, weights_digest, runtime_digest, device_digest]
            .iter().all(|digest| !digest.is_zero()),
        BackendIdentity::HostedOpaque {
            provider_binding_digest, requested_model, client_source_digest,
        } => !provider_binding_digest.is_zero()
            && !client_source_digest.is_zero()
            && !requested_model.is_empty()
            && requested_model.len() <= 256,
    };
    backend_valid && [
        binding.preprocessing_digest,
        binding.conditioning_adapter_digest,
        binding.postprocessor_digest,
    ].iter().all(|digest| !digest.is_zero())
}

fn checked_product(values: &[u64]) -> Option<u64> {
    values.iter().try_fold(1_u64, |product, value| {
        if *value == 0 {
            None
        } else {
            product.checked_mul(*value)
        }
    })
}

fn validate_layout(
    binding: &DecoderBinding,
    bytes: &[u8],
) -> Result<(), JoinError> {
    let length = u64::try_from(bytes.len()).map_err(|_| JoinError::OutputLimit)?;
    let expected = match (&binding.modality, &binding.layout) {
        (Modality::Text, RawLayout::Utf8) => {
            if bytes.is_empty()
                || bytes.len() > MAX_TEXT_BYTES
                || std::str::from_utf8(bytes).is_err()
            {
                return Err(JoinError::InvalidLayout);
            }
            return Ok(());
        }
        (
            Modality::Audio,
            RawLayout::PcmS16Le {
                frames,
                channels,
                sample_rate_hz,
            },
        ) if *sample_rate_hz > 0 => {
            checked_product(&[*frames, u64::from(*channels), 2])
        }
        (Modality::Image, RawLayout::Rgb8 { width, height }) => {
            checked_product(&[u64::from(*width), u64::from(*height), 3])
        }
        (
            Modality::Video,
            RawLayout::VideoRgb8 {
                width,
                height,
                frames,
                fps_num,
                fps_den,
            },
        ) if *fps_num > 0 && *fps_den > 0 => checked_product(&[
            u64::from(*width),
            u64::from(*height),
            u64::from(*frames),
            3,
        ]),
        _ => return Err(JoinError::InvalidLayout),
    };
    if expected != Some(length) {
        return Err(JoinError::InvalidLayout);
    }
    Ok(())
}

/// Pure bounded join. It cannot claim natural quality or current backend readiness.
/// No caller may use an error to synthesize zero outputs or release pending work.
pub(crate) fn join_decoder_completions(
    expected: &ExpectedCompletion,
    observations: &[DecoderObservation<'_>],
) -> Result<[Digest32; 4], JoinError> {
    if expected.pending_kind != PendingKind::EmitAll
        || expected.session_id == 0
        || expected.pending_version == 0
        || expected.state_digest.is_zero()
        || expected.request_digest.is_zero()
        || expected.maximum_total_bytes == 0
        || expected.conditioning_digests.iter().any(|digest| digest.is_zero())
    {
        return Err(JoinError::InvalidPlan);
    }
    for (slot, binding) in expected.bindings.iter().enumerate() {
        if binding.modality.slot() != slot
            || binding.maximum_output_bytes == 0
            || !nonzero_binding(binding)
        {
            return Err(JoinError::InvalidPlan);
        }
    }
    if observations.len() != 4 {
        return Err(JoinError::IncompleteSet);
    }
    let mut seen = [false; 4];
    let mut outputs = [Digest32::ZERO; 4];
    let mut total_bytes = 0_usize;
    for observation in observations {
        let slot = observation.binding.modality.slot();
        if seen[slot] {
            return Err(JoinError::DuplicateModality);
        }
        seen[slot] = true;
        if observation.session_id != expected.session_id
            || observation.pending_version != expected.pending_version
            || observation.state_digest != expected.state_digest
            || observation.request_digest != expected.request_digest
        {
            return Err(JoinError::StaleCompletion);
        }
        if observation.binding != expected.bindings[slot]
            || observation.conditioning_digest != expected.conditioning_digests[slot]
        {
            return Err(JoinError::BindingMismatch);
        }
        if observation.terminal != Terminal::Succeeded || !observation.terminal_observed {
            return Err(JoinError::NotSuccessful);
        }
        if observation.output_bytes.len() > observation.binding.maximum_output_bytes {
            return Err(JoinError::OutputLimit);
        }
        total_bytes = total_bytes
            .checked_add(observation.output_bytes.len())
            .filter(|sum| *sum <= expected.maximum_total_bytes)
            .ok_or(JoinError::OutputLimit)?;
        validate_layout(&observation.binding, observation.output_bytes)?;
        if observation.output_digest.is_zero()
            || Digest32::of_bytes(observation.output_bytes) != observation.output_digest
        {
            return Err(JoinError::OutputDigestMismatch);
        }
        outputs[slot] = observation.output_digest;
    }
    // Exact four entries, duplicate rejection, and four closed enum values cover all slots.
    Ok(outputs)
}

#[cfg(test)]
#[path = "decoder_completion_join_v1_tests.rs"]
mod tests;
