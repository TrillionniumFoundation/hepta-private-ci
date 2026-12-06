use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::consumer::CognitiveConsumerV1;
use crate::consumer::ShadowComparisonReceiptV1;

#[test]
fn rehashed_foreign_profile_remains_structural_but_is_not_cutover_eligible()
-> Result<(), Box<dyn std::error::Error>> {
    let digest = Digest32::of_bytes(b"matched-write");
    let current = ShadowComparisonReceiptV1::new(
        StableId::new("comparison:current-profile")?,
        CognitiveConsumerV1::CognitiveStore,
        Some(digest),
        Some(digest),
        /*observed_at_unix_ms*/ 10,
    )?;
    current.validate()?;
    assert!(current.cutover_eligible());

    let mut foreign = current.clone();
    foreign.profile_revision_digest = Digest32::of_bytes(b"unrelated-consumer-profile");
    assert_ne!(
        foreign.profile_revision_digest,
        current.profile_revision_digest
    );
    foreign.receipt_digest = foreign.compute_receipt_digest();
    foreign.validate()?;
    assert!(!foreign.cutover_eligible());
    Ok(())
}
