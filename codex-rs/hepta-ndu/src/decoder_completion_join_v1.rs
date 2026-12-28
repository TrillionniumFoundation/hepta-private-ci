//! Completion join and typed port for the existing MP1 research owner.
//! The pure join verifies returned artifacts. PendingEmission then invokes only
//! the original owner transition, under the caller's serialization boundary.
//! No model execution, provider attestation, dispatch authority, or durable
//! artifact store is supplied by this module.

use codex_hepta_types::Digest32;

pub(crate) use crate::modality_portfolio::ModalityV1 as Modality;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

#[path = "decoder_completion_layout_v1.rs"]
mod layout;
pub(crate) use layout::RawLayout;
use layout::validate_layout;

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
    pub maximum_wire_bytes: usize,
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
    pub maximum_total_wire_bytes: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Terminal {
    Succeeded,
    Failed,
    Cancelled,
    Indeterminate,
}

#[derive(Clone, Debug)]
pub(crate) struct WirePrefix<'a> {
    pub digest: Digest32,
    pub bytes: &'a [u8],
    pub complete: bool,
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
    pub wire: WirePrefix<'a>,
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
    WireIncomplete,
    OwnerMismatch,
    RetentionFailed,
    CustodyMismatch,
    Owner(PortfolioError),
}

fn nonzero_binding(binding: &DecoderBinding) -> bool {
    let backend_valid = match &binding.backend {
        BackendIdentity::LocalPinned {
            model_digest,
            weights_digest,
            runtime_digest,
            device_digest,
        } => [model_digest, weights_digest, runtime_digest, device_digest]
            .iter()
            .all(|digest| !digest.is_zero()),
        BackendIdentity::HostedOpaque {
            provider_binding_digest,
            requested_model,
            client_source_digest,
        } => {
            !provider_binding_digest.is_zero()
                && !client_source_digest.is_zero()
                && !requested_model.is_empty()
                && requested_model.len() <= 256
        }
    };
    backend_valid
        && [
            binding.preprocessing_digest,
            binding.conditioning_adapter_digest,
            binding.postprocessor_digest,
        ]
        .iter()
        .all(|digest| !digest.is_zero())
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
        || expected.maximum_total_wire_bytes == 0
        || expected
            .conditioning_digests
            .iter()
            .any(|digest| digest.is_zero())
    {
        return Err(JoinError::InvalidPlan);
    }
    for (slot, binding) in expected.bindings.iter().enumerate() {
        if binding.modality.slot() != slot
            || binding.maximum_output_bytes == 0
            || binding.maximum_wire_bytes == 0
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
    let mut wire_bytes = 0_usize;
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
        if observation.wire.bytes.len() > observation.binding.maximum_wire_bytes {
            return Err(JoinError::OutputLimit);
        }
        wire_bytes = wire_bytes
            .checked_add(observation.wire.bytes.len())
            .filter(|sum| *sum <= expected.maximum_total_wire_bytes)
            .ok_or(JoinError::OutputLimit)?;
        if !observation.wire.complete || observation.wire.bytes.is_empty() {
            return Err(JoinError::WireIncomplete);
        }
        if observation.wire.digest.is_zero()
            || Digest32::of_bytes(observation.wire.bytes) != observation.wire.digest
        {
            return Err(JoinError::OutputDigestMismatch);
        }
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

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct CompletionPlan {
    // Frozen from the original task before dispatch, never filled from output.
    pub control_context_digest: Digest32,
    pub request_digest: Digest32,
    pub conditioning_digests: [Digest32; 4],
    pub bindings: [DecoderBinding; 4],
    pub maximum_total_bytes: usize,
    pub maximum_total_wire_bytes: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct PendingEmission {
    pending_owner: SessionV1,
    expected: ExpectedCompletion,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum CommitOutcome {
    Committed,
    // Same local operation state; the retention port must also bind this request.
    // This is not independent proof that a remote model executed.
    AlreadyCommitted,
}

/// Existing trusted artifact-owner port, not evidence manufactured by this join.
/// Persist the admitted original wire/canonical prefix and failures before Ok.
/// Repeated completed content is idempotent; conflicting final content for the
/// same request must fail. Partial progress stays append-only. Enforce frozen
/// retention caps and preserve the bounded prefix if retention itself fails.
pub(crate) trait RetainAttempt {
    /// Freeze the full expected record for the original (session, pending version).
    /// Only the serialized, currently AwaitOutputs owner may register this record.
    /// An identical registration is idempotent; any changed field must fail.
    fn bind_pending(&mut self, expected: &ExpectedCompletion) -> Result<(), JoinError>;

    /// Require that exact full record to be already bound. A fresh custody may not
    /// bind from returned artifacts or a sealed owner. Preserve rejected prefixes.
    fn retain(
        &mut self,
        expected: &ExpectedCompletion,
        observations: &[DecoderObservation<'_>],
    ) -> Result<(), JoinError>;
}

fn state_digest(snapshot: SnapshotV1, context: Digest32) -> Digest32 {
    let mut words = Vec::with_capacity(192);
    words.extend_from_slice(&snapshot.session_id.to_le_bytes());
    words.extend_from_slice(&snapshot.version.to_le_bytes());
    words.extend_from_slice(&snapshot.remaining_macs.to_le_bytes());
    for count in snapshot.counts {
        words.extend_from_slice(&count.to_le_bytes());
    }
    // Only called after the actual original AwaitOutputs phase was checked.
    words.push(2);
    for digest in snapshot.latent_digests {
        words.extend_from_slice(digest.as_array());
    }
    Digest32::of_parts(&[
        b"hepta.mp1.decoder-pending.v1\0",
        &words,
        context.as_array(),
    ])
}

impl PendingEmission {
    pub(crate) fn bind(
        owner: &SessionV1,
        plan: CompletionPlan,
        retained: &mut impl RetainAttempt,
    ) -> Result<Self, JoinError> {
        let snapshot = owner.snapshot();
        if snapshot.phase != PhaseV1::AwaitOutputs
            || snapshot.version == 0
            || plan.control_context_digest.is_zero()
        {
            return Err(JoinError::OwnerMismatch);
        }
        let expected = ExpectedCompletion {
            pending_kind: PendingKind::EmitAll,
            session_id: snapshot.session_id,
            pending_version: snapshot.version,
            state_digest: state_digest(snapshot, plan.control_context_digest),
            request_digest: plan.request_digest,
            conditioning_digests: plan.conditioning_digests,
            bindings: plan.bindings,
            maximum_total_bytes: plan.maximum_total_bytes,
            maximum_total_wire_bytes: plan.maximum_total_wire_bytes,
        };
        // Reuse the pure join's plan gates without manufacturing any outputs.
        if join_decoder_completions(&expected, &[]) != Err(JoinError::IncompleteSet) {
            return Err(JoinError::InvalidPlan);
        }
        retained.bind_pending(&expected)?;
        Ok(Self {
            pending_owner: owner.clone(),
            expected,
        })
    }

    pub(crate) fn expected(&self) -> &ExpectedCompletion {
        &self.expected
    }

    /// Hold the original owner serialization boundary for this complete call.
    /// Every semantic failure is reported after the retention port was invoked.
    /// Rejected prefixes remain unadopted; retention never counts as a confirm.
    pub(crate) fn complete(
        &self,
        owner: &mut SessionV1,
        observations: &[DecoderObservation<'_>],
        retained: &mut impl RetainAttempt,
    ) -> Result<CommitOutcome, JoinError> {
        retained.retain(&self.expected, observations)?;
        let outputs = join_decoder_completions(&self.expected, observations)?;
        let pending = self.pending_owner.snapshot();
        let mut sealed = self.pending_owner.clone();
        sealed
            .confirm_emission(
                pending.session_id,
                pending.version,
                pending.joint_digest(),
                outputs,
            )
            .map_err(JoinError::Owner)?;
        if *owner == sealed {
            return Ok(CommitOutcome::AlreadyCommitted);
        }
        if *owner != self.pending_owner {
            return Err(JoinError::OwnerMismatch);
        }
        // The original MP1 transition remains the sole mutation of the owner.
        owner
            .confirm_emission(
                pending.session_id,
                pending.version,
                pending.joint_digest(),
                outputs,
            )
            .map_err(JoinError::Owner)?;
        Ok(CommitOutcome::Committed)
    }
}

#[cfg(test)]
#[path = "decoder_completion_join_v1_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "decoder_completion_owner_v1_tests.rs"]
mod owner_tests;
