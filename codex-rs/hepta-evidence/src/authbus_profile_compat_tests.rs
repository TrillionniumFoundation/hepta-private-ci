use codex_hepta_authbus::AuthBusAlgorithm;
use codex_hepta_authbus::AuthBusVerifyingKey;
use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use codex_hepta_contracts::pq_auth::ml_dsa_65_key_id_from_spki;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use sqlx::migrate::Migrator;

use crate::AuthBusClaimRequest;
use crate::AuthBusDeliveryState;
use crate::AuthBusDeliveryStatus;
use crate::EVIDENCE_DATABASE_LINEAGE;
use crate::HeptaEvidenceStore;
use crate::ReplayCheckpoint;

static MIGRATIONS: Migrator = sqlx::migrate!("./migrations");

fn config(path: &std::path::Path) -> SqliteConfig {
    SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(path.canonicalize().unwrap()).unwrap())
}

fn signed_fixture(algorithm: AuthBusAlgorithm) -> (IssuerRegistration, SignedMessage) {
    let classic = ed25519_dalek::SigningKey::from_bytes(&[61; 32]);
    let spki = PqNativeSigningKey::public_spki_from_seed(&[61; 32].into());
    let pq = PqNativeSigningKey::from_owned_seed(
        [61; 32].into(),
        ml_dsa_65_key_id_from_spki(&spki).unwrap(),
    )
    .unwrap();
    let issuer = IssuerRegistration {
        issuer_id: StableId::new("issuer:profile-compat").unwrap(),
        key_epoch: Generation::new(/*value*/ 1).unwrap(),
        verifying_key: match algorithm {
            AuthBusAlgorithm::Ed25519V1 => classic.verifying_key().into(),
            AuthBusAlgorithm::MlDsa65V2 => {
                AuthBusVerifyingKey::from_pq_spki(pq.public_spki()).unwrap()
            }
        },
        revoked: false,
    };
    let claims = SignedMessageClaims {
        issuer_id: issuer.issuer_id.clone(),
        key_epoch: issuer.key_epoch,
        message_id: StableId::new("message:profile-compat").unwrap(),
        subject_id: StableId::new("subject:profile-compat").unwrap(),
        scope_digest: Digest32::of_bytes(b"profile-compat-route"),
        payload_digest: Digest32::of_bytes(b"profile-compat-payload"),
        sequence: 1,
        expires_at_ms: u64::try_from(crate::store::now_millis().unwrap()).unwrap() + 60_000,
    };
    let signature = match algorithm {
        AuthBusAlgorithm::Ed25519V1 => classic.sign(&claims.signing_bytes()).to_bytes().into(),
        AuthBusAlgorithm::MlDsa65V2 => pq
            .sign_exact_message(&claims.signing_bytes_for(algorithm))
            .unwrap()
            .into(),
    };
    (issuer, SignedMessage { claims, signature })
}

async fn publish_pending(store: &HeptaEvidenceStore, prior: ReplayCheckpoint) -> ReplayCheckpoint {
    let pending = store
        .pending_authbus_restore_checkpoint()
        .await
        .unwrap()
        .unwrap();
    assert_eq!(pending.generation, prior.generation + 1);
    store
        .advance_authbus_restore_checkpoint(prior.generation, pending)
        .await
        .unwrap();
    pending
}

#[tokio::test]
async fn classic_and_pq_retained_delivery_survive_normal_checkpoint_reopen() {
    for algorithm in [AuthBusAlgorithm::Ed25519V1, AuthBusAlgorithm::MlDsa65V2] {
        let temp = tempfile::tempdir().unwrap();
        let config = config(temp.path());
        let store = HeptaEvidenceStore::open(&config).await.unwrap();
        let (issuer, message) = signed_fixture(algorithm);
        store.bind_authbus_profile(algorithm).await.unwrap();
        store.pin_authbus_issuer(&issuer).await.unwrap();
        let initial = ReplayCheckpoint {
            generation: 1,
            digest: store.authbus_replay_frontier_digest().await.unwrap(),
        };
        store
            .initialize_authbus_restore_checkpoint(initial)
            .await
            .unwrap();
        assert_eq!(
            store
                .reconcile_authbus_restore_checkpoint(initial)
                .await
                .unwrap(),
            None
        );
        let queued = store
            .enqueue_authbus_message(
                &issuer,
                &message,
                &message.claims.subject_id,
                message.claims.scope_digest,
                b"profile-compat-payload",
            )
            .await
            .unwrap();
        let pending = store
            .pending_authbus_restore_checkpoint()
            .await
            .unwrap()
            .unwrap();
        assert_eq!(
            store
                .reconcile_authbus_restore_checkpoint(initial)
                .await
                .unwrap(),
            Some(pending)
        );
        let clock = store.authbus_time_floor().await.unwrap();
        store.close().await;

        let reopened = HeptaEvidenceStore::open(&config).await.unwrap();
        assert_eq!(
            reopened
                .reconcile_authbus_restore_checkpoint(initial)
                .await
                .unwrap(),
            Some(pending)
        );
        let external = publish_pending(&reopened, initial).await;
        assert_eq!(external, pending);
        reopened.bind_authbus_profile(algorithm).await.unwrap();
        let retained = reopened
            .retained_authbus_delivery(queued.delivery_id)
            .await
            .unwrap();
        assert_eq!(retained.message.claims, message.claims);
        assert_eq!(retained.message.signature, message.signature);
        assert_eq!(retained.payload, b"profile-compat-payload");
        assert_eq!(retained.status, queued);
        let worker = StableId::new("worker:profile-compat").unwrap();
        let delivery = reopened
            .claim_authbus_delivery(
                &issuer,
                AuthBusClaimRequest {
                    delivery_id: queued.delivery_id,
                    subject_id: &message.claims.subject_id,
                    scope_digest: message.claims.scope_digest,
                    worker_id: &worker,
                    lease_ms: 30_000,
                },
            )
            .await
            .unwrap();
        let acknowledgement = Digest32::of_bytes(b"accepted-profile-compat");
        reopened
            .ack_authbus_delivery(&issuer, &delivery.lease, acknowledgement)
            .await
            .unwrap();
        let retained = reopened
            .retained_authbus_delivery(queued.delivery_id)
            .await
            .unwrap();
        assert_eq!(retained.message.claims, message.claims);
        assert_eq!(retained.message.signature, message.signature);
        assert_eq!(retained.payload, b"profile-compat-payload");
        assert_eq!(
            (retained.status.state, retained.status.acknowledgement),
            (AuthBusDeliveryState::Acked, Some(acknowledgement))
        );
        assert_eq!(
            reopened
                .reconcile_authbus_restore_checkpoint(external)
                .await
                .unwrap(),
            None
        );
        assert!(reopened.authbus_time_floor().await.unwrap().wall_time_ms >= clock.wall_time_ms);
    }
}

#[tokio::test]
async fn pq_owner_policy_and_renewed_delivery_recover_through_current_owner() {
    let temp = tempfile::tempdir().unwrap();
    let config = config(temp.path());
    let store = HeptaEvidenceStore::open(&config).await.unwrap();
    let (issuer, message) = signed_fixture(AuthBusAlgorithm::MlDsa65V2);
    store
        .bind_authbus_profile(AuthBusAlgorithm::MlDsa65V2)
        .await
        .unwrap();
    let initial = ReplayCheckpoint {
        generation: 1,
        digest: store.authbus_replay_frontier_digest().await.unwrap(),
    };
    store
        .initialize_authbus_restore_checkpoint(initial)
        .await
        .unwrap();
    let revision = Generation::new(/*value*/ 1).unwrap();
    let policy = Digest32::of_bytes(b"owner-policy-current");
    store
        .pin_authbus_issuer_with_owner_policy(&issuer, revision, policy)
        .await
        .unwrap();
    let external = publish_pending(&store, initial).await;
    let status = store
        .enqueue_authbus_message(
            &issuer,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            b"profile-compat-payload",
        )
        .await
        .unwrap();
    let external = publish_pending(&store, external).await;
    let worker = StableId::new("worker:owner-policy").unwrap();
    let delivery = store
        .claim_authbus_delivery(
            &issuer,
            AuthBusClaimRequest {
                delivery_id: status.delivery_id,
                subject_id: &message.claims.subject_id,
                scope_digest: message.claims.scope_digest,
                worker_id: &worker,
                lease_ms: 10_000,
            },
        )
        .await
        .unwrap();
    let renewed = store
        .renew_authbus_delivery_with_owner_policy(
            &issuer,
            &delivery.lease,
            revision,
            policy,
            /*lease_ms*/ 20_000,
        )
        .await
        .unwrap();
    let leased = store
        .authbus_delivery_status(status.delivery_id)
        .await
        .unwrap();
    store.close().await;
    let reopened = HeptaEvidenceStore::open(&config).await.unwrap();
    assert_eq!(
        reopened
            .reconcile_authbus_restore_checkpoint(external)
            .await
            .unwrap(),
        None
    );
    let retained = reopened
        .retained_authbus_delivery(status.delivery_id)
        .await
        .unwrap();
    assert_eq!(retained.status, leased);
    assert_eq!(retained.message.signature, message.signature);
    reopened
        .ack_authbus_delivery(
            &issuer,
            &renewed,
            Digest32::of_bytes(b"owner-policy-accepted"),
        )
        .await
        .unwrap();
    let next_revision = Generation::new(/*value*/ 2).unwrap();
    reopened
        .pin_authbus_issuer_with_owner_policy(
            &issuer,
            next_revision,
            Digest32::of_bytes(b"owner-policy-next"),
        )
        .await
        .unwrap();
    let next = publish_pending(&reopened, external).await;
    assert_eq!(
        reopened
            .reconcile_authbus_restore_checkpoint(next)
            .await
            .unwrap(),
        None
    );
}

#[tokio::test]
async fn integrated_classic_database_upgrades_without_rewriting_existing_migration_receipts() {
    let temp = tempfile::tempdir().unwrap();
    let config = config(temp.path());
    let path = config.home().join(EVIDENCE_DATABASE_LINEAGE);
    let pool = config.open_durable_evidence_pool(&path).await.unwrap();
    // This is the exact integrated migration set before the three restored
    // migrations: versions 1..=12 plus the independently shipped 18 and 19.
    let integrated = Migrator::with_migrations(
        MIGRATIONS
            .iter()
            .filter(|m| !(13..=15).contains(&m.version))
            .cloned()
            .collect(),
    );
    integrated.run(&pool).await.unwrap();
    let before: Vec<(i64, String, Vec<u8>)> = sqlx::query_as(
        "SELECT version, description, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&pool)
    .await
    .unwrap();
    let (issuer, message) = signed_fixture(AuthBusAlgorithm::Ed25519V1);
    let c = &message.claims;
    let now = crate::store::now_millis().unwrap();
    sqlx::query("INSERT INTO authbus_outbox (delivery_id, issuer_id, key_epoch, message_id, subject_id, scope_digest, payload_digest, sequence, expires_at_ms, signature, payload, state, fence, attempts, available_at_ms, created_at_ms, updated_at_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', 0, 0, ?, ?, ?)")
        .bind(message.delivery_id().as_array().as_slice()).bind(c.issuer_id.as_str())
        .bind(c.key_epoch.get().to_be_bytes().as_slice()).bind(c.message_id.as_str())
        .bind(c.subject_id.as_str()).bind(c.scope_digest.as_array().as_slice())
        .bind(c.payload_digest.as_array().as_slice()).bind(c.sequence.to_be_bytes().as_slice())
        .bind(c.expires_at_ms.to_be_bytes().as_slice()).bind(message.signature.as_slice())
        .bind(b"profile-compat-payload".as_slice()).bind(now).bind(now).bind(now)
        .execute(&pool).await.unwrap();
    pool.close().await;
    drop(pool);
    let upgraded = HeptaEvidenceStore::open(&config).await.unwrap();
    let after: Vec<(i64, String, Vec<u8>)> = sqlx::query_as("SELECT version, description, checksum FROM _sqlx_migrations WHERE version NOT BETWEEN 13 AND 15 ORDER BY version").fetch_all(&upgraded.pool).await.unwrap();
    assert_eq!(after, before);
    let retained = upgraded
        .retained_authbus_delivery(message.delivery_id())
        .await
        .unwrap();
    assert_eq!(retained.message.claims, message.claims);
    assert_eq!(retained.message.signature, message.signature);
    assert_eq!(retained.payload, b"profile-compat-payload");
    assert_eq!(
        retained.status,
        AuthBusDeliveryStatus {
            delivery_id: message.delivery_id(),
            issuer_id: issuer.issuer_id,
            key_epoch: issuer.key_epoch,
            subject_id: c.subject_id.clone(),
            scope_digest: c.scope_digest,
            state: AuthBusDeliveryState::Queued,
            fence: 0,
            attempts: 0,
            available_at_ms: now,
            lease_until_ms: None,
            acknowledgement: None,
        }
    );
    upgraded
        .bind_authbus_profile(AuthBusAlgorithm::Ed25519V1)
        .await
        .unwrap();
    assert!(
        upgraded.authbus_time_floor().await.unwrap().wall_time_ms >= u64::try_from(now).unwrap()
    );
}
