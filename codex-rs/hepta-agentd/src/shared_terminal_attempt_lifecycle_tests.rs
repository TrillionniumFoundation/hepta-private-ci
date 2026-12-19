//! Real locked files and crash windows; observations are explicitly storage-only fixtures.
use super::*;
use std::fs::OpenOptions;
fn pair(root: &tempfile::TempDir, fresh: bool) -> (File, File) {
    let open = |name| OpenOptions::new().read(true).write(true).create_new(fresh)
        .open(root.path().join(name)).unwrap();
    (open("journal"), open("witness"))
}
fn store(root: &tempfile::TempDir, mode: TerminalAttemptOpenV1) -> TerminalAttemptStoreV1 {
    let fresh = matches!(mode, TerminalAttemptOpenV1::CreateEmpty | TerminalAttemptOpenV1::CreateEmptyV2 | TerminalAttemptOpenV1::CreateEmptyV3);
    let (a,b) = pair(root,fresh);
    TerminalAttemptStoreV1::open(a,b,Digest32::of_bytes(b"v3 storage fixture"),mode).unwrap()
}
fn completed(s: &mut TerminalAttemptStoreV1, id: &str) {
    s.begin(id, serde_json::json!({"fixture":"storage only; no fitted result"})).unwrap();
    s.finish(id, serde_json::json!({"cost":null,"fixture":"not training"})).unwrap();
}
fn bytes(root: &tempfile::TempDir) -> (Vec<u8>, Vec<u8>) {
    (std::fs::read(root.path().join("journal")).unwrap(),std::fs::read(root.path().join("witness")).unwrap())
}
#[test]
fn v3_roll_is_explicit_retains_old_ids_and_recovers_held() {
    let root=tempfile::tempdir().unwrap(); let mut s=store(&root,TerminalAttemptOpenV1::CreateEmptyV3);
    for i in 0..16 { completed(&mut s,&format!("id-{i}")); }
    let prior=serde_json::to_value(s.read("id-0")).unwrap();
    let expected=s.history_v3().checkpoint().clone();
    assert!(s.begin("overflow",Value::Null).is_err());
    let before=bytes(&root); let rolled=s.roll_v3(&expected).unwrap();
    assert_eq!((rolled.event(),rolled.segment(),rolled.total_completed()),("rolled",1,16));
    assert_ne!(bytes(&root),before); completed(&mut s,"id-16");
    assert_eq!(serde_json::to_value(s.read("id-0")).unwrap(),prior);
    assert!(s.begin("id-0",Value::Null).is_err()); drop(s);
    let before=bytes(&root); let mut s=store(&root,TerminalAttemptOpenV1::RecoverVersionedV3);
    assert!(!s.history_v3().writable()); assert!(s.begin("no-resume",Value::Null).is_err());
    let historical=s.roll_v3(&expected).unwrap();
    assert_eq!(historical.event(),"already_rolled"); assert!(!historical.writable());
    assert_eq!(bytes(&root),before);
    let next=s.history_v3().checkpoint().clone(); s.resume_v3(&next).unwrap();
    completed(&mut s,"id-17"); assert_eq!(s.history_v3().total_completed(),18);
    assert_eq!(serde_json::to_value(s.read("id-0")).unwrap(),prior);
    drop(s); assert_ne!(bytes(&root),before);
}
#[test]
fn v3_does_not_upgrade_explicit_read_only_or_old_versions() {
    for mode in [TerminalAttemptOpenV1::CreateEmpty,TerminalAttemptOpenV1::CreateEmptyV2,TerminalAttemptOpenV1::CreateEmptyV3] {
        let root=tempfile::tempdir().unwrap(); let mut s=store(&root,mode); completed(&mut s,"one"); drop(s);
        for recover in [TerminalAttemptOpenV1::RecoverReadOnly,TerminalAttemptOpenV1::RecoverVersionedV3] {
            let before=bytes(&root); let mut s=store(&root,recover);
            let expected=s.history_v3().checkpoint().clone();
            if matches!((mode,recover),(TerminalAttemptOpenV1::CreateEmptyV3,TerminalAttemptOpenV1::RecoverVersionedV3)) {
                assert!(s.resume_v3(&expected).unwrap().writable());
            } else { assert!(s.resume_v3(&expected).is_err()); assert!(!s.history_v3().writable()); }
            drop(s); assert_eq!(bytes(&root),before);
        }
    }
}
#[test]
fn v3_pending_unwitnessed_or_partial_never_resumes_or_acknowledges() {
    for case in 0..3 {
        let root=tempfile::tempdir().unwrap(); let mut s=store(&root,TerminalAttemptOpenV1::CreateEmptyV3);
        s.begin("uncertain",Value::Null).unwrap();
        if case!=0 { s.finish("uncertain",serde_json::json!({"cost":null})).unwrap(); } drop(s);
        if case==1 {
            let w=OpenOptions::new().write(true).open(root.path().join("witness")).unwrap();
            w.set_len(224).unwrap(); w.sync_all().unwrap();
        } else if case==2 {
            let mut j=OpenOptions::new().append(true).open(root.path().join("journal")).unwrap();
            j.write_all(&[0,0]).unwrap(); j.sync_all().unwrap();
        }
        let before=bytes(&root); let mut s=store(&root,TerminalAttemptOpenV1::RecoverVersionedV3);
        let expected=s.history_v3().checkpoint().clone();
        assert!(s.resume_v3(&expected).is_err()); assert!(s.roll_v3(&expected).is_err());
        assert!(s.begin("new",Value::Null).is_err()); assert!(s.finish("uncertain",Value::Null).is_err());
        assert_eq!(s.read("uncertain").state(),["started_outcome_unknown","final_unacknowledged","final_witnessed"][case]);
        drop(s); assert_eq!(bytes(&root),before);
    }
}
#[test]
fn v3_retained_bytes_and_stale_checkpoint_are_checked_before_resume() {
    let root=tempfile::tempdir().unwrap(); let mut s=store(&root,TerminalAttemptOpenV1::CreateEmptyV3);
    let stale=s.history_v3().checkpoint().clone(); completed(&mut s,"one");
    assert!(s.resume_v3(&stale).is_err()); assert!(!s.history_v3().writable());
    let current=s.history_v3().checkpoint().clone(); s.resume_v3(&current).unwrap(); s.hold_v3();
    let mut raw=std::fs::read(root.path().join("journal")).unwrap(); let last=raw.len()-1; raw[last]^=1;
    // Deliberate fault injection by the fixture, not a permitted production writer.
    std::fs::write(root.path().join("journal"),raw).unwrap();
    assert!(s.resume_v3(&current).is_err()); assert!(!s.history_v3().writable());
    assert!(!s.history_v3().complete_history());
}
#[test]
fn v3_unwitnessed_boundary_is_preserved_and_never_replayed_as_success() {
    let root=tempfile::tempdir().unwrap(); let mut s=store(&root,TerminalAttemptOpenV1::CreateEmptyV3);
    for i in 0..16 { completed(&mut s,&format!("old-{i}")); }
    let expected=s.history_v3().checkpoint().clone(); s.roll_v3(&expected).unwrap(); drop(s);
    let w=OpenOptions::new().write(true).open(root.path().join("witness")).unwrap();
    w.set_len(112+32*112).unwrap(); w.sync_all().unwrap(); drop(w);
    let before=bytes(&root); let mut s=store(&root,TerminalAttemptOpenV1::RecoverVersionedV3);
    assert!(!s.history_v3().complete_history()); assert!(s.roll_v3(&expected).is_err());
    let actual=s.history_v3().checkpoint().clone(); assert!(s.resume_v3(&actual).is_err());
    assert!(s.read("old-0").final_witnessed()); assert_eq!(s.read("new").state(),"history_unknown");
    drop(s); assert_eq!(bytes(&root),before);
}
#[test]
fn v3_sixteen_segments_keep_global_id_and_witness_caps() {
    let root=tempfile::tempdir().unwrap(); let mut s=store(&root,TerminalAttemptOpenV1::CreateEmptyV3);
    for segment in 0..16 {
        for i in 0..16 { completed(&mut s,&format!("bounded-{segment}-{i}")); }
        if segment<15 { let head=s.history_v3().checkpoint().clone(); s.roll_v3(&head).unwrap(); }
    }
    assert_eq!(s.history_v3().total_completed(),256); assert_eq!(s.history_v3().segment(),15);
    assert_eq!(s.records.len(),527); assert_eq!(s.acknowledged,527);
    assert!(s.begin("bounded-0-0",Value::Null).is_err()); assert!(s.begin("overflow",Value::Null).is_err());
    let head=s.history_v3().checkpoint().clone(); assert!(s.roll_v3(&head).is_err()); drop(s);
    let mut s=store(&root,TerminalAttemptOpenV1::RecoverVersionedV3);
    assert!(s.read("bounded-0-0").final_witnessed()); assert!(s.read("bounded-15-15").final_witnessed());
    let head=s.history_v3().checkpoint().clone(); s.resume_v3(&head).unwrap();
    assert!(s.begin("still-full",Value::Null).is_err());
}
#[test]
fn v3_byte_reservation_can_reject_before_the_segment_count_cap() {
    let root=tempfile::tempdir().unwrap(); let mut s=store(&root,TerminalAttemptOpenV1::CreateEmptyV3);
    let large=Value::String("x".repeat(FRAME_CAP-256)); let mut completed_count=0;
    for i in 0..16 {
        let id=format!("large-{i}");
        if s.begin(&id,large.clone()).is_err() { break; }
        s.finish(&id,large.clone()).unwrap(); completed_count+=1;
    }
    assert!(completed_count>0 && completed_count<16);
    assert_eq!(s.history_v3().total_completed(),completed_count);
    assert!(s.length<=FILE_CAP); assert!(s.cursor.pending.is_none());
    assert!(s.begin("cannot-reserve",large).is_err());
}
