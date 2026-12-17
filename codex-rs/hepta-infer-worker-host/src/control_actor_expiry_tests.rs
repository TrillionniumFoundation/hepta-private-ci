use super::*;
use pretty_assertions::assert_eq;

fn actor_with_clock(
    journal: PathBuf,
    now: u64,
) -> (NativeJournalWriterActor, Arc<std::sync::atomic::AtomicU64>) {
    let clock = Arc::new(std::sync::atomic::AtomicU64::new(now));
    let actor = NativeJournalWriterActor::spawn_with_clock(
        journal,
        /*capacity*/ 8,
        NativeWriterLimits::default(),
        WriterClock {
            test_now: Some(Arc::clone(&clock)),
        },
    )
    .unwrap();
    (actor, clock)
}

#[tokio::test]
async fn queued_bind_and_dispatch_use_the_writer_clock_instead_of_submission_time() {
    const NOW: u64 = 1_000_000;
    for bind in [true, false] {
        for before_validity in [false, true] {
            let directory = tempfile::tempdir().unwrap();
            let journal = directory.path().join("queued-authority.journal");
            let (actor, clock) = actor_with_clock(journal.clone(), NOW);
            let writer = actor.handle();
            let plan = Arc::new(signed::plan("queued-authority", NOW));
            writer
                .reserve(
                    signed::request("queued-authority"),
                    /*maximum_in_flight*/ 1,
                )
                .await
                .unwrap();
            if !bind {
                writer
                    .bind_execution("queued-authority".to_string(), Arc::clone(&plan), NOW)
                    .await
                    .unwrap();
            }
            let before = writer
                .record("queued-authority".to_string())
                .await
                .unwrap()
                .unwrap();
            let release = pause(&writer);
            let submitting = writer.clone();
            let queued_plan = Arc::clone(&plan);
            let caller = tokio::spawn(async move {
                if bind {
                    submitting
                        .bind_execution("queued-authority".to_string(), queued_plan, NOW)
                        .await
                } else {
                    submitting
                        .prepare_authorized_dispatch_raw(
                            "queued-authority".to_string(),
                            signed::dispatch("thread-queued"),
                            queued_plan,
                            NOW,
                        )
                        .await
                        .map(|(record, abort)| {
                            drop(abort);
                            record
                        })
                }
            });
            tokio::time::timeout(Duration::from_secs(5), async {
                while writer.queue_metrics().unwrap().ordinary_depth != 1 {
                    tokio::task::yield_now().await;
                }
            })
            .await
            .unwrap();
            clock.store(
                if before_validity {
                    NOW - 11
                } else {
                    plan.valid_until_unix_ms()
                },
                std::sync::atomic::Ordering::SeqCst,
            );
            release.send(()).unwrap();
            assert_eq!(
                tokio::time::timeout(Duration::from_secs(5), caller)
                    .await
                    .unwrap()
                    .unwrap()
                    .err(),
                Some(NativeControlActorError::Control("InvalidTime".to_string()))
            );
            assert_eq!(
                writer.record("queued-authority".to_string()).await.unwrap(),
                Some(before.clone())
            );
            actor.shutdown().await.unwrap();
            let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
            assert_eq!(reopened.native_record("queued-authority"), Some(&before));
        }
    }
}

#[tokio::test]
async fn queued_settlement_expiry_retains_terminal_facts_without_text_or_reference() {
    use codex_hepta_infer_core::control_contracts::OutputStorageMode;
    use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
    use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
    const NOW: u64 = 1_000_000;
    const PRIVATE: &str = "queued-expiry-private-sentinel";
    for storage in [
        OutputStorageMode::DigestOnly,
        OutputStorageMode::ExternalEncrypted,
    ] {
        let directory = tempfile::tempdir().unwrap();
        let journal = directory.path().join("queued-settlement.journal");
        let (actor, clock) = actor_with_clock(journal.clone(), NOW);
        let writer = actor.handle();
        let plan = Arc::new(signed::plan_with_storage("expiry", NOW, storage));
        writer
            .reserve(signed::request("expiry"), /*maximum_in_flight*/ 1)
            .await
            .unwrap();
        writer
            .bind_execution("expiry".to_string(), Arc::clone(&plan), NOW)
            .await
            .unwrap();
        let dispatched = writer
            .prepare_authorized_dispatch(
                "expiry".to_string(),
                signed::dispatch("thread-expiry"),
                Arc::clone(&plan),
                NOW,
            )
            .await
            .unwrap()
            .cross_effect_boundary();
        dispatched.started("turn-expiry".to_string()).await.unwrap();
        writer.cancel("expiry".to_string()).await.unwrap();
        let mut output = signed::terminal_output("thread-expiry", "turn-expiry", PRIVATE);
        output.owner_authority = NativeOwnerAuthority::Lost {
            reason: "original owner lost".to_string(),
        };
        let expected = output.clone();
        let protected_output = if storage == OutputStorageMode::ExternalEncrypted {
            Some(
                ProtectedOutput::external_encrypted(
                    NOW,
                    plan.output_policy(),
                    PRIVATE.as_bytes(),
                    "vault://vault-1/queued-object".to_string(),
                    "c".repeat(64),
                )
                .unwrap(),
            )
        } else {
            None
        };
        let release = pause(&writer);
        let (reply, response) = oneshot::channel();
        writer
            .send(Command::SettleAuthorized {
                request_id: "expiry".to_string(),
                plan: Arc::clone(&plan),
                output,
                protected_output,
                reply,
            })
            .unwrap();
        clock.store(
            plan.output_policy().delete_after_unix_ms,
            std::sync::atomic::Ordering::SeqCst,
        );
        release.send(()).unwrap();
        let settled = tokio::time::timeout(Duration::from_secs(5), response)
            .await
            .unwrap()
            .unwrap()
            .unwrap();
        let observed = settled.observation.as_ref().unwrap();
        assert_eq!(settled.state, NativeReservationState::Released);
        assert!(settled.cancel_requested);
        assert!(settled.protected_output.is_none());
        let mut expected = expected;
        expected.output.clear();
        expected.boundary_status = NativeBoundaryStatus::Quarantined;
        expected.stop_reason = Some(
            "output data policy expired; execution facts retained without output authority"
                .to_string(),
        );
        assert_eq!(observed, &expected);
        assert!(observed.terminal_observed);
        assert!(observed.output.is_empty());
        assert!(!observed.succeeded());
        let raw = std::fs::read_to_string(&journal).unwrap();
        assert!(!raw.contains(PRIVATE));
        assert!(!raw.contains("vault://vault-1/queued-object"));
        actor.shutdown().await.unwrap();
        let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("expiry"), Some(&settled));
    }
}

fn recovery_plan(id: &str, now: u64) -> Arc<RecoveryExecutionPlan> {
    let (trust, bundle) = signed::authority_bundle(
        id,
        now,
        codex_hepta_infer_core::control_contracts::OutputStorageMode::DigestOnly,
    );
    Arc::new(
        codex_hepta_infer_core::recovery_contracts::verify_execution_plan_for_recovery(
            &trust, &bundle,
        )
        .unwrap(),
    )
}

fn recovery_receipt(
    plan: &RecoveryExecutionPlan,
    record: &NativeRunRecord,
    issued: u64,
    expires: u64,
) -> Arc<VerifiedRecoveryReconciliationReceipt> {
    use codex_hepta_infer_core::control_contracts::ReconciledTerminalStatus;
    use codex_hepta_infer_core::control_contracts::TrustRole;
    use codex_hepta_infer_core::recovery_contracts::RecoveryReconciliationReceipt;
    use codex_hepta_infer_core::recovery_contracts::SignedRecoveryReconciliationReceipt;
    let key = ed25519_dalek::SigningKey::from_bytes(&[5; 32]);
    let trust = vec![signed::trust_key(
        "receipt-key",
        "reconciler",
        TrustRole::ReconciliationIssuer,
        &key,
    )];
    let dispatch = record.dispatch.as_ref().unwrap();
    let receipt = RecoveryReconciliationReceipt {
        schema_version: 1,
        issuer_id: "reconciler".to_string(),
        issuer_authority_epoch: 3,
        execution_authority_epoch: plan.execution_authority_epoch(),
        request_id: plan.request_id().to_string(),
        principal_id: plan.principal_id().to_string(),
        execution_binding_digest: plan.execution_binding_digest().to_string(),
        dispatch_digest: signed::digest(
            b"hepta.inference-control.native-dispatch.v1\0",
            &serde_json::to_vec(dispatch).unwrap(),
        ),
        thread_id: dispatch.thread_id.clone(),
        turn_id: record.turn_id.clone().unwrap(),
        provider_id: plan.provider_id().to_string(),
        model_digest: plan.model_digest().to_string(),
        terminal_sequence: 1,
        terminal_status: ReconciledTerminalStatus::Failed,
        output_digest: None,
        encrypted_output_reference: None,
        observed_output_tokens: Some(7),
        usage_microunits: Some(42),
        issued_at_unix_ms: issued,
        expires_at_unix_ms: expires,
    };
    let signature = signed::signature(
        "receipt-key",
        "reconciler",
        &key,
        &receipt.signing_bytes().unwrap(),
    );
    Arc::new(
        codex_hepta_infer_core::recovery_contracts::verify_recovery_reconciliation_receipt(
            issued,
            &trust,
            plan,
            &SignedRecoveryReconciliationReceipt { receipt, signature },
        )
        .unwrap(),
    )
}

fn recovery_retirement(
    plan: &RecoveryExecutionPlan,
    record: &NativeRunRecord,
    issued: u64,
    expires: u64,
) -> Arc<VerifiedRecoveryRetirement> {
    use codex_hepta_infer_core::control_contracts::TrustRole;
    use codex_hepta_infer_core::recovery_contracts::RecoveryIndeterminateRetirement;
    use codex_hepta_infer_core::recovery_contracts::SignedRecoveryIndeterminateRetirement;
    let key_a = ed25519_dalek::SigningKey::from_bytes(&[6; 32]);
    let key_b = ed25519_dalek::SigningKey::from_bytes(&[7; 32]);
    let trust = vec![
        signed::trust_key(
            "operator-a",
            "operator-a",
            TrustRole::RetirementOperator,
            &key_a,
        ),
        signed::trust_key(
            "operator-b",
            "operator-b",
            TrustRole::RetirementOperator,
            &key_b,
        ),
    ];
    let retirement = RecoveryIndeterminateRetirement {
        schema_version: 1,
        operator_authority_epoch: 3,
        execution_authority_epoch: plan.execution_authority_epoch(),
        request_id: plan.request_id().to_string(),
        principal_id: plan.principal_id().to_string(),
        execution_binding_digest: plan.execution_binding_digest().to_string(),
        dispatch_digest: signed::digest(
            b"hepta.inference-control.native-dispatch.v1\0",
            &serde_json::to_vec(record.dispatch.as_ref().unwrap()).unwrap(),
        ),
        record_revision: record.revision,
        reason_code: "provider_unrecoverable".to_string(),
        reason: "two operators attest that terminal truth cannot be recovered".to_string(),
        issued_at_unix_ms: issued,
        expires_at_unix_ms: expires,
    };
    let message = retirement.signing_bytes().unwrap();
    let approvals = vec![
        signed::signature("operator-a", "operator-a", &key_a, &message),
        signed::signature("operator-b", "operator-b", &key_b, &message),
    ];
    Arc::new(
        codex_hepta_infer_core::recovery_contracts::verify_recovery_retirement(
            issued,
            &trust,
            plan,
            &SignedRecoveryIndeterminateRetirement {
                retirement,
                approvals,
            },
        )
        .unwrap(),
    )
}

struct IndeterminateActor {
    actor: NativeJournalWriterActor,
    writer: NativeJournalWriterHandle,
    clock: Arc<std::sync::atomic::AtomicU64>,
    plan: Arc<RecoveryExecutionPlan>,
    record: NativeRunRecord,
}

async fn indeterminate_actor(journal: PathBuf, now: u64) -> IndeterminateActor {
    use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
    use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
    use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
    let (actor, clock) = actor_with_clock(journal, now);
    let writer = actor.handle();
    let plan = Arc::new(signed::plan("recover", now));
    writer
        .reserve(signed::request("recover"), /*maximum_in_flight*/ 1)
        .await
        .unwrap();
    writer
        .bind_execution("recover".to_string(), Arc::clone(&plan), now)
        .await
        .unwrap();
    writer
        .prepare_authorized_dispatch(
            "recover".to_string(),
            signed::dispatch("thread-recover"),
            Arc::clone(&plan),
            now,
        )
        .await
        .unwrap()
        .cross_effect_boundary()
        .started("turn-recover".to_string())
        .await
        .unwrap();
    let mut output = signed::terminal_output("thread-recover", "turn-recover", "");
    output.status = NativeRunStatus::Indeterminate;
    output.boundary_status = NativeBoundaryStatus::Indeterminate;
    output.terminal_observed = false;
    output.owner_authority = NativeOwnerAuthority::Unverified;
    output.codex_terminal_correlation_digest = None;
    let record = writer
        .settle_authorized(
            "recover".to_string(),
            plan,
            now,
            output,
            /*protected_output*/ None,
        )
        .await
        .unwrap();
    assert_eq!(record.state, NativeReservationState::Indeterminate);
    IndeterminateActor {
        actor,
        writer,
        clock,
        plan: recovery_plan("recover", now),
        record,
    }
}

#[tokio::test]
async fn queued_recovery_and_retirement_cannot_outlive_their_own_signed_window() {
    const NOW: u64 = 1_000_000;
    for retire in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let journal = directory.path().join("expired-recovery.journal");
        let IndeterminateActor {
            actor,
            writer,
            clock,
            plan,
            record: before,
        } = indeterminate_actor(journal.clone(), NOW).await;
        let (reply, response) = oneshot::channel();
        let command = if retire {
            Command::RetireRecovery {
                request_id: "recover".to_string(),
                plan: Arc::clone(&plan),
                verified: recovery_retirement(&plan, &before, NOW, NOW + 10),
                reply,
            }
        } else {
            Command::ReconcileRecovery {
                request_id: "recover".to_string(),
                plan: Arc::clone(&plan),
                verified: recovery_receipt(&plan, &before, NOW, NOW + 10),
                reply,
            }
        };
        let release = pause(&writer);
        writer.send(command).unwrap();
        clock.store(NOW + 10, std::sync::atomic::Ordering::SeqCst);
        release.send(()).unwrap();
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(5), response)
                .await
                .unwrap()
                .unwrap()
                .err(),
            Some(NativeControlActorError::Control("InvalidTime".to_string()))
        );
        assert_eq!(
            writer.record("recover".to_string()).await.unwrap(),
            Some(before.clone())
        );
        actor.shutdown().await.unwrap();
        let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("recover"), Some(&before));
    }
}

#[tokio::test]
async fn fresh_recovery_and_retirement_remain_valid_after_the_original_dispatch_lease() {
    const NOW: u64 = 1_000_000;
    for retire in [false, true] {
        let directory = tempfile::tempdir().unwrap();
        let journal = directory.path().join("fresh-recovery.journal");
        let IndeterminateActor {
            actor,
            writer,
            clock,
            plan,
            record: before,
        } = indeterminate_actor(journal.clone(), NOW).await;
        let recovery_now = NOW + 60_001;
        clock.store(recovery_now, std::sync::atomic::Ordering::SeqCst);
        assert!(
            signed::plan("recover", NOW)
                .assert_valid_at(recovery_now)
                .is_err()
        );
        let reconciler = NativeReconcilerActor::new(writer.clone());
        let after = if retire {
            reconciler
                .retire(
                    "recover".to_string(),
                    Arc::clone(&plan),
                    recovery_retirement(&plan, &before, recovery_now, recovery_now + 100),
                )
                .await
                .unwrap()
        } else {
            reconciler
                .reconcile(
                    "recover".to_string(),
                    Arc::clone(&plan),
                    recovery_receipt(&plan, &before, recovery_now, recovery_now + 100),
                )
                .await
                .unwrap()
        };
        assert_eq!(after.state, NativeReservationState::Released);
        assert_eq!(after.dispatch, before.dispatch);
        assert_eq!(after.turn_id, before.turn_id);
        assert!(after.protected_output.is_none());
        if retire {
            assert!(after.retirement.is_some());
        } else {
            let observed = after.observation.as_ref().unwrap();
            assert!(observed.terminal_observed);
            assert!(observed.output.is_empty());
            assert!(!observed.succeeded());
            assert!(after.reconciliation.is_some());
        }
        actor.shutdown().await.unwrap();
        let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("recover"), Some(&after));
    }
}
