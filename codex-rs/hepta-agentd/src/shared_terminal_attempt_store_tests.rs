//! File lifecycle tests; no training value is invented by this fixture.
#![cfg(unix)]
use super::*;
use std::fs::OpenOptions;
fn files(root: &tempfile::TempDir, fresh: bool) -> (File, File) {
    let open = |name| OpenOptions::new().read(true).write(true).create_new(fresh)
        .open(root.path().join(name)).unwrap();
    (open("journal"), open("witness"))
}
fn open(root: &tempfile::TempDir, fresh: bool) -> TerminalAttemptStoreV1 {
    let (a,b) = files(root, fresh);
    TerminalAttemptStoreV1::open(a,b,Digest32::of_bytes(b"fixture owner"),
        if fresh { TerminalAttemptOpenV1::CreateEmpty } else { TerminalAttemptOpenV1::RecoverReadOnly }).unwrap()
}
#[test]
fn final_is_read_back_without_a_new_fit_or_write() {
    let root = tempfile::tempdir().unwrap();
    let mut store = open(&root, true);
    store.begin("one", serde_json::json!({"fixture":"storage-only"})).unwrap();
    store.finish("one", serde_json::json!({"fixture":"not-a-training-observation"})).unwrap();
    assert_eq!(store.read("one").state(), "final_witnessed");
    assert!(store.begin("one", Value::Null).is_err());
    drop(store);
    let journal = std::fs::read(root.path().join("journal")).unwrap();
    let witness = std::fs::read(root.path().join("witness")).unwrap();
    let mut restored = open(&root, false);
    assert!(restored.read("one").final_witnessed());
    assert_eq!(restored.read("missing").state(), "not_started");
    assert!(restored.begin("new", Value::Null).is_err(), "recovery has no write capability");
    drop(restored);
    assert_eq!(std::fs::read(root.path().join("journal")).unwrap(), journal);
    assert_eq!(std::fs::read(root.path().join("witness")).unwrap(), witness);
}
#[test]
fn started_without_final_remains_unknown_and_consumes_no_automatic_retry() {
    let root = tempfile::tempdir().unwrap();
    let mut store = open(&root, true);
    store.begin("crashed", Value::Null).unwrap();
    assert_eq!(store.read("crashed").state(), "started_outcome_unknown");
    assert!(store.begin("other", Value::Null).is_err());
    drop(store);
    let mut restored = open(&root, false);
    assert_eq!(restored.read("crashed").state(), "started_outcome_unknown");
    assert!(restored.read("crashed").final_observation().is_none());
    assert!(restored.finish("crashed", Value::Null).is_err());
}
#[test]
fn partial_suffix_is_preserved_and_does_not_prove_an_absent_attempt_unexecuted() {
    let root = tempfile::tempdir().unwrap();
    let mut store = open(&root, true);
    store.begin("started", Value::Null).unwrap();
    drop(store);
    let path = root.path().join("journal");
    let mut file = OpenOptions::new().append(true).open(&path).unwrap();
    file.write_all(&[0,0]).unwrap(); file.sync_all().unwrap(); drop(file);
    let before = std::fs::read(&path).unwrap();
    let restored = open(&root, false);
    assert_eq!(restored.read("started").state(), "started_outcome_unknown");
    assert_eq!(restored.read("absent").state(), "history_unknown");
    assert!(!restored.read("absent").complete_history());
    drop(restored);
    assert_eq!(std::fs::read(path).unwrap(), before);
}
#[test]
fn missing_witnessed_history_or_wrong_owner_never_becomes_a_new_store() {
    let root = tempfile::tempdir().unwrap();
    let mut store = open(&root, true);
    store.begin("one", Value::Null).unwrap();
    store.finish("one", Value::Null).unwrap();
    drop(store);
    let (a,b) = files(&root, false);
    assert!(TerminalAttemptStoreV1::open(a,b,Digest32::of_bytes(b"other owner"),
        TerminalAttemptOpenV1::RecoverReadOnly).is_err());
    let path = root.path().join("journal");
    let file = OpenOptions::new().write(true).open(&path).unwrap();
    file.set_len(40).unwrap(); drop(file);
    let (a,b) = files(&root, false);
    assert!(TerminalAttemptStoreV1::open(a,b,Digest32::of_bytes(b"fixture owner"),
        TerminalAttemptOpenV1::RecoverReadOnly).is_err());
    let (a,b) = files(&root, false);
    assert!(TerminalAttemptStoreV1::open(a,b,Digest32::of_bytes(b"fixture owner"),
        TerminalAttemptOpenV1::CreateEmpty).is_err());
}
#[test]
fn completed_unwitnessed_final_is_read_only_and_never_claims_ack() {
    let root = tempfile::tempdir().unwrap();
    let mut store = open(&root, true);
    store.begin("one", Value::Null).unwrap();
    store.finish("one", serde_json::json!({"fixture":"complete journal without final witness"})).unwrap();
    drop(store);
    // Construct precisely the crash window after final journal sync but before its witness.
    let file = OpenOptions::new().write(true).open(root.path().join("witness")).unwrap();
    file.set_len(112+112).unwrap(); file.sync_all().unwrap(); drop(file);
    let mut restored = open(&root, false);
    assert_eq!(restored.read("one").state(), "final_unacknowledged");
    assert!(restored.read("one").final_observation().is_some());
    assert!(!restored.read("one").final_witnessed());
    assert!(restored.begin("new", Value::Null).is_err());
}
#[test]
fn eight_attempts_reserve_a_final_record_and_fail_closed_at_capacity() {
    let root = tempfile::tempdir().unwrap();
    let mut store = open(&root, true);
    for i in 0..8 {
        let id = format!("attempt-{i}");
        store.begin(&id, Value::Null).unwrap();
        store.finish(&id, Value::Null).unwrap();
    }
    assert!(store.read("attempt-7").final_witnessed());
    assert!(store.begin("overflow", Value::Null).is_err());
}

#[test]
fn v2_sixteen_attempts_preserve_caps_and_read_only_versioned_recovery() {
    let root = tempfile::tempdir().unwrap();
    let (a, b) = files(&root, true);
    let scope = Digest32::of_bytes(b"fixture owner");
    let mut store = TerminalAttemptStoreV1::open(a, b, scope, TerminalAttemptOpenV1::CreateEmptyV2).unwrap();
    for i in 0..16 {
        let id = format!("v2-attempt-{i}");
        store.begin(&id, Value::Null).unwrap();
        store.finish(&id, Value::Null).unwrap();
    }
    assert!(store.read("v2-attempt-15").final_witnessed());
    assert!(store.begin("v2-overflow", Value::Null).is_err());
    assert_eq!(FRAME_CAP, 1_048_576);
    assert_eq!(FILE_CAP, 16_777_216);
    drop(store);
    let before = std::fs::read(root.path().join("journal")).unwrap();
    let witness = std::fs::read(root.path().join("witness")).unwrap();
    assert_eq!(&before[..8], MAGIC_V2);
    let mut recovered = open(&root, false);
    assert!(recovered.read("v2-attempt-15").final_witnessed());
    assert!(recovered.begin("new-after-recovery", Value::Null).is_err());
    drop(recovered);
    assert_eq!(std::fs::read(root.path().join("journal")).unwrap(), before);
    assert_eq!(std::fs::read(root.path().join("witness")).unwrap(), witness);
    let (a, b) = files(&root, false);
    assert!(TerminalAttemptStoreV1::open(a, b, scope, TerminalAttemptOpenV1::CreateEmptyV2).is_err());
}
#[test]
fn v2_header_cannot_be_downgraded_to_a_v1_witness_scope() {
    let root = tempfile::tempdir().unwrap();
    let (a, b) = files(&root, true);
    let store = TerminalAttemptStoreV1::open(a, b, Digest32::of_bytes(b"fixture owner"),
        TerminalAttemptOpenV1::CreateEmptyV2).unwrap();
    drop(store);
    let mut file = OpenOptions::new().write(true).open(root.path().join("journal")).unwrap();
    file.write_all(MAGIC).unwrap(); file.sync_all().unwrap(); drop(file);
    let (a, b) = files(&root, false);
    assert!(TerminalAttemptStoreV1::open(a, b, Digest32::of_bytes(b"fixture owner"),
        TerminalAttemptOpenV1::RecoverReadOnly).is_err());
}
