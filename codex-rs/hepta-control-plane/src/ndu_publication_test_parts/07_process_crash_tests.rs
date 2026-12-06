
#[cfg(unix)]
#[test]
fn abrupt_process_exit_after_control_begin_fences_recovery() {
    use std::io::Write as _;
    use std::path::PathBuf;
    use std::process::Command;

    // Run the genuine fsync-backed original Control owner in a separate
    // process. No simulated in-memory panic or manually fabricated B row can
    // substitute for a process exit after Begin but before the Control C.
    // The external "effect" here is only a durable test-owned marker file:
    // it is NOT a serving CNS operation or independent runtime signature.
    const CHILD_WAL: &str = "HEPTA_PRIVATE_CONTROL_BEGIN_EXIT_TEST_WAL";
    const CHILD_EFFECT: &str = "HEPTA_PRIVATE_CONTROL_BEGIN_EXIT_TEST_EFFECT";
    const EFFECT_BYTES: &[u8] = b"test-only-external-effect-after-control-begin";

    if let Some(child_wal) = std::env::var_os(CHILD_WAL) {
        let wal = PathBuf::from(child_wal);
        let effect =
            PathBuf::from(std::env::var_os(CHILD_EFFECT).expect("private child effect path"));
        let frozen = snapshot(3);
        let owner = NduPublicationOwnerV1::open_production(&wal, frozen.clone(), Digest32::ZERO)
            .expect("real original Control writer and fsynced G");
        // The callback runs only AFTER the authentic B has been synced by
        // the same Control owner. Terminate the process without unwinding or
        // executing a post-effect Control Commit.
        let _ = owner.publish_cutover_with_external_effect(
            &frozen,
            Digest32::ZERO,
            snapshot(4),
            Digest32::of_bytes(b"migrated-external-effect-fixture"),
            || -> Result<((), Vec<u8>), &'static str> {
                let mut marker = OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&effect)
                    .expect("original external fixture marker");
                marker
                    .write_all(EFFECT_BYTES)
                    .expect("write external effect fixture");
                marker.sync_all().expect("fsync external effect fixture");
                // Deliberately do not return a fabricated signed CNS receipt.
                // Process exit skips owner Drop and demonstrates cold replay.
                std::process::exit(77);
            },
        );
        panic!("the child must terminate before Control Commit");
    }

    let dir = private_control_dir();
    let wal = dir.path().join("actual-begin-without-commit.wal");
    let effect = dir.path().join("external-effect-fixture");
    let output = Command::new(std::env::current_exe().expect("current native test executable"))
        .arg("--exact")
        .arg("ndu_publication::tests::abrupt_process_exit_after_control_begin_fences_recovery")
        .arg("--nocapture")
        .env(CHILD_WAL, &wal)
        .env(CHILD_EFFECT, &effect)
        .output()
        .expect("execute separate original Control process");
    assert_eq!(
        output.status.code(),
        Some(77),
        "child must exit only after fsynced Begin and external fixture: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(
        std::fs::read(&effect).expect("fsynced external test effect"),
        EFFECT_BYTES
    );
    let original_bytes = std::fs::read(&wal).expect("real fsynced original Control WAL");
    let original = std::str::from_utf8(&original_bytes).expect("original ASCII WAL");
    assert_eq!(
        original
            .lines()
            .filter(|row| row.split('|').nth(4) == Some("G"))
            .count(),
        1,
        "one original canonical Genesis must survive process death"
    );
    assert_eq!(
        original
            .lines()
            .filter(|row| row.split('|').nth(4) == Some("B"))
            .count(),
        1,
        "exactly one original durable Control Begin is retained"
    );
    assert!(
        original
            .lines()
            .all(|row| row.split('|').nth(4) != Some("C")),
        "no Control C may be forged after a terminated runtime"
    );

    // Do not auto-reconcile an ambiguous external effect by looking at the
    // fixture marker. Neither the old nor the new generation can be promoted
    // and cold re-open must never rewrite or append an original WAL record.
    for (snapshot, checkpoint) in [
        (snapshot(3), Digest32::ZERO),
        (
            snapshot(4),
            Digest32::of_bytes(b"migrated-external-effect-fixture"),
        ),
    ] {
        assert!(matches!(
            NduPublicationOwnerV1::open_production(&wal, snapshot, checkpoint),
            Err(NduPublicationErrorV1::Indeterminate)
        ));
        assert_eq!(
            std::fs::read(&wal).expect("original quarantined WAL after failed reopen"),
            original_bytes,
            "a cold start must never erase an orphan original Begin"
        );
        assert_eq!(
            std::fs::read(&effect).expect("external effect is never reissued"),
            EFFECT_BYTES
        );
    }
}

#[cfg(unix)]
#[test]
fn sigkill_after_control_begin_without_commit_keeps_original_wal_quarantined() {
    use std::io::Write as _;
    use std::os::unix::process::ExitStatusExt as _;
    use std::path::PathBuf;
    use std::process::Command;
    use std::process::Stdio;
    use std::time::Duration;
    use std::time::Instant;

    const CHILD_WAL: &str = "HEPTA_ORIGINAL_CONTROL_SIGKILL_CHILD_WAL";
    const CHILD_EFFECT: &str = "HEPTA_ORIGINAL_CONTROL_SIGKILL_CHILD_EFFECT";
    const CHILD_READY: &str = "HEPTA_ORIGINAL_CONTROL_SIGKILL_CHILD_READY";
    const EFFECT_BYTES: &[u8] = b"test-only-fsynced-external-effect-sigkill";
    const READY_BYTES: &[u8] = b"ready-after-original-effect-fsync";

    if let Some(original_wal) = std::env::var_os(CHILD_WAL) {
        let wal = PathBuf::from(original_wal);
        let effect_source = std::env::var_os(CHILD_EFFECT).expect("private child effect path");
        let ready_source = std::env::var_os(CHILD_READY).expect("private child ready path");
        let effect = PathBuf::from(effect_source);
        let ready = PathBuf::from(ready_source);
        let old = snapshot(3);
        let owner = NduPublicationOwnerV1::open_production(&wal, old.clone(), Digest32::ZERO)
            .expect("independent original Control child owner");
        let _ = owner.publish_cutover_with_external_effect(
            &old,
            Digest32::ZERO,
            snapshot(4),
            Digest32::of_bytes(b"migrated-sigkill-fixture"),
            || -> Result<((), Vec<u8>), &'static str> {
                // Runs only after the original B is fsynced by Control.
                // The external marker is NOT a real CNS runtime receipt.
                let mut marker = OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&effect)
                    .expect("create test-only external effect");
                marker
                    .write_all(EFFECT_BYTES)
                    .expect("write original effect");
                marker.sync_all().expect("fsync external fixture");
                let parent = effect.parent().expect("private effect parent");
                std::fs::File::open(parent)
                    .expect("reopen private parent directory")
                    .sync_all()
                    .expect("fsync private parent entry");
                // Readiness is created after the durable test-only effect.
                let mut signal = OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&ready)
                    .expect("ready after original effect");
                signal.write_all(READY_BYTES).expect("write readiness");
                signal.sync_all().expect("fsync readiness");
                loop {
                    std::thread::park();
                }
            },
        );
        panic!("SIGKILL must prevent a post-effect Control C");
    }

    let dir = private_control_dir();
    let wal = dir.path().join("sigkill-original-control.wal");
    let effect = dir.path().join("sigkill-fixture-effect");
    let ready = dir.path().join("sigkill-ready-after-effect");
    let executable = std::env::current_exe().expect("exact native test executable");
    let mut child = Command::new(executable)
        .arg("--exact")
        .arg(concat!(
            "ndu_publication::tests::",
            "sigkill_after_control_begin_without_commit_keeps_original_wal_quarantined",
        ))
        .arg("--nocapture")
        .env(CHILD_WAL, &wal)
        .env(CHILD_EFFECT, &effect)
        .env(CHILD_READY, &ready)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("spawn real independent Control actor");

    let started = Instant::now();
    loop {
        if std::fs::read(&ready).ok().as_deref() == Some(READY_BYTES) {
            break;
        }
        if let Some(status) = child.try_wait().expect("poll child status") {
            panic!("Control actor exited before SIGKILL: {status}");
        }
        if started.elapsed() >= Duration::from_secs(20) {
            let _ = child.kill();
            let _ = child.wait();
            panic!("no fsynced external readiness before bounded deadline");
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    child
        .kill()
        .expect("deliver actual SIGKILL to original Control");
    let status = child.wait().expect("reap original Control process");
    assert_eq!(
        status.signal(),
        Some(9),
        "child must be terminated by SIGKILL, not a clean process exit"
    );
    assert_eq!(
        std::fs::read(&effect).expect("original external fixture bytes"),
        EFFECT_BYTES
    );
    let original_bytes = std::fs::read(&wal).expect("original fsynced WAL");
    let original = std::str::from_utf8(&original_bytes).expect("ASCII WAL");
    let rows = original.lines().collect::<Vec<_>>();
    let event_count = |kind: &str| {
        rows.iter()
            .filter(|row| row.split('|').nth(4) == Some(kind))
            .count()
    };
    assert_eq!(event_count("G"), 1, "one original Genesis");
    assert_eq!(event_count("B"), 1, "one durable pre-effect Begin");
    assert_eq!(event_count("C"), 0, "no post-SIGKILL Commit");

    // The separate Control process was killed *after* the original Begin
    // was fsynced. The forensic port may describe that original uncertainty,
    // but cannot adopt the external test marker as a signed CNS Commit.
    let marker_path = wal.with_file_name("sigkill-original-control.wal.owner-lock");
    let original_marker = std::fs::read(&marker_path).expect("original pinned writer marker");
    let inspected = NduPublicationOwnerV1::inspect_original_pending_begin_v1(
        &wal,
        &snapshot(3),
        Digest32::ZERO,
    )
    .expect("read-only original Control Begin after real SIGKILL");
    assert_eq!(
        inspected.predecessor_semantic_digest,
        snapshot(3).semantic_digest().unwrap()
    );
    assert_eq!(
        inspected.successor_semantic_digest,
        snapshot(4).semantic_digest().unwrap()
    );
    assert_eq!(inspected.previous_checkpoint, Digest32::ZERO);
    assert_eq!(
        inspected.migrated_checkpoint,
        Digest32::of_bytes(b"migrated-sigkill-fixture")
    );
    assert_eq!(inspected.sequence, 2, "one Genesis plus one fsynced Begin");
    assert_eq!(inspected.wal_bytes, original_bytes.len() as u64);
    assert!(!inspected.head.is_zero());
    assert_eq!(
        std::fs::read(&wal).expect("original WAL after read-only inspection"),
        original_bytes,
    );
    assert_eq!(
        std::fs::read(&marker_path).expect("original marker after inspection"),
        original_marker,
    );
    assert!(matches!(
        NduPublicationOwnerV1::inspect_original_pending_begin_v1(
            &wal,
            &snapshot(4),
            Digest32::of_bytes(b"migrated-sigkill-fixture"),
        ),
        Err(NduPublicationErrorV1::Indeterminate)
    ));

    for (frozen, checkpoint) in [
        (snapshot(3), Digest32::ZERO),
        (snapshot(4), Digest32::of_bytes(b"migrated-sigkill-fixture")),
    ] {
        assert!(matches!(
            NduPublicationOwnerV1::open_production(&wal, frozen, checkpoint),
            Err(NduPublicationErrorV1::Indeterminate)
        ));
        assert_eq!(
            std::fs::read(&wal).expect("original WAL after denied reopen"),
            original_bytes,
            "neither generation may append, retry or reset an orphan Begin"
        );
        assert_eq!(
            std::fs::read(&effect).expect("effect never replayed"),
            EFFECT_BYTES
        );
    }
}

#[cfg(not(unix))]
#[test]
fn unsupported_platform_denies_frontier_owner() {
    assert!(matches!(
        NduPublicationOwnerV1::open_production(
            Path::new("control.wal"),
            snapshot(3),
            Digest32::ZERO,
        ),
        Err(NduPublicationErrorV1::Unsupported)
    ));
}
