//! Retain the exact V2 commitment preimage used by ordinary publication.
//! The new storage namespace does not alter that commitment or its V1 projection.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactOwnerHostError;
use crate::LearningArtifactManifestV2;
use crate::ProvenanceModeV1;
use crate::ValidatedArtifactManifestV2;
use crate::closure_v2::MAX_DATASET_INPUTS;
use crate::closure_v2::MAX_LINEAGE_DIGESTS;
use crate::closure_v2::MAX_PREDECESSORS;
use crate::closure_v2::canonical_manifest_bytes;
use crate::validate_artifact_manifest_v2;

pub(crate) const MAX_PROVENANCE_BYTES: usize = 64 * 1024;
const MAGIC: &[u8] = b"HEPTA-ARTIFACT-MANIFEST-PROVENANCE-V1\n";
const COMMITMENT_DOMAIN: &[u8] = b"hepta.learning-artifacts.manifest.v2";

pub(crate) fn envelope_from_canonical_preimage(
    original: &[u8],
    expected: &ArtifactManifest,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    if original.len() > MAX_PROVENANCE_BYTES - MAGIC.len() {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut bytes = MAGIC.to_vec();
    bytes.extend_from_slice(original);
    // Decode checks the commitment, the full V1 projection and canonical bytes.
    // Neither a digest nor a caller-supplied dataset relation can replace these bytes.
    decode(&bytes, expected)?;
    Ok(bytes)
}

impl ValidatedArtifactManifestV2 {
    /// Preserve every parent when crossing the single-parent V1 registry boundary.
    /// Rich V2 manifests may retain multiple parents, but V1 cannot represent them.
    pub(crate) fn compatibility_manifest(
        &self,
    ) -> Result<ArtifactManifest, ArtifactOwnerHostError> {
        let value = &self.manifest;
        let predecessor_id = match value.predecessor_ids.as_slice() {
            [] => None,
            [parent] => Some(parent.clone()),
            _ => return Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage),
        };
        Ok(ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id,
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: self.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        })
    }
}

pub(crate) fn encode(
    value: &ValidatedArtifactManifestV2,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    // Historical identity verification is not a renewed admission or expiry check.
    let checked = validate_artifact_manifest_v2(value.manifest.clone(), value.manifest.created_at)
        .map_err(|_| ArtifactOwnerHostError::ManifestProvenanceMismatch)?;
    if &checked != value {
        return Err(ArtifactOwnerHostError::ManifestProvenanceMismatch);
    }
    let mut bytes = MAGIC.to_vec();
    bytes.extend_from_slice(
        &canonical_manifest_bytes(&value.manifest)
            .map_err(|_| ArtifactOwnerHostError::ManifestProvenanceMismatch)?,
    );
    if bytes.len() > MAX_PROVENANCE_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    Ok(bytes)
}

pub(crate) fn decode(
    bytes: &[u8],
    expected: &ArtifactManifest,
) -> Result<ValidatedArtifactManifestV2, ArtifactOwnerHostError> {
    let invalid = || ArtifactOwnerHostError::ManifestProvenanceMismatch;
    if bytes.len() > MAX_PROVENANCE_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let commitment = bytes.strip_prefix(MAGIC).ok_or_else(invalid)?;
    if Digest32::of_bytes(commitment) != expected.support_digest {
        return Err(invalid());
    }
    let mut cursor = Cursor(
        commitment
            .strip_prefix(COMMITMENT_DOMAIN)
            .ok_or_else(invalid)?,
    );
    let artifact_id = cursor.id()?;
    let kind = match cursor.array::<1>()? {
        [0] => ArtifactKind::Prompt,
        [1] => ArtifactKind::Policy,
        [2] => ArtifactKind::Model,
        [3] => ArtifactKind::Workflow,
        [4] => ArtifactKind::Skill,
        [5] => ArtifactKind::Parameters,
        [6] => ArtifactKind::Topology,
        [7] => ArtifactKind::Code,
        [8] => ArtifactKind::ExternalAdapter,
        [9] => ArtifactKind::SensorCore,
        _ => return Err(invalid()),
    };
    let generation = Generation::new(cursor.u64()?).map_err(|_| invalid())?;
    let provenance_mode = match cursor.array::<1>()? {
        [0] => ProvenanceModeV1::DatasetDerived,
        [1] => ProvenanceModeV1::DatasetIndependent,
        _ => return Err(invalid()),
    };
    let source_dataset_digests = cursor.digests(MAX_DATASET_INPUTS)?;
    let lineage_digests = cursor.digests(MAX_LINEAGE_DIGESTS)?;
    let predecessor_count = cursor.count(MAX_PREDECESSORS)?;
    let predecessor_ids = (0..predecessor_count)
        .map(|_| cursor.id())
        .collect::<Result<Vec<_>, _>>()?;
    let rollback_predecessor = match cursor.array::<1>()? {
        [0] => None,
        [1] => Some(cursor.id()?),
        _ => return Err(invalid()),
    };
    let value = LearningArtifactManifestV2 {
        artifact_id,
        kind,
        generation,
        provenance_mode,
        source_dataset_digests,
        lineage_digests,
        predecessor_ids,
        rollback_predecessor,
        bytes_digest: Digest32::from_array(cursor.array()?),
        training_code_digest: Digest32::from_array(cursor.array()?),
        runtime_tuple_digest: Digest32::from_array(cursor.array()?),
        device_profile_digest: Digest32::from_array(cursor.array()?),
        objective_class_digest: Digest32::from_array(cursor.array()?),
        compatibility_digest: Digest32::from_array(cursor.array()?),
        schema_profile_digest: Digest32::from_array(cursor.array()?),
        normalization_digest: Digest32::from_array(cursor.array()?),
        encoded_size_bytes: cursor.u64()?,
        producer_id: cursor.id()?,
        created_at: cursor.u64()?,
        expires_at: cursor.u64()?,
    };
    let created_at = value.created_at;
    let checked = validate_artifact_manifest_v2(value, created_at).map_err(|_| invalid())?;
    if !cursor.0.is_empty()
        || checked.compatibility_manifest()? != *expected
        || encode(&checked)? != bytes
    {
        return Err(invalid());
    }
    Ok(checked)
}

struct Cursor<'a>(&'a [u8]);

impl Cursor<'_> {
    fn array<const N: usize>(&mut self) -> Result<[u8; N], ArtifactOwnerHostError> {
        let (value, rest) = self
            .0
            .split_at_checked(N)
            .ok_or(ArtifactOwnerHostError::ManifestProvenanceMismatch)?;
        self.0 = rest;
        value
            .try_into()
            .map_err(|_| ArtifactOwnerHostError::ManifestProvenanceMismatch)
    }

    fn u64(&mut self) -> Result<u64, ArtifactOwnerHostError> {
        Ok(u64::from_be_bytes(self.array()?))
    }

    fn count(&mut self, maximum: usize) -> Result<usize, ArtifactOwnerHostError> {
        let count = usize::try_from(u32::from_be_bytes(self.array()?))
            .map_err(|_| ArtifactOwnerHostError::Capacity)?;
        if count > maximum {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        Ok(count)
    }

    fn id(&mut self) -> Result<StableId, ArtifactOwnerHostError> {
        let length = self.count(/*maximum*/ 128)?;
        let (value, rest) = self
            .0
            .split_at_checked(length)
            .ok_or(ArtifactOwnerHostError::ManifestProvenanceMismatch)?;
        self.0 = rest;
        let text = std::str::from_utf8(value)
            .map_err(|_| ArtifactOwnerHostError::ManifestProvenanceMismatch)?;
        StableId::new(text.to_owned())
            .map_err(|_| ArtifactOwnerHostError::ManifestProvenanceMismatch)
    }

    fn digests(&mut self, maximum: usize) -> Result<Vec<Digest32>, ArtifactOwnerHostError> {
        let count = self.count(maximum)?;
        (0..count)
            .map(|_| self.array().map(Digest32::from_array))
            .collect()
    }
}
