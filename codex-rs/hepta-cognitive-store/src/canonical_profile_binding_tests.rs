use super::*;

use crate::CanonicalCognitiveStoreV1Ext;
use crate::CanonicalStoreAdapterErrorV1;

#[test]
fn rehashed_foreign_profile_cannot_attest_a_real_canonical_store_write()
-> Result<(), Box<dyn std::error::Error>> {
    let mut store = store();
    let value = candidate(
        "memory:profile-binding",
        "profile-bound-content",
        MemoryAdmissionKind::Inference,
    );
    let write_intent = intent(&store, "intent:profile-binding", &value);
    let current = store.append_admitted_canonical(
        &Verifier,
        value,
        write_intent,
        "writer:profile-binding",
        /*issued_at_unix_ms*/ 10,
    )?;
    current.validate()?;
    assert!(current.shadow_receipt.cutover_eligible());
    let committed = store.export_image()?;

    let mut foreign = current.clone();
    foreign.shadow_receipt.profile_revision_digest = digest("unrelated-consumer-profile");
    assert_ne!(
        foreign.shadow_receipt.profile_revision_digest,
        current.shadow_receipt.profile_revision_digest
    );
    foreign.shadow_receipt.receipt_digest = foreign.shadow_receipt.compute_receipt_digest();
    foreign.shadow_receipt.validate()?;
    assert!(matches!(
        foreign.validate(),
        Err(CanonicalStoreAdapterErrorV1::SemanticMismatch)
    ));
    assert_eq!(store.export_image()?, committed);
    current.validate()?;
    Ok(())
}
