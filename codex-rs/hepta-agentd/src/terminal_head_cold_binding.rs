//! Exact bindings shared by publication and read-only recovery.
use super::*;
pub(super) fn require_ack(
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    expected: &ArtifactPublicationReceiptV1,
) -> Result<(), TerminalHeadColdErrorV1> {
    if owner
        .acknowledged_publication_receipt(request)
        .map_err(TerminalHeadPublicationErrorV1::from)?
        .as_ref()
        != Some(expected)
    {
        return Err(TerminalHeadColdErrorV1::Binding(
            "actual acknowledged publication required",
        ));
    }
    Ok(())
}
pub(super) fn descriptor_lineage(value: &TerminalHeadDescriptorV1) -> Vec<Digest32> {
    let mut values = vec![
        value.head.admission.validated_manifest.manifest_digest,
        value
            .head
            .admission
            .validated_manifest
            .manifest
            .bytes_digest,
        value.head_ack.state_digest,
        value.dataset.snapshot.dataset_digest,
        value.ledger_trust_digest,
        value.ledger_distribution_digest,
        terminal_head_provenance_schema_digest_v1(),
    ];
    values.sort();
    values.dedup();
    values
}
pub(super) fn validate_descriptor_manifest(
    d: &TerminalHeadDescriptorV1,
    admission: &WithdrawalBoundArtifactAdmissionV3,
    payload: &[u8],
    now: u64,
) -> Result<(), TerminalHeadColdErrorV1> {
    let validated = &admission.validated_manifest;
    if validate_artifact_manifest_v2(validated.manifest.clone(), now)
        .map_err(TerminalHeadPublicationErrorV1::from)?
        != *validated
    {
        return Err(TerminalHeadColdErrorV1::Binding(
            "descriptor manifest digest",
        ));
    }
    let m = &validated.manifest;
    let head = &d.head.admission.validated_manifest.manifest;
    if m.kind != ArtifactKind::Policy
        || m.artifact_id == head.artifact_id
        || m.producer_id != head.producer_id
        || m.generation != head.generation
        || m.provenance_mode != ProvenanceModeV1::DatasetDerived
        || m.source_dataset_digests != [d.dataset.snapshot.dataset_digest]
        || m.lineage_digests != descriptor_lineage(d)
        || !m.predecessor_ids.is_empty()
        || m.rollback_predecessor.is_some()
        || m.bytes_digest != Digest32::of_bytes(payload)
        || m.encoded_size_bytes != payload.len() as u64
        || payload.len() > MAX_DESCRIPTOR_BYTES
        || m.runtime_tuple_digest != head.runtime_tuple_digest
        || m.device_profile_digest != head.device_profile_digest
        || m.normalization_digest != head.normalization_digest
        || m.objective_class_digest != head.objective_class_digest
        || m.compatibility_digest != head.compatibility_digest
        || m.schema_profile_digest != terminal_head_provenance_schema_digest_v1()
        || admission.withdrawal_scope_digest != d.head.admission.withdrawal_scope_digest
    {
        return Err(TerminalHeadColdErrorV1::Binding("descriptor full manifest"));
    }
    Ok(())
}
pub(super) fn validate_descriptor(
    d: &TerminalHeadDescriptorV1,
    owner: &LearningArtifactOwnerService,
    ledger: &LedgerWriter,
    now: u64,
) -> Result<(), TerminalHeadColdErrorV1> {
    codec::validate_descriptor_content(d, now)?;
    if d.artifact_trust_digest != owner.trust_digest()
        || d.ledger_trust_digest != ledger.verifier().trust_digest()
        || d.ledger_distribution_digest != ledger.trust_distribution_digest()
        || d.ledger_trust_generation != ledger.trust_generation()
        || d.ledger_scope_digest != ledger.verifier().scope_digest()
        || d.dataset.snapshot.objective_digest != ledger.verifier().objective_digest()
    {
        return Err(TerminalHeadColdErrorV1::Binding(
            "current original owner identities",
        ));
    }
    validate_source(owner, ledger, &d.dataset, now)?;
    Ok(())
}
