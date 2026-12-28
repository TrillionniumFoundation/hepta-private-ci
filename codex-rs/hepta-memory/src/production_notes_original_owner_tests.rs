//! Original Notes owner cases, using the retained current owner and source envelope.

use super::*;
use pretty_assertions::assert_eq;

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
        let event_payload: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_rejected'",
        ).bind(LEASE).bind(&operation).fetch_one(&store.pool).await?;
        let rejection: serde_json::Value = serde_json::from_str(&event_payload)?;
        assert_eq!(rejection["namespace"], "notes_source_pre_entry_rejection");
        assert_eq!(rejection["operation_id"], operation);
        let reason = rejection["reason"]
            .as_str()
            .ok_or("source rejection reason")?;
        assert!(reason.starts_with(&format!("final-use {stage} rejected:")));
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
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_path)?;
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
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
