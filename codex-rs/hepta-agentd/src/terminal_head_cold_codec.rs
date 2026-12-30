//! Strict bounded metadata decoding, followed by the ORIGINAL receipt validators.
use super::wire::Reader;
use super::wire::Writer;
use super::*;
use TerminalHeadColdErrorV1 as E;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_types::AuthorityPosture;
pub(super) fn encode_descriptor(d: &TerminalHeadDescriptorV1) -> Result<Vec<u8>, E> {
    validate_descriptor_content(d, d.head.admission.admitted_at)?;
    let mut w = Writer(DESCRIPTOR_DOMAIN.to_vec());
    wire::write_header(&mut w, &d.head)?;
    wire::write_receipt(&mut w, &d.head_ack)?;
    wire::write_dataset(&mut w, &d.dataset)?;
    for value in [
        d.storage_binding,
        d.artifact_trust_digest,
        d.ledger_trust_digest,
        d.ledger_distribution_digest,
        d.ledger_scope_digest,
    ] {
        w.digest(value);
    }
    w.u64(d.ledger_trust_generation);
    for value in d.source_bindings {
        w.digest(value);
    }
    w.bytes(&d.credit_profile_bytes, wire::MAX_PROFILE_BYTES)?;
    if w.0.len() > MAX_DESCRIPTOR_BYTES {
        return Err(E::Encoding("descriptor size"));
    }
    Ok(w.0)
}
pub(super) fn decode_descriptor(
    bytes: &[u8],
    expected: Digest32,
    now: u64,
) -> Result<TerminalHeadDescriptorV1, E> {
    let mut r = pinned_reader(bytes, expected, DESCRIPTOR_DOMAIN, MAX_DESCRIPTOR_BYTES)?;
    let head = wire::read_header(&mut r)?;
    let head_ack = wire::read_receipt(&mut r)?;
    let dataset = wire::read_dataset(&mut r)?;
    let storage_binding = r.digest()?;
    let artifact_trust_digest = r.digest()?;
    let ledger_trust_digest = r.digest()?;
    let ledger_distribution_digest = r.digest()?;
    let ledger_scope_digest = r.digest()?;
    let ledger_trust_generation = r.u64()?;
    let mut source_bindings = [Digest32::ZERO; 11];
    for value in &mut source_bindings {
        *value = r.digest()?;
    }
    let credit_profile_bytes = r.bytes(wire::MAX_PROFILE_BYTES)?.to_vec();
    let value = TerminalHeadDescriptorV1 {
        head,
        head_ack,
        dataset,
        storage_binding,
        artifact_trust_digest,
        ledger_trust_digest,
        ledger_distribution_digest,
        ledger_scope_digest,
        ledger_trust_generation,
        source_bindings,
        credit_profile_bytes,
    };
    validate_descriptor_content(&value, now)?;
    if !r.0.is_empty() || encode_descriptor(&value)? != bytes {
        return Err(E::Encoding("noncanonical descriptor"));
    }
    Ok(value)
}
pub(super) fn encode_pin(pin: &RetainedTerminalHeadColdPinV1) -> Result<Vec<u8>, E> {
    receipt_shape(&pin.descriptor, &pin.descriptor_ack)?;
    let mut w = Writer(PIN_DOMAIN.to_vec());
    wire::write_header(&mut w, &pin.descriptor)?;
    wire::write_receipt(&mut w, &pin.descriptor_ack)?;
    if w.0.len() > MAX_PIN_BYTES {
        return Err(E::Encoding("pin size"));
    }
    Ok(w.0)
}
pub(super) fn decode_pin(
    bytes: &[u8],
    expected: Digest32,
) -> Result<RetainedTerminalHeadColdPinV1, E> {
    let mut r = pinned_reader(bytes, expected, PIN_DOMAIN, MAX_PIN_BYTES)?;
    let pin = RetainedTerminalHeadColdPinV1 {
        descriptor: wire::read_header(&mut r)?,
        descriptor_ack: wire::read_receipt(&mut r)?,
    };
    if pin.descriptor.admission.validated_manifest.manifest.kind != ArtifactKind::Policy
        || pin
            .descriptor
            .admission
            .validated_manifest
            .manifest
            .schema_profile_digest
            != terminal_head_provenance_schema_digest_v1()
        || !r.0.is_empty()
        || encode_pin(&pin)? != bytes
    {
        return Err(E::Encoding("noncanonical descriptor pin"));
    }
    Ok(pin)
}
fn pinned_reader<'a>(
    bytes: &'a [u8],
    expected: Digest32,
    domain: &[u8],
    maximum: usize,
) -> Result<Reader<'a>, E> {
    if bytes.len() > maximum || expected.is_zero() || Digest32::of_bytes(bytes) != expected {
        return Err(E::Encoding("pinned extent/digest"));
    }
    let mut r = Reader(bytes);
    if r.take(domain.len())? != domain {
        return Err(E::Encoding("version"));
    }
    Ok(r)
}
fn receipt_shape(
    header: &ColdPublicationHeaderV1,
    ack: &ArtifactPublicationReceiptV1,
) -> Result<(), E> {
    if ack.authority != AuthorityPosture::DENY_ALL
        || ack.operation_id != header.operation_id
        || ack.admission_digest != header.admission.admission_digest
        || ack.registry_head_digest != header.signed_current_head.witness.head_digest
        || ack.witness_digest.is_zero()
        || ack.state_digest.is_zero()
        || ack.acknowledged_at < header.admission.admitted_at
    {
        return Err(E::Encoding("historical ACK shape"));
    }
    Ok(())
}
pub(super) fn validate_descriptor_content(d: &TerminalHeadDescriptorV1, now: u64) -> Result<(), E> {
    verify_dataset_snapshot_receipt_v3(&d.dataset, now)
        .map_err(|_| E::Binding("original dataset receipt"))?;
    let head = &d.head.admission.validated_manifest;
    if validate_artifact_manifest_v2(head.manifest.clone(), now)
        .map_err(TerminalHeadPublicationErrorV1::from)?
        != *head
    {
        return Err(E::Binding("complete original head manifest"));
    }
    receipt_shape(&d.head, &d.head_ack)?;
    let m = &head.manifest;
    if m.kind != ArtifactKind::Parameters
        || m.provenance_mode != ProvenanceModeV1::DatasetDerived
        || m.source_dataset_digests != [d.dataset.snapshot.dataset_digest]
        || m.objective_class_digest != d.dataset.snapshot.objective_digest
        || m.schema_profile_digest != super::super::cell_head_payload_schema_digest_v1()
        || m.bytes_digest != d.source_bindings[0]
        || d.source_bindings
            .iter()
            .any(|v| v.is_zero() || !m.lineage_digests.contains(v))
        || d.credit_profile_bytes.len() > wire::MAX_PROFILE_BYTES
        || !d
            .credit_profile_bytes
            .starts_with(b"hepta.terminal-selected-action-bias.exact-q32-q24.v1\0")
        || Digest32::of_bytes(&d.credit_profile_bytes) != m.compatibility_digest
        || d.dataset.snapshot.source_record_digests.len() > wire::MAX_SOURCE_RECORDS
        || d.storage_binding != d.head.signed_current_head.binding
        || d.storage_binding.is_zero()
        || d.artifact_trust_digest.is_zero()
        || d.ledger_trust_digest.is_zero()
        || d.ledger_distribution_digest.is_zero()
        || d.ledger_scope_digest.is_zero()
        || d.ledger_trust_generation == 0
        || d.ledger_scope_digest != d.dataset.producer.scope_digest
    {
        return Err(E::Binding("descriptor source/protocol identities"));
    }
    Ok(())
}
