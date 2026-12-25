//! Complete original-owner parameter bytes under one CURRENT frontier.
//! This profile grants no model execution, selection, install or effect authority.

use std::fs::File;

use codex_hepta_types::AuthorityPosture;

use crate::ArtifactClosureError;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactStorageError;
use crate::CellParameterBundleErrorV1;
use crate::CellParameterBundleOwnerV1;
use crate::CellParameterBundleReceiptV1;
use crate::CellParameterBundleV1;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::VerifiedCurrentRegistryViewV1;
use crate::read_candidate_payload;
use crate::validate_artifact_manifest_v2;

/// One independently opened original CAS object and its complete V2 manifest.
pub struct CellParameterPayloadV1 {
    pub file: File,
    pub manifest: LearningArtifactManifestV2,
}

/// Fixed roles, never a best-effort search through an incomplete candidate list.
pub struct CellParameterClosureInputsV1 {
    pub shared_base: CellParameterPayloadV1,
    pub adapter: CellParameterPayloadV1,
    pub head: CellParameterPayloadV1,
    pub maximum_payload_bytes: u64,
}

#[derive(Debug)]
pub enum CellParameterClosureErrorV1 {
    Bundle(CellParameterBundleErrorV1),
    Manifest(ArtifactClosureError),
    Owner(LearningArtifactOwnerServiceError),
    Storage(ArtifactStorageError),
    RecordNotCurrent,
    ManifestProfile,
    ReferenceMismatch,
    Budget,
    Clock,
    Invalidated,
}

impl std::fmt::Display for CellParameterClosureErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "cell parameter closure rejected: {self:?}")
    }
}
impl std::error::Error for CellParameterClosureErrorV1 {}

/// Owned bytes and provenance, not a reusable permission. A failed refresh is
/// terminal for this material; historical Cell readback uses the original owner.
pub struct LoadedCellParameterClosureV1 {
    bundle: CellParameterBundleV1,
    receipt: CellParameterBundleReceiptV1,
    manifests: [LearningArtifactManifestV2; 3],
    payloads: [Vec<u8>; 3],
    current: VerifiedCurrentRegistryViewV1,
    checked_at: u64,
    invalidated: bool,
}

impl LoadedCellParameterClosureV1 {
    pub fn bundle(&self) -> &CellParameterBundleV1 {
        &self.bundle
    }
    pub fn payloads(&self) -> [&[u8]; 3] {
        self.payloads.each_ref().map(Vec::as_slice)
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// The host samples its actual owner clock after I/O/waits. No new CURRENT,
    /// replacement record or fallback payload is selected on a failed refresh.
    pub fn revalidate(
        &mut self,
        parameters: &CellParameterBundleOwnerV1,
        artifacts: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), CellParameterClosureErrorV1> {
        if self.invalidated {
            return Err(CellParameterClosureErrorV1::Invalidated);
        }
        self.invalidated = true;
        if now < self.checked_at {
            return Err(CellParameterClosureErrorV1::Clock);
        }
        if current_bundle(parameters, &self.receipt)? != &self.bundle {
            return Err(CellParameterClosureErrorV1::RecordNotCurrent);
        }
        artifacts
            .revalidate_current_registry_view(&self.current, now)
            .map_err(CellParameterClosureErrorV1::Owner)?;
        validate_manifests(&self.bundle, &self.manifests, &self.current, now)?;
        self.checked_at = now;
        self.invalidated = false;
        Ok(())
    }
}

/// Read actual files only after all role, reference and byte-budget checks.
/// Both owners are the original host-held instances; this does not authenticate
/// an arbitrary caller-created parameter owner or create a branch publication.
pub fn load_owned_cell_parameter_closure_v1(
    parameters: &CellParameterBundleOwnerV1,
    artifacts: &LearningArtifactOwnerService,
    receipt: &CellParameterBundleReceiptV1,
    input: CellParameterClosureInputsV1,
    mut clock: impl FnMut() -> u64,
) -> Result<LoadedCellParameterClosureV1, CellParameterClosureErrorV1> {
    let bundle = current_bundle(parameters, receipt)?.clone();
    let refs = [
        &bundle.shared_base,
        &bundle.adapter.artifact,
        &bundle.head.artifact,
    ];
    let total = refs.iter().try_fold(0_u64, |sum, item| {
        sum.checked_add(item.encoded_size_bytes)
            .ok_or(CellParameterClosureErrorV1::Budget)
    })?;
    if input.maximum_payload_bytes == 0
        || total > input.maximum_payload_bytes
        || refs
            .iter()
            .any(|item| item.encoded_size_bytes > 64 * 1024 * 1024)
        || bundle.head.artifact.encoded_size_bytes > 64 * 1024
    {
        return Err(CellParameterClosureErrorV1::Budget);
    }
    let manifests = [
        input.shared_base.manifest,
        input.adapter.manifest,
        input.head.manifest,
    ];
    let now = clock();
    let current = artifacts
        .current_registry_view(now)
        .map_err(CellParameterClosureErrorV1::Owner)?;
    artifacts
        .revalidate_current_registry_view(&current, now)
        .map_err(CellParameterClosureErrorV1::Owner)?;
    validate_manifests(&bundle, &manifests, &current, now)?;
    let files = [input.shared_base.file, input.adapter.file, input.head.file];
    let mut payloads = [Vec::new(), Vec::new(), Vec::new()];
    for (index, file) in files.into_iter().enumerate() {
        payloads[index] =
            read_candidate_payload(file, current.registry(), &refs[index].artifact_id)
                .map_err(CellParameterClosureErrorV1::Storage)?;
    }
    let mut loaded = LoadedCellParameterClosureV1 {
        bundle,
        receipt: receipt.clone(),
        manifests,
        payloads,
        current,
        checked_at: now,
        invalidated: false,
    };
    loaded.revalidate(parameters, artifacts, clock())?;
    Ok(loaded)
}

fn current_bundle<'a>(
    owner: &'a CellParameterBundleOwnerV1,
    receipt: &CellParameterBundleReceiptV1,
) -> Result<&'a CellParameterBundleV1, CellParameterClosureErrorV1> {
    let replay = owner
        .replay_receipt(receipt)
        .map_err(CellParameterClosureErrorV1::Bundle)?;
    let bundle = owner
        .current()
        .ok_or(CellParameterClosureErrorV1::RecordNotCurrent)?;
    bundle
        .validate()
        .map_err(CellParameterClosureErrorV1::Bundle)?;
    if replay.head_digest != owner.head_digest()
        || replay.bundle_id != bundle.bundle_id
        || replay.bundle_digest != bundle.bundle_digest
        || owner.scope_digest() != bundle.identity.scope_digest
        || replay.authority != AuthorityPosture::DENY_ALL
    {
        return Err(CellParameterClosureErrorV1::RecordNotCurrent);
    }
    Ok(bundle)
}

fn validate_manifests(
    bundle: &CellParameterBundleV1,
    manifests: &[LearningArtifactManifestV2; 3],
    current: &VerifiedCurrentRegistryViewV1,
    now: u64,
) -> Result<(), CellParameterClosureErrorV1> {
    if bundle.adapter.compatibility_digest != bundle.adapter.artifact.compatibility_digest
        || bundle.head.compatibility_digest != bundle.head.artifact.compatibility_digest
    {
        return Err(CellParameterClosureErrorV1::ReferenceMismatch);
    }
    let refs = [
        &bundle.shared_base,
        &bundle.adapter.artifact,
        &bundle.head.artifact,
    ];
    for (reference, manifest) in refs.into_iter().zip(manifests) {
        let validated = validate_artifact_manifest_v2(manifest.clone(), now)
            .map_err(CellParameterClosureErrorV1::Manifest)?;
        let m = validated.manifest;
        if m.kind != ArtifactKind::Parameters || m.predecessor_ids.len() > 1 {
            return Err(CellParameterClosureErrorV1::ManifestProfile);
        }
        let projection = ArtifactManifest {
            artifact_id: m.artifact_id,
            kind: m.kind,
            generation: m.generation,
            predecessor_id: m.predecessor_ids.first().cloned(),
            content_digest: m.bytes_digest,
            objective_digest: m.objective_class_digest,
            support_digest: validated.manifest_digest,
            producer_id: m.producer_id,
            compatibility_digest: m.compatibility_digest,
            encoded_size_bytes: m.encoded_size_bytes,
        };
        if projection.artifact_id != reference.artifact_id
            || projection.content_digest != reference.content_digest
            || projection.support_digest != reference.manifest_digest
            || projection.compatibility_digest != reference.compatibility_digest
            || projection.encoded_size_bytes != reference.encoded_size_bytes
            || !current.registry().is_eligible(&reference.artifact_id)
            || current.registry().manifest(&reference.artifact_id) != Some(&projection)
        {
            return Err(CellParameterClosureErrorV1::ReferenceMismatch);
        }
    }
    Ok(())
}
