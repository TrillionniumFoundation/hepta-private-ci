#![cfg(test)]

use std::os::unix::fs::PermissionsExt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityOwner;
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

async fn fixture() -> (TempDir, TempDir, AuthBusAuthorityOwner) {
    let database_root = private_root();
    let checkpoint_root = private_root();
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let owner =
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint, "terminal-settlement-test")
            .await
            .expect("bootstrap fresh actual owner");
    (database_root, checkpoint_root, owner)
}

struct TerminalSettlementFixture {
    owner: AuthBusAuthorityOwner,
    issuer: IssuerRecord,
    evidence: SignedSettlementEvidence,
    receipt: Settlement,
    quota: QuotaSnapshot,
    reservation: QuotaReservation,
    _database_root: TempDir,
    _checkpoint_root: TempDir,
}

impl TerminalSettlementFixture {
    async fn assert_preserved(&self, expected_time: TrustedTimeSample) {
        assert_eq!(
            self.owner
                .read()
                .quota_snapshot(&self.quota.quota_key)
                .await
                .expect("unchanged terminal quota"),
            self.quota
        );
        assert_eq!(
            self.owner
                .read()
                .reservation(&self.reservation.reservation_id)
                .await
                .expect("unchanged terminal reservation and receipt fields"),
            self.reservation
        );
        // Rejected calls still publish their committed trusted-time advance.
        let snapshot = self
            .owner
            .read()
            .operational_snapshot(expected_time.wall_time_ms())
            .await
            .expect("coherent checkpoint after replay");
        assert_eq!(
            snapshot.checkpoint,
            self.owner
                .host
                .checkpoint
                .read()
                .expect("external checkpoint")
        );
        assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
        assert_eq!(
            (snapshot.checkpoint_dirty, snapshot.recovery_required),
            (false, false)
        );
        assert_eq!(
            self.owner
                .host
                .store
                .last_trusted_time()
                .await
                .expect("committed trusted time"),
            Some(expected_time)
        );
    }
}

async fn terminal_settlement_fixture(status: SettlementStatus) -> TerminalSettlementFixture {
    let (database_root, checkpoint_root, owner) = fixture().await;
    let signing_key = SigningKey::from_bytes(&[91; 32]);
    let issuer = owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::Settlement,
            IssuerSpec {
                issuer_id: id("issuer:terminal-replay"),
                key_epoch: Generation::new(/*value*/ 1).expect("initial issuer epoch"),
                verifying_key: signing_key.verifying_key().into(),
            },
        )
        .await
        .expect("enroll durable settlement issuer");
    let created = owner
        .admin()
        .create_policy(
            policy("policy:terminal-replay".to_owned()),
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("policy");
    let decision = owner
        .effects()
        .authorize(
            &created.principal,
            &created.action,
            created.scope_digest,
            created.revision,
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await
        .expect("authorization");
    let quota = owner
        .admin()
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
    let held = owner
        .effects()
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
    owner
        .effects()
        .mark_dispatch_attempted(
            &held.reservation_id,
            held.revision,
            held.effect_digest,
            time(/*wall_time_ms*/ 1_100, /*source_revision*/ 2),
        )
        .await
        .expect("dispatch attempt");
    let claims = SettlementEvidenceClaims {
        issuer_id: issuer.issuer_id.clone(),
        key_epoch: issuer.key_epoch,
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
        signature: signing_key.sign(&claims.signing_bytes()).to_bytes().into(),
        claims,
    };
    let receipt = owner
        .effects()
        .settle(
            &evidence,
            time(/*wall_time_ms*/ 1_200, /*source_revision*/ 3),
        )
        .await
        .expect("initial terminal settlement");
    let quota = owner
        .read()
        .quota_snapshot(&quota.quota_key)
        .await
        .expect("terminal quota snapshot");
    let reservation = owner
        .read()
        .reservation(&held.reservation_id)
        .await
        .expect("terminal reservation snapshot");
    TerminalSettlementFixture {
        owner,
        issuer,
        evidence,
        receipt,
        quota,
        reservation,
        _database_root: database_root,
        _checkpoint_root: checkpoint_root,
    }
}

#[tokio::test]
async fn terminal_settlement_replay_rechecks_revoked_and_retired_issuer() {
    for status in [SettlementStatus::Completed, SettlementStatus::Rejected] {
        let fixture = terminal_settlement_fixture(status).await;
        let replay_time = time(/*wall_time_ms*/ 1_300, /*source_revision*/ 4);
        assert_eq!(
            fixture
                .owner
                .effects()
                .settle(&fixture.evidence, replay_time.clone())
                .await
                .expect("valid terminal replay is idempotent"),
            fixture.receipt
        );
        fixture.assert_preserved(replay_time).await;
        let revoked = fixture
            .owner
            .admin()
            .revoke_issuer(
                IssuerPurpose::Settlement,
                &fixture.issuer.issuer_id,
                fixture.issuer.key_epoch,
                fixture.issuer.revision,
            )
            .await
            .expect("revoke the already-used issuer");
        assert_eq!(revoked.state, IssuerLifecycleState::Revoked);
        let revoked_time = time(/*wall_time_ms*/ 1_400, /*source_revision*/ 5);
        assert!(matches!(
            fixture
                .owner
                .effects()
                .settle(&fixture.evidence, revoked_time.clone())
                .await,
            Err(AuthBusAuthorityError::SettlementIssuerRevoked)
        ));
        fixture.assert_preserved(revoked_time).await;
        fixture
            .owner
            .admin()
            .retire_issuer_epoch(
                IssuerPurpose::Settlement,
                &revoked.issuer_id,
                revoked.key_epoch,
                revoked.revision,
            )
            .await
            .expect("retire the revoked issuer");
        let retired = fixture
            .owner
            .read()
            .issuer_record(
                IssuerPurpose::Settlement,
                &revoked.issuer_id,
                revoked.key_epoch,
            )
            .await
            .expect("retired durable record");
        assert_eq!(retired.state, IssuerLifecycleState::Retired);
        let retired_time = time(/*wall_time_ms*/ 1_500, /*source_revision*/ 6);
        assert!(matches!(
            fixture
                .owner
                .effects()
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
                    .owner
                    .effects()
                    .settle(&fixture.evidence, expired_time.clone())
                    .await,
                Err(AuthBusAuthorityError::InvalidSettlementEvidence)
            ));
            fixture.assert_preserved(expired_time).await;
        }
    }
}
