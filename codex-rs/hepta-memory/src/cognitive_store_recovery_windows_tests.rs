use super::*;
use crate::cognitive_store::COGNITIVE_ACTIVE_DB_POINTER;
use crate::cognitive_store::COGNITIVE_DB_FILENAME;
use crate::cognitive_store::COGNITIVE_RECOVERED_DB_PREFIX;
use pretty_assertions::assert_eq;
use std::io::Write;

#[tokio::test]
async fn exact_cut_recovers_twice_and_keeps_activation_across_reopen() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(97);
    let (store, access, memory) = seeded(&temp, &owner).await;
    let anchor = store
        .recovery_anchor()
        .await
        .expect("independent current cut");
    let original_path = store.path().to_path_buf();
    store.close().await;

    let first = CognitiveStore::open_with_recovery(
        &layout(&temp, &owner),
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &recovery_authority(&owner),
        &RecoveryVerifier,
    )
    .await
    .expect("first retained-handle recovery");
    assert_eq!(first.recovery_anchor().await.expect("first cut"), anchor);
    assert_ne!(first.path(), original_path.as_path());
    let first_path = first.path().to_path_buf();
    first.close().await;

    // The second activation replaces a real existing pointer using the same
    // retained-handle rename and explicit flush path as the first recovery.
    let second = CognitiveStore::open_with_recovery(
        &layout(&temp, &owner),
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &recovery_authority(&owner),
        &RecoveryVerifier,
    )
    .await
    .expect("second retained-handle recovery");
    assert_eq!(second.recovery_anchor().await.expect("second cut"), anchor);
    assert_ne!(second.path(), first_path.as_path());
    assert_ne!(second.path(), original_path.as_path());
    let second_path = second.path().to_path_buf();
    second.close().await;

    let reopened = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("reopen activated generation");
    assert_eq!(reopened.path(), second_path.as_path());
    assert_eq!(
        reopened.recovery_anchor().await.expect("reopened cut"),
        anchor
    );
    assert_eq!(
        reopened
            .latest_memory(&access, &memory.id.memory_id)
            .await
            .expect("read original memory after activation"),
        memory,
    );
    reopened.close().await;
}

#[tokio::test]
async fn retained_handles_do_not_authorize_a_stale_current_cut() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(98);
    let (store, access, _) = seeded(&temp, &owner).await;
    let stale = store.recovery_anchor().await.expect("first cut");
    store
        .append_source(
            &access,
            &source(CognitiveScope::AgentPrivate, "new-current-fact", "new fact"),
        )
        .await
        .expect("advance authoritative current cut");
    let current = store.recovery_anchor().await.expect("current cut");
    assert_ne!(current, stale);
    let original = store.path().to_path_buf();
    store.close().await;
    let before = std::fs::read(&original).expect("complete original bytes");

    assert!(matches!(
        CognitiveStore::open_with_recovery(
            &layout(&temp, &owner),
            CognitiveRecoveryRequirement::ExactCurrentCut(&stale),
            &recovery_authority(&owner),
            &RecoveryVerifier,
        )
        .await,
        Err(CognitiveRecoveryError::AccessDenied(message))
            if message == "recovery candidate differs from independently retained current cut"
    ));
    assert_eq!(
        std::fs::read(&original).expect("original remains unchanged"),
        before
    );
    let reopened = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("original generation remains active");
    assert_eq!(reopened.path(), original.as_path());
    assert_eq!(
        reopened.recovery_anchor().await.expect("original cut"),
        current
    );
    reopened.close().await;
}

#[tokio::test]
async fn recovery_without_valid_retained_identity_never_activates_a_writer() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(99);
    let (store, _, _) = seeded(&temp, &owner).await;
    let anchor = store.recovery_anchor().await.expect("current witness");
    let original = store.path().to_path_buf();
    store.close().await;
    let layout = layout(&temp, &owner);
    std::fs::hard_link(&original, layout.cognitive_root().join("aliased-database"))
        .expect("real additional hard link");
    let before = capture_recovery_tree(layout.cognitive_root());
    assert!(matches!(
        CognitiveStore::open_with_recovery(
            &layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
            &recovery_authority(&owner),
            &RecoveryVerifier,
        )
        .await,
        Err(CognitiveRecoveryError::Indeterminate(message))
            if message == SqliteRecoveryError::Indeterminate.to_string()
    ));
    assert_eq!(capture_recovery_tree(layout.cognitive_root()), before);
}

#[tokio::test]
async fn pointer_create_collision_preserves_existing_temporary_evidence() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(96);
    let (store, _, _) = seeded(&temp, &owner).await;
    let root = store.path().parent().expect("private parent").to_path_buf();
    store.close().await;
    let generation = "a".repeat(64);
    let candidate = root.join(format!(
        "{COGNITIVE_RECOVERED_DB_PREFIX}{generation}.sqlite3"
    ));
    std::fs::copy(root.join(COGNITIVE_DB_FILENAME), &candidate).expect("candidate bytes");
    let temporary = root.join(format!(
        "{COGNITIVE_ACTIVE_DB_POINTER}.tmp-{}-{}",
        std::process::id(),
        &generation[..16],
    ));
    std::fs::write(&temporary, b"earlier publication evidence").expect("existing temporary");
    let before = capture_recovery_tree(&root);
    assert!(publish_active_database(&root, &candidate).is_err());
    assert_eq!(capture_recovery_tree(&root), before);
}

#[test]
fn owned_temporary_cleanup_removes_only_the_created_object() {
    let temp = TempDir::new().expect("temp dir");
    let root = temp.path().join("private");
    let directory = codex_utils_path::create_private_state_directory(&root).expect("private root");
    let mut created = codex_utils_path::create_private_state_child(&directory, "attempt.tmp")
        .expect("new owned temporary");
    created
        .write_all(b"failed staged bytes")
        .expect("staged bytes");
    std::fs::write(root.join("unrelated"), b"must remain").expect("independent file");
    crate::cognitive_store::windows::discard_owned_temporary(&directory, "attempt.tmp", &created)
        .expect("acknowledged deletion of created object");
    drop(created);
    assert!(!root.join("attempt.tmp").exists());
    assert_eq!(
        std::fs::read(root.join("unrelated")).expect("other bytes"),
        b"must remain"
    );
}

#[test]
fn replaced_temporary_name_and_retained_original_both_survive_cleanup_refusal() {
    let temp = TempDir::new().expect("temp dir");
    let root = temp.path().join("private");
    let directory = codex_utils_path::create_private_state_directory(&root).expect("private root");
    let mut created = codex_utils_path::create_private_state_child(&directory, "attempt.tmp")
        .expect("new owned temporary");
    created
        .write_all(b"original owned bytes")
        .expect("original bytes");
    created.sync_all().expect("original flush");
    // A different native filesystem operation moves the original and installs
    // a distinct file at its former name while our original HANDLE remains live.
    std::fs::rename(root.join("attempt.tmp"), root.join("moved-original"))
        .expect("replace the name without replacing the retained object");
    let mut replacement = codex_utils_path::create_private_state_child(&directory, "attempt.tmp")
        .expect("replacement object");
    replacement
        .write_all(b"another operation's bytes")
        .expect("replacement bytes");
    replacement.sync_all().expect("replacement flush");
    let before = capture_recovery_tree(&root);
    let error = crate::cognitive_store::windows::discard_owned_temporary(
        &directory,
        "attempt.tmp",
        &created,
    )
    .expect_err("different native identities must prevent deletion");
    assert_eq!(
        error.to_string(),
        "temporary name no longer identifies this operation's file"
    );
    assert_eq!(capture_recovery_tree(&root), before);
}

#[test]
fn pointer_publication_rejects_a_replacement_for_the_created_temporary() {
    let temp = TempDir::new().expect("temp dir");
    let root = temp.path().join("private");
    let directory = codex_utils_path::create_private_state_directory(&root).expect("private root");
    let mut created = codex_utils_path::create_private_state_child(&directory, "attempt.tmp")
        .expect("original temporary");
    created
        .write_all(b"intended-generation\n")
        .expect("original bytes");
    created.sync_all().expect("original flush");
    std::fs::rename(root.join("attempt.tmp"), root.join("moved-original"))
        .expect("replace name while original HANDLE remains live");
    let mut replacement = codex_utils_path::create_private_state_child(&directory, "attempt.tmp")
        .expect("different private file");
    replacement
        .write_all(b"foreign-generation\n")
        .expect("replacement bytes");
    replacement.sync_all().expect("replacement flush");
    let mut pointer = codex_utils_path::create_private_state_child(&directory, "active")
        .expect("previous active pointer");
    pointer
        .write_all(b"previous-generation\n")
        .expect("previous bytes");
    pointer.sync_all().expect("previous flush");
    drop(pointer);
    let before = capture_recovery_tree(&root);
    let error = crate::cognitive_store::windows::replace_owned_temporary(
        &directory,
        "attempt.tmp",
        "active",
        &created,
    )
    .expect_err("a valid private pathname is not the created object's identity");
    assert_eq!(
        error.to_string(),
        "temporary name no longer identifies this operation's file"
    );
    assert_eq!(capture_recovery_tree(&root), before);
}

#[test]
fn pointer_publication_renames_the_retained_object_and_flushes_it() {
    let temp = TempDir::new().expect("temp dir");
    let root = temp.path().join("private");
    let directory = codex_utils_path::create_private_state_directory(&root).expect("private root");
    let mut pointer = codex_utils_path::create_private_state_child(&directory, "active")
        .expect("previous active pointer");
    pointer
        .write_all(b"previous-generation\n")
        .expect("previous bytes");
    pointer.sync_all().expect("previous flush");
    drop(pointer);
    let mut created = codex_utils_path::create_private_state_child(&directory, "attempt.tmp")
        .expect("original temporary");
    created
        .write_all(b"owned-generation\n")
        .expect("owned bytes");
    created.sync_all().expect("owned flush");
    crate::cognitive_store::windows::replace_owned_temporary(
        &directory,
        "attempt.tmp",
        "active",
        &created,
    )
    .expect("handle rename plus file and directory flush acknowledgements");
    assert!(!root.join("attempt.tmp").exists());
    assert_eq!(
        std::fs::read(root.join("active")).expect("published bytes"),
        b"owned-generation\n"
    );
    // A write through the original creation HANDLE changes the published file,
    // independently showing that rename moved that object instead of a copy.
    std::io::Seek::rewind(&mut created).expect("original HANDLE rewind");
    created
        .write_all(b"BOUND")
        .expect("write through retained object");
    created.sync_all().expect("retained object flush");
    assert_eq!(
        std::fs::read(root.join("active")).expect("same object bytes"),
        b"BOUND-generation\n"
    );
}
