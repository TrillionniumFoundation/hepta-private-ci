//! Actual candidate consumption of persistent Call/Put drift with integer RN64.
//!
//! Each call rechecks the signed artifact frontier, withdrawal, expiry, exact
//! training binding and pinned payload. This read-only numeric layer does not
//! acquire Memory Replay grants or authorize effects; the embedding host must
//! still obtain any required live source-use grant at its own use boundary.

use std::fs::File;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ArtifactClosureError;
use crate::ArtifactManifest;
use crate::HcsnCoupledParameterErrorV3;
use crate::HcsnFisherBindingV3;
use crate::HcsnFisherCandidateErrorV3;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::PinnedCandidateLoadError;
use crate::PinnedCandidateSpec;
use crate::RevalidatingCandidate;
use crate::ValidatedArtifactManifestV2;
use crate::VerifiedCurrentRegistryViewV1;
use crate::hcsn_coupled_parameters_v3::HcsnCoupledBlockV3;
use crate::hcsn_coupled_parameters_v3::PAYLOAD_BYTES;
use crate::hcsn_fisher_learning_v3::validate_hcsn_fisher_manifest_v3;
use crate::load_pinned_candidate;

#[derive(Debug)]
pub enum HcsnCoupledConsumerErrorV3 {
    Binding(HcsnFisherCandidateErrorV3),
    Numeric(HcsnCoupledParameterErrorV3),
    Manifest(ArtifactClosureError),
    Owner(LearningArtifactOwnerServiceError),
    Pin(PinnedCandidateLoadError),
    OwnerUnavailable,
    OwnerMismatch,
    InputContractMismatch,
    Unavailable,
}

impl std::fmt::Display for HcsnCoupledConsumerErrorV3 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HcsnCoupledConsumerErrorV3 {}

/// One bounded persistent Call/Put drift, not a complete neuron/filter output.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnCoupledOutputV3 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub input_digest: Digest32,
    pub drift: f64,
    pub authority: AuthorityPosture,
}

/// Any failed use discards the cache. An old owner cannot revive this consumer.
pub struct PublishedHcsnCoupledParametersV3 {
    state: Option<CoupledStateV3>,
}

struct CoupledStateV3 {
    binding: HcsnFisherBindingV3,
    manifest: ValidatedArtifactManifestV2,
    block: HcsnCoupledBlockV3,
    cache: RevalidatingCandidate,
    trust_digest: Digest32,
    last_now: u64,
}

fn current_manifest(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    now: u64,
) -> Result<(ValidatedArtifactManifestV2, VerifiedCurrentRegistryViewV1), HcsnCoupledConsumerErrorV3>
{
    if !owner.status(now).ready {
        return Err(HcsnCoupledConsumerErrorV3::OwnerUnavailable);
    }
    let validated = owner
        .withdrawal_registry()
        .admit_manifest(manifest, now)
        .map_err(HcsnCoupledConsumerErrorV3::Manifest)?;
    let current = owner
        .current_registry_view(now)
        .map_err(HcsnCoupledConsumerErrorV3::Owner)?;
    owner
        .revalidate_current_registry_view(&current, now)
        .map_err(HcsnCoupledConsumerErrorV3::Owner)?;
    Ok((validated, current))
}

/// Cold-load files pinned by the owner's signed CURRENT and the host's admitted
/// training request. Loading supplies no activation or Replay authority.
pub fn load_hcsn_coupled_parameters_v3(
    owner: &LearningArtifactOwnerService,
    expected: HcsnFisherBindingV3,
    manifest: LearningArtifactManifestV2,
    snapshot_file: File,
    payload_file: File,
    now: u64,
) -> Result<PublishedHcsnCoupledParametersV3, HcsnCoupledConsumerErrorV3> {
    validate_hcsn_fisher_manifest_v3(&expected, &manifest)
        .map_err(HcsnCoupledConsumerErrorV3::Binding)?;
    let (validated, current) = current_manifest(owner, manifest, now)?;
    let value = &validated.manifest;
    if value.encoded_size_bytes != PAYLOAD_BYTES as u64 {
        return Err(HcsnCoupledConsumerErrorV3::Numeric(
            HcsnCoupledParameterErrorV3::PayloadMismatch,
        ));
    }
    let pin = ArtifactManifest {
        artifact_id: value.artifact_id.clone(),
        kind: value.kind,
        generation: value.generation,
        predecessor_id: value.predecessor_ids.first().cloned(),
        content_digest: value.bytes_digest,
        objective_digest: value.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: value.producer_id.clone(),
        compatibility_digest: value.compatibility_digest,
        encoded_size_bytes: value.encoded_size_bytes,
    };
    if current.registry().manifest(&pin.artifact_id) != Some(&pin) {
        return Err(HcsnCoupledConsumerErrorV3::Pin(
            PinnedCandidateLoadError::PinMismatch,
        ));
    }
    let loaded = load_pinned_candidate(
        snapshot_file,
        payload_file,
        PinnedCandidateSpec {
            registry_receipt: current.receipt(),
            manifest: pin,
        },
    )
    .map_err(HcsnCoupledConsumerErrorV3::Pin)?;
    let block = HcsnCoupledBlockV3::decode(loaded.bytes(), expected.parameter_contract)
        .map_err(HcsnCoupledConsumerErrorV3::Numeric)?;
    let trust_digest = current.trust_digest();
    let mut cache = RevalidatingCandidate::new(loaded);
    owner
        .revalidate_current_registry_view(&current, now)
        .map_err(HcsnCoupledConsumerErrorV3::Owner)?;
    cache
        .with_current(current, |_| ())
        .map_err(HcsnCoupledConsumerErrorV3::Pin)?;
    Ok(PublishedHcsnCoupledParametersV3 {
        state: Some(CoupledStateV3 {
            binding: expected,
            manifest: validated,
            block,
            cache,
            trust_digest,
            last_now: now,
        }),
    })
}

impl PublishedHcsnCoupledParametersV3 {
    /// The host supplies its actual clock after waits and serializes source and
    /// artifact refresh with this read-only call. Feature identity is pinned by
    /// the consuming model; numeric values alone cannot prove feature origin.
    pub fn evaluate(
        &mut self,
        owner: &LearningArtifactOwnerService,
        input_contract: Digest32,
        features: &[f64],
        now: u64,
    ) -> Result<HcsnCoupledOutputV3, HcsnCoupledConsumerErrorV3> {
        let mut state = self
            .state
            .take()
            .ok_or(HcsnCoupledConsumerErrorV3::Unavailable)?;
        if input_contract != state.binding.parameter_contract.digest() {
            return Err(HcsnCoupledConsumerErrorV3::InputContractMismatch);
        }
        if now < state.last_now {
            return Err(HcsnCoupledConsumerErrorV3::OwnerUnavailable);
        }
        let (manifest, current) = current_manifest(owner, state.manifest.manifest.clone(), now)?;
        if manifest != state.manifest || current.trust_digest() != state.trust_digest {
            return Err(HcsnCoupledConsumerErrorV3::OwnerMismatch);
        }
        let drift = state
            .cache
            .with_current(current, |_| state.block.evaluate(features))
            .map_err(HcsnCoupledConsumerErrorV3::Pin)?
            .map_err(HcsnCoupledConsumerErrorV3::Numeric)?;
        let mut input = input_contract.as_array().to_vec();
        for value in features {
            input.extend_from_slice(&value.to_be_bytes());
        }
        let output = HcsnCoupledOutputV3 {
            artifact_id: state.manifest.manifest.artifact_id.clone(),
            manifest_digest: state.manifest.manifest_digest,
            input_digest: Digest32::of_bytes(&input),
            drift,
            authority: AuthorityPosture::DENY_ALL,
        };
        state.last_now = now;
        self.state = Some(state);
        Ok(output)
    }
}
