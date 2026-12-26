#![cfg(test)]

use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityOwner;
use crate::AuthBusAuthorityStore;
use crate::AuthorityAlert;
use crate::AuthorityMaintenanceConfig;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::QuotaSpec;
use crate::ReservationRequest;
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

fn private_root() -> TempDir {
    let root = std::env::temp_dir()
        .canonicalize()
        .expect("canonical temporary directory");
    let directory = tempfile::tempdir_in(root).expect("private fixture directory");
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private fixture permissions");
    directory
}

fn paths(root: &Path) -> (PathBuf, PathBuf) {
    for directory in ["database", "witness"] {
        std::fs::DirBuilder::new()
            .mode(/*mode*/ 0o700)
            .create(root.join(directory))
            .expect("separate private fixture directories");
    }
    (
        root.join("database/authority.sqlite"),
        root.join("witness/authority.json"),
    )
}

struct Fixture {
    owner: AuthBusAuthorityOwner,
    database: PathBuf,
    checkpoint: PathBuf,
    _root: TempDir,
}

async fn fixture() -> Fixture {
    let root = private_root();
    let (database, checkpoint) = paths(root.path());
    let owner = AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "host-test")
        .await
        .expect("bootstrap from actual empty database frontier");
    Fixture {
        owner,
        database,
        checkpoint,
        _root: root,
    }
}

#[tokio::test]
async fn bootstrap_binds_real_frontier_and_missing_witness_is_not_recreated() {
    let Fixture {
        owner: host,
        database,
        checkpoint,
        _root,
    } = fixture().await;
    let external = host.host.checkpoint.read().expect("external checkpoint");
    let local = host
        .host
        .store
        .authority_checkpoint()
        .await
        .expect("local checkpoint")
        .expect("initialized checkpoint");
    assert_eq!(external, local);
    assert_eq!(
        external.digest,
        host.host
            .store
            .authority_frontier_digest()
            .await
            .expect("actual frontier")
    );
    host.host.close().await;
    drop(host);
    std::fs::remove_file(&checkpoint).expect("remove only external test witness");
    let result = AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "host-test").await;
    assert!(matches!(result, Err(AuthBusAuthorityError::Storage(_))));
    assert!(!checkpoint.exists());
}

#[tokio::test]
async fn maintenance_preserves_quota_and_respects_each_batch_bound() {
    let fixture = fixture().await;
    let host = &fixture.owner;
    let spec = policy("policy:maintenance".to_owned());
    let created = host
        .admin()
        .create_policy(spec, time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1))
        .await
        .expect("policy");
    let decision = host
        .effects()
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
        .admin()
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
            .read()
            .quota_snapshot(&quota.quota_key)
            .await
            .expect("quota revision");
        host.effects()
            .reserve(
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
        .admin()
        .run_maintenance(&config, time(/*wall_time_ms*/ 3_000, /*source_revision*/ 2))
        .await
        .expect("first bounded maintenance pass");
    assert_eq!(
        (
            first.sweep.examined,
            first.sweep.expired_held,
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
        .admin()
        .run_maintenance(&config, time(/*wall_time_ms*/ 4_000, /*source_revision*/ 3))
        .await
        .expect("second bounded maintenance pass");
    assert_eq!(
        (
            second.sweep.examined,
            second.sweep.expired_held,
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
        .read()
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
    let root = private_root();
    let (database, checkpoint) = paths(root.path());
    let database_dir = database.parent().expect("database parent");
    let home = AbsolutePathBuf::from_absolute_path(database_dir).expect("absolute database home");
    SqliteConfig::from_sqlite_home(home)
        .prepare_private_bootstrap_database(&database)
        .expect("private preexisting database fixture");
    let store = AuthBusAuthorityStore::open(&database)
        .await
        .expect("preexisting database");
    store.pool.close().await;
    let result =
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "host-test").await;
    assert!(matches!(result, Err(AuthBusAuthorityError::AlreadyExists)));
    assert!(!checkpoint.exists());
}
