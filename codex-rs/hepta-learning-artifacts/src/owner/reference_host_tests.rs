//! Actual host, owner files and signed requests; no transport/provider fiction.

use super::*;
use crate::owner::*;
use std::collections::BTreeSet;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;

#[path = "reference_host_support.rs"]
mod support;
use support::*;

#[test]
fn current_grants_fence_old_generation_writes_and_exact_receipt_reads() {
    for boundary in ["permission", "revoked", "removed", "rotated"] {
        let directory = TestDir::new();
        let clock = Arc::new(Clock(AtomicU64::new(20)));
        let host =
            LearningArtifactReferenceHostV1::open_with_clock(bootstrap(&directory), clock.clone())
                .fixture("host");
        let old_status = request(
            "old-status",
            ArtifactOwnerActionV1::Status,
            Vec::new(),
            20,
            1,
        );
        let stored = host
            .handle(old_status.clone(), 20)
            .fixture("initial actual status");
        assert!(!stored.replayed);
        let mut grant = operator_grant();
        grant.allowed_actions = BTreeSet::from([ArtifactOwnerActionV1::Status]);
        if boundary == "revoked" {
            grant.revoked_at = Some(21);
        }
        if boundary == "rotated" {
            grant.verifying_key = SigningKey::from_bytes(&[43; 32]).verifying_key().to_bytes();
        }
        write_authz(
            &directory,
            2,
            &grants((boundary != "removed").then_some(grant)),
        );
        clock.0.store(22, Ordering::Release);
        let reload = admin_request("reload", ArtifactOwnerActionV1::ReloadAuthz, 22, 1);
        let result = host.handle(reload, 22).fixture("authenticated reload");
        assert!(String::from_utf8_lossy(&result.response).contains("\"generation\":2"));
        assert_eq!(host.metrics().authz_reloads, 1);
        let write = request(
            "stale-shutdown",
            ArtifactOwnerActionV1::Shutdown,
            Vec::new(),
            20,
            1,
        );
        assert!(
            host.handle(write, 22).is_err(),
            "{boundary} retained write authority"
        );
        assert!(!directory.0.join("store/writer/DRAIN.v1").exists());
        assert!(
            !directory
                .0
                .join("store/host/requests/stale-shutdown.prepared")
                .exists()
        );
        let read = host.handle(old_status, 22);
        if boundary == "permission" {
            let read = read.fixture("current read grant permits only exact existing terminal");
            assert!(read.replayed);
            assert_eq!(read.response, stored.response);
            let missing = request(
                "old-missing",
                ArtifactOwnerActionV1::Status,
                Vec::new(),
                20,
                1,
            );
            assert!(host.handle(missing, 22).is_err());
            assert!(
                !directory
                    .0
                    .join("store/host/requests/old-missing.prepared")
                    .exists()
            );
        } else {
            assert!(
                read.is_err(),
                "{boundary} retained historical authentication"
            );
        }
    }
}

#[test]
fn not_yet_valid_current_grant_cannot_use_request_clock_skew() {
    let directory = TestDir::new();
    let mut bootstrap = bootstrap(&directory);
    let mut grant = operator_grant();
    grant.valid_from = 24;
    bootstrap.keyring = ArtifactOwnerKeyringV1::new(1, grants(Some(grant))).fixture("future grant");
    let host = LearningArtifactReferenceHostV1::open_with_clock(
        bootstrap,
        Arc::new(Clock(AtomicU64::new(20))),
    )
    .fixture("host");
    let future = request(
        "future-grant",
        ArtifactOwnerActionV1::Shutdown,
        Vec::new(),
        24,
        1,
    );
    assert!(host.handle(future, 20).is_err());
    assert!(!directory.0.join("store/writer/DRAIN.v1").exists());
    assert!(
        !directory
            .0
            .join("store/host/requests/future-grant.prepared")
            .exists()
    );
}

struct AdvanceAfterPrepared {
    inner: FsOwnerDurableStoreV1,
    clock: Arc<Clock>,
    advanced: AtomicBool,
}
impl OwnerDurableStoreV1 for AdvanceAfterPrepared {
    fn root(&self) -> &Path {
        self.inner.root()
    }
    fn ensure_directory(&self, path: &Path) -> Result<(), OwnerJournalError> {
        self.inner.ensure_directory(path)
    }
    fn write_new(&self, path: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.write_new(path, bytes)?;
        if path == Path::new("host/requests/expired-after-prepare.prepared") {
            self.clock.0.store(100, Ordering::Release);
            self.advanced.store(true, Ordering::Release);
        }
        Ok(())
    }
    fn read_optional(
        &self,
        path: &Path,
        maximum: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        self.inner.read_optional(path, maximum)
    }
    fn sync_exact(&self, path: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.sync_exact(path, bytes)
    }
}

#[test]
fn expiry_after_real_journal_io_prevents_shutdown_effect() {
    let directory = TestDir::new();
    let bootstrap = bootstrap(&directory);
    let clock = Arc::new(Clock(AtomicU64::new(20)));
    let store = Arc::new(AdvanceAfterPrepared {
        inner: FsOwnerDurableStoreV1::open(&bootstrap.runtime.service.root)
            .fixture("actual durable journal"),
        clock: clock.clone(),
        advanced: AtomicBool::new(false),
    });
    let host =
        LearningArtifactReferenceHostV1::open_with_clock_and_store(bootstrap, clock, store.clone())
            .fixture("host");
    assert!(
        host.handle(
            request(
                "expired-after-prepare",
                ArtifactOwnerActionV1::Shutdown,
                Vec::new(),
                20,
                1
            ),
            20
        )
        .is_err()
    );
    assert!(store.advanced.load(Ordering::Acquire));
    assert!(
        directory
            .0
            .join("store/host/requests/expired-after-prepare.prepared")
            .is_file()
    );
    assert!(!directory.0.join("store/writer/DRAIN.v1").exists());
    assert!(!host.shutdown_requested());
}

#[test]
fn readiness_rechecks_live_service_lease_after_host_startup() {
    let directory = TestDir::new();
    let clock = Arc::new(Clock(AtomicU64::new(20)));
    let host =
        LearningArtifactReferenceHostV1::open_with_clock(bootstrap(&directory), clock.clone())
            .fixture("host");
    assert_eq!(
        host.status(20, "before expiry")
            .fixture("ready status")
            .phase,
        ArtifactOwnerRuntimePhaseV1::Ready
    );
    clock.0.store(1001, Ordering::Release);
    let result = host
        .handle(
            request(
                "expired-writer-readiness",
                ArtifactOwnerActionV1::Ready,
                Vec::new(),
                1001,
                1,
            ),
            1001,
        )
        .fixture("current authenticated readiness");
    assert!(String::from_utf8_lossy(&result.response).contains("\"ready\":false"));
    assert_eq!(
        host.status(20, "caller sample cannot roll time back")
            .fixture("fresh status")
            .phase,
        ArtifactOwnerRuntimePhaseV1::Failed
    );
}

#[path = "reference_host_concurrency_tests.rs"]
mod concurrency;
#[path = "reference_host_drain_tests.rs"]
mod drain;
#[path = "reference_host_journal_tests.rs"]
mod journal;

#[path = "reference_host_restore_tests.rs"]
mod restore;
