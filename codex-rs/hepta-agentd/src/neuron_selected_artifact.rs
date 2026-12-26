//! Strict model-descriptor Artifact binding for a witnessed local Neuron.
//!
//! The independently signed ArtifactSelectionVerifier checks a CURRENT registry
//! view. We then load the exact small Model descriptor from the pinned files,
//! validate all relevant model tuple fields, and bind that identity to the
//! already acknowledged Neuron checkpoint. This is a diagnostic candidate:
//! selected Artifact != currently serving CNS/Cell and != physical weight load.

use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactAdmissionError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::admit_manifest_at_withdrawal_head_v3;
use codex_hepta_learning_artifacts::load_selected_candidate;
use codex_hepta_neuron::NeuronLocalCheckpointBindingV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

const SCHEMA: &str = "hepta.neuron.selected-model-descriptor.v1";
const DOMAIN: &[u8] = b"hepta.agentd.neuron.model-descriptor-candidate.v1\0";
const MAX_DESCRIPTOR_BYTES: u64 = 8192;

/// This frozen UTF-8 manifest MUST be serialized with serde_json::to_vec;
/// noncanonical whitespace, duplicate keys, unknown fields and trailing data
/// are refused. Actual model weights are NOT stored inside this Artifact.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronSelectedModelDescriptorV1 {
    pub schema: String,
    pub model_id: String,
    pub generation: u64,
    pub scope_digest: String,
    pub objective_digest: String,
    pub model_manifest_digest: String,
    pub encoder_digest: String,
    pub head_digest: String,
    pub weights_digest: String,
    pub tokenizer_digest: String,
    pub preprocessor_digest: String,
    pub quantization_digest: String,
    pub runtime_digest: String,
    pub device_digest: String,
    pub normalization_digest: String,
    pub native_config_digest: String,
}

/// Frozen, signed Artifact + verified registry + native checkpoint comparison.
/// No field asserts that the CNS/Cell route currently serves this descriptor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronCandidateModelArtifactV1 {
    pub artifact_id: StableId,
    pub artifact_generation: Generation,
    pub descriptor_sha256: Digest32,
    pub selection_digest: Digest32,
    pub selection_trust_digest: Digest32,
    pub current_registry_head_digest: Digest32,
    pub current_registry_witness_digest: Digest32,
    pub local_checkpoint_binding_digest: Digest32,
    pub candidate_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl NeuronCandidateModelArtifactV1 {
    #[must_use]
    pub fn computed_digest(&self) -> Digest32 {
        let mut bytes = DOMAIN.to_vec();
        let id = self.artifact_id.as_str().as_bytes();
        bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
        bytes.extend_from_slice(id);
        bytes.extend_from_slice(&self.artifact_generation.get().to_be_bytes());
        for digest in [
            self.descriptor_sha256,
            self.selection_digest,
            self.selection_trust_digest,
            self.current_registry_head_digest,
            self.current_registry_witness_digest,
            self.local_checkpoint_binding_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }

    #[must_use]
    pub fn validate_integrity(&self) -> bool {
        self.authority == AuthorityPosture::DENY_ALL
            && !self.descriptor_sha256.is_zero()
            && !self.selection_digest.is_zero()
            && !self.selection_trust_digest.is_zero()
            && !self.current_registry_head_digest.is_zero()
            && !self.current_registry_witness_digest.is_zero()
            && !self.local_checkpoint_binding_digest.is_zero()
            && !self.candidate_digest.is_zero()
            && self.candidate_digest == self.computed_digest()
    }
}

#[derive(Debug, thiserror::Error)]
pub enum NeuronCandidateModelArtifactErrorV1 {
    #[error("local Neuron checkpoint binding: {0}")]
    Neuron(#[from] codex_hepta_neuron::NeuronRuntimeError),
    #[error("independent Model selection: {0}")]
    Selection(#[from] ArtifactSelectionError),
    #[error("pinned descriptor load/currentness: {0}")]
    Load(#[from] PinnedCandidateLoadError),
    #[error("artifact owner/current observation: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("artifact source withdrawal/manifest admission: {0}")]
    Admission(#[from] ArtifactAdmissionError),
    #[error("invalid selected model descriptor: {0}")]
    Descriptor(&'static str),
}

/// Host-supplied owner, complete manifest, independent selector and live clock.
/// The clock is the embedding host's installed clock; this data structure does
/// not authenticate one. The now field is only this bounded observation's floor.
/// A Model descriptor is not a Parameters artifact and does not use the
/// Parameters-only typed reader. The owner retains all CURRENT/withdrawal and
/// recovery checks. No lock is manufactured across the Neuron and artifact stores.
pub struct NeuronModelArtifactOwnerContextV1<'a> {
    pub owner: &'a LearningArtifactOwnerService,
    pub manifest: &'a LearningArtifactManifestV2,
    pub verifier: &'a ArtifactSelectionVerifierV1,
    pub signed: &'a SignedArtifactSelectionV1,
    pub now: u64,
    pub clock: &'a mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
}

/// The sole production caller supplies a closure over its actual Neuron owner.
/// Read both witnesses around payload I/O, then resample the clock after the
/// final CURRENT read. There is no stale-time fallback and no model callback.
pub(crate) fn read_owner_neuron_model_descriptor_v1(
    mut read_local: impl FnMut() -> Result<
        NeuronLocalCheckpointBindingV1,
        codex_hepta_neuron::NeuronRuntimeError,
    >,
    registry_snapshot: File,
    descriptor_payload: File,
    context: NeuronModelArtifactOwnerContextV1<'_>,
) -> Result<NeuronCandidateModelArtifactV1, NeuronCandidateModelArtifactErrorV1> {
    let local = read_local()?;
    let mut floor = context.now;
    let observed_at = sample_owner_clock(context.clock, &mut floor)?;
    let current = context.owner.current_registry_view(observed_at)?;
    let admitted_at = sample_owner_clock(context.clock, &mut floor)?;
    context
        .owner
        .revalidate_current_registry_view(&current, admitted_at)?;
    check_owner_model_manifest(context.owner, context.manifest, context.signed, admitted_at)?;
    let report = verify_pinned_neuron_model_descriptor_v1(
        &local,
        context.verifier,
        context.signed,
        current,
        registry_snapshot,
        descriptor_payload,
        admitted_at,
    )?;

    // The model tuple and independently witnessed checkpoint must still match
    // after the descriptor files were read. Host serialization remains required.
    if read_local()? != local {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "live Neuron checkpoint or model binding changed during descriptor read",
        ));
    }
    let observed_at = sample_owner_clock(context.clock, &mut floor)?;
    let current = context.owner.current_registry_view(observed_at)?;
    let final_now = sample_owner_clock(context.clock, &mut floor)?;
    check_owner_model_manifest(context.owner, context.manifest, context.signed, final_now)?;
    context
        .owner
        .revalidate_current_registry_view(&current, final_now)?;
    let selected = context
        .verifier
        .verify(context.signed, &current, final_now)?;
    if selected.selection_digest() != report.selection_digest
        || selected.trust_digest() != report.selection_trust_digest
        || current.receipt().head_digest != report.current_registry_head_digest
        || current.witness_digest() != report.current_registry_witness_digest
    {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "artifact owner or independent selection changed during descriptor read",
        ));
    }
    Ok(report)
}

fn sample_owner_clock(
    clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    floor: &mut u64,
) -> Result<u64, NeuronCandidateModelArtifactErrorV1> {
    let now = clock()?;
    if now < *floor {
        return Err(LearningArtifactOwnerServiceError::ClockRegression.into());
    }
    *floor = now;
    Ok(now)
}

fn check_owner_model_manifest(
    owner: &LearningArtifactOwnerService,
    manifest: &LearningArtifactManifestV2,
    signed: &SignedArtifactSelectionV1,
    now: u64,
) -> Result<(), NeuronCandidateModelArtifactErrorV1> {
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest.clone(),
        now,
    )?;
    let full = &admission.validated_manifest.manifest;
    let compact = ArtifactManifest {
        artifact_id: full.artifact_id.clone(),
        kind: full.kind,
        generation: full.generation,
        predecessor_id: if full.predecessor_ids.len() == 1 {
            full.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: full.bytes_digest,
        objective_digest: full.objective_class_digest,
        support_digest: admission.validated_manifest.manifest_digest,
        producer_id: full.producer_id.clone(),
        compatibility_digest: full.compatibility_digest,
        encoded_size_bytes: full.encoded_size_bytes,
    };
    if compact.kind != ArtifactKind::Model
        || compact.artifact_id != signed.artifact_id
        || owner.registry().manifest(&signed.artifact_id) != Some(&compact)
    {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "full Model manifest does not match the current owner registry",
        ));
    }
    Ok(())
}

/// Verify one registered, independently signed Model candidate, read its pinned
/// small descriptor bytes, and compare the exact frozen model tuple with a
/// witnessed live Neuron. Never mint selector keys, update a registry, load
/// weights, invoke inference, select the CNS route, or authorize promotion.
#[allow(clippy::too_many_arguments)]
pub(crate) fn verify_pinned_neuron_model_descriptor_v1(
    local: &NeuronLocalCheckpointBindingV1,
    verifier: &ArtifactSelectionVerifierV1,
    signed: &SignedArtifactSelectionV1,
    current: VerifiedCurrentRegistryViewV1,
    registry_snapshot: File,
    descriptor_payload: File,
    now: u64,
) -> Result<NeuronCandidateModelArtifactV1, NeuronCandidateModelArtifactErrorV1> {
    if !local.validate_integrity() {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "local runtime/checkpoint integrity",
        ));
    }
    // Actual independent signing and current-registry verification happens
    // before any payload is examined. A checksum supplied by the caller alone
    // is not sufficient to enter this code path.
    let selection = verifier.verify(signed, &current, now)?;
    if selection.authority() != AuthorityPosture::DENY_ALL
        || selection.artifact_id() != &signed.artifact_id
        || signed.artifact_kind != ArtifactKind::Model
        || signed.encoded_size_bytes == 0
        || signed.encoded_size_bytes > MAX_DESCRIPTOR_BYTES
        || signed.objective_digest != local.scope.objective_digest
    {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "selection does not bind a bounded Model descriptor for this objective",
        ));
    }
    let trust_digest = selection.trust_digest();
    let selection_digest = selection.selection_digest();
    let registry_head = current.receipt().head_digest;
    let registry_witness = current.witness_digest();

    // This first verifies the exact immutable Artifact bytes against the
    // selected manifest and independently retained registry snapshot. The
    // CURRENT view is checked again through the cached candidate path.
    let mut loaded = load_selected_candidate(registry_snapshot, descriptor_payload, selection)?;
    let descriptor = loaded.with_current(current, |bytes| {
        let descriptor = decode_descriptor(bytes)?;
        if Digest32::of_bytes(bytes) != signed.content_digest {
            return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
                "Model descriptor digest mismatches signed selection",
            ));
        }
        descriptor.matches(local)?;
        Ok(descriptor)
    })??;
    let mut report = NeuronCandidateModelArtifactV1 {
        artifact_id: signed.artifact_id.clone(),
        artifact_generation: signed.artifact_generation,
        descriptor_sha256: signed.content_digest,
        selection_digest,
        selection_trust_digest: trust_digest,
        current_registry_head_digest: registry_head,
        current_registry_witness_digest: registry_witness,
        local_checkpoint_binding_digest: local.binding_digest,
        candidate_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    // The model description is consumed only to validate the actual local
    // model tuple. No textual prompts or classification labels are exported.
    let _ = descriptor;
    report.candidate_digest = report.computed_digest();
    Ok(report)
}

/// An old diagnostic is only usable while a NEW independent CURRENT view,
/// selector signature, pinned immutable descriptor and live witnessed Neuron
/// all produce the identical candidate. No stale/self-rehashed receipt can
/// mint fresh authority. The host supplies owner-authenticated inputs again.
#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(crate) fn revalidate_pinned_neuron_model_descriptor_v1(
    previous: &NeuronCandidateModelArtifactV1,
    local: &NeuronLocalCheckpointBindingV1,
    verifier: &ArtifactSelectionVerifierV1,
    signed: &SignedArtifactSelectionV1,
    current: VerifiedCurrentRegistryViewV1,
    registry_snapshot: File,
    descriptor_payload: File,
    now: u64,
) -> Result<(), NeuronCandidateModelArtifactErrorV1> {
    if !previous.validate_integrity() {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "previous candidate diagnostic integrity",
        ));
    }
    let fresh = verify_pinned_neuron_model_descriptor_v1(
        local,
        verifier,
        signed,
        current,
        registry_snapshot,
        descriptor_payload,
        now,
    )?;
    if &fresh != previous {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "candidate model or current artifact frontier changed",
        ));
    }
    Ok(())
}

fn decode_descriptor(
    bytes: &[u8],
) -> Result<NeuronSelectedModelDescriptorV1, NeuronCandidateModelArtifactErrorV1> {
    if bytes.is_empty() || bytes.len() > MAX_DESCRIPTOR_BYTES as usize {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "Model descriptor size",
        ));
    }
    let descriptor: NeuronSelectedModelDescriptorV1 =
        serde_json::from_slice(bytes).map_err(|_| {
            NeuronCandidateModelArtifactErrorV1::Descriptor("non-JSON/unknown descriptor fields")
        })?;
    let expected = serde_json::to_vec(&descriptor).map_err(|_| {
        NeuronCandidateModelArtifactErrorV1::Descriptor("Model descriptor serialization")
    })?;
    if expected != bytes {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "noncanonical/duplicate Model descriptor",
        ));
    }
    if descriptor.schema != SCHEMA {
        return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
            "wrong model descriptor schema",
        ));
    }
    Ok(descriptor)
}

impl NeuronSelectedModelDescriptorV1 {
    fn matches(
        &self,
        local: &NeuronLocalCheckpointBindingV1,
    ) -> Result<(), NeuronCandidateModelArtifactErrorV1> {
        let config = &local.config;
        if self.schema != SCHEMA
            || self.model_id != config.model_id.as_str()
            || self.generation != config.generation.get()
            || self.scope_digest != local.scope.scope_digest.to_string()
            || self.objective_digest != local.scope.objective_digest.to_string()
            || self.model_manifest_digest != config.model_manifest_digest.to_string()
            || self.encoder_digest != config.encoder_digest.to_string()
            || self.head_digest != config.head_digest.to_string()
            || self.weights_digest != config.weights_digest.to_string()
            || self.tokenizer_digest != config.tokenizer_digest.to_string()
            || self.preprocessor_digest != config.preprocessor_digest.to_string()
            || self.quantization_digest != config.quantization_digest.to_string()
            || self.runtime_digest != config.runtime_digest.to_string()
            || self.device_digest != config.device_digest.to_string()
            || self.normalization_digest != config.normalization_digest.to_string()
            || self.native_config_digest != config.native_config_digest.to_string()
        {
            return Err(NeuronCandidateModelArtifactErrorV1::Descriptor(
                "descriptor is not the actual local Neuron model configuration",
            ));
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "neuron_selected_artifact_tests.rs"]
mod tests;
