//! Actual pools, worker handles and filesystem fences exercise admission.

use super::*;
use crate::CognitiveStore;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use pretty_assertions::assert_eq;
use sqlx::ConnectOptions;
use sqlx::Connection;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteConnectOptions;
use std::time::Duration;

struct Fixture {
    directory: tempfile::TempDir,
    store: CognitiveStore,
    provider: SqliteProvider,
}

impl Fixture {
    async fn new() -> Self {
        let directory = tempfile::tempdir().expect("private provider fixture");
        let store = CognitiveStore::open(&layout(&directory, &agent_id(229)))
            .await
            .expect("actual Cognitive SQLx store");
        let provider = store
            .provider
            .clone()
            .expect("registered production factory");
        Self {
            directory,
            store,
            provider,
        }
    }

    async fn reopen(&self) -> Result<CognitiveStore, super::super::CognitiveStoreError> {
        CognitiveStore::open(&layout(&self.directory, &agent_id(229))).await
    }

    async fn close_pool(&self) {
        self.store.pool.close().await;
        self.provider
            .wait_closed(Duration::from_secs(5))
            .await
            .expect("physical worker closes");
    }
}

#[expect(
    clippy::disallowed_methods,
    reason = "The controlled lifecycle fixtures reopen original cloned SQLx options to verify that the real connection observer refuses them before SQLite opens."
)]
async fn connect(options: &SqliteConnectOptions) -> Result<SqliteConnection, Error> {
    options.connect().await
}

#[tokio::test]
async fn cloned_factory_is_disabled_during_and_after_native_admission() {
    let fixture = Fixture::new().await;
    let options = fixture.store.pool.connect_options().as_ref().clone();
    let mut native = fixture
        .provider
        .reserve_native()
        .expect("freeze factory and admission");
    fixture.close_pool().await;
    native
        .admit_after_closes()
        .expect("all real handles acknowledged closed");
    assert!(connect(&options).await.is_err());
    assert!(fixture.reopen().await.is_err());
    native
        .acknowledge_closed()
        .expect("explicit native cleanup acknowledgement");
    assert!(connect(&options).await.is_err());
    fixture
        .reopen()
        .await
        .expect("new factory after completed handoff")
        .close()
        .await;
}

#[tokio::test]
async fn another_registered_pool_prevents_native_reservation() {
    let fixture = Fixture::new().await;
    let second = fixture
        .reopen()
        .await
        .expect("ordinary SQLx providers may coexist");
    let options = second.pool.connect_options().as_ref().clone();
    let second_provider = second.provider.clone().expect("independent provider");
    assert!(fixture.provider.reserve_native().is_err());
    second.close().await;
    second_provider
        .wait_closed(Duration::from_secs(5))
        .await
        .expect("second pool physical close");
    assert!(connect(&options).await.is_err());
    let mut native = fixture
        .provider
        .reserve_native()
        .expect("disabled and physically closed peer");
    fixture.close_pool().await;
    native
        .admit_after_closes()
        .expect("no other registered handles");
    native
        .acknowledge_closed()
        .expect("release completed admission");
}

#[tokio::test]
async fn detached_handle_survives_pool_close_and_blocks_handoff() {
    let fixture = Fixture::new().await;
    let detached = fixture
        .store
        .pool
        .acquire()
        .await
        .expect("actual checked-out connection")
        .detach();
    let mut native = fixture
        .provider
        .reserve_native()
        .expect("freeze all factory clones");
    fixture.store.pool.close().await;
    assert!(native.admit_after_closes().is_err());
    assert!(fixture.reopen().await.is_err());
    detached
        .close()
        .await
        .expect("original detached close result");
    fixture
        .provider
        .wait_closed(Duration::from_secs(5))
        .await
        .expect("detached physical ACK");
    native
        .admit_after_closes()
        .expect("only actual ACK releases outstanding handle");
    native
        .acknowledge_closed()
        .expect("native cleanup acknowledged");
}

#[tokio::test]
async fn borrowed_connection_keeps_activity_after_close_future_is_dropped() {
    let fixture = Fixture::new().await;
    let borrowed = fixture
        .store
        .pool
        .acquire()
        .await
        .expect("actual borrowed connection");
    let mut native = fixture
        .provider
        .reserve_native()
        .expect("reserve admission");
    assert!(
        tokio::time::timeout(Duration::from_millis(50), fixture.store.pool.close())
            .await
            .is_err()
    );
    assert!(native.admit_after_closes().is_err());
    borrowed
        .close()
        .await
        .expect("original borrowed close result");
    fixture.close_pool().await;
    native
        .admit_after_closes()
        .expect("physical close precedes native admission");
    native
        .acknowledge_closed()
        .expect("completed native admission");
}

#[tokio::test]
async fn lost_reservation_retains_fences_after_sqlx_handles_close() {
    let fixture = Fixture::new().await;
    let options = fixture.store.pool.connect_options().as_ref().clone();
    {
        let _lost_reservation = fixture
            .provider
            .reserve_native()
            .expect("synchronous admission reservation");
    }
    fixture.close_pool().await;
    assert!(connect(&options).await.is_err());
    assert!(fixture.reopen().await.is_err());
    assert!(ColdAdmission::acquire(fixture.store.path()).is_err());
    let activity =
        open_fence(fixture.store.path(), Fence::Activity).expect("actual activity fence");
    assert!(activity.try_lock().is_err());
}

#[tokio::test]
async fn cold_file_scope_prevents_factory_reconnect_without_writing_source() {
    let fixture = Fixture::new().await;
    let options = fixture.store.pool.connect_options().as_ref().clone();
    assert!(ColdAdmission::acquire(fixture.store.path()).is_err());
    fixture.close_pool().await;
    let before = std::fs::read(fixture.store.path()).expect("closed source bytes");
    let admission = ColdAdmission::acquire(fixture.store.path()).expect("no physical handles");
    let source = File::open(fixture.store.path()).expect("actual cold source descriptor");
    assert!(connect(&options).await.is_err());
    assert!(fixture.provider.reserve_native().is_err());
    drop(source);
    drop(admission);
    let connection = connect(&options)
        .await
        .expect("factory resumes only after source FD close");
    connection.close().await.expect("original physical close");
    assert_eq!(
        std::fs::read(fixture.store.path()).expect("source readback"),
        before
    );
}

#[tokio::test]
async fn filename_and_uri_redirects_are_refused_before_creation() {
    let fixture = Fixture::new().await;
    let options = fixture.store.pool.connect_options().as_ref().clone();
    let other = fixture.directory.path().join("redirected.sqlite3");
    assert!(connect(&options.clone().filename(&other)).await.is_err());
    assert!(!other.exists());
    assert!(connect(&options.immutable(true)).await.is_err());
    fixture.close_pool().await;
}

#[cfg(unix)]
#[tokio::test]
async fn symlinks_and_hardlinks_do_not_bypass_same_inode_admission() {
    let fixture = Fixture::new().await;
    let alias = fixture.directory.path().join("alias.sqlite3");
    std::os::unix::fs::symlink(fixture.store.path(), &alias).expect("actual symlink alias");
    assert!(ColdAdmission::acquire(&alias).is_err());
    std::fs::remove_file(&alias).expect("remove fixture alias");
    std::fs::hard_link(fixture.store.path(), &alias).expect("actual same-inode hardlink");
    assert!(ColdAdmission::acquire(&alias).is_err());
    assert!(fixture.provider.reserve_native().is_err());
    std::fs::remove_file(alias).expect("restore single-link source");
    fixture.close_pool().await;
}

#[tokio::test]
async fn ordinary_store_drop_keeps_recovery_fence_for_detached_connection() {
    let fixture = Fixture::new().await;
    let root = fixture
        .store
        .path()
        .parent()
        .expect("database parent")
        .to_owned();
    let detached = fixture
        .store
        .pool
        .acquire()
        .await
        .expect("borrow actual connection")
        .detach();
    drop(fixture.store);
    drop(fixture.provider);
    assert!(CognitiveStoreOpenGuard::acquire_exclusive(&root).is_err());
    detached
        .close()
        .await
        .expect("actual detached handle close");
    tokio::time::timeout(Duration::from_secs(5), async {
        loop {
            if let Ok(recovery) = CognitiveStoreOpenGuard::acquire_exclusive(&root) {
                drop(recovery);
                break;
            }
            tokio::time::sleep(Duration::from_millis(1)).await;
        }
    })
    .await
    .expect("recovery becomes available after all actual worker closes");
}

#[tokio::test]
async fn cross_process_provider_lease_and_native_gate_are_both_enforced() {
    const ROLE: &str = "HEPTA_MEMORY_PROVIDER_PROBE_ROLE";
    const DATABASE: &str = "HEPTA_MEMORY_PROVIDER_PROBE_DATABASE";
    const READY: &str = "HEPTA_MEMORY_PROVIDER_PROBE_READY";
    const RELEASE: &str = "HEPTA_MEMORY_PROVIDER_PROBE_RELEASE";
    const TEST: &str = "cognitive_store::provider::tests::cross_process_provider_lease_and_native_gate_are_both_enforced";
    if let Some(role) = std::env::var_os(ROLE) {
        let path = PathBuf::from(std::env::var_os(DATABASE).expect("parent database"));
        let recovery = CognitiveStoreOpenGuard::acquire_shared(path.parent().expect("parent"))
            .expect("actual shared recovery fence");
        let provider = SqliteProvider::register(&path, recovery);
        if role == "denied" {
            assert!(
                provider.is_err(),
                "native admission must exclude a different process"
            );
            return;
        }
        assert_eq!(role, "hold");
        let provider = provider.expect("different process registers an actual SQLx provider");
        let connection = connect(
            &SqliteConnectOptions::new()
                .filename(&path)
                .connection_observer(provider.observer()),
        )
        .await
        .expect("actual child SQLite handle");
        std::fs::write(std::env::var_os(READY).expect("ready path"), b"opened")
            .expect("publish only after actual open");
        let release = PathBuf::from(std::env::var_os(RELEASE).expect("release path"));
        let released = tokio::time::timeout(Duration::from_secs(5), async {
            while !release.exists() {
                tokio::time::sleep(Duration::from_millis(5)).await;
            }
        })
        .await
        .is_ok();
        connection
            .close()
            .await
            .expect("original child physical close result");
        provider.disable();
        assert!(
            released,
            "parent must release its controlled child before the deadline"
        );
        return;
    }

    struct ChildRelease(PathBuf);
    impl Drop for ChildRelease {
        fn drop(&mut self) {
            // A failed parent assertion still lets the real child close normally.
            let _ = std::fs::write(&self.0, b"release");
        }
    }
    let fixture = Fixture::new().await;
    let ready = fixture.directory.path().join("provider-child-ready");
    let release = ChildRelease(fixture.directory.path().join("provider-child-release"));
    let executable = std::env::current_exe().expect("same actual test ELF");
    let mut child = std::process::Command::new(&executable)
        .args(["--exact", TEST, "--nocapture"])
        .env(ROLE, "hold")
        .env(DATABASE, fixture.store.path())
        .env(READY, &ready)
        .env(RELEASE, &release.0)
        .spawn()
        .expect("actual child provider process");
    tokio::time::timeout(Duration::from_secs(5), async {
        while !ready.exists() {
            assert!(
                child.try_wait().expect("child status").is_none(),
                "child failed before ready"
            );
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    })
    .await
    .expect("child opened a registered physical SQLite handle");
    let mut native = fixture
        .provider
        .reserve_native()
        .expect("freeze cross-process admission");
    fixture.close_pool().await;
    assert!(
        native.admit_after_closes().is_err(),
        "foreign activity SH lease must prevent EX admission"
    );
    drop(release);
    assert!(child.wait().expect("join original child").success());
    native
        .admit_after_closes()
        .expect("foreign actual close and lease release precede EX admission");
    let denied = std::process::Command::new(executable)
        .args(["--exact", TEST, "--nocapture"])
        .env(ROLE, "denied")
        .env(DATABASE, fixture.store.path())
        .output()
        .expect("cross-process admission probe");
    assert!(denied.status.success(), "{denied:?}");
    native
        .acknowledge_closed()
        .expect("completed native cleanup");
}
