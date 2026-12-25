use super::*;

pub(super) fn digest_binding(binding: &CellBundleBindingV1) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-bundle-binding.v1".to_vec();
    push_id(&mut bytes, &binding.child_cell_id);
    for digest in [
        binding.base_digest,
        binding.organ_adapter_digest,
        binding.cell_adapter_digest,
        binding.head_digest,
        binding.compatibility_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn digest_fence(
    operation_id: &StableId,
    split_digest: Digest32,
    registry_head: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-artifact-fence.v1".to_vec();
    push_id(&mut bytes, operation_id);
    bytes.extend_from_slice(split_digest.as_array());
    bytes.extend_from_slice(registry_head.as_array());
    Digest32::of_bytes(&bytes)
}

pub(super) fn digest_registry_receipt(
    operation_id: &StableId,
    predecessor: Digest32,
    head: Digest32,
    events: &[Digest32],
    records: usize,
) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-artifact-registry-receipt.v1".to_vec();
    push_id(&mut bytes, operation_id);
    for digest in [predecessor, head] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(records as u64).to_be_bytes());
    for digest in events {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn digest_publication_receipt(
    operation_id: &StableId,
    split_digest: Digest32,
    fence_digest: Digest32,
    registry: &CellArtifactRegistryReceiptV1,
    cas: &[Digest32],
    state: CellArtifactPublicationStateV1,
) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-artifact-publication-receipt.v1".to_vec();
    push_id(&mut bytes, operation_id);
    for digest in [split_digest, fence_digest, registry.receipt_digest] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.push(state.tag());
    for digest in cas {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn event_id(
    operation_id: &StableId,
    child: &StableId,
) -> Result<StableId, CellArtifactOwnerErrorV1> {
    StableId::new(format!(
        "{}:register:{}",
        operation_id.as_str(),
        child.as_str()
    ))
    .map_err(|_| CellArtifactOwnerErrorV1::ManifestBinding(child.clone()))
}

pub(super) fn format_id(
    prefix: &str,
    child: &StableId,
) -> Result<StableId, CellArtifactOwnerErrorV1> {
    StableId::new(format!("{prefix}:{}", child.as_str()))
        .map_err(|_| CellArtifactOwnerErrorV1::ManifestBinding(child.clone()))
}

pub(super) fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}
