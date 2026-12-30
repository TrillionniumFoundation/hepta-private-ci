//! Canonical, bounded storage of the original publication intent and V2 body.
//! Decoding verifies existing manifest, admission, intent and Prepared-state
//! digests. It never authenticates a publisher or creates an authority token.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactKind;
use crate::ArtifactPublicationIntentV1;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationTransactionSnapshotV1;
use crate::ArtifactPublicationTransactionV1;
use crate::LearningArtifactManifestV2;
use crate::ProvenanceModeV1;
use crate::ValidatedArtifactManifestV2;
use crate::WithdrawalBoundArtifactAdmissionV3;

use super::ArtifactOwnerHostError;

pub(super) const MAX_MANIFEST_RECORD_BYTES: usize = 64 * 1024;
const MAGIC: &[u8] = b"HEPTA-ARTIFACT-MANIFEST-RECORD-V2\0";
const MAX_ID_BYTES: usize = 128;
const MAX_DATASETS: usize = 64;
const MAX_LINEAGE: usize = 1_024;
const MAX_PARENTS: usize = 64;

pub(super) fn encode(
    transaction: &ArtifactPublicationTransactionV1,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    let snapshot = transaction.prepared_snapshot();
    ArtifactPublicationTransactionV1::from_snapshot(snapshot.clone())?;
    let intent = &snapshot.intent;
    let admission = &intent.admission;
    let validated = &admission.validated_manifest;
    let manifest = &validated.manifest;
    let mut out = MAGIC.to_vec();
    push_id(&mut out, &intent.operation_id);
    push_id(&mut out, &manifest.artifact_id);
    out.push(manifest.kind.tag());
    out.extend_from_slice(&manifest.generation.get().to_be_bytes());
    out.push(match manifest.provenance_mode {
        ProvenanceModeV1::DatasetDerived => 0,
        ProvenanceModeV1::DatasetIndependent => 1,
    });
    for values in [&manifest.source_dataset_digests, &manifest.lineage_digests] {
        out.extend_from_slice(&(values.len() as u32).to_be_bytes());
        for value in values {
            out.extend_from_slice(value.as_array());
        }
    }
    out.extend_from_slice(&(manifest.predecessor_ids.len() as u32).to_be_bytes());
    for parent in &manifest.predecessor_ids {
        push_id(&mut out, parent);
    }
    match &manifest.rollback_predecessor {
        Some(parent) => {
            out.push(1);
            push_id(&mut out, parent);
        }
        None => out.push(0),
    }
    for value in [
        manifest.bytes_digest,
        manifest.training_code_digest,
        manifest.runtime_tuple_digest,
        manifest.device_profile_digest,
        manifest.objective_class_digest,
        manifest.compatibility_digest,
        manifest.schema_profile_digest,
        manifest.normalization_digest,
    ] {
        out.extend_from_slice(value.as_array());
    }
    out.extend_from_slice(&manifest.encoded_size_bytes.to_be_bytes());
    push_id(&mut out, &manifest.producer_id);
    out.extend_from_slice(&manifest.created_at.to_be_bytes());
    out.extend_from_slice(&manifest.expires_at.to_be_bytes());
    out.extend_from_slice(validated.manifest_digest.as_array());
    out.push(validated.authority.flags().wire_mask());
    out.extend_from_slice(admission.withdrawal_scope_digest.as_array());
    out.extend_from_slice(admission.withdrawal_head_digest.as_array());
    out.extend_from_slice(&admission.admitted_at.to_be_bytes());
    out.extend_from_slice(admission.admission_digest.as_array());
    out.push(admission.authority.flags().wire_mask());
    out.extend_from_slice(intent.expected_registry_predecessor_head.as_array());
    out.extend_from_slice(intent.intent_digest.as_array());
    out.extend_from_slice(snapshot.state_digest.as_array());
    if out.len() > MAX_MANIFEST_RECORD_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    Ok(out)
}

pub(super) fn decode(
    bytes: &[u8],
) -> Result<ArtifactPublicationTransactionSnapshotV1, ArtifactOwnerHostError> {
    if bytes.len() > MAX_MANIFEST_RECORD_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut input = Input { remaining: bytes };
    if input.take(MAGIC.len())? != MAGIC {
        return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
    }
    let operation_id = input.id()?;
    let artifact_id = input.id()?;
    let kind = match input.byte()? {
        0 => ArtifactKind::Prompt,
        1 => ArtifactKind::Policy,
        2 => ArtifactKind::Model,
        3 => ArtifactKind::Workflow,
        4 => ArtifactKind::Skill,
        5 => ArtifactKind::Parameters,
        6 => ArtifactKind::Topology,
        7 => ArtifactKind::Code,
        8 => ArtifactKind::ExternalAdapter,
        9 => ArtifactKind::SensorCore,
        _ => return Err(ArtifactOwnerHostError::ManifestRecordMismatch),
    };
    let generation = Generation::new(input.u64()?)
        .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)?;
    let provenance_mode = match input.byte()? {
        0 => ProvenanceModeV1::DatasetDerived,
        1 => ProvenanceModeV1::DatasetIndependent,
        _ => return Err(ArtifactOwnerHostError::ManifestRecordMismatch),
    };
    let source_dataset_digests = input.digests(MAX_DATASETS)?;
    let lineage_digests = input.digests(MAX_LINEAGE)?;
    let parent_count = input.count(MAX_PARENTS)?;
    let predecessor_ids = (0..parent_count)
        .map(|_| input.id())
        .collect::<Result<Vec<_>, _>>()?;
    let rollback_predecessor = match input.byte()? {
        0 => None,
        1 => Some(input.id()?),
        _ => return Err(ArtifactOwnerHostError::ManifestRecordMismatch),
    };
    let manifest = LearningArtifactManifestV2 {
        artifact_id,
        kind,
        generation,
        provenance_mode,
        source_dataset_digests,
        lineage_digests,
        predecessor_ids,
        rollback_predecessor,
        bytes_digest: input.digest()?,
        training_code_digest: input.digest()?,
        runtime_tuple_digest: input.digest()?,
        device_profile_digest: input.digest()?,
        objective_class_digest: input.digest()?,
        compatibility_digest: input.digest()?,
        schema_profile_digest: input.digest()?,
        normalization_digest: input.digest()?,
        encoded_size_bytes: input.u64()?,
        producer_id: input.id()?,
        created_at: input.u64()?,
        expires_at: input.u64()?,
    };
    let validated_manifest = ValidatedArtifactManifestV2 {
        manifest,
        manifest_digest: input.digest()?,
        authority: input.authority()?,
    };
    let admission = WithdrawalBoundArtifactAdmissionV3 {
        validated_manifest,
        withdrawal_scope_digest: input.digest()?,
        withdrawal_head_digest: input.digest()?,
        admitted_at: input.u64()?,
        admission_digest: input.digest()?,
        authority: input.authority()?,
    };
    let intent = ArtifactPublicationIntentV1 {
        operation_id,
        admission,
        expected_registry_predecessor_head: input.digest()?,
        intent_digest: input.digest()?,
    };
    let snapshot = ArtifactPublicationTransactionSnapshotV1 {
        intent,
        phase: ArtifactPublicationPhaseV1::Prepared,
        registry_receipt: None,
        witness_receipt: None,
        acknowledged_at: None,
        state_digest: input.digest()?,
    };
    if !input.remaining.is_empty() {
        return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
    }
    let transaction = ArtifactPublicationTransactionV1::from_snapshot(snapshot.clone())?;
    if encode(&transaction)? != bytes {
        return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
    }
    Ok(snapshot)
}

fn push_id(out: &mut Vec<u8>, value: &StableId) {
    out.extend_from_slice(&(value.as_str().len() as u32).to_be_bytes());
    out.extend_from_slice(value.as_str().as_bytes());
}

struct Input<'a> {
    remaining: &'a [u8],
}

impl<'a> Input<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8], ArtifactOwnerHostError> {
        if count > self.remaining.len() {
            return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
        }
        let (value, remaining) = self.remaining.split_at(count);
        self.remaining = remaining;
        Ok(value)
    }

    fn byte(&mut self) -> Result<u8, ArtifactOwnerHostError> {
        Ok(self.take(/*count*/ 1)?[0])
    }

    fn u64(&mut self) -> Result<u64, ArtifactOwnerHostError> {
        Ok(u64::from_be_bytes(
            self.take(/*count*/ 8)?
                .try_into()
                .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)?,
        ))
    }

    fn count(&mut self, limit: usize) -> Result<usize, ArtifactOwnerHostError> {
        let value = u32::from_be_bytes(
            self.take(/*count*/ 4)?
                .try_into()
                .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)?,
        ) as usize;
        if value > limit {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        Ok(value)
    }

    fn digest(&mut self) -> Result<Digest32, ArtifactOwnerHostError> {
        Ok(Digest32::from_array(
            self.take(/*count*/ 32)?
                .try_into()
                .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)?,
        ))
    }

    fn digests(&mut self, limit: usize) -> Result<Vec<Digest32>, ArtifactOwnerHostError> {
        let count = self.count(limit)?;
        (0..count).map(|_| self.digest()).collect()
    }

    fn id(&mut self) -> Result<StableId, ArtifactOwnerHostError> {
        let count = self.count(MAX_ID_BYTES)?;
        let raw = std::str::from_utf8(self.take(count)?)
            .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)?;
        StableId::new(raw).map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)
    }

    fn authority(&mut self) -> Result<AuthorityPosture, ArtifactOwnerHostError> {
        AuthorityPosture::try_from_wire_bytes(self.take(/*count*/ 1)?)
            .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)
    }
}
