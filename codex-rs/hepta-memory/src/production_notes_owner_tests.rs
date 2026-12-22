//! Real SQLite durability and reopen tests with an explicit observer fixture.
//! No fixture authority below is a production issuer or native-device proof.

use super::*;
use crate::NotesTargetIdentity;
use crate::notes_operation_intent;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;
const LEASE: &str = "notes-owner-recovery-fixture";

struct Verifier;
impl ProductionAuthorityVerifier for Verifier {
    fn verify(&self, _lease: &ProductionAuthorityLease, _owner: &AgentId) -> Result<(), String> {
        Ok(())
    }
}

struct Observer {
    destination: String,
    receipt: String,
    observations: AtomicUsize,
    retirements: AtomicUsize,
    lose_first_ack: AtomicBool,
}
impl ProductionOutboxTarget for Observer {
    fn dispatch<'a>(&'a self, _request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        panic!("recovery must never dispatch an effect")
    }
}
impl FinalUseProductionOutboxTarget for Observer {
    fn destination_id(&self) -> &str {
        &self.destination
    }
    fn observe_terminal<'a>(
        &'a self,
        _request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        self.observations.fetch_add(1, Ordering::SeqCst);
        Box::pin(async {
            ProductionTerminalObservation::Applied {
                receipt: self.receipt.clone(),
            }
        })
    }
    fn retire_notes_receipt(
        &self,
        permit: &NotesRetirementPermit,
    ) -> Result<crate::ProductionRetirementAck, String> {
        assert_eq!(permit.receipt(), self.receipt);
        assert_eq!(permit.request().operation_destination_id, self.destination);
        self.retirements.fetch_add(1, Ordering::SeqCst);
        if self.lose_first_ack.swap(false, Ordering::SeqCst) {
            return Err("explicit fixture lost retirement acknowledgement".to_string());
        }
        crate::ProductionRetirementAck::from_validated_target(permit.request(), permit.receipt())
    }
}

fn source(owner: &AgentId, epoch: u64) -> TestResult<ProductionAuthorityLease> {
    Ok(ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(format!("notes-fixture-{epoch}").as_bytes()),
        /*authority_epoch*/ 1,
        epoch,
        /*lease_expires_at_unix_seconds*/ 4_000_000_000,
        ProductionAuthorityToken::from_verified_bytes(
            format!("notes-fixture-token-{epoch}").into_bytes(),
        )?,
    )?)
}

fn fixture() -> TestResult<(String, NotesTargetIdentity, Observer)> {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../tests/fixtures/notes-target-v1.json"))?;
    let payload = fixture["request_utf8"]
        .as_str()
        .ok_or("payload")?
        .to_string();
    let request: serde_json::Value = serde_json::from_str(&payload)?;
    let identity: NotesTargetIdentity = serde_json::from_value(request["target"].clone())?;
    let observer = Observer {
        destination: identity.destination_id(),
        receipt: fixture["application_response_utf8"]
            .as_str()
            .ok_or("receipt")?
            .to_string(),
        observations: AtomicUsize::new(0),
        retirements: AtomicUsize::new(0),
        lose_first_ack: AtomicBool::new(true),
    };
    Ok((payload, identity, observer))
}

async fn prepare(
    writer: &ProductionDurableWriter,
    payload: String,
    identity: &NotesTargetIdentity,
) -> TestResult<String> {
    let intent = notes_operation_intent(
        identity,
        &payload,
        StableId::new(writer.owner_agent_id().as_str())?,
        Generation::new(1)?,
    )?;
    let queued = writer
        .prepare_operation(intent, crate::NOTES_REPLACE_TOPIC_V1, payload)
        .await?;
    writer
        .mark_indeterminate(
            &queued.occurrence_key,
            "fixture app applied; effect reply lost",
        )
        .await?;
    Ok(queued.occurrence_key)
}

#[tokio::test]
async fn failed_terminal_persistence_never_acks_and_reopened_writer_retries_exact_retirement()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d18")?;
    let layout = fleet.layout().agent(&owner);
    let store = CognitiveStore::open(&layout).await?;
    let authority = source(&owner, 1)?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        authority.clone(),
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let (payload, identity, target) = fixture()?;
    let operation = prepare(&writer, payload, &identity).await?;
    assert_eq!(
        writer.retained_notes_terminal_receipt(&operation).await?,
        None
    );
    assert!(
        writer
            .retained_notes_terminal_receipt("absent-original-operation")
            .await
            .is_err()
    );
    assert!(
        writer
            .retire_notes_receipt(&target, &operation)
            .await
            .is_err()
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
    sqlx::query("CREATE TRIGGER notes_fixture_fail_terminal BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind = 'reconcile_committed' BEGIN SELECT RAISE(ABORT, 'fixture durability failure'); END").execute(&store.pool).await?;
    assert!(
        writer
            .reconcile_target_batch(&target, /*limit*/ 1)
            .await
            .is_err()
    );
    assert_eq!(
        writer.status(&operation).await?,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
    sqlx::query("DROP TRIGGER notes_fixture_fail_terminal")
        .execute(&store.pool)
        .await?;
    assert_eq!(
        writer.reconcile_target_batch(&target, /*limit*/ 1).await?,
        1
    );
    assert_eq!(
        writer.status(&operation).await?,
        LocalOutcomeState::Committed
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
    let event_payload: String = sqlx::query_scalar("SELECT payload_json FROM cognitive_local_events WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'")
        .bind(LEASE).bind(&operation).fetch_one(&store.pool).await?;
    let request = writer
        .reconciliation_request(&operation, &identity.destination_id())
        .await?;
    let persisted =
        terminal_journal::committed_terminal_observation(&request, &event_payload)?.receipt;
    assert_eq!(persisted, target.receipt);
    let anchor_before_observation = writer.recovery_anchor().await?;
    assert_eq!(
        writer.retained_notes_terminal_receipt(&operation).await?,
        Some(target.receipt.clone())
    );
    assert_eq!(writer.recovery_anchor().await?, anchor_before_observation);
    drop(writer);
    store.close().await;
    let reopened_store = CognitiveStore::open(&layout).await?;
    let reopened = ProductionDurableWriter::open_with_live_verifier(
        reopened_store,
        authority,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    assert_eq!(
        reopened
            .reconcile_target_batch(&target, /*limit*/ 1)
            .await?,
        0
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 2);
    let reopened_anchor = reopened.recovery_anchor().await?;
    assert_eq!(
        reopened.retained_notes_terminal_receipt(&operation).await?,
        Some(target.receipt.clone())
    );
    assert_eq!(reopened.recovery_anchor().await?, reopened_anchor);
    assert_eq!(
        target.observations.load(Ordering::SeqCst),
        2,
        "reopen retries metadata retirement only"
    );
    Ok(())
}

#[tokio::test]
async fn inherited_notes_settlement_preserves_complete_receipt_under_successor_fence() -> TestResult
{
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d17")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let (payload, identity, target) = fixture()?;
    let operation = prepare(&writer, payload, &identity).await?;
    // Normal release must not hide the unresolved application effect. Use the
    // existing test clock seam to exercise the separate expiry transition at
    // the persisted deadline, without weakening the production lease fence.
    assert!(matches!(
        writer.release().await,
        Err(ProductionWriterError::Local(
            LocalLeaseOutboxError::IllegalTransition(reason)
        )) if reason.contains(&operation)
    ));
    let expiry = writer.authority().lease_expires_at_unix_seconds;
    assert!(matches!(
        writer.lease.expire_lease_at_unix_seconds(expiry - 1).await,
        Err(LocalLeaseOutboxError::StaleFence(_))
    ));
    assert_eq!(
        writer.status(&operation).await?,
        LocalOutcomeState::Indeterminate
    );
    let expired = writer.lease.expire_lease_at_unix_seconds(expiry).await?;
    assert_eq!(expired.state, crate::LocalLeaseState::RolledBack);
    assert_eq!(expired.generation, 1);
    assert_eq!(expired.owner_epoch, Some(1));
    drop(writer);
    let successor = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, 2)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 2,
    )
    .await?;
    assert_eq!(successor.generation(), 2);
    assert_eq!(
        successor.status(&operation).await?,
        LocalOutcomeState::Indeterminate
    );
    let request = successor
        .reconciliation_request(&operation, &identity.destination_id())
        .await?;
    successor
        .settle_inherited_dispatch_outcome(
            request,
            "fixture-original-claim".to_string(),
            ProductionTargetOutcome::Committed {
                receipt: target.receipt.clone(),
            },
        )
        .await?;
    let (event_payload, generation): (String, i64) = sqlx::query_as("SELECT payload_json, generation FROM cognitive_local_events WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'")
        .bind(LEASE).bind(&operation).fetch_one(&store.pool).await?;
    let request = successor
        .reconciliation_request(&operation, &identity.destination_id())
        .await?;
    let persisted =
        terminal_journal::committed_terminal_observation(&request, &event_payload)?.receipt;
    assert_eq!(persisted, target.receipt);
    assert_eq!(generation, 2);
    Ok(())
}

#[test]
fn committed_notes_observation_keeps_historical_grant_binding() -> TestResult {
    // Pure codec fixture: no writer, issuer, grant claim or destination effect.
    let (payload, identity, target) = fixture()?;
    let historical_digest = Sha256Digest::for_bytes(b"original-observation-owner");
    let recovered_digest = Sha256Digest::for_bytes(b"recovered-observation-owner");
    let mut request = ProductionDispatchRequest {
        schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
        namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
        lease_id: LEASE.to_string(),
        occurrence_key: "retained-notes-observation-fixture".to_string(),
        topic: crate::NOTES_REPLACE_TOPIC_V1.to_string(),
        payload_sha256: Sha256Digest::for_bytes(payload.as_bytes()),
        payload_json: payload,
        idempotency_key: "retained-notes-observation-fixture".to_string(),
        operation_scope_sha256: Sha256Digest::for_bytes(b"notes-codec-scope"),
        operation_subject_id: "notes-codec-subject".to_string(),
        operation_destination_id: identity.destination_id(),
        operation_semantic_sha256: Sha256Digest::for_bytes(b"notes-codec-operation"),
        operation_policy_generation: 1,
        expected_predecessor_sha256: None,
        operation_digest: historical_digest.clone(),
    };
    let (outcome, payload) = terminal_journal::encode_terminal_observation(
        &request,
        TerminalObservation::Committed {
            receipt: &target.receipt,
        },
    )?;
    request.operation_digest = recovered_digest.clone();
    let retained = terminal_journal::committed_terminal_observation(&request, &payload)?;
    assert_eq!(outcome, LocalReconcileOutcome::Committed);
    assert_eq!(retained.receipt, target.receipt);
    assert_eq!(retained.operation_digest, historical_digest);
    assert_eq!(request.operation_digest, recovered_digest);
    Ok(())
}

#[path = "production_retained_operation_tests.rs"]
mod retained_operation_tests;

#[tokio::test]
async fn generic_terminal_outcomes_cannot_replace_notes_application_evidence() -> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d19")?;
    let mut observed = Vec::new();
    let mut expected = Vec::new();
    for route in [
        "reconcile_committed",
        "reconcile_rejected",
        "apply",
        "reject",
        "rollback",
    ] {
        let fleet_path = temp.path().join(route);
        crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            source(&owner, /*epoch*/ 1)?,
            Arc::new(Verifier),
            LEASE,
            /*generation*/ 1,
        )
        .await?;
        let (payload, identity, target) = fixture()?;
        let operation = prepare(&writer, payload, &identity).await?;
        writer
            .reconcile(&operation, LocalReconcileOutcome::StillIndeterminate)
            .await?;
        for outcome in [
            LocalReconcileOutcome::Committed,
            LocalReconcileOutcome::Rejected,
        ] {
            let structured = writer
                .lease
                .reconcile_with_payload(
                    operation.clone(),
                    outcome,
                    "unverified structured terminal observation".to_string(),
                )
                .await;
            assert!(matches!(
                structured,
                Err(LocalLeaseOutboxError::AccessDenied(_))
            ));
        }
        let result = match route {
            "reconcile_committed" => {
                writer
                    .reconcile(&operation, LocalReconcileOutcome::Committed)
                    .await
            }
            "reconcile_rejected" => {
                writer
                    .reconcile(&operation, LocalReconcileOutcome::Rejected)
                    .await
            }
            "apply" => {
                writer
                    .apply(&operation, "unverified application receipt")
                    .await
            }
            "reject" => writer.reject(&operation, "unverified rejection").await,
            "rollback" => {
                writer
                    .rollback_occurrence(&operation, "cancel unknown effect")
                    .await
            }
            _ => unreachable!(),
        };
        let denied = matches!(
            result,
            Err(ProductionWriterError::Local(
                LocalLeaseOutboxError::AccessDenied(_)
            ))
        );
        let state_after_attempt = writer.status(&operation).await?;
        let recovered = writer.reconcile_target_batch(&target, /*limit*/ 1).await?;
        let persisted: Option<String> = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
        )
        .bind(LEASE)
        .bind(&operation)
        .fetch_optional(&store.pool)
        .await?;
        let request = writer
            .observation_request(&operation, &identity.destination_id())
            .await?;
        let persisted = persisted
            .map(|payload| {
                terminal_journal::committed_terminal_observation(&request, &payload)
                    .map(|observation| observation.receipt)
            })
            .transpose()?;
        observed.push((
            route,
            denied,
            state_after_attempt,
            recovered,
            persisted,
            target.retirements.load(Ordering::SeqCst),
        ));
        expected.push((
            route,
            true,
            LocalOutcomeState::Indeterminate,
            1,
            Some(target.receipt.clone()),
            1,
        ));
        store.close().await;
    }
    assert_eq!(observed, expected);
    Ok(())
}

#[cfg(unix)]
#[tokio::test]
async fn original_final_use_rejection_preserves_notes_no_entry_settlement() -> TestResult {
    use codex_hepta_contracts::AuthorityClock;
    use codex_hepta_contracts::AuthorityTrustError;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::FinalUseRevocations;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;

    struct EntryClock {
        calls: AtomicUsize,
        expire_after: usize,
    }
    impl AuthorityClock for EntryClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            Ok(
                if self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst) >= self.expire_after {
                    1_120_000
                } else {
                    1_000_000
                },
            )
        }
    }

    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d20")?;
    for (stage, expire_after) in [("claim", 0), ("entry", 2), ("storage-failure", 0)] {
        let fleet_path = temp.path().join(stage);
        std::fs::create_dir(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            source(&owner, /*epoch*/ 1)?,
            Arc::new(Verifier),
            LEASE,
            /*generation*/ 1,
        )
        .await?;
        let (payload, identity, target) = fixture()?;
        let intent = notes_operation_intent(
            &identity,
            &payload,
            StableId::new(owner.as_str())?,
            Generation::new(/*value*/ 1)?,
        )?;
        let queued = writer
            .prepare_operation(intent, crate::NOTES_REPLACE_TOPIC_V1, payload)
            .await?;
        let binding = writer
            .final_use_binding(&queued, &identity.destination_id())
            .await?;
        let authority_dir = fleet_path.join("final-use");
        std::fs::create_dir(&authority_dir)?;
        std::fs::set_permissions(
            &authority_dir,
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )?;
        let issuer = SigningKey::from_bytes(&[85; 32]);
        let clock = Arc::new(EntryClock {
            calls: AtomicUsize::new(/*v*/ 0),
            expire_after,
        });
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &authority_dir,
            "notes-fixture-issuer".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            clock.clone(),
        )?;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "notes-fixture-issuer".to_string(),
            authority_epoch: 71,
            grant_id: format!("notes-rejected-{stage}"),
            nonce: [86; 32],
            binding: binding.clone(),
            not_before_unix_ms: 999_000,
            expires_at_unix_ms: 1_060_000,
        };
        let signature = issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
        let signed = SignedFinalUseGrant { grant, signature };
        clock.calls.store(/*val*/ 0, Ordering::SeqCst);
        let target = Arc::new(target);
        let dispatcher = ProductionFinalUseOutboxDispatcher::attach(authority, target.clone());
        let operation = queued.occurrence_key.clone();
        if stage == "storage-failure" {
            sqlx::query("CREATE TRIGGER notes_fixture_fail_rejection BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind = 'reconcile_rejected' BEGIN SELECT RAISE(ABORT, 'fixture rejection durability failure'); END").execute(&store.pool).await?;
        }
        assert!(matches!(
            dispatcher
                .dispatch(&writer, &signed, &binding, queued)
                .await,
            Err(ProductionWriterError::FinalUse(_))
        ));
        if stage == "storage-failure" {
            assert_eq!(
                writer.status(&operation).await?,
                LocalOutcomeState::Indeterminate
            );
            let rejected: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'reconcile_rejected'").fetch_one(&store.pool).await?;
            assert_eq!(rejected, 0);
            assert_eq!(
                (
                    target.observations.load(Ordering::SeqCst),
                    target.retirements.load(Ordering::SeqCst)
                ),
                (0, 0)
            );
            store.close().await;
            continue;
        }
        assert_eq!(
            writer.status(&operation).await?,
            LocalOutcomeState::Rejected
        );
        let reason: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_rejected'",
        ).bind(LEASE).bind(&operation).fetch_one(&store.pool).await?;
        let rejection: serde_json::Value = serde_json::from_str(&reason)?;
        assert_eq!(rejection["namespace"], "notes_source_pre_entry_rejection");
        assert!(
            rejection["reason"]
                .as_str()
                .ok_or("source rejection reason")?
                .starts_with(&format!("final-use {stage} rejected:"))
        );
        assert_eq!(rejection["operation_id"], operation);
        assert_eq!(
            writer.retained_notes_terminal_receipt(&operation).await?,
            None
        );
        assert_eq!(
            (
                target.observations.load(Ordering::SeqCst),
                target.retirements.load(Ordering::SeqCst)
            ),
            (0, 0)
        );
        store.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn notes_queued_cancellation_remains_available_before_effect_boundary() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d21")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, /*epoch*/ 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let (payload, identity, target) = fixture()?;
    let intent = notes_operation_intent(
        &identity,
        &payload,
        StableId::new(owner.as_str())?,
        Generation::new(/*value*/ 1)?,
    )?;
    let queued = writer
        .prepare_operation(intent, crate::NOTES_REPLACE_TOPIC_V1, payload)
        .await?;
    let cancelled = writer
        .rollback_occurrence(&queued.occurrence_key, "cancel before dispatch")
        .await?;
    assert_eq!(cancelled.state, LocalOutcomeState::RolledBack);
    assert_eq!(
        writer.status(&queued.occurrence_key).await?,
        LocalOutcomeState::RolledBack
    );
    assert_eq!(
        writer.reconcile_target_batch(&target, /*limit*/ 1).await?,
        0
    );
    assert_eq!(
        (
            target.observations.load(Ordering::SeqCst),
            target.retirements.load(Ordering::SeqCst)
        ),
        (0, 0)
    );
    store.close().await;
    Ok(())
}

#[path = "production_notes_previous_tests.rs"]
mod previous_recovery_tests;

#[path = "production_notes_cancellation_owner_tests.rs"]
mod cancellation_tests;
#[path = "production_notes_read_fence_tests.rs"]
mod read_fence_tests;

#[tokio::test]
async fn notes_writer_clone_cannot_close_the_live_original_pool() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d26")?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, /*epoch*/ 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let duplicate = writer.clone();
    assert!(duplicate.close().await.is_err());
    writer.verify_current_authority().await?;
    writer.close().await?;
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn original_writer_close_waits_for_checked_out_connection_with_live_wal_reader() -> TestResult
{
    use sqlx::Connection;
    use std::future::Future;
    use std::task::Poll;

    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d27")?;
    let layout = fleet.layout().agent(&owner);
    let genesis = CognitiveStore::open(&layout).await?;
    let initial_cut = genesis.recovery_anchor().await?;
    genesis.close().await;
    let authority = source(&owner, /*epoch*/ 1)?;
    let verifier = Arc::new(Verifier);
    let store = CognitiveStore::open_with_recovery(
        &layout,
        crate::CognitiveRecoveryRequirement::ExactCurrentCut(&initial_cut),
        &authority,
        verifier.as_ref(),
    )
    .await?;
    let path = store.path().to_path_buf();
    let pool = store.pool.clone();
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store,
        authority.clone(),
        verifier.clone(),
        LEASE,
        /*generation*/ 1,
    )
    .await?;

    // An independent physical SQLite reader pins the original WAL snapshot.
    // It is not a pool clone and must remain independently owned after close.
    let sqlite = codex_state::SqliteConfig::new_for_testing(
        codex_utils_absolute_path::AbsolutePathBuf::try_from(temp.path().to_path_buf())?,
    );
    let reader_pool = sqlite.open_read_only_pool(&path).await?;
    let mut reader = reader_pool.acquire().await?.detach();
    reader_pool.close().await;
    sqlx::query("BEGIN").execute(&mut reader).await?;
    let observed_owner: String =
        sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
            .fetch_one(&mut reader)
            .await?;
    assert_eq!(observed_owner, owner.as_str());
    writer
        .admit("close-barrier-committed", "test", "{}")
        .await?;
    let current_cut = writer.recovery_anchor().await?;
    let mut wal_path = path.as_os_str().to_os_string();
    wal_path.push("-wal");
    assert!(std::fs::metadata(std::path::PathBuf::from(wal_path))?.len() > 0);

    let checked_out = pool.acquire().await?;
    let close = writer.close();
    tokio::pin!(close);
    let first_poll = std::future::poll_fn(|cx| Poll::Ready(close.as_mut().poll(cx))).await;
    assert!(first_poll.is_pending());
    assert!(pool.is_closed());
    assert!(
        CognitiveStore::open(&layout).await.is_err(),
        "the original recovery fence must remain held while close is pending"
    );
    let still_observed: String =
        sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
            .fetch_one(&mut reader)
            .await?;
    assert_eq!(still_observed, owner.as_str());

    drop(checked_out);
    close.await?;
    assert!(pool.acquire().await.is_err());
    // Closing the owner pool does not pretend to close this independent reader.
    let after_owner_close: String =
        sqlx::query_scalar("SELECT owner_agent_id FROM cognitive_meta WHERE singleton = 1")
            .fetch_one(&mut reader)
            .await?;
    assert_eq!(after_owner_close, owner.as_str());
    sqlx::query("ROLLBACK").execute(&mut reader).await?;
    reader.close().await?;

    let reopened = CognitiveStore::open_with_recovery(
        &layout,
        crate::CognitiveRecoveryRequirement::ExactCurrentCut(&current_cut),
        &authority,
        verifier.as_ref(),
    )
    .await?;
    assert_eq!(reopened.recovery_anchor().await?, current_cut);
    reopened.close().await;
    Ok(())
}
