//! Actual bounded consumption of the versioned parameter families.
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
use crate::HcsnCandidateErrorV2;
use crate::HcsnLearningBindingV2;
use crate::HcsnParameterErrorV2;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::PinnedCandidateLoadError;
use crate::PinnedCandidateSpec;
use crate::RevalidatingCandidate;
use crate::ValidatedArtifactManifestV2;
use crate::VerifiedCurrentRegistryViewV1;
use crate::hcsn_learning_v2::validate_hcsn_parameter_manifest_v2;
use crate::hcsn_parameters_v2::HcsnParameterBlockV2;
use crate::load_pinned_candidate;

#[derive(Debug)]
pub enum HcsnParameterConsumerErrorV2 {
    Binding(HcsnCandidateErrorV2),
    Numeric(HcsnParameterErrorV2),
    Manifest(ArtifactClosureError),
    Owner(LearningArtifactOwnerServiceError),
    Pin(PinnedCandidateLoadError),
    OwnerUnavailable,
    OwnerMismatch,
    InputContractMismatch,
    Unavailable,
}

impl std::fmt::Display for HcsnParameterConsumerErrorV2 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HcsnParameterConsumerErrorV2 {}

/// Drift or readout coordinates; readout values are not globally probabilities.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnParameterOutputV2 {
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub input_digest: Digest32,
    pub values: Vec<f64>,
    pub authority: AuthorityPosture,
}

/// Any failed use discards the cache. An old owner cannot revive this consumer.
pub struct PublishedHcsnParametersV2 {
    state: Option<ParameterStateV2>,
}

struct ParameterStateV2 {
    binding: HcsnLearningBindingV2,
    manifest: ValidatedArtifactManifestV2,
    block: HcsnParameterBlockV2,
    cache: RevalidatingCandidate,
    trust_digest: Digest32,
    last_now: u64,
}

fn current_manifest(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    now: u64,
) -> Result<
    (ValidatedArtifactManifestV2, VerifiedCurrentRegistryViewV1),
    HcsnParameterConsumerErrorV2,
> {
    if !owner.status(now).ready {
        return Err(HcsnParameterConsumerErrorV2::OwnerUnavailable);
    }
    let validated = owner
        .withdrawal_registry()
        .admit_manifest(manifest, now)
        .map_err(HcsnParameterConsumerErrorV2::Manifest)?;
    let current = owner
        .current_registry_view(now)
        .map_err(HcsnParameterConsumerErrorV2::Owner)?;
    owner
        .revalidate_current_registry_view(&current, now)
        .map_err(HcsnParameterConsumerErrorV2::Owner)?;
    Ok((validated, current))
}

/// Cold-load files pinned by the owner's signed CURRENT and the host's admitted
/// training request. Loading supplies no activation or Replay authority.
pub fn load_hcsn_parameters_v2(
    owner: &LearningArtifactOwnerService,
    expected: HcsnLearningBindingV2,
    manifest: LearningArtifactManifestV2,
    snapshot_file: File,
    payload_file: File,
    now: u64,
) -> Result<PublishedHcsnParametersV2, HcsnParameterConsumerErrorV2> {
    validate_hcsn_parameter_manifest_v2(&expected, &manifest)
        .map_err(HcsnParameterConsumerErrorV2::Binding)?;
    let (validated, current) = current_manifest(owner, manifest, now)?;
    let value = &validated.manifest;
    if value.encoded_size_bytes
        != expected
            .parameter_contract
            .encoded_size()
            .map_err(HcsnParameterConsumerErrorV2::Numeric)? as u64
    {
        return Err(HcsnParameterConsumerErrorV2::Numeric(
            HcsnParameterErrorV2::PayloadMismatch,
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
        return Err(HcsnParameterConsumerErrorV2::Pin(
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
    .map_err(HcsnParameterConsumerErrorV2::Pin)?;
    let block = HcsnParameterBlockV2::decode(loaded.bytes(), expected.parameter_contract)
        .map_err(HcsnParameterConsumerErrorV2::Numeric)?;
    let trust_digest = current.trust_digest();
    let mut cache = RevalidatingCandidate::new(loaded);
    owner
        .revalidate_current_registry_view(&current, now)
        .map_err(HcsnParameterConsumerErrorV2::Owner)?;
    cache
        .with_current(current, |_| ())
        .map_err(HcsnParameterConsumerErrorV2::Pin)?;
    Ok(PublishedHcsnParametersV2 {
        state: Some(ParameterStateV2 {
            binding: expected,
            manifest: validated,
            block,
            cache,
            trust_digest,
            last_now: now,
        }),
    })
}

impl PublishedHcsnParametersV2 {
    /// The host supplies its actual clock after waits and serializes source and
    /// artifact refresh with this read-only call. Feature identity is pinned by
    /// the consuming model; numeric values alone cannot prove feature origin.
    pub fn evaluate(
        &mut self,
        owner: &LearningArtifactOwnerService,
        input_contract: Digest32,
        features: &[f64],
        now: u64,
    ) -> Result<HcsnParameterOutputV2, HcsnParameterConsumerErrorV2> {
        let mut state = self
            .state
            .take()
            .ok_or(HcsnParameterConsumerErrorV2::Unavailable)?;
        if input_contract != state.binding.parameter_contract.digest() {
            return Err(HcsnParameterConsumerErrorV2::InputContractMismatch);
        }
        if now < state.last_now {
            return Err(HcsnParameterConsumerErrorV2::OwnerUnavailable);
        }
        let (manifest, current) = current_manifest(owner, state.manifest.manifest.clone(), now)?;
        if manifest != state.manifest || current.trust_digest() != state.trust_digest {
            return Err(HcsnParameterConsumerErrorV2::OwnerMismatch);
        }
        let values = state
            .cache
            .with_current(current, |_| state.block.evaluate(features))
            .map_err(HcsnParameterConsumerErrorV2::Pin)?
            .map_err(HcsnParameterConsumerErrorV2::Numeric)?;
        let mut input = input_contract.as_array().to_vec();
        for value in features {
            input.extend_from_slice(&value.to_be_bytes());
        }
        let output = HcsnParameterOutputV2 {
            artifact_id: state.manifest.manifest.artifact_id.clone(),
            manifest_digest: state.manifest.manifest_digest,
            input_digest: Digest32::of_bytes(&input),
            values,
            authority: AuthorityPosture::DENY_ALL,
        };
        state.last_now = now;
        self.state = Some(state);
        Ok(output)
    }
}
