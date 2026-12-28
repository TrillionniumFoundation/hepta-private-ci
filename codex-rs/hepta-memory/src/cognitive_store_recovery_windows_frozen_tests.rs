//! The writable recovery caller chooses source freezing after its store fence.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn writable_recovery_refuses_an_external_source_writer_before_materialization() {
    let temp = TempDir::new().expect("temp dir");
    let owner_number = 234;
    let owner = agent_id(owner_number);
    let (store, _, _) = seeded(&temp, &owner).await;
    let anchor = store
        .recovery_anchor()
        .await
        .expect("independent current cut");
    let source = store.path().to_path_buf();
    store.close().await;
    let owner_layout = layout(&temp, &owner);
    let before = capture_recovery_tree(owner_layout.cognitive_root());
    let writer = std::fs::OpenOptions::new()
        .write(true)
        .open(&source)
        .expect("external writer on the closed source");

    let rejected = CognitiveStore::open_with_recovery(
        &owner_layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &recovery_authority(&owner),
        &RecoveryVerifier,
    )
    .await;
    assert!(matches!(
        rejected,
        Err(CognitiveRecoveryError::Indeterminate(_))
    ));
    assert_eq!(capture_recovery_tree(owner_layout.cognitive_root()), before);
    drop(writer);

    let recovered = CognitiveStore::open_with_recovery(
        &owner_layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &recovery_authority(&owner),
        &RecoveryVerifier,
    )
    .await
    .expect("closed source admits the same authenticated current cut");
    assert_eq!(
        recovered.recovery_anchor().await.expect("recovered cut"),
        anchor
    );
    assert_ne!(recovered.path(), source.as_path());
    recovered.close().await;
}
