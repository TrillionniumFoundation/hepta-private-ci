//! Exact current bundle/head/component relation for the loaded numerical pair.
use codex_hepta_learning_artifacts::{CasArtifactRefV1, CellParameterBundleOwnerV1, LearningArtifactOwnerService, ValidatedArtifactManifestV2, VerifiedCurrentArtifactViewV2};
use codex_hepta_types::{Digest32, Generation, StableId};
use crate::LoadedPublishedCellHeadV1;
use super::{NativeQ24AffineV1, NativeQ24EncoderArtifactErrorV1 as E, native_q24_encoder_digest_v1};

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeQ24EncoderBindingV1 {
    cell_id: StableId,
    generation: Generation,
    current_head_digest: Digest32,
    bundle_digest: Digest32,
    bundle_owner_head_digest: Digest32,
    encoder_digest: Digest32,
    input_capacity: usize,
    feature_width: usize,
    base_payload_digest: Digest32,
    adapter_payload_digest: Digest32,
    base_manifest_digest: Digest32,
    adapter_manifest_digest: Digest32,
    head_manifest_digest: Digest32,
    selection_digests: [Digest32; 2],
    digest: Digest32,
}

impl NativeQ24EncoderBindingV1 {
    pub fn cell_id(&self) -> &StableId { &self.cell_id }
    pub fn generation(&self) -> Generation { self.generation }
    pub fn encoder_digest(&self) -> Digest32 { self.encoder_digest }
    pub fn input_capacity(&self) -> usize { self.input_capacity }
    pub fn feature_width(&self) -> usize { self.feature_width }
    pub fn current_head_digest(&self) -> Digest32 { self.current_head_digest }
    pub fn bundle_digest(&self) -> Digest32 { self.bundle_digest }
    pub fn base_payload_digest(&self) -> Digest32 { self.base_payload_digest }
    pub fn adapter_payload_digest(&self) -> Digest32 { self.adapter_payload_digest }
    pub fn digest(&self) -> Digest32 { self.digest }

    pub(super) fn capture(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        published_head: &mut LoadedPublishedCellHeadV1,
        parameters: (&NativeQ24AffineV1, &NativeQ24AffineV1),
        manifests: &[ValidatedArtifactManifestV2; 2],
        selection_digests: [Digest32; 2],
        now: u64,
    ) -> Result<(Self, Vec<VerifiedCurrentArtifactViewV2>), E> {
        let (head, head_manifest) = published_head.with_current_head(artifacts, now,
            |head, _, manifest| (head.clone(), manifest.clone()))?;
        let bundle = bundles.current().ok_or(E::Binding("empty current bundle"))?;
        bundle.validate()?;
        let encoder_digest = native_q24_encoder_digest_v1(parameters.0, parameters.1)?;
        if bundle.identity.scope_digest != bundles.scope_digest()
            || bundle.identity.cell_id != *head.cell_id()
            || !matches_reference(&bundle.shared_base, &manifests[0])
            || !matches_reference(&bundle.adapter.artifact, &manifests[1])
            || !matches_reference(&bundle.head.artifact, &head_manifest)
            || head.encoder_digest() != encoder_digest
            || head.input_width() != parameters.1.output_width()
        { return Err(E::Binding("actual base/adapter/bundle/current head")); }
        let mut component_readback = Vec::with_capacity(bundle.artifact_manifest.entries.len());
        for component in &bundle.artifact_manifest.entries {
            let current = artifacts.current_artifact_view_v2(&component.artifact_id, now)?;
            if !matches_reference(component, current.manifest()) {
                return Err(E::Binding("complete current component readback"));
            }
            artifacts.revalidate_current_artifact_view_v2(&current, now)?;
            component_readback.push(current);
        }
        let mut result = Self {
            cell_id: head.cell_id().clone(), generation: head.generation(),
            current_head_digest: head.head_digest(), bundle_digest: bundle.bundle_digest,
            bundle_owner_head_digest: bundles.head_digest(), encoder_digest,
            input_capacity: parameters.0.input_width(), feature_width: parameters.1.output_width(),
            base_payload_digest: parameters.0.payload_digest(), adapter_payload_digest: parameters.1.payload_digest(),
            base_manifest_digest: manifests[0].manifest_digest,
            adapter_manifest_digest: manifests[1].manifest_digest,
            head_manifest_digest: head_manifest.manifest_digest,
            selection_digests, digest: Digest32::ZERO,
        };
        let mut bytes = b"hepta.native-q24.current-weight-owner-binding.v1\0".to_vec();
        bytes.extend_from_slice(&(result.cell_id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(result.cell_id.as_str().as_bytes());
        for value in [result.generation.get(), result.input_capacity as u64, result.feature_width as u64] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in [result.current_head_digest, result.bundle_digest, result.bundle_owner_head_digest,
            result.encoder_digest, result.base_payload_digest, result.adapter_payload_digest,
            result.base_manifest_digest, result.adapter_manifest_digest, result.head_manifest_digest,
            selection_digests[0], selection_digests[1]]
        { bytes.extend_from_slice(value.as_array()); }
        result.digest = Digest32::of_bytes(&bytes);
        Ok((result, component_readback))
    }
}

fn matches_reference(reference: &CasArtifactRefV1, actual: &ValidatedArtifactManifestV2) -> bool {
    reference.artifact_id == actual.manifest.artifact_id
        && reference.content_digest == actual.manifest.bytes_digest
        && reference.manifest_digest == actual.manifest_digest
        && reference.compatibility_digest == actual.manifest.compatibility_digest
        && reference.encoded_size_bytes == actual.manifest.encoded_size_bytes
}
