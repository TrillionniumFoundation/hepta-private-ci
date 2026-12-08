use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::ExitStatusExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::AuthBusAuthorityHost;
use crate::AuthBusAuthorityError;
use crate::AuthorityCheckpoint;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::QuotaReservation;
use crate::QuotaSnapshot;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::ReservationState;
use crate::TrustedTimeSample;

const CHILD_ROOT: &str = "HEPTA_AUTHBUS_OWNER_TEST_ROOT";
const CHILD_CASE: &str = "HEPTA_AUTHBUS_OWNER_TEST_CASE";
const CHILD_RESERVATION: &str = "HEPTA_AUTHBUS_OWNER_TEST_RESERVATION";
const HANDSHAKE_LIMIT: Duration = Duration::from_secs(/*secs*/ 10);

fn private_root() -> TempDir {
    let root = TempDir::new().expect("private test root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .expect("private root mode");
    root
}

fn paths(root: &Path) -> (PathBuf, PathBuf) {
    (
        root.join("database/authority.sqlite"),
        root.join("witness/authority.json"),
    )
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}

fn time(wall_time_ms: u64) -> TrustedTimeSample {
    TrustedTimeSample::new(
        wall_time_ms,
        wall_time_ms,
        Digest32::of_bytes(format!("owner-time:{wall_time_ms}").as_bytes()),
    )
    .expect("fixture trusted time")
}

fn policy() -> PolicySpec {
    PolicySpec {
        policy_id: id("policy:owner"),
        principal: id("principal:owner"),
        action: id("action:owner"),
        scope_digest: Digest32::of_bytes(b"owner-scope"),
        effect: PolicyEffect::Allow,
        not_before_ms: 1,
        expires_at_ms: 20_000,
    }
}

fn directory_names(path: &Path) -> Vec<std::ffi::OsString> {
    let mut names: Vec<_> = std::fs::read_dir(path)
        .expect("fixture directory")
        .map(|entry| entry.expect("fixture entry").file_name())
        .collect();
    names.sort();
    names
}

#[tokio::test]
async fn missing_database_with_initial_or_advanced_witness_is_never_recreated() {
    for state in ["initial", "advanced"] {
        let temporary = private_root();
        let root = temporary.path().canonicalize().expect("canonical root");
        let (database, checkpoint) = paths(&root);
        let host =
            AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
                .await
                .expect("fresh authority");
        if state == "advanced" {
            host.create_policy(policy(), time(/*wall_time_ms*/ 1_000))
                .await
                .expect("real mutation");
        }
        host.store.pool.close().await;
        drop(host);
        let witness = std::fs::read(&checkpoint).expect("retained witness");
        std::fs::remove_file(&database).expect("remove only fixture database");
        let names = directory_names(database.parent().expect("database parent"));
        for entry in ["open", "open_or_bootstrap"] {
            let result = match entry {
                "open" => {
                    AuthBusAuthorityHost::open(&database, checkpoint.clone(), "owner-test").await
                }
                "open_or_bootstrap" => {
                    AuthBusAuthorityHost::open_or_bootstrap(
                        &database,
                        checkpoint.clone(),
                        "owner-test",
                    )
                    .await
                }
                _ => unreachable!(),
            };
            assert!(
                matches!(result, Err(AuthBusAuthorityError::UnsafeCheckpoint)),
                "{state}/{entry}"
            );
            assert!(
                !database.exists(),
                "{state}/{entry} must not create a database"
            );
            assert_eq!(
                std::fs::read(&checkpoint).expect("unchanged witness"),
                witness
            );
            assert_eq!(
                directory_names(database.parent().expect("database parent")),
                names
            );
        }
    }
}

#[tokio::test]
async fn public_open_rejects_missing_witness_before_opening_database() {
    let temporary = private_root();
    let root = temporary.path().canonicalize().expect("canonical root");
    let (database, checkpoint) = paths(&root);
    let host = AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
        .await
        .expect("fresh authority");
    host.store.pool.close().await;
    drop(host);
    std::fs::remove_file(&checkpoint).expect("remove only fixture witness");
    let bytes = std::fs::read(&database).expect("closed database bytes");
    let names = directory_names(database.parent().expect("database parent"));
    assert!(matches!(
        AuthBusAuthorityHost::open(&database, checkpoint.clone(), "owner-test").await,
        Err(AuthBusAuthorityError::UnsafeCheckpoint)
    ));
    assert_eq!(std::fs::read(&database).expect("unchanged database"), bytes);
    assert_eq!(
        directory_names(database.parent().expect("database parent")),
        names
    );
    assert!(!checkpoint.exists());
}

#[tokio::test]
async fn dangling_storage_entries_are_not_fresh_bootstrap_material() {
    for domain in ["database", "witness"] {
        let temporary = private_root();
        let root = temporary.path().canonicalize().expect("canonical root");
        let (database, checkpoint) = paths(&root);
        super::prepare_private_parent(&database).expect("private database parent");
        super::prepare_private_parent(&checkpoint).expect("private witness parent");
        let entry = if domain == "database" {
            &database
        } else {
            &checkpoint
        };
        let target = root.join("absent-target");
        std::os::unix::fs::symlink(&target, entry).expect("dangling test symlink");
        let result =
            AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
                .await;
        match domain {
            "database" => assert!(matches!(
                result,
                Err(AuthBusAuthorityError::OwnerLockUnavailable)
            )),
            "witness" => assert!(matches!(
                result,
                Err(AuthBusAuthorityError::UnsafeCheckpoint)
            )),
            _ => unreachable!(),
        }
        assert!(!target.exists());
        assert_eq!(
            std::fs::read_link(entry).expect("original symlink retained"),
            target
        );
        let other = if domain == "database" {
            &checkpoint
        } else {
            &database
        };
        assert!(!other.exists());
    }
}

async fn held_reservation(host: &AuthBusAuthorityHost) -> (QuotaSnapshot, QuotaReservation) {
    let policy = host
        .create_policy(policy(), time(/*wall_time_ms*/ 1_000))
        .await
        .expect("policy");
    let decision = host
        .authorize(
            &policy.principal,
            &policy.action,
            policy.scope_digest,
            policy.revision,
            time(/*wall_time_ms*/ 1_000),
        )
        .await
        .expect("authorization");
    let quota = host
        .create_quota(
            QuotaSpec {
                quota_key: id("quota:owner"),
                principal: policy.principal,
                scope_digest: policy.scope_digest,
                unit: id("unit:request"),
                period_id: id("period:owner"),
                limit: 3,
            },
            time(/*wall_time_ms*/ 1_000),
        )
        .await
        .expect("quota");
    let reservation = host
        .reserve(
            &decision,
            ReservationRequest {
                quota_key: quota.quota_key.clone(),
                operation_id: id("operation:owner"),
                amount: 1,
                effect_digest: Digest32::of_bytes(b"owner-effect"),
                expected_quota_revision: quota.revision,
                expires_at_ms: 10_000,
            },
            time(/*wall_time_ms*/ 1_000),
        )
        .await
        .expect("held reservation");
    (
        host.quota_snapshot(&quota.quota_key)
            .await
            .expect("reserved balance"),
        reservation,
    )
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum OwnerExit {
    Normal,
    Killed,
}

impl OwnerExit {
    fn case(self) -> &'static str {
        match self {
            Self::Normal => {
                "host::owner_tests::independent_process_owner_excludes_contenders_until_normal_exit"
            }
            Self::Killed => {
                "host::owner_tests::killed_owner_releases_fence_and_restart_preserves_reserved_quota"
            }
        }
    }
}

struct OwnerChild(Child);

impl OwnerChild {
    fn wait_for_exit(&mut self) -> ExitStatus {
        let deadline = Instant::now() + HANDSHAKE_LIMIT;
        loop {
            if let Some(status) = self.0.try_wait().expect("observe fixture child") {
                return status;
            }
            assert!(
                Instant::now() < deadline,
                "fixture child did not exit within its bound"
            );
            std::thread::sleep(Duration::from_millis(/*millis*/ 10));
        }
    }
}

impl Drop for OwnerChild {
    fn drop(&mut self) {
        if matches!(self.0.try_wait(), Ok(None)) {
            let _ = self.0.kill();
            let deadline = Instant::now() + Duration::from_secs(/*secs*/ 2);
            while Instant::now() < deadline && matches!(self.0.try_wait(), Ok(None)) {
                std::thread::sleep(Duration::from_millis(/*millis*/ 10));
            }
        }
    }
}

async fn owner_child(root: &Path, exit: OwnerExit) {
    assert_eq!(
        std::env::var(CHILD_CASE).expect("explicit fixture case"),
        exit.case()
    );
    let (database, checkpoint) = paths(root);
    let host = AuthBusAuthorityHost::open(&database, checkpoint, "owner-test")
        .await
        .expect("child owner");
    if exit == OwnerExit::Killed {
        let reservation_id =
            id(&std::env::var(CHILD_RESERVATION).expect("parent's actual reservation identity"));
        let held = host
            .reservation(&reservation_id)
            .await
            .expect("existing held reservation");
        host.mark_dispatch_attempted(
            &held.reservation_id,
            held.revision,
            held.effect_digest,
            time(/*wall_time_ms*/ 2_000),
        )
        .await
        .expect("durable dispatch before process death");
    }
    let pending = root.join("ready.pending");
    std::fs::write(&pending, std::process::id().to_string()).expect("child identity");
    std::fs::rename(pending, root.join("ready")).expect("publish readiness after commit");
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 20);
    while !root.join("release").exists() {
        assert!(
            Instant::now() < deadline,
            "parent did not release or kill fixture child"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    }
    host.store.pool.close().await;
}

async fn owner_process_case(exit: OwnerExit) {
    if let Some(root) = std::env::var_os(CHILD_ROOT) {
        owner_child(Path::new(&root), exit).await;
        return;
    }
    let temporary = private_root();
    let root = temporary.path().canonicalize().expect("canonical root");
    let (database, checkpoint) = paths(&root);
    let host = AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
        .await
        .expect("parent provisions real authority");
    let (quota, mut reservation) = held_reservation(&host).await;
    let initial = host.checkpoint.read().expect("initial durable frontier");
    host.store.pool.close().await;
    drop(host);
    let mut child = OwnerChild(
        Command::new(std::env::current_exe().expect("current test executable"))
            .args(["--exact", exit.case(), "--nocapture"])
            .env(CHILD_ROOT, &root)
            .env(CHILD_CASE, exit.case())
            .env(CHILD_RESERVATION, reservation.reservation_id.as_str())
            .stdin(Stdio::null())
            .stdout(Stdio::inherit())
            .stderr(Stdio::inherit())
            .spawn()
            .expect("spawn only this fixture child"),
    );
    let deadline = Instant::now() + HANDSHAKE_LIMIT;
    while !root.join("ready").exists() {
        assert!(
            child.0.try_wait().expect("child state").is_none(),
            "child exited before readiness"
        );
        assert!(
            Instant::now() < deadline,
            "child did not acquire authority within its bound"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    }
    let child_pid = std::fs::read_to_string(root.join("ready"))
        .expect("ready identity")
        .parse::<u32>()
        .expect("child pid");
    assert_eq!(child_pid, child.0.id());
    assert_ne!(child_pid, std::process::id());
    let witness = std::fs::read(&checkpoint).expect("committed child witness");
    for _ in 0..2 {
        assert!(matches!(
            AuthBusAuthorityHost::open(&database, checkpoint.clone(), "owner-test").await,
            Err(AuthBusAuthorityError::OwnerAlreadyActive)
        ));
        assert!(matches!(
            AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
                .await,
            Err(AuthBusAuthorityError::OwnerAlreadyActive)
        ));
    }
    assert_eq!(
        std::fs::read(&checkpoint).expect("contenders cannot mutate witness"),
        witness
    );
    match exit {
        OwnerExit::Normal => {
            std::fs::write(root.join("release"), b"release").expect("release fixture child");
            assert!(child.wait_for_exit().success());
        }
        OwnerExit::Killed => {
            child
                .0
                .kill()
                .expect("SIGKILL only the identity-checked fixture child");
            assert_eq!(child.wait_for_exit().signal(), Some(9));
            reservation.state = ReservationState::Indeterminate;
            reservation.revision += 2;
            reservation.updated_at_ms = 2_000;
            reservation.dispatch_digest = Some(reservation.effect_digest);
        }
    }
    let reopened = AuthBusAuthorityHost::open(&database, checkpoint, "owner-test")
        .await
        .expect("owner released on child exit");
    assert_eq!(
        reopened
            .quota_snapshot(&quota.quota_key)
            .await
            .expect("conserved quota"),
        quota
    );
    assert_eq!(
        reopened
            .reservation(&reservation.reservation_id)
            .await
            .expect("conserved reservation identity and terminal fields"),
        reservation
    );
    let snapshot = reopened
        .operational_snapshot(/*now_ms*/ 2_000)
        .await
        .expect("recovered coherent frontier");
    let expected_generation = match exit {
        OwnerExit::Normal => initial.generation,
        OwnerExit::Killed => initial.generation + 2,
    };
    assert_eq!(
        snapshot.checkpoint,
        AuthorityCheckpoint {
            generation: expected_generation,
            digest: snapshot.frontier_digest
        }
    );
    assert_eq!(
        snapshot.checkpoint,
        reopened
            .checkpoint
            .read()
            .expect("durable external witness")
    );
    assert_eq!(
        (snapshot.checkpoint_dirty, snapshot.recovery_required),
        (false, false)
    );
    reopened.store.pool.close().await;
}

#[tokio::test]
async fn independent_process_owner_excludes_contenders_until_normal_exit() {
    owner_process_case(OwnerExit::Normal).await;
}

#[tokio::test]
async fn killed_owner_releases_fence_and_restart_preserves_reserved_quota() {
    owner_process_case(OwnerExit::Killed).await;
}

const CHECKPOINT_CHILD_ROOT: &str = "HEPTA_AUTHBUS_CHECKPOINT_STAGE_ROOT";
const CHECKPOINT_CHILD_STAGE: &str = "HEPTA_AUTHBUS_CHECKPOINT_STAGE";
const CHECKPOINT_CHILD_CASE: &str = "HEPTA_AUTHBUS_CHECKPOINT_STAGE_CASE";
const CHECKPOINT_STAGE_CASE: &str =
    "host::owner_tests::checkpoint_publication_stage_failures_recover_in_independent_processes";

fn assert_checkpoint_stage_issuer(record: &crate::IssuerRecord) {
    let key = ed25519_dalek::SigningKey::from_bytes(&[91; 32]);
    assert_eq!(record.issuer_id(), &id("issuer:checkpoint-stage"));
    assert_eq!(record.purpose(), crate::IssuerPurpose::Message);
    assert_eq!(
        record.key_epoch(),
        codex_hepta_types::Generation::new(1).unwrap()
    );
    assert_eq!(
        record.verifying_key_digest(),
        Digest32::of_bytes(key.verifying_key().as_bytes())
    );
    assert_eq!(record.state(), crate::IssuerLifecycleState::Active);
    assert_eq!(record.revision(), 1);
}

async fn checkpoint_stage_child(root: &Path, stage: u8) {
    assert!((1..=4).contains(&stage));
    assert_eq!(
        std::env::var(CHECKPOINT_CHILD_CASE).expect("exact checkpoint fixture case"),
        CHECKPOINT_STAGE_CASE,
    );
    assert_eq!(root.canonicalize().expect("canonical fixture root"), root);
    let (database, checkpoint) = paths(root);
    let host = AuthBusAuthorityHost::open(&database, checkpoint, "owner-test")
        .await
        .expect("child opens the parent's provisioned owner");
    let previous = host.checkpoint.read().expect("initial witness");
    let before = host.operational_snapshot(1_000).await.unwrap();
    assert!(!before.checkpoint_dirty && !before.recovery_required);
    assert_eq!(before.checkpoint, previous);
    let quota = host.quota_snapshot(&id("quota:owner")).await.unwrap();
    let key = ed25519_dalek::SigningKey::from_bytes(&[91; 32]);
    super::inject_checkpoint_fault_once(stage);
    let result = host
        .enroll_issuer(
            crate::IssuerPurpose::Message,
            crate::IssuerSpec {
                issuer_id: id("issuer:checkpoint-stage"),
                key_epoch: codex_hepta_types::Generation::new(1).unwrap(),
                verifying_key: key.verifying_key(),
            },
        )
        .await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::Storage(ref message))
            if message == &format!("injected checkpoint failure at stage {stage}")
    ));
    let committed = host
        .issuer_record(
            crate::IssuerPurpose::Message,
            &id("issuer:checkpoint-stage"),
            codex_hepta_types::Generation::new(1).unwrap(),
        )
        .await
        .expect("issuer SQLite commit survives the rejected publication");
    assert_checkpoint_stage_issuer(&committed);
    let interrupted = host.operational_snapshot(1_000).await.unwrap();
    assert_eq!(interrupted.checkpoint, previous);
    assert!(interrupted.checkpoint_dirty);
    assert!(!interrupted.recovery_required);
    assert_ne!(interrupted.frontier_digest, previous.digest);
    assert_eq!(host.quota_snapshot(&quota.quota_key).await.unwrap(), quota);
    let external = host
        .checkpoint
        .read()
        .expect("bounded current witness read");
    if stage < 4 {
        assert_eq!(external, previous);
    } else {
        assert_eq!(
            external,
            AuthorityCheckpoint {
                generation: previous.generation + 1,
                digest: interrupted.frontier_digest,
            }
        );
    }
    let report = serde_json::to_vec(&serde_json::json!({
        "pid": std::process::id(),
        "stage": stage,
        "injected_error_observed": true,
        "previous_generation": previous.generation,
        "previous_digest": previous.digest.to_string(),
        "local_generation_after_error": interrupted.checkpoint.generation,
        "local_digest_after_error": interrupted.checkpoint.digest.to_string(),
        "external_generation_after_error": external.generation,
        "external_digest_after_error": external.digest.to_string(),
        "committed_frontier_after_error": interrupted.frontier_digest.to_string(),
        "checkpoint_dirty_after_error": interrupted.checkpoint_dirty,
    }))
    .unwrap();
    assert!(report.len() <= 4_096);
    std::fs::write(root.join("stage-ready.pending"), &report).expect("fixture result");
    std::fs::rename(
        root.join("stage-ready.pending"),
        root.join("stage-ready.json"),
    )
    .expect("publish identity and observed failure together");
    let deadline = Instant::now() + Duration::from_secs(20);
    while !root.join("stage-release").exists() {
        assert!(
            Instant::now() < deadline,
            "parent must release its child within the fixture bound"
        );
        std::thread::sleep(Duration::from_millis(10));
    }
    // Leave the logical publication failure intact. Parent reopening the real
    // owner must reconcile the committed frontier; this is no power-loss claim.
    host.store.pool.close().await;
}

#[tokio::test]
async fn checkpoint_publication_stage_failures_recover_in_independent_processes() {
    if let Some(root) = std::env::var_os(CHECKPOINT_CHILD_ROOT) {
        let stage = std::env::var(CHECKPOINT_CHILD_STAGE)
            .expect("explicit private failure stage")
            .parse::<u8>()
            .expect("stage number");
        checkpoint_stage_child(Path::new(&root), stage).await;
        return;
    }
    for stage in 1_u8..=4 {
        let temporary = private_root();
        let root = temporary.path().canonicalize().expect("canonical root");
        let (database, checkpoint) = paths(&root);
        let host =
            AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
                .await
                .expect("parent provisions one independent stage fixture");
        let (quota, reservation) = held_reservation(&host).await;
        assert_eq!(reservation.state, ReservationState::Held);
        let previous = host.checkpoint.read().unwrap();
        let previous_witness = std::fs::read(&checkpoint).unwrap();
        host.store.pool.close().await;
        drop(host);
        let mut child = OwnerChild(
            Command::new(std::env::current_exe().expect("current test binary"))
                .args(["--exact", CHECKPOINT_STAGE_CASE, "--nocapture"])
                .env(CHECKPOINT_CHILD_ROOT, &root)
                .env(CHECKPOINT_CHILD_STAGE, stage.to_string())
                .env(CHECKPOINT_CHILD_CASE, CHECKPOINT_STAGE_CASE)
                .env_remove(CHILD_ROOT)
                .env_remove(CHILD_CASE)
                .env_remove(CHILD_RESERVATION)
                .stdin(Stdio::null())
                .stdout(Stdio::inherit())
                .stderr(Stdio::inherit())
                .spawn()
                .expect("launch only this exact owned checkpoint-stage child"),
        );
        let deadline = Instant::now() + HANDSHAKE_LIMIT;
        while !root.join("stage-ready.json").exists() {
            assert!(
                child.0.try_wait().expect("observe own child").is_none(),
                "stage child exited before reporting the real failure"
            );
            assert!(
                Instant::now() < deadline,
                "stage child did not report within the original bound"
            );
            std::thread::sleep(Duration::from_millis(10));
        }
        let report_bytes = std::fs::read(root.join("stage-ready.json")).unwrap();
        assert!(report_bytes.len() <= 4_096);
        let report: serde_json::Value = serde_json::from_slice(&report_bytes).unwrap();
        assert_eq!(report["pid"].as_u64(), Some(u64::from(child.0.id())));
        assert_ne!(child.0.id(), std::process::id());
        assert_eq!(report["stage"].as_u64(), Some(u64::from(stage)));
        assert_eq!(report["injected_error_observed"].as_bool(), Some(true));
        assert_eq!(report["checkpoint_dirty_after_error"].as_bool(), Some(true));
        assert_eq!(
            report["previous_generation"].as_u64(),
            Some(previous.generation)
        );
        assert_eq!(
            report["previous_digest"].as_str(),
            Some(previous.digest.to_string().as_str())
        );
        assert_eq!(
            report["local_generation_after_error"].as_u64(),
            Some(previous.generation)
        );
        assert_eq!(
            report["local_digest_after_error"].as_str(),
            Some(previous.digest.to_string().as_str())
        );
        if stage < 4 {
            assert_eq!(std::fs::read(&checkpoint).unwrap(), previous_witness);
            assert_eq!(
                report["external_generation_after_error"].as_u64(),
                Some(previous.generation)
            );
            assert_eq!(
                report["external_digest_after_error"].as_str(),
                Some(previous.digest.to_string().as_str())
            );
        } else {
            assert_eq!(
                report["external_generation_after_error"].as_u64(),
                Some(previous.generation + 1)
            );
            assert_eq!(
                report["external_digest_after_error"],
                report["committed_frontier_after_error"]
            );
        }
        assert!(matches!(
            AuthBusAuthorityHost::open(&database, checkpoint.clone(), "owner-test").await,
            Err(AuthBusAuthorityError::OwnerAlreadyActive)
        ));
        assert!(matches!(
            AuthBusAuthorityHost::open_or_bootstrap(&database, checkpoint.clone(), "owner-test")
                .await,
            Err(AuthBusAuthorityError::OwnerAlreadyActive)
        ));
        assert!(child.0.try_wait().unwrap().is_none());
        std::fs::write(root.join("stage-release"), b"release")
            .expect("release this identity-checked child");
        assert!(
            child.wait_for_exit().success(),
            "stage {stage} child assertions must all pass"
        );
        let reopened = AuthBusAuthorityHost::open(&database, checkpoint, "owner-test")
            .await
            .expect("reopen performs actual interrupted-publication recovery");
        let committed = reopened
            .issuer_record(
                crate::IssuerPurpose::Message,
                &id("issuer:checkpoint-stage"),
                codex_hepta_types::Generation::new(1).unwrap(),
            )
            .await
            .expect("committed issuer must remain present");
        assert_checkpoint_stage_issuer(&committed);
        assert_eq!(
            reopened.quota_snapshot(&quota.quota_key).await.unwrap(),
            quota
        );
        assert_eq!(
            reopened
                .reservation(&reservation.reservation_id)
                .await
                .unwrap(),
            reservation
        );
        let recovered = reopened.operational_snapshot(1_000).await.unwrap();
        assert_eq!(
            recovered.checkpoint,
            AuthorityCheckpoint {
                generation: previous.generation + 1,
                digest: recovered.frontier_digest,
            }
        );
        assert_eq!(
            recovered.frontier_digest.to_string(),
            report["committed_frontier_after_error"].as_str().unwrap()
        );
        assert_eq!(
            (recovered.checkpoint_dirty, recovered.recovery_required),
            (false, false)
        );
        assert_eq!(recovered.checkpoint, reopened.checkpoint.read().unwrap());
        reopened
            .sync_checkpoint()
            .await
            .expect("clean recovered publication is idempotent");
        assert_eq!(
            reopened.operational_snapshot(1_000).await.unwrap(),
            recovered
        );
        reopened.store.pool.close().await;
    }
}
