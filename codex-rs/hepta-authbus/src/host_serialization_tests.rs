use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::task::JoinSet;

use super::AuthBusAuthorityHost;
use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::AuthorityAlert;
use crate::AuthorityMaintenanceConfig;
use crate::IssuerLifecycleState;
use crate::IssuerPurpose;
use crate::IssuerRecord;
use crate::IssuerSpec;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::QuotaReservation;
use crate::QuotaSnapshot;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::Settlement;
use crate::SettlementEvidenceClaims;
use crate::SettlementStatus;
use crate::SignedSettlementEvidence;
use crate::TrustedTimeSample;

fn id(value: impl Into<String>) -> StableId {
    StableId::new(value).expect("valid test identity")
}

fn time(wall_time_ms: u64, source_revision: u64) -> TrustedTimeSample {
    TrustedTimeSample::new(
        wall_time_ms,
        source_revision,
        Digest32::of_bytes(format!("host-time:{wall_time_ms}:{source_revision}").as_bytes()),
    )
    .expect("valid trusted time")
}

fn policy(name: String) -> PolicySpec {
    let scope_digest = Digest32::of_bytes(name.as_bytes());
    PolicySpec {
        policy_id: id(name),
        principal: id("principal:host"),
        action: id("action:host"),
        scope_digest,
        effect: PolicyEffect::Allow,
        not_before_ms: 1,
        expires_at_ms: 20_000,
    }
}

async fn fixture() -> (TempDir, Arc<AuthBusAuthorityHost>) {
    let root = TempDir::new().expect("private authority root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private root permissions");
    let database = root.path().join("database/authority.sqlite");
    let checkpoint = root.path().join("witness/authority.json");
    let host = AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint, "host-test")
        .await
        .expect("bootstrap from actual empty database frontier");
    (root, Arc::new(host))
}

#[tokio::test]
async fn bootstrap_binds_real_frontier_and_missing_witness_is_not_recreated() {
    let (root, host) = fixture().await;
    let external = host.checkpoint.read().expect("external checkpoint");
    let local = host
        .store
        .authority_checkpoint()
        .await
        .expect("local checkpoint")
        .expect("initialized checkpoint");
    assert_eq!(external, local);
    assert_eq!(
        external.digest,
        host.store
            .authority_frontier_digest()
            .await
            .expect("actual frontier")
    );
    host.store.pool.close().await;
    drop(host);
    let checkpoint = root.path().join("witness/authority.json");
    std::fs::remove_file(&checkpoint).expect("remove only external test witness");
    let result = AuthBusAuthorityHost::open_or_bootstrap(
        &root.path().join("database/authority.sqlite"),
        checkpoint.clone(),
        "host-test",
    )
    .await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::UnsafeCheckpoint)
    ));
    assert!(!checkpoint.exists());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn concurrent_mutations_and_public_sync_publish_one_valid_frontier() {
    let (_root, host) = fixture().await;
    let initial = host.checkpoint.read().expect("initial checkpoint");
    let mut tasks = JoinSet::new();
    for index in 0..32 {
        let host = Arc::clone(&host);
        tasks.spawn(async move {
            let created = host
                .create_policy(
                    policy(format!("policy:parallel:{index}")),
                    time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
                )
                .await?;
            host.sync_checkpoint().await?;
            Ok::<_, AuthBusAuthorityError>(created)
        });
    }
    while let Some(result) = tasks.join_next().await {
        result
            .expect("writer task completed")
            .expect("no false rollback");
    }
    let snapshot = host
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .expect("coherent final snapshot");
    let external = host.checkpoint.read().expect("published checkpoint");
    assert_eq!(snapshot.checkpoint, external);
    assert_eq!(snapshot.frontier_digest, external.digest);
    assert_eq!(external.generation, initial.generation + 32);
    assert_eq!(
        (snapshot.checkpoint_dirty, snapshot.recovery_required),
        (false, false)
    );
}

#[tokio::test]
async fn published_successor_is_reconciled_before_the_next_mutation() {
    let (_root, host) = fixture().await;
    let previous = host.checkpoint.read().expect("initial checkpoint");
    let writer = host
        .begin_write()
        .await
        .expect("exclusive interrupted write");
    host.store
        .create_policy(
            policy("policy:before-cut".to_owned()),
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("SQLite commit before the cut");
    let successor = host
        .store
        .reconcile_authority_checkpoint(previous)
        .await
        .expect("compute committed successor")
        .expect("committed state needs publication");
    host.checkpoint
        .replace(previous, successor)
        .expect("external publication");
    // This is the cancellation/crash boundary before advancing the local
    // checkpoint. No new mutation may make this exact successor unrecognizable.
    drop(writer);
    host.create_policy(
        policy("policy:after-cut".to_owned()),
        time(/*wall_time_ms*/ 2_000, /*source_revision*/ 2),
    )
    .await
    .expect("reconcile the published frontier before accepting another write");
    let snapshot = host
        .operational_snapshot(/*now_ms*/ 2_000)
        .await
        .expect("coherent recovered snapshot");
    assert_eq!(snapshot.checkpoint.generation, previous.generation + 2);
    assert_eq!(snapshot.checkpoint.digest, snapshot.frontier_digest);
    assert_eq!(
        snapshot.checkpoint,
        host.checkpoint.read().expect("external witness")
    );
    assert!(!snapshot.checkpoint_dirty);
}

#[tokio::test]
async fn mutation_error_still_publishes_committed_trusted_time() {
    let (_root, host) = fixture().await;
    let initial = host.checkpoint.read().expect("initial checkpoint");
    let result = host
        .replace_policy(
            policy("policy:missing".to_owned()),
            /*expected_revision*/ 1,
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::NotFound)));
    let snapshot = host
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .expect("snapshot after error");
    assert_eq!(snapshot.checkpoint.generation, initial.generation + 1);
    assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
    assert!(!snapshot.checkpoint_dirty);
}

#[tokio::test]
async fn maintenance_preserves_quota_and_respects_each_batch_bound() {
    let (_root, host) = fixture().await;
    let spec = policy("policy:maintenance".to_owned());
    let created = host
        .create_policy(spec, time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1))
        .await
        .expect("policy");
    let decision = host
        .authorize(
            &created.principal,
            &created.action,
            created.scope_digest,
            created.revision,
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("decision");
    let quota = host
        .create_quota(
            QuotaSpec {
                quota_key: id("quota:maintenance"),
                principal: created.principal,
                scope_digest: created.scope_digest,
                unit: id("unit:request"),
                period_id: id("period:maintenance"),
                limit: 3,
            },
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("quota");
    for index in 0..3 {
        let current = host
            .quota_snapshot(&quota.quota_key)
            .await
            .expect("quota revision");
        host.reserve(
            &decision,
            ReservationRequest {
                quota_key: quota.quota_key.clone(),
                operation_id: id(format!("operation:maintenance:{index}")),
                amount: 1,
                effect_digest: Digest32::of_bytes(format!("effect:{index}").as_bytes()),
                expected_quota_revision: current.revision,
                expires_at_ms: 2_000,
            },
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("held reservation");
    }
    let mut config = AuthorityMaintenanceConfig {
        sweep_limit: 1,
        terminal_compaction_limit: 1,
        terminal_compaction_before_ms: 2_500,
        active_reservation_warning: 1,
        expired_reservation_warning: 1,
        indeterminate_reservation_warning: 1,
    };
    let first = host
        .run_maintenance(&config, time(/*wall_time_ms*/ 3_000, /*source_revision*/ 2))
        .await
        .expect("first bounded maintenance pass");
    assert_eq!(
        (
            first.sweep.scanned,
            first.sweep.expired,
            first.sweep.remaining
        ),
        (1, 1, true)
    );
    assert_eq!(first.compacted_terminal_reservations, 0);
    assert_eq!(
        (
            first.snapshot.active_reservations,
            first.snapshot.expired_active_reservations
        ),
        (2, 2)
    );
    assert!(
        first
            .alerts
            .contains(&AuthorityAlert::ExpiredReservationBacklog { count: 2 })
    );
    assert_eq!(
        first.snapshot.checkpoint.digest,
        first.snapshot.frontier_digest
    );
    assert!(!first.snapshot.checkpoint_dirty);

    config.terminal_compaction_before_ms = 3_500;
    let second = host
        .run_maintenance(&config, time(/*wall_time_ms*/ 4_000, /*source_revision*/ 3))
        .await
        .expect("second bounded maintenance pass");
    assert_eq!(
        (
            second.sweep.scanned,
            second.sweep.expired,
            second.sweep.remaining
        ),
        (1, 1, true)
    );
    assert_eq!(second.compacted_terminal_reservations, 1);
    assert_eq!(
        (
            second.snapshot.active_reservations,
            second.snapshot.expired_active_reservations
        ),
        (1, 1)
    );
    assert_eq!(
        second.snapshot.checkpoint.digest,
        second.snapshot.frontier_digest
    );
    assert!(!second.snapshot.checkpoint_dirty);
    let balance = host
        .quota_snapshot(&quota.quota_key)
        .await
        .expect("remaining quota");
    assert_eq!(
        (balance.available, balance.reserved, balance.consumed),
        (2, 1, 0)
    );
}

#[tokio::test]
async fn existing_database_without_external_witness_is_not_bootstrap_material() {
    let root = TempDir::new().expect("private authority root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private root permissions");
    let database_dir = root.path().join("database");
    std::fs::create_dir(&database_dir).expect("database directory");
    std::fs::set_permissions(&database_dir, std::fs::Permissions::from_mode(0o700))
        .expect("private database directory");
    let database = database_dir.join("authority.sqlite");
    let home = AbsolutePathBuf::from_absolute_path(&database_dir).expect("absolute database home");
    SqliteConfig::from_sqlite_home(home)
        .prepare_private_bootstrap_database(&database)
        .expect("private preexisting database fixture");
    let store = AuthBusAuthorityStore::open(&database)
        .await
        .expect("preexisting database");
    store.pool.close().await;
    let checkpoint = root.path().join("witness/authority.json");
    let result =
        AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "host-test").await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::UnsafeCheckpoint)
    ));
    assert!(!checkpoint.exists());
}

struct TerminalSettlementFixture {
    host: Arc<AuthBusAuthorityHost>,
    issuer: IssuerRecord,
    evidence: SignedSettlementEvidence,
    receipt: Settlement,
    quota: QuotaSnapshot,
    reservation: QuotaReservation,
    _root: TempDir,
}

impl TerminalSettlementFixture {
    async fn assert_preserved(&self, expected_time: TrustedTimeSample) {
        assert_eq!(
            self.host
                .quota_snapshot(&self.quota.quota_key)
                .await
                .expect("unchanged terminal quota"),
            self.quota
        );
        assert_eq!(
            self.host
                .reservation(&self.reservation.reservation_id)
                .await
                .expect("unchanged terminal reservation and receipt fields"),
            self.reservation
        );
        // Rejected calls still publish their committed trusted-time advance.
        let snapshot = self
            .host
            .operational_snapshot(expected_time.wall_time_ms())
            .await
            .expect("coherent checkpoint after replay");
        assert_eq!(
            snapshot.checkpoint,
            self.host.checkpoint.read().expect("external checkpoint")
        );
        assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
        assert_eq!(
            (snapshot.checkpoint_dirty, snapshot.recovery_required),
            (false, false)
        );
        assert_eq!(
            self.host
                .store
                .last_trusted_time()
                .await
                .expect("committed trusted time"),
            Some(expected_time)
        );
    }
}

async fn terminal_settlement_fixture(status: SettlementStatus) -> TerminalSettlementFixture {
    let (root, host) = fixture().await;
    let signing_key = SigningKey::from_bytes(&[91; 32]);
    let issuer = host
        .enroll_issuer(
            IssuerPurpose::Settlement,
            IssuerSpec {
                issuer_id: id("issuer:terminal-replay"),
                key_epoch: Generation::new(/*value*/ 1).expect("initial issuer epoch"),
                verifying_key: signing_key.verifying_key(),
            },
        )
        .await
        .expect("enroll durable settlement issuer");
    let created = host
        .create_policy(
            policy("policy:terminal-replay".to_owned()),
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("policy");
    let decision = host
        .authorize(
            &created.principal,
            &created.action,
            created.scope_digest,
            created.revision,
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("authorization");
    let quota = host
        .create_quota(
            QuotaSpec {
                quota_key: id("quota:terminal-replay"),
                principal: created.principal,
                scope_digest: created.scope_digest,
                unit: id("unit:request"),
                period_id: id("period:terminal-replay"),
                limit: 10,
            },
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("quota");
    let held = host
        .reserve(
            &decision,
            ReservationRequest {
                quota_key: quota.quota_key.clone(),
                operation_id: id("operation:terminal-replay"),
                amount: 5,
                effect_digest: Digest32::of_bytes(b"terminal-replay-effect"),
                expected_quota_revision: quota.revision,
                expires_at_ms: 5_000,
            },
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("reserve quota");
    host.mark_dispatch_attempted(
        &held.reservation_id,
        held.revision,
        held.effect_digest,
        time(/*wall_time_ms*/ 1_100, /*source_revision*/ 2),
    )
    .await
    .expect("dispatch attempt");
    let claims = SettlementEvidenceClaims {
        issuer_id: issuer.issuer_id().clone(),
        key_epoch: issuer.key_epoch(),
        reservation_id: held.reservation_id.clone(),
        operation_id: held.operation_id,
        status,
        observed_cost: match status {
            SettlementStatus::Completed => 4,
            SettlementStatus::Rejected => 0,
        },
        terminal_evidence_digest: Digest32::of_bytes(b"terminal-replay-evidence"),
        observed_at_ms: 1_200,
        expires_at_ms: 2_000,
    };
    let evidence = SignedSettlementEvidence {
        signature: signing_key.sign(&claims.signing_bytes()).to_bytes(),
        claims,
    };
    let receipt = host
        .settle(
            &evidence,
            time(/*wall_time_ms*/ 1_200, /*source_revision*/ 3),
        )
        .await
        .expect("initial terminal settlement");
    let quota = host
        .quota_snapshot(&quota.quota_key)
        .await
        .expect("terminal quota snapshot");
    let reservation = host
        .reservation(&held.reservation_id)
        .await
        .expect("terminal reservation snapshot");
    TerminalSettlementFixture {
        host,
        issuer,
        evidence,
        receipt,
        quota,
        reservation,
        _root: root,
    }
}

#[tokio::test]
async fn terminal_settlement_replay_rechecks_revoked_and_retired_issuer() {
    for status in [SettlementStatus::Completed, SettlementStatus::Rejected] {
        let fixture = terminal_settlement_fixture(status).await;
        let replay_time = time(/*wall_time_ms*/ 1_300, /*source_revision*/ 4);
        assert_eq!(
            fixture
                .host
                .settle(&fixture.evidence, replay_time.clone())
                .await
                .expect("valid terminal replay is idempotent"),
            fixture.receipt
        );
        fixture.assert_preserved(replay_time).await;
        let revoked = fixture
            .host
            .revoke_issuer(
                IssuerPurpose::Settlement,
                fixture.issuer.issuer_id(),
                fixture.issuer.key_epoch(),
                fixture.issuer.revision(),
            )
            .await
            .expect("revoke the already-used issuer");
        assert_eq!(revoked.state(), IssuerLifecycleState::Revoked);
        let revoked_time = time(/*wall_time_ms*/ 1_400, /*source_revision*/ 5);
        assert!(matches!(
            fixture
                .host
                .settle(&fixture.evidence, revoked_time.clone())
                .await,
            Err(AuthBusAuthorityError::SettlementIssuerRevoked)
        ));
        fixture.assert_preserved(revoked_time).await;
        fixture
            .host
            .retire_issuer_epoch(
                IssuerPurpose::Settlement,
                revoked.issuer_id(),
                revoked.key_epoch(),
                revoked.revision(),
            )
            .await
            .expect("retire the revoked issuer");
        let retired = fixture
            .host
            .issuer_record(
                IssuerPurpose::Settlement,
                revoked.issuer_id(),
                revoked.key_epoch(),
            )
            .await
            .expect("retired durable record");
        assert_eq!(retired.state(), IssuerLifecycleState::Retired);
        let retired_time = time(/*wall_time_ms*/ 1_500, /*source_revision*/ 6);
        assert!(matches!(
            fixture
                .host
                .settle(&fixture.evidence, retired_time.clone())
                .await,
            Err(AuthBusAuthorityError::SettlementIssuerRevoked)
        ));
        fixture.assert_preserved(retired_time).await;
    }
}

#[tokio::test]
async fn terminal_settlement_replay_rechecks_evidence_expiry() {
    for status in [SettlementStatus::Completed, SettlementStatus::Rejected] {
        let fixture = terminal_settlement_fixture(status).await;
        for (now_ms, source_revision) in [(2_000, 4), (2_100, 5)] {
            let expired_time = time(now_ms, source_revision);
            assert!(matches!(
                fixture
                    .host
                    .settle(&fixture.evidence, expired_time.clone())
                    .await,
                Err(AuthBusAuthorityError::InvalidSettlementEvidence)
            ));
            fixture.assert_preserved(expired_time).await;
        }
    }
}
