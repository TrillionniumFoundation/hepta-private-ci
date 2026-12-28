#![cfg(unix)]

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;
use crate::AuthBusAuthorityOwner;
use crate::AuthorityMaintenanceConfig;
use crate::IssuerPurpose;
use crate::IssuerSpec;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::ReservationState;
use crate::SignedTrustedTimeAttestation;
use crate::TrustedTimeAttestationClaims;
use crate::TrustedTimeSample;

fn private_paths() -> (tempfile::TempDir, PathBuf, PathBuf) {
    let root = tempfile::tempdir().unwrap();
    let root_path = root.path().canonicalize().unwrap();
    fs::set_permissions(&root_path, fs::Permissions::from_mode(/*mode*/ 0o700)).unwrap();
    for name in ["authority", "witness"] {
        let directory = root_path.join(name);
        fs::create_dir(&directory).unwrap();
        fs::set_permissions(directory, fs::Permissions::from_mode(/*mode*/ 0o700)).unwrap();
    }
    let database = root_path.join("authority/state.sqlite");
    let checkpoint = root_path.join("witness/checkpoint.json");
    (root, database, checkpoint)
}

#[tokio::test]
async fn owner_health_reads_preserve_trusted_time_and_refresh_durable_issuer_state() {
    let (_root, database, checkpoint) = private_paths();
    let owner = AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint, "registry-health-test")
        .await
        .unwrap();
    let thresholds = AuthBusSloThresholds::default();
    let initial = owner
        .read()
        .health_snapshot(/*observed_at_ms*/ 1_000)
        .await
        .unwrap();
    assert_eq!(initial.last_trusted_time_ms, None);
    assert!(
        initial
            .alerts(/*observed_at_ms*/ 1_000, thresholds)
            .contains(&AuthBusHealthAlertKind::TrustedTimeMissing)
    );

    let clock_key = SigningKey::from_bytes(&[41; 32]);
    let clock_id = StableId::new("clock:one").unwrap();
    let epoch = Generation::new(/*value*/ 1).unwrap();
    owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::TrustedTime,
            IssuerSpec {
                issuer_id: clock_id.clone(),
                key_epoch: epoch,
                verifying_key: clock_key.verifying_key().into(),
            },
        )
        .await
        .unwrap();
    let claims = TrustedTimeAttestationClaims {
        issuer_id: clock_id,
        key_epoch: epoch,
        wall_time_ms: 1_000,
        source_revision: 1,
        source_digest: Digest32::of_bytes(b"registered-clock"),
        challenge: None,
    };
    let signature = clock_key.sign(&claims.signing_bytes()).to_bytes().into();
    let time = owner
        .effects()
        .observe_trusted_time_attestation(&SignedTrustedTimeAttestation { claims, signature })
        .await
        .unwrap();

    let message_id = StableId::new("message:issuer").unwrap();
    let message_key = SigningKey::from_bytes(&[42; 32]);
    let enrolled = owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            IssuerSpec {
                issuer_id: message_id.clone(),
                key_epoch: epoch,
                verifying_key: message_key.verifying_key().into(),
            },
        )
        .await
        .unwrap();
    let active = owner
        .read()
        .verified_message_issuer(&message_id, epoch)
        .await
        .unwrap();
    assert!(active.is_active());
    assert_eq!(active.registry_revision(), enrolled.revision);
    owner
        .admin()
        .revoke_issuer(
            IssuerPurpose::Message,
            &message_id,
            epoch,
            enrolled.revision,
        )
        .await
        .unwrap();
    let revoked = owner
        .read()
        .verified_message_issuer(&message_id, epoch)
        .await
        .unwrap();
    assert!(revoked.is_revoked());
    assert_ne!(active.registry_digest(), revoked.registry_digest());

    let config = AuthorityMaintenanceConfig {
        sweep_limit: 8,
        terminal_compaction_limit: 8,
        terminal_compaction_before_ms: 999,
        active_reservation_warning: 8,
        expired_reservation_warning: 1,
        indeterminate_reservation_warning: 1,
    };
    let report = owner
        .admin()
        .run_maintenance_with_health(&config, time, /*observed_at_ms*/ 1_001, thresholds)
        .await
        .unwrap();
    assert_eq!(report.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(report.health.last_trusted_time_ms, Some(1_000));
    assert!(report.alerts.is_empty());

    let later = owner
        .read()
        .health_snapshot(/*observed_at_ms*/ 65_001)
        .await
        .unwrap();
    assert_eq!(later, report.health);
    assert_eq!(
        later.alerts(/*observed_at_ms*/ 65_001, thresholds),
        vec![AuthBusHealthAlertKind::TrustedTimeStale],
    );
    owner.host.close().await;
}

#[tokio::test]
async fn restart_refunds_only_held_reservations_expired_at_the_persisted_legacy_time() {
    let (_root, database, checkpoint) = private_paths();
    let owner =
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "expiry-recovery-test")
            .await
            .unwrap();
    let time = TrustedTimeSample::new(
        /*wall_time_ms*/ 1_000,
        /*source_revision*/ 1,
        Digest32::of_bytes(b"test-clock"),
    )
    .unwrap();
    let principal = StableId::new("principal:one").unwrap();
    let action = StableId::new("action:one").unwrap();
    let scope = Digest32::of_bytes(b"test-scope");
    let policy = owner
        .admin()
        .create_policy(
            PolicySpec {
                policy_id: StableId::new("policy:one").unwrap(),
                principal: principal.clone(),
                action: action.clone(),
                scope_digest: scope,
                effect: PolicyEffect::Allow,
                not_before_ms: 1,
                expires_at_ms: 10_000,
            },
            time.clone(),
        )
        .await
        .unwrap();
    let quota_key = StableId::new("quota:one").unwrap();
    owner
        .admin()
        .create_quota(
            QuotaSpec {
                quota_key: quota_key.clone(),
                principal: principal.clone(),
                scope_digest: scope,
                unit: StableId::new("unit:token").unwrap(),
                period_id: StableId::new("period:one").unwrap(),
                limit: 100,
            },
            time.clone(),
        )
        .await
        .unwrap();
    let decision = owner
        .effects()
        .authorize(&principal, &action, scope, policy.revision, time.clone())
        .await
        .unwrap();
    let mut reservations = Vec::new();
    for (operation, expires_at_ms) in [("operation:expired", 1_500), ("operation:live", 3_000)] {
        let quota = owner.read().quota_snapshot(&quota_key).await.unwrap();
        reservations.push(
            owner
                .effects()
                .reserve(
                    &decision,
                    ReservationRequest {
                        quota_key: quota_key.clone(),
                        operation_id: StableId::new(operation).unwrap(),
                        amount: 10,
                        effect_digest: Digest32::of_bytes(operation.as_bytes()),
                        expected_quota_revision: quota.revision,
                        expires_at_ms,
                    },
                    time.clone(),
                )
                .await
                .unwrap(),
        );
    }
    owner
        .admin()
        .create_policy(
            PolicySpec {
                policy_id: StableId::new("policy:advance-clock").unwrap(),
                principal: StableId::new("principal:clock-observation").unwrap(),
                action: StableId::new("action:clock-observation").unwrap(),
                scope_digest: scope,
                effect: PolicyEffect::Allow,
                not_before_ms: 1,
                expires_at_ms: 10_000,
            },
            TrustedTimeSample::new(
                /*wall_time_ms*/ 2_000,
                /*source_revision*/ 2,
                Digest32::of_bytes(b"test-clock"),
            )
            .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(
        owner
            .read()
            .reservation(&reservations[0].reservation_id)
            .await
            .unwrap()
            .state,
        ReservationState::Held,
    );
    owner.host.close().await;
    drop(owner);
    let reopened = AuthBusAuthorityOwner::open(&database, checkpoint, "expiry-recovery-test")
        .await
        .unwrap();
    assert_eq!(
        reopened
            .read()
            .reservation(&reservations[0].reservation_id)
            .await
            .unwrap()
            .state,
        ReservationState::Expired,
    );
    assert_eq!(
        reopened
            .read()
            .reservation(&reservations[1].reservation_id)
            .await
            .unwrap()
            .state,
        ReservationState::Held,
    );
    let quota = reopened.read().quota_snapshot(&quota_key).await.unwrap();
    assert_eq!(
        (quota.available, quota.reserved, quota.consumed),
        (90, 10, 0)
    );
    assert_eq!(
        reopened
            .read()
            .health_snapshot(/*observed_at_ms*/ 9_000)
            .await
            .unwrap()
            .last_trusted_time_ms,
        Some(2_000),
    );
    reopened.host.close().await;
}
