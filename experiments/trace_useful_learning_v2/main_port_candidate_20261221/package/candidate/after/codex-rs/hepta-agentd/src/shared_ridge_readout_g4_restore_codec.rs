//! Canonical bounded claims only; all current authority remains in real owners.
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV3;
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV4;
use codex_hepta_intelligence::CellRidgeReadoutProvenanceV4;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::decode_cell_head_payload_v1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_types::Digest32;

use super::PublicationMetadataV1;
use crate::SharedRidgeReadoutRestoreIdentityV3;
use super::SharedRidgeReadoutRestoreRecordV4;
use super::SharedRidgeSourceBatchV2;
use super::fixed_codec;
use crate::SharedRidgeRestoreErrorV1 as Error;
use crate::decision_replay_binding_payload_v1;
use crate::shared_ridge_restore::MAX_SHARED_RIDGE_RESTORE_BYTES_V1;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use crate::shared_ridge_restore_codec::append;
use crate::shared_ridge_restore_codec::wire_struct;

const HEADER: &[u8] = b"hepta.shared-ridge.readout-restore\0\x04";
const MAX_BATCHES: usize = 64;

wire_struct!(CellRidgeReadoutProvenanceV4 {
    native_namespace_digest, predecessor_active_binding_digest, target_digest,
    original_member_index_digest, inherited_g3_training_closure, training_closure_frontier,
    normalization_digest, captured_checkpoint_digest, captured_sequence, captured_epoch, rows,
});

fn put_head(head: &CellHeadV1, output: &mut Vec<u8>) -> Result<(), Error> {
    let bytes = encode_cell_head_payload_v1(head);
    head.head_digest().put(output)?;
    (bytes.len() as u64).put(output)?;
    append(output, &bytes)
}

fn take_bytes<'a>(input: &mut Reader<'a>) -> Result<&'a [u8], Error> {
    let count = usize::try_from(u64::get(input)?).map_err(|_| Error::Bounds)?;
    if count == 0 || count > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 || count > input.remaining() {
        return Err(Error::Bounds);
    }
    input.take(count)
}

fn get_head(input: &mut Reader<'_>) -> Result<CellHeadV1, Error> {
    let digest = Digest32::get(input)?;
    decode_cell_head_payload_v1(take_bytes(input)?, digest)
        .map_err(|_| Error::Invalid("readout canonical head"))
}

fn put_g3_pin(pin: &CellRidgeReadoutArtifactPinV3, output: &mut Vec<u8>) -> Result<(), Error> {
    pin.operation_id.put(output)?;
    pin.anchor_manifest.put(output)?;
    pin.predecessor_manifest.put(output)?;
    put_head(&pin.anchor_head, output)?;
    put_head(&pin.predecessor_head, output)?;
    pin.head_digest.put(output)?;
    pin.numerical_contract_digest.put(output)?;
    pin.numerical_snapshot_digest.put(output)?;
    pin.numerical_snapshot_bytes.put(output)?;
    pin.regularization_q24.put(output)?;
    pin.provenance.put(output)
}

fn get_g3_pin(input: &mut Reader<'_>) -> Result<CellRidgeReadoutArtifactPinV3, Error> {
    Ok(CellRidgeReadoutArtifactPinV3 {
        operation_id: Wire::get(input)?,
        anchor_manifest: Wire::get(input)?,
        predecessor_manifest: Wire::get(input)?,
        anchor_head: get_head(input)?,
        predecessor_head: get_head(input)?,
        head_digest: Wire::get(input)?,
        numerical_contract_digest: Wire::get(input)?,
        numerical_snapshot_digest: Wire::get(input)?,
        numerical_snapshot_bytes: Wire::get(input)?,
        regularization_q24: Wire::get(input)?,
        provenance: Wire::get(input)?,
    })
}

fn put_pin(pin: &CellRidgeReadoutArtifactPinV4, output: &mut Vec<u8>) -> Result<(), Error> {
    pin.operation_id.put(output)?;
    put_g3_pin(&pin.predecessor_pin, output)?;
    pin.predecessor_manifest.put(output)?;
    put_head(&pin.predecessor_head, output)?;
    pin.head_digest.put(output)?;
    pin.numerical_contract_digest.put(output)?;
    pin.numerical_snapshot_digest.put(output)?;
    pin.numerical_snapshot_bytes.put(output)?;
    pin.regularization_q24.put(output)?;
    pin.provenance.put(output)
}
fn get_pin(input: &mut Reader<'_>) -> Result<CellRidgeReadoutArtifactPinV4, Error> {
    Ok(CellRidgeReadoutArtifactPinV4 {
        operation_id: Wire::get(input)?, predecessor_pin: get_g3_pin(input)?,
        predecessor_manifest: Wire::get(input)?, predecessor_head: get_head(input)?,
        head_digest: Wire::get(input)?, numerical_contract_digest: Wire::get(input)?,
        numerical_snapshot_digest: Wire::get(input)?, numerical_snapshot_bytes: Wire::get(input)?,
        regularization_q24: Wire::get(input)?, provenance: Wire::get(input)?,
    })
}

pub(super) fn encode_claims(
    pin: &CellRidgeReadoutArtifactPinV4,
    ancestor: &SharedRidgeReadoutRestoreIdentityV3,
    publication: &PublicationMetadataV1,
    original: &[u8],
    batches: &[SharedRidgeSourceBatchV2],
) -> Result<Vec<u8>, Error> {
    validate_shape(pin, ancestor, publication, original, batches)?;
    let mut output = Vec::new();
    append(&mut output, HEADER)?;
    put_pin(pin, &mut output)?;
    ancestor.bytes_digest.put(&mut output)?;
    ancestor.byte_count.put(&mut output)?;
    publication.put(&mut output)?;
    (original.len() as u64).put(&mut output)?;
    append(&mut output, original)?;
    (batches.len() as u32).put(&mut output)?;
    for batch in batches {
        batch.policy_id.put(&mut output)?;
        batch.dataset.put(&mut output)?;
        batch.relations.put(&mut output)?;
    }
    Ok(output)
}

pub(super) fn decode(bytes: &[u8]) -> Result<SharedRidgeReadoutRestoreRecordV4, Error> {
    if bytes.len() > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 {
        return Err(Error::Bounds);
    }
    let mut input = Reader::new(bytes);
    if input.take(HEADER.len())? != HEADER {
        return Err(Error::Invalid("readout restore version"));
    }
    let pin = get_pin(&mut input)?;
    let ancestor = SharedRidgeReadoutRestoreIdentityV3 { bytes_digest: Wire::get(&mut input)?, byte_count: Wire::get(&mut input)? };
    let publication = Wire::get(&mut input)?;
    let original_state = take_bytes(&mut input)?.to_vec();
    let count = u32::get(&mut input)? as usize;
    if count == 0 || count > MAX_BATCHES || count > input.remaining() {
        return Err(Error::Bounds);
    }
    let mut new_batches = Vec::with_capacity(count);
    let mut relations = 0_usize;
    for _ in 0..count {
        let batch = SharedRidgeSourceBatchV2 {
            policy_id: Wire::get(&mut input)?,
            dataset: Wire::get(&mut input)?,
            relations: Wire::get(&mut input)?,
        };
        relations = relations
            .checked_add(batch.relations.len())
            .ok_or(Error::Bounds)?;
        if relations > 65_536 {
            return Err(Error::Bounds);
        }
        new_batches.push(batch);
    }
    if input.remaining() != 0 {
        return Err(Error::Invalid("readout restore trailing bytes"));
    }
    if encode_claims(&pin, &ancestor, &publication, &original_state, &new_batches)? != bytes {
        return Err(Error::Invalid("readout restore noncanonical encoding"));
    }
    Ok(SharedRidgeReadoutRestoreRecordV4 {
        pin,
        ancestor,
        publication,
        original_state,
        new_batches,
    })
}

fn validate_shape(
    pin: &CellRidgeReadoutArtifactPinV4,
    ancestor: &SharedRidgeReadoutRestoreIdentityV3,
    publication: &PublicationMetadataV1,
    original: &[u8],
    batches: &[SharedRidgeSourceBatchV2],
) -> Result<(), Error> {
    fixed_codec::decode_batches(original)?;
    if ancestor.bytes_digest.is_zero() || ancestor.byte_count == 0 || ancestor.byte_count > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64 { return Err(Error::Bounds); }
    if batches.is_empty() || batches.len() > MAX_BATCHES {
        return Err(Error::Bounds);
    }
    let mut total = 0_usize;
    for batch in batches {
        if !(1..=4096).contains(&batch.relations.len())
            || !(1..=4096).contains(&batch.dataset.snapshot.source_record_digests.len())
        {
            return Err(Error::Bounds);
        }
        total = total
            .checked_add(batch.relations.len())
            .ok_or(Error::Bounds)?;
        if total > 65_536 {
            return Err(Error::Bounds);
        }
        verify_dataset_snapshot_receipt_v3(&batch.dataset, batch.dataset.producer.authenticated_at)
            .map_err(|_| Error::Invalid("readout dataset receipt shape"))?;
        for relation in &batch.relations {
            decision_replay_binding_payload_v1(&relation.binding)
                .map_err(|_| Error::Invalid("readout signed relation shape"))?;
        }
    }
    for validated in [
        &pin.predecessor_pin.anchor_manifest,
        &pin.predecessor_pin.predecessor_manifest,
        &pin.predecessor_manifest,
        &publication.admission.validated_manifest,
    ] {
        let manifest = &validated.manifest;
        if manifest.source_dataset_digests.len() > 64
            || manifest.lineage_digests.len() > 1024
            || manifest.predecessor_ids.len() > 64
        {
            return Err(Error::Bounds);
        }
        if validate_artifact_manifest_v2(manifest.clone(), manifest.created_at)
            .map_err(|_| Error::Invalid("readout manifest shape"))?
            != *validated
        {
            return Err(Error::Invalid("readout manifest identity"));
        }
    }
    let manifest = &publication.admission.validated_manifest.manifest;
    let sources = pin
        .source_dataset_digests()
        .map_err(|_| Error::Invalid("readout source union"))?;
    let compatibility = pin
        .compatibility_digest()
        .map_err(|_| Error::Invalid("readout compatibility"))?;
    let lineage = pin
        .lineage_digests()
        .map_err(|_| Error::Invalid("readout lineage"))?;
    if pin.operation_id != publication.operation_id
        || manifest.artifact_id != pin.operation_id
        || manifest.kind != ArtifactKind::Parameters
        || manifest.generation.get() != 4
        || manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
        || manifest.predecessor_ids != [pin.predecessor_manifest.manifest.artifact_id.clone()]
        || manifest.rollback_predecessor.as_ref()
            != Some(&pin.predecessor_manifest.manifest.artifact_id)
        || manifest.source_dataset_digests != sources
        || manifest.lineage_digests != lineage
        || manifest.compatibility_digest != compatibility
        || manifest.normalization_digest != pin.provenance.normalization_digest
        || manifest.schema_profile_digest != pin.schema_profile_digest()
        || manifest.objective_class_digest
            != pin.predecessor_manifest.manifest.objective_class_digest
        || publication.payload_bytes == 0
        || publication.payload_bytes > 64 * 1024 * 1024
        || publication.payload_bytes != manifest.encoded_size_bytes
        || publication.payload_digest != manifest.bytes_digest
        || manifest.bytes_digest != pin.head_digest
    {
        return Err(Error::Invalid("readout publication descriptor"));
    }
    Ok(())
}
