use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

use super::*;
use crate::AllocationGrant;
use crate::DurableFleetAuthorityPortV2 as FleetAuthorityPort;
use crate::DurableLeaseDispositionV1;
use crate::HostObservation;
use crate::ResourceVectorV1;

#[path = "durable_authorized_commit_tests.rs"]
mod authorized_commit;

#[derive(Debug)]
struct ManualClock(AtomicU64);

impl ManualClock {
    fn new(now_ms: u64) -> Self {
        Self(AtomicU64::new(now_ms))
    }

    fn set(&self, now_ms: u64) {
        self.0.store(now_ms, Ordering::SeqCst);
    }
}

impl AuthorityClock for ManualClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

fn host(generation: u64, observed_at_ms: u64) -> HostObservation {
    HostObservation {
        host_id: "host-one".into(),
        failure_domain_id: "rack-one".into(),
        generation,
        observed_at_ms,
        valid_until_ms: 10_000,
        capacity: ResourceVectorV1 {
            cpu_millis: 8_000,
            memory_bytes: 1 << 30,
            accelerator_millis: 0,
            concurrent_turns: 8,
            tool_processes: 32,
            turn_queue_slots: 512,
        },
    }
}

fn grant(id: &str, expires_at_ms: u64) -> AllocationGrant {
    AllocationGrant {
        allocation_id: id.into(),
        request_id: format!("request-{id}"),
        principal_id: "agent-one".into(),
        host_id: "host-one".into(),
        failure_domain_id: "rack-one".into(),
        host_generation: 1,
        authority_epoch: 7,
        lease_generation: 1,
        expires_at_ms,
        resources: ResourceVectorV1 {
            cpu_millis: 500,
            memory_bytes: 1 << 20,
            accelerator_millis: 0,
            concurrent_turns: 1,
            tool_processes: 2,
            turn_queue_slots: 16,
        },
        semantic_digest: format!("{:x}", Sha256::digest(id.as_bytes())),
        revoked: false,
    }
}

fn authority_registry(
    root: &Path,
    clock: Arc<ManualClock>,
) -> Result<AuthorityLeaseRegistry, Box<dyn std::error::Error>> {
    std::fs::create_dir_all(root)?;
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    Ok(AuthorityLeaseRegistry::open_state_dir_with_clock(
        root,
        "security-authority".into(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7)?,
        clock,
    )?)
}

fn put_lease(
    registry: &AuthorityLeaseRegistry,
    lease_id: &str,
    binding: codex_hepta_contracts::authority_lease::AuthorityLeaseBinding,
) -> Result<(), Box<dyn std::error::Error>> {
    registry.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: lease_id.into(),
            authority_epoch: 7,
            revision: 1,
            binding,
            issued_at_unix_ms: 1_000,
            expires_at_unix_ms: 8_000,
        },
        /*expected_revision*/ 0,
    )?;
    Ok(())
}

#[tokio::test]
async fn durable_grant_survives_reopen_and_revoke_releases_capacity() {
    let directory = tempfile::tempdir().expect("tempdir");
    let database = directory.path().join("supervisor.sqlite3");
    let clock = Arc::new(ManualClock::new(/*now_ms*/ 2_000));
    let store = DurableFleetStore::open_with_clock(&database, clock.clone())
        .await
        .expect("store");
    store
        .observe_host(
            &host(/*generation*/ 1, /*observed_at_ms*/ 1_500),
            "test-observer",
        )
        .await
        .expect("host");

    let registry = authority_registry(&directory.path().join("authority"), clock.clone())
        .expect("authority registry");
    let grant = grant("allocation-one", /*expires_at_ms*/ 7_000);
    put_lease(
        &registry,
        "issue-one",
        FleetAuthorityPort::binding_for_issue(&grant).expect("issue binding"),
    )
    .expect("put authority lease");
    let authority = FleetAuthorityPort::new(registry.verifier());
    let issued = store
        .issue_authorized(
            &authority,
            "issue-one",
            /*expected_authority_revision*/ 1,
            grant.clone(),
        )
        .await
        .expect("issue");
    assert_eq!(issued.grant, grant);
    assert_eq!(
        store
            .verify_use(
                "allocation-one",
                "agent-one",
                "host-one",
                /*host_generation*/ 1,
                /*expected_lease_generation*/ 1,
                &grant.semantic_digest,
            )
            .await
            .expect("permit")
            .resources,
        grant.resources
    );
    store.close().await;

    let reopened = DurableFleetStore::open_with_clock(&database, clock.clone())
        .await
        .expect("reopen");
    reopened
        .verify_use(
            "allocation-one",
            "agent-one",
            "host-one",
            /*host_generation*/ 1,
            /*expected_lease_generation*/ 1,
            &grant.semantic_digest,
        )
        .await
        .expect("persisted permit");
    put_lease(
        &registry,
        "revoke-one",
        FleetAuthorityPort::binding_for_revoke(&grant).expect("revoke binding"),
    )
    .expect("put authority lease");
    reopened
        .mutate_lease_authorized(
            &authority,
            "revoke-one",
            /*expected_authority_revision*/ 1,
            &grant,
            DurableLeaseDispositionV1::Revoke,
        )
        .await
        .expect("revoke");
    assert!(matches!(
        reopened
            .verify_use(
                "allocation-one",
                "agent-one",
                "host-one",
                /*host_generation*/ 1,
                /*expected_lease_generation*/ 2,
                &grant.semantic_digest,
            )
            .await,
        Err(DurableFleetError::Stale)
    ));
    let metrics = reopened.metrics().await.expect("metrics");
    assert_eq!(metrics.active_grants, 0);
    assert_eq!(
        metrics.host_resources[0].reserved,
        ResourceVectorV1::default()
    );
}

#[tokio::test]
async fn expiry_and_host_generation_fence_are_durable() {
    let directory = tempfile::tempdir().expect("tempdir");
    let database = directory.path().join("supervisor.sqlite3");
    let clock = Arc::new(ManualClock::new(/*now_ms*/ 2_000));
    let store = DurableFleetStore::open_with_clock(&database, clock.clone())
        .await
        .expect("store");
    store
        .observe_host(
            &host(/*generation*/ 1, /*observed_at_ms*/ 1_500),
            "test-observer",
        )
        .await
        .expect("host");
    let registry = authority_registry(&directory.path().join("authority"), clock.clone())
        .expect("authority registry");
    let grant = grant("expires", /*expires_at_ms*/ 2_500);
    put_lease(
        &registry,
        "issue-expires",
        FleetAuthorityPort::binding_for_issue(&grant).expect("binding"),
    )
    .expect("put authority lease");
    store
        .issue_authorized(
            &FleetAuthorityPort::new(registry.verifier()),
            "issue-expires",
            /*expected_authority_revision*/ 1,
            grant.clone(),
        )
        .await
        .expect("issue");
    clock.set(/*now_ms*/ 2_501);
    assert_eq!(store.collect_expired().await.expect("expire"), 1);
    assert_eq!(store.metrics().await.expect("metrics").active_grants, 0);

    clock.set(/*now_ms*/ 3_000);
    store
        .observe_host(
            &host(/*generation*/ 2, /*observed_at_ms*/ 3_000),
            "test-observer",
        )
        .await
        .expect("next host generation");
    store.close().await;
    DurableFleetStore::open_with_clock(&database, clock)
        .await
        .expect("durable reopen")
        .close()
        .await;
}

#[tokio::test]
async fn workspace_overlap_and_clock_rollback_fail_closed() {
    let directory = tempfile::tempdir().expect("tempdir");
    let workspace = tempfile::tempdir().expect("workspace");
    let child = workspace.path().join("child");
    std::fs::create_dir(&child).expect("child workspace");
    let clock = Arc::new(ManualClock::new(/*now_ms*/ 2_000));
    let store = DurableFleetStore::open_with_clock(
        &directory.path().join("supervisor.sqlite3"),
        clock.clone(),
    )
    .await
    .expect("store");
    store
        .reserve_workspace("agent-one", workspace.path())
        .await
        .expect("reservation");
    assert!(matches!(
        store.reserve_workspace("agent-two", &child).await,
        Err(DurableFleetError::Conflict(_))
    ));
    clock.set(/*now_ms*/ 1_999);
    assert_eq!(
        store.metrics().await.expect_err("rollback"),
        DurableFleetError::ClockRollback
    );
}

#[cfg(target_os = "linux")]
#[path = "capacity_refresh_tests.rs"]
mod capacity_refresh_tests;

#[tokio::test]
async fn independent_owner_clock_floor_bounds_permit_reads_without_publishing_time() {
    let directory = tempfile::tempdir().expect("temporary owner state");
    let database = directory.path().join("fleet.sqlite3");
    let reader_clock = Arc::new(ManualClock::new(/*now_ms*/ 2_000));
    let reader = DurableFleetStore::open_with_clock(&database, reader_clock.clone())
        .await
        .expect("reader owner");
    reader
        .observe_host(
            &host(/*generation*/ 1, /*observed_at_ms*/ 1_500),
            "test-observer",
        )
        .await
        .expect("observed host");

    let registry = authority_registry(&directory.path().join("authority"), reader_clock.clone())
        .expect("authority registry");
    let expected_grant = grant("clock-floor", /*expires_at_ms*/ 7_000);
    put_lease(
        &registry,
        "issue-clock-floor",
        FleetAuthorityPort::binding_for_issue(&expected_grant).expect("issue binding"),
    )
    .expect("put authority lease");
    let issued = reader
        .issue_authorized(
            &FleetAuthorityPort::new(registry.verifier()),
            "issue-clock-floor",
            /*expected_authority_revision*/ 1,
            expected_grant.clone(),
        )
        .await
        .expect("authorized grant");

    // Independently opened owners have separate in-memory clock frontiers.
    let writer_clock = Arc::new(ManualClock::new(/*now_ms*/ 2_000));
    let writer = DurableFleetStore::open_with_clock(&database, writer_clock.clone())
        .await
        .expect("independent writer owner");
    writer_clock.set(/*now_ms*/ 3_000);
    let workspace = directory.path().join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    writer
        .reserve_workspace("maintenance-owner", &workspace)
        .await
        .expect("ordinary owner transaction advances the durable floor");

    let floor: i64 = sqlx::query_scalar("SELECT last_now_ms FROM fleet_clock WHERE singleton = 1")
        .fetch_one(&writer.pool)
        .await
        .expect("committed clock floor");
    assert_eq!(floor, 3_000);
    let saved_grant = writer.allocation_grant("clock-floor").await.expect("grant");
    assert_eq!(saved_grant, Some(expected_grant.clone()));
    let saved_receipt = writer
        .operation_receipt(&issued.operation.operation_id)
        .await
        .expect("original issue receipt");
    assert_eq!(saved_receipt, Some(issued.operation.clone()));
    let saved_resources = writer.metrics().await.expect("resources").host_resources;
    assert_eq!(saved_resources[0].reserved, expected_grant.resources);

    // A rejected sample, an equal sample and a later successful sample are all
    // read-only observations of this already committed SQL snapshot.
    for sampled_at_ms in [2_500, 3_000, 3_500] {
        reader_clock.set(sampled_at_ms);
        let outcome = reader
            .verify_use(
                "clock-floor",
                "agent-one",
                "host-one",
                /*host_generation*/ 1,
                /*expected_lease_generation*/ 1,
                &expected_grant.semantic_digest,
            )
            .await;
        if sampled_at_ms < 3_000 {
            assert_eq!(
                outcome.expect_err("persisted clock rollback is refused"),
                DurableFleetError::ClockRollback
            );
        } else {
            let permit = outcome.expect("sample respects the durable floor");
            assert_eq!(permit.checked_at_ms, sampled_at_ms);
            assert_eq!(permit.resources, expected_grant.resources);
        }

        let after_floor: i64 =
            sqlx::query_scalar("SELECT last_now_ms FROM fleet_clock WHERE singleton = 1")
                .fetch_one(&writer.pool)
                .await
                .expect("unchanged durable floor");
        assert_eq!(after_floor, floor);
        assert_eq!(
            writer.allocation_grant("clock-floor").await.expect("grant"),
            saved_grant
        );
        assert_eq!(
            writer
                .operation_receipt(&issued.operation.operation_id)
                .await
                .expect("receipt"),
            saved_receipt
        );
        assert_eq!(
            writer.metrics().await.expect("resources").host_resources,
            saved_resources
        );
    }
    reader.close().await;
    writer.close().await;
}
