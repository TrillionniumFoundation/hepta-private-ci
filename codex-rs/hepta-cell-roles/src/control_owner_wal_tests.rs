use super::*;
use pretty_assertions::assert_eq;
fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}
fn path() -> PathBuf {
    let name = format!(
        "hepta-incremental-wal-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    );
    std::env::temp_dir().join(name)
}
fn request(name: &str) -> ControlDispatchIntentV1 {
    ControlDispatchIntentV1 {
        dispatch_id: StableId::new(name).expect("dispatch"),
        cell_id: StableId::new("cell.control").expect("cell"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        scope_digest: digest("scope"),
        operation: ControlOperationKindV1::Router,
        request_digest: digest(name),
        route_fence_digest: digest("fence"),
        idempotency_key_digest: digest(name),
        payload_digest: digest("payload"),
        precondition_digest: digest("precondition"),
        effect_class_digest: digest("effect"),
        deadline_ms: 10,
        expiry_ms: 500,
        authority: AuthorityPosture::DENY_ALL,
    }
}
#[test]
fn append_reopen_terminal_reconcile_and_stale_writer_are_fenced() {
    let path = path();
    let mut writer = IncrementalControlRoleWalV2::open(&path).expect("writer");
    let mut stale = IncrementalControlRoleWalV2::open(&path).expect("other reader");
    writer.set_now_ms(/*now_ms*/ 20).expect("clock");
    writer
        .activate_generation(
            StableId::new("cell.control").expect("cell"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("generation");
    assert_eq!(
        stale.set_now_ms(/*now_ms*/ 20),
        Err(ControlOwnerErrorV1::StaleWriter)
    );
    let prepared = writer.prepare(request("first")).expect("prepare");
    writer.forward(&prepared.dispatch_id).expect("forward");
    writer
        .record_terminal(&prepared.dispatch_id, digest("terminal"))
        .expect("terminal");
    drop(writer);
    let mut reopened = IncrementalControlRoleWalV2::open(&path).expect("recover");
    assert_eq!(reopened.committed_operations(), 5);
    assert_eq!(
        reopened
            .inner()
            .dispatch_receipt(&prepared.dispatch_id)
            .expect("receipt")
            .status,
        ControlDispatchStatusV1::Terminal
    );
    reopened
        .reconcile_restart(&prepared.dispatch_id)
        .expect("reconcile");
    let before = fs::read(&path).expect("saved log");
    reopened
        .reconcile_restart(&prepared.dispatch_id)
        .expect("idempotent");
    assert_eq!(fs::read(&path).expect("same log"), before);
    fs::remove_file(&path).expect("remove log");
    fs::remove_file(path.with_extension("control.writer.lock")).expect("remove lock");
}
#[test]
fn log_frames_are_bounded_and_corruption_refuses_reopen() {
    let path = path();
    let mut writer = IncrementalControlRoleWalV2::open(&path).expect("writer");
    writer.set_now_ms(/*now_ms*/ 20).expect("clock");
    writer
        .activate_generation(
            StableId::new("cell.control").expect("cell"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("generation");
    let mut sizes = Vec::new();
    for n in 0..24 {
        let before = fs::metadata(&path).expect("file").len();
        writer
            .prepare(request(&format!("operation-{n}")))
            .expect("prepare");
        sizes.push(fs::metadata(&path).expect("file").len() - before);
    }
    assert!(sizes.iter().all(|size| *size > 0 && *size < 1024));
    drop(writer);
    assert_eq!(
        IncrementalControlRoleWalV2::open(&path)
            .expect("reopen")
            .committed_operations(),
        26
    );
    let mut contents = fs::read(&path).expect("read");
    let last = contents.len() - 1;
    contents[last] ^= 0x80;
    fs::write(&path, contents).expect("tamper");
    assert!(matches!(
        IncrementalControlRoleWalV2::open(&path),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    fs::remove_file(&path).expect("remove");
    fs::remove_file(path.with_extension("control.writer.lock")).expect("remove lock");
}
