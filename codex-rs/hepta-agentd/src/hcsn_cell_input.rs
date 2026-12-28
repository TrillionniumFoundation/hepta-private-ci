//! Explicit data binding for an HCSN payload restored by an external Cell owner.
//!
//! A matching readback is not a storage proof, CURRENT, Replay grant or adoption
//! token. The caller retains the expected pins independently of the restored
//! catalog. The existing actor still authenticates CURRENT, the exact manifest,
//! live Replay use and the actual payload at load and at every prediction.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::HcsnPenModelErrorV1;
use crate::HcsnPenPhaseProfileV1;
use crate::SharedTerminalRuntimeRequestV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Exact caller-selected material and original Cell duty. All fields are data;
/// creating this struct cannot issue authority. In particular, `version` is the
/// existing 64-byte TCV1 commitment, not a 32-byte payload or manifest digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnCellMaterialBindingV1 {
    pub version: [u8; 64],
    pub store_id: Digest32,
    pub operation: Digest32,
    pub contract: Digest32,
    pub catalog_generation: u64,
    pub catalog_commitment: Digest32,
    pub artifact_id: StableId,
    pub generation: Generation,
    pub manifest_digest: Digest32,
    pub payload_digest: Digest32,
    pub normalization_digest: Digest32,
    pub profile: HcsnPenPhaseProfileV1,
}

/// Independently opened files and the external owner's observed data binding.
/// The snapshot comes from the existing artifact owner, never a Cell fallback.
pub struct RestoredHcsnPenInputV1 {
    pub observed: HcsnCellMaterialBindingV1,
    pub manifest: LearningArtifactManifestV2,
    pub policy_id: Sha256Digest,
    pub snapshot: File,
    pub payload: File,
}

#[derive(Debug, thiserror::Error)]
pub enum HcsnCellInputErrorV1 {
    #[error("restored HCSN input binding: {0}")]
    Binding(&'static str),
    #[error("restored HCSN manifest: {0}")]
    Model(#[from] HcsnPenModelErrorV1),
    #[error("restored HCSN file: {0}")]
    Io(#[from] std::io::Error),
}

impl HcsnCellMaterialBindingV1 {
    pub(crate) fn validate_independent_pins(&self) -> Result<(), HcsnCellInputErrorV1> {
        if self.version == [0; 64]
            || self.catalog_generation == 0
            || [
                self.store_id,
                self.operation,
                self.contract,
                self.catalog_commitment,
                self.manifest_digest,
                self.payload_digest,
                self.normalization_digest,
            ]
            .iter()
            .copied()
            .any(Digest32::is_zero)
            || self.profile != HcsnPenPhaseProfileV1::native_scalar()
        {
            return Err(HcsnCellInputErrorV1::Binding("independent pins or ABI"));
        }
        Ok(())
    }
}

/// Prepare the existing actor request without opening an owner, renewing a
/// lease, publishing a manifest or granting a source policy. Downloading and
/// restoring bytes happens before this call; the actor samples its native clock
/// again after queueing and Memory I/O. If CURRENT advanced after the caller
/// opened `snapshot`, its original exact-snapshot check may refuse the request.
pub fn restored_hcsn_pen_request_v1(
    expected: &HcsnCellMaterialBindingV1,
    input: RestoredHcsnPenInputV1,
) -> Result<SharedTerminalRuntimeRequestV1, HcsnCellInputErrorV1> {
    expected.validate_independent_pins()?;
    if input.observed != *expected {
        return Err(HcsnCellInputErrorV1::Binding("original Cell material"));
    }
    let now = SharedTerminalClockV1::NativeMilliseconds
        .now()
        .map_err(HcsnPenModelErrorV1::from)?;
    let validated =
        validate_artifact_manifest_v2(input.manifest, now).map_err(HcsnPenModelErrorV1::from)?;
    let manifest = validated.manifest;
    let profile = expected.profile;
    if manifest.artifact_id != expected.artifact_id
        || manifest.generation != expected.generation
        || validated.manifest_digest != expected.manifest_digest
        || manifest.bytes_digest != expected.payload_digest
        || manifest.encoded_size_bytes != 10_664
        || manifest.normalization_digest != expected.normalization_digest
        || manifest.schema_profile_digest != profile.schema
        || manifest.runtime_tuple_digest != profile.runtime
        || manifest.device_profile_digest != profile.device
        || manifest.objective_class_digest != profile.objective
        || manifest.compatibility_digest != profile.compatibility
    {
        return Err(HcsnCellInputErrorV1::Binding("original manifest or ABI"));
    }
    let metadata = input.payload.metadata()?;
    if !metadata.is_file() || metadata.len() != manifest.encoded_size_bytes {
        return Err(HcsnCellInputErrorV1::Binding("payload file size"));
    }
    // The ordinary loader reads and hashes this exact File. No cached bytes,
    // path reopen, alternate model or trust/authority supplied by Cell is used.
    Ok(SharedTerminalRuntimeRequestV1::LoadPenPhase {
        manifest: Box::new(manifest),
        policy_id: input.policy_id,
        snapshot: input.snapshot,
        payload: input.payload,
    })
}
