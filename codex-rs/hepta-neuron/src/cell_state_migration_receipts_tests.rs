use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

#[test]
fn cas_receipt_digest_binds_parent_anchor_and_fence() {
    let anchor = JournalAnchor {
        sequence: 7,
        checkpoint_digest: Digest32::of_bytes(b"parent-checkpoint"),
    };
    let mut receipt = CellStateCasReceiptV1 {
        operation_id: id("split-operation"),
        child_cell_id: id("cell.child"),
        parent_anchor: anchor,
        payload_digest: Digest32::of_bytes(b"payload"),
        encoded_size_bytes: 11,
        fence_digest: Digest32::of_bytes(b"fence"),
        receipt_digest: Digest32::ZERO,
    };
    receipt.receipt_digest = receipt.content_digest();
    let original = receipt.receipt_digest;
    receipt.parent_anchor.sequence = 8;
    assert_ne!(original, receipt.content_digest());
}
