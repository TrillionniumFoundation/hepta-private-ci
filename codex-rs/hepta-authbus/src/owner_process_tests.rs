#![allow(clippy::expect_used)]

use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::os::unix::process::ExitStatusExt;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::AuthBusAuthorityOwner;
use super::writer_lock_path;
use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityWorker;
use crate::AuthBusAuthorityWorkerConfig;
use crate::ownership_test_support::Fixture;
use crate::ownership_test_support::OWNER_ID;

const PROBE_CASE: &str = "owner::process_tests::child_probes_actual_owner";
const HOLD_CASE: &str = "owner::process_tests::owner_child_process_holds_both_leases";
const COMPLETED: &str = "authbus-owner-process-probe-completed";
const PROBE_DEADLINE: Duration = Duration::from_secs(/*secs*/ 10);
const CHILD_OUTPUT_LIMIT: u64 = 32 * 1024;

struct ChildGuard {
    child: Child,
}

impl Drop for ChildGuard {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn spawn_child(fixture: &Fixture, case: &str, mode: &str) -> ChildGuard {
    let child = Command::new(std::env::current_exe().expect("test executable"))
        .args(["--exact", case, "--nocapture"])
        .env("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_MODE", mode)
        .env("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_DATABASE", &fixture.database)
        .env(
            "HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_CHECKPOINT",
            &fixture.checkpoint,
        )
        .env(
            "HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_MARKER",
            fixture.root.path().join("owner-ready"),
        )
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn exact owner child");
    ChildGuard { child }
}

fn child_output(child: &mut Child) -> (String, String) {
    let mut stdout = String::new();
    let mut stderr = String::new();
    child
        .stdout
        .take()
        .expect("child stdout")
        .take(CHILD_OUTPUT_LIMIT + 1)
        .read_to_string(&mut stdout)
        .expect("bounded stdout");
    child
        .stderr
        .take()
        .expect("child stderr")
        .take(CHILD_OUTPUT_LIMIT + 1)
        .read_to_string(&mut stderr)
        .expect("bounded stderr");
    assert!(stdout.len() as u64 <= CHILD_OUTPUT_LIMIT);
    assert!(stderr.len() as u64 <= CHILD_OUTPUT_LIMIT);
    (stdout, stderr)
}

fn probe(fixture: &Fixture, expected_blocked: bool) {
    let mut child = spawn_child(
        fixture,
        PROBE_CASE,
        if expected_blocked { "blocked" } else { "open" },
    );
    let deadline = Instant::now() + PROBE_DEADLINE;
    let status = loop {
        if let Some(status) = child.child.try_wait().expect("poll probe") {
            break status;
        }
        assert!(
            Instant::now() < deadline,
            "owner probe exceeded original ten second deadline"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    };
    let (stdout, stderr) = child_output(&mut child.child);
    assert!(
        status.success(),
        "owner probe failed: stdout={stdout} stderr={stderr}"
    );
    assert!(
        stdout.contains("running 1 test"),
        "exact child selector matched no test"
    );
    assert!(
        stdout.contains(COMPLETED),
        "selected child did not finish its owner assertions"
    );
}

fn child_paths() -> (PathBuf, PathBuf) {
    (
        PathBuf::from(
            std::env::var_os("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_DATABASE").expect("child database"),
        ),
        PathBuf::from(
            std::env::var_os("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_CHECKPOINT")
                .expect("child checkpoint"),
        ),
    )
}

#[tokio::test]
async fn live_worker_retains_owner_after_original_handle_is_dropped() {
    let fixture = Fixture::new();
    let owner = Arc::new(fixture.bootstrap().await);
    let weak = Arc::downgrade(&owner);
    let worker =
        AuthBusAuthorityWorker::new(Arc::clone(&owner), AuthBusAuthorityWorkerConfig::default())
            .expect("worker");
    drop(owner);
    assert!(weak.upgrade().is_some());
    assert!(matches!(
        AuthBusAuthorityOwner::open(&fixture.database, fixture.checkpoint.clone(), OWNER_ID).await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    probe(&fixture, /*expected_blocked*/ true);
    drop(worker);
    fixture
        .reopen()
        .await
        .close()
        .await
        .expect("replacement close");
    probe(&fixture, /*expected_blocked*/ false);
}

#[tokio::test]
async fn retained_host_keeps_process_exclusion_until_closed_and_dropped() {
    let fixture = Fixture::new();
    let owner = fixture.bootstrap().await;
    let retained = Arc::clone(&owner.host);
    drop(owner);
    // The lower-level host is private; retaining this existing capability
    // must retain both current writer leases without reopening a public pool.
    probe(&fixture, /*expected_blocked*/ true);
    retained.close().await;
    drop(retained);
    probe(&fixture, /*expected_blocked*/ false);
}

#[tokio::test]
async fn bootstrap_requires_both_state_domains_to_be_new() {
    let fixture = Fixture::new();
    std::fs::write(&fixture.database, b"preexisting").expect("preexisting database");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(
            &fixture.database,
            fixture.checkpoint.clone(),
            OWNER_ID
        )
        .await,
        Err(AuthBusAuthorityError::AlreadyExists)
    ));
    assert_eq!(
        std::fs::read(&fixture.database).expect("unchanged database"),
        b"preexisting"
    );
    std::fs::remove_file(&fixture.database).expect("remove own database fixture");
    std::fs::write(&fixture.checkpoint, b"preexisting").expect("preexisting checkpoint");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(
            &fixture.database,
            fixture.checkpoint.clone(),
            OWNER_ID
        )
        .await,
        Err(AuthBusAuthorityError::AlreadyExists)
    ));
    assert_eq!(
        std::fs::read(&fixture.checkpoint).expect("unchanged checkpoint"),
        b"preexisting"
    );
    assert!(!fixture.database.exists());
}

#[tokio::test]
async fn duplicate_open_keeps_both_leases_and_real_process_exclusion() {
    let fixture = Fixture::new();
    let first = fixture.bootstrap().await;
    let before = [
        std::fs::read(writer_lock_path(&fixture.database).expect("database lease"))
            .expect("database witness"),
        std::fs::read(writer_lock_path(&fixture.checkpoint).expect("checkpoint lease"))
            .expect("checkpoint witness"),
    ];
    for _ in 0..3 {
        assert!(matches!(
            AuthBusAuthorityOwner::open(&fixture.database, fixture.checkpoint.clone(), OWNER_ID)
                .await,
            Err(AuthBusAuthorityError::WriterLeaseHeld)
        ));
    }
    assert_eq!(
        [
            std::fs::read(writer_lock_path(&fixture.database).expect("database lease"))
                .expect("database witness"),
            std::fs::read(writer_lock_path(&fixture.checkpoint).expect("checkpoint lease"))
                .expect("checkpoint witness"),
        ],
        before,
    );
    probe(&fixture, /*expected_blocked*/ true);
    first.close().await.expect("close same writer");
    probe(&fixture, /*expected_blocked*/ false);
}

#[tokio::test]
async fn failed_second_lease_acquisition_releases_only_the_first_owned_file() {
    let fixture = Fixture::new();
    fixture
        .bootstrap()
        .await
        .close()
        .await
        .expect("initial close");
    let database_lock = writer_lock_path(&fixture.database).expect("database lease");
    let checkpoint_lock = writer_lock_path(&fixture.checkpoint).expect("checkpoint lease");
    std::fs::write(&checkpoint_lock, b"preexisting unrelated witness").expect("fixture witness");
    assert!(matches!(
        AuthBusAuthorityOwner::open(&fixture.database, fixture.checkpoint.clone(), OWNER_ID).await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    assert!(!database_lock.exists());
    assert_eq!(
        std::fs::read(&checkpoint_lock).expect("retained unrelated witness"),
        b"preexisting unrelated witness"
    );
    // This is the exact test-owned file, not stale-owner recovery in production.
    std::fs::remove_file(&checkpoint_lock).expect("remove own fixture witness");
    let owner = fixture.reopen().await;
    probe(&fixture, /*expected_blocked*/ true);
    owner.close().await.expect("close");
}

#[tokio::test]
async fn child_probes_actual_owner() {
    let Some(mode) = std::env::var_os("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_MODE") else {
        return;
    };
    let (database, checkpoint) = child_paths();
    let result = AuthBusAuthorityOwner::open(&database, checkpoint, OWNER_ID).await;
    if mode == "blocked" {
        assert!(matches!(
            result,
            Err(AuthBusAuthorityError::WriterLeaseHeld)
        ));
    } else {
        assert_eq!(mode, "open");
        assert!(result.is_ok(), "released owner must be available");
        result
            .expect("opened owner")
            .close()
            .await
            .expect("child orderly close");
    }
    println!("{COMPLETED}");
}

#[tokio::test]
async fn kill_nine_preserves_stale_witnesses_until_explicit_fixture_recovery() {
    let fixture = Fixture::new();
    fixture
        .bootstrap()
        .await
        .close()
        .await
        .expect("initial close");
    let marker = fixture.root.path().join("owner-ready");
    let mut child = spawn_child(&fixture, HOLD_CASE, "hold");
    for _ in 0..100 {
        if marker.exists() {
            break;
        }
        std::thread::sleep(Duration::from_millis(/*millis*/ 50));
    }
    assert!(marker.exists(), "child did not acquire both owner leases");
    assert!(matches!(
        AuthBusAuthorityOwner::open(&fixture.database, fixture.checkpoint.clone(), OWNER_ID).await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    let child_pid = child.child.id();
    let witnesses = [&fixture.database, &fixture.checkpoint].map(|path| {
        let path = writer_lock_path(path).expect("lease path");
        let metadata = std::fs::symlink_metadata(&path).expect("lease metadata");
        assert!(metadata.file_type().is_file());
        assert_eq!(metadata.nlink(), 1);
        assert!(metadata.len() <= 4096);
        let bytes = std::fs::read(&path).expect("bounded own lease");
        let document: serde_json::Value = serde_json::from_slice(&bytes).expect("lease document");
        assert_eq!(document["owner_id"], OWNER_ID);
        assert_eq!(document["process_id"], child_pid);
        assert_eq!(
            document["database_path_digest"],
            Digest32::of_bytes(fixture.database.as_os_str().as_encoded_bytes()).to_string(),
        );
        assert_eq!(
            document["checkpoint_path_digest"],
            Digest32::of_bytes(fixture.checkpoint.as_os_str().as_encoded_bytes()).to_string(),
        );
        (path, metadata.dev(), metadata.ino(), bytes)
    });
    let kill_status = Command::new("kill")
        .args(["-9", &child_pid.to_string()])
        .status()
        .expect("kill child");
    assert!(kill_status.success());
    let status = child.child.wait().expect("wait for exact killed child");
    assert_eq!(status.signal(), Some(9));
    let (stdout, _) = child_output(&mut child.child);
    assert!(
        stdout.contains("running 1 test"),
        "exact hold selector matched no test"
    );
    // Persistent witnesses deliberately do not inherit the retired POSIX-lock
    // auto-release policy. A killed process cannot authorize their removal.
    assert!(matches!(
        AuthBusAuthorityOwner::open(&fixture.database, fixture.checkpoint.clone(), OWNER_ID).await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    for (path, dev, ino, bytes) in witnesses {
        let metadata = std::fs::symlink_metadata(&path).expect("stale witness");
        assert_eq!((metadata.dev(), metadata.ino()), (dev, ino));
        assert_eq!(
            std::fs::read(&path).expect("unchanged stale witness"),
            bytes
        );
        // Recovery is limited to this private fixture after reaping its exact
        // child and verifying the original file identity and complete payload.
        std::fs::remove_file(&path).expect("remove exact dead-child fixture witness");
        std::fs::File::open(path.parent().expect("private parent"))
            .expect("parent")
            .sync_all()
            .expect("sync fixture recovery");
    }
    fixture
        .reopen()
        .await
        .close()
        .await
        .expect("explicit fixture recovery");
}

#[tokio::test]
async fn owner_child_process_holds_both_leases() {
    let Some(mode) = std::env::var_os("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_MODE") else {
        return;
    };
    assert_eq!(mode, "hold");
    let (database, checkpoint) = child_paths();
    let marker = PathBuf::from(
        std::env::var_os("HEPTA_AUTHBUS_DIAGNOSTIC_CHILD_MARKER").expect("child marker"),
    );
    let _owner = AuthBusAuthorityOwner::open(&database, checkpoint, OWNER_ID)
        .await
        .expect("child owner");
    std::fs::write(marker, b"ready").expect("write child marker");
    tokio::time::sleep(Duration::from_secs(/*secs*/ 60)).await;
}
