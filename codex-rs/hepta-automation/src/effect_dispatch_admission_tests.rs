//! Dispatch/cancellation interleavings and terminal-observation crash recovery.

use pretty_assertions::assert_eq;

use super::tests::prepared_current_v25_store;
use super::tests::prepared_store;
use super::*;
use crate::AuthorizedEffectError;
use crate::AuthorizedEffectOutcome;
use crate::AuthorizedEffectProviderReceipt;
use crate::AuthorizedEffectRecovery;
use crate::AuthorizedEffectRecoveryResult;
use crate::TaskFlowCommand;
use crate::TaskFlowRunState;
use crate::TaskFlowTransition;

#[tokio::test]
async fn cancellation_or_expiry_after_preflight_prevents_the_dispatch_barrier() {
    for cancelled in [false, true] {
        let intent = Sha256Digest::for_bytes(b"effect-intent");
        let payload = Sha256Digest::for_bytes(b"effect-payload");
        let (_temp, _layout, store, fence) = prepared_store(&intent, &payload).await;
        store
            .verify_taskflow_effect_dispatch(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                /*now_ms*/ 21,
            )
            .await
            .expect("live preflight");
        if cancelled {
            let run = store
                .taskflow_run("effect-run")
                .await
                .expect("read")
                .expect("run");
            store
                .apply_taskflow_command(
                    &TaskFlowCommand::new(
                        "effect-run",
                        "cancel-after-preflight",
                        fence.clone(),
                        run.revision,
                        TaskFlowTransition::Cancel {
                            reason: "user_cancelled".to_string(),
                        },
                        /*now_ms*/ 22,
                    )
                    .expect("cancel command"),
                )
                .await
                .expect("cancel run");
        }
        let started_at_ms = if cancelled { 23 } else { 10_020 };
        let result = store
            .begin_effect_dispatch_attempt(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &intent,
                &payload,
                /*provider_effect_key*/ None,
                &Sha256Digest::for_bytes(b"effect-binding"),
                "provider:test",
                /*authority_epoch*/ 7,
                "grant-1",
                &Sha256Digest::for_bytes(b"effect-nonce"),
                "record-effect",
                &fence,
                started_at_ms,
                /*retained_wire_payload*/ None,
            )
            .await;
        assert!(result.is_err());
        assert_eq!(
            store
                .effect_dispatch_attempt("effect-run", "work", /*attempt*/ 1)
                .await
                .expect("attempt"),
            None,
        );
    }
}

async fn admitted_attempt(store: &AutomationStore, fence: &TaskFlowFence) {
    store
        .begin_effect_dispatch_attempt(
            "effect-run",
            "work",
            /*attempt*/ 1,
            &Sha256Digest::for_bytes(b"effect-intent"),
            &Sha256Digest::for_bytes(b"effect-payload"),
            /*provider_effect_key*/ None,
            &Sha256Digest::for_bytes(b"effect-binding"),
            "provider:test",
            /*authority_epoch*/ 7,
            "grant-1",
            &Sha256Digest::for_bytes(b"effect-nonce"),
            "record-effect",
            fence,
            /*started_at_ms*/ 21,
            /*retained_wire_payload*/ None,
        )
        .await
        .expect("admit provider attempt");
}

async fn legacy_admitted_attempt(store: &AutomationStore) {
    // Persist the original v25 row before the profile migrations. Current
    // admission correctly requires columns and guards that did not yet exist.
    sqlx::query(
        "INSERT INTO taskflow_effect_dispatch_attempts (
            owner_agent_id, run_id, step_id, attempt, intent_digest, payload_digest,
            binding_digest, destination_id, authority_epoch, grant_id,
            grant_nonce_digest, record_command_id, started_at_ms, provider_effect_key
         ) VALUES (?, 'effect-run', 'work', 1, ?, ?, ?, 'provider:test', 7,
                   'grant-1', ?, 'record-effect', 21, NULL)",
    )
    .bind(store.taskflow_owner_agent_id().as_str())
    .bind(Sha256Digest::for_bytes(b"effect-intent").as_str())
    .bind(Sha256Digest::for_bytes(b"effect-payload").as_str())
    .bind(Sha256Digest::for_bytes(b"effect-binding").as_str())
    .bind(Sha256Digest::for_bytes(b"effect-nonce").as_str())
    .execute(store.taskflow_pool())
    .await
    .expect("actual pre-profile first barrier");
}

async fn claim_second_attempt(store: &AutomationStore, fence: &TaskFlowFence) -> Sha256Digest {
    let intent = Sha256Digest::for_bytes(b"effect-intent-2");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    store
        .prepare_taskflow_step(
            "effect-run",
            "work",
            /*attempt*/ 2,
            fence,
            &intent,
            &payload,
            "prepare-effect-2",
            /*now_ms*/ 20,
        )
        .await
        .expect("prepare second attempt");
    store
        .claim_taskflow_step(
            "effect-run",
            "work",
            /*attempt*/ 2,
            fence,
            &intent,
            &payload,
            "claim-effect-2",
            /*now_ms*/ 20,
        )
        .await
        .expect("claim second attempt");
    intent
}

#[tokio::test]
async fn rejected_recovery_fence_cannot_append_or_poison_provider_evidence() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    let (_temp, _layout, store, fence) = prepared_store(&intent, &payload).await;
    admitted_attempt(&store, &fence).await;
    let mut wrong_fence = fence.clone();
    wrong_fence.fencing_token = "different-owner-fence".to_string();
    assert!(matches!(
        store
            .recover_authorized_taskflow_effect(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &wrong_fence,
                AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                    provider_ack: None,
                    outcome: AuthorizedEffectOutcome::Succeeded,
                    receipt_digest: Sha256Digest::for_bytes(b"wrong-owner-receipt"),
                }),
                /*observed_at_ms*/ 22,
            )
            .await,
        Err(AuthorizedEffectError::TaskFlow(TaskFlowError::StaleFence)),
    ));
    assert_eq!(
        store
            .effect_dispatch_attempt("effect-run", "work", /*attempt*/ 1)
            .await
            .expect("read")
            .expect("attempt")
            .observation,
        None
    );
    assert_eq!(
        store
            .recover_authorized_taskflow_effect(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                AuthorizedEffectRecovery::ProvenAbsent {
                    proof_digest: Sha256Digest::for_bytes(b"actual-provider-absence"),
                },
                /*observed_at_ms*/ 10_030,
            )
            .await
            .expect("correct historical owner can still report different evidence"),
        AuthorizedEffectRecoveryResult::ProvenAbsent,
    );
}

#[tokio::test]
async fn only_one_unfinished_effect_crosses_the_run_dispatch_barrier() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    let (_temp, _layout, store, fence) = prepared_store(&intent, &payload).await;
    let second_intent = claim_second_attempt(&store, &fence).await;
    for attempt in [1, 2] {
        store
            .verify_taskflow_effect_dispatch(
                "effect-run",
                "work",
                attempt,
                &fence,
                /*now_ms*/ 21,
            )
            .await
            .expect("both preflights preceded provider admission");
    }
    admitted_attempt(&store, &fence).await;
    assert!(matches!(
        store
            .begin_effect_dispatch_attempt(
                "effect-run",
                "work",
                /*attempt*/ 2,
                &second_intent,
                &payload,
                /*provider_effect_key*/ None,
                &Sha256Digest::for_bytes(b"effect-binding-2"),
                "provider:test",
                /*authority_epoch*/ 7,
                "grant-2",
                &Sha256Digest::for_bytes(b"effect-nonce-2"),
                "record-effect-2",
                &fence,
                /*started_at_ms*/ 22,
                /*retained_wire_payload*/ None,
            )
            .await,
        Err(TaskFlowError::Conflict(_)),
    ));
    assert_eq!(
        store
            .effect_dispatch_attempt("effect-run", "work", /*attempt*/ 2)
            .await
            .expect("attempt"),
        None,
    );
    assert!(
        store
            .verify_taskflow_effect_dispatch(
                "effect-run",
                "work",
                /*attempt*/ 2,
                &fence,
                /*now_ms*/ 22,
            )
            .await
            .is_err()
    );
    let run = store
        .taskflow_run("effect-run")
        .await
        .expect("read")
        .expect("run");
    store
        .apply_taskflow_command(
            &TaskFlowCommand::new(
                "effect-run",
                "cancel-single-admitted-effect",
                fence.clone(),
                run.revision,
                TaskFlowTransition::Cancel {
                    reason: "user_cancelled".to_string(),
                },
                /*now_ms*/ 23,
            )
            .expect("cancel command"),
        )
        .await
        .expect("cancel run");
    store
        .recover_authorized_taskflow_effect(
            "effect-run",
            "work",
            /*attempt*/ 1,
            &fence,
            AuthorizedEffectRecovery::ProvenAbsent {
                proof_digest: Sha256Digest::for_bytes(b"provider-proved-absence"),
            },
            /*observed_at_ms*/ 24,
        )
        .await
        .expect("only the admitted effect requires recovery");
    assert_eq!(
        store
            .taskflow_run("effect-run")
            .await
            .expect("read")
            .expect("run")
            .state,
        TaskFlowRunState::Cancelled,
    );
}

#[tokio::test]
async fn legacy_multiple_admitted_effects_retain_their_recovery_fence_and_evidence() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    let (_temp, layout, store, fence) = prepared_current_v25_store(&intent, &payload).await;
    let second_intent = claim_second_attempt(&store, &fence).await;
    legacy_admitted_attempt(&store).await;
    // Model an old store that permitted a second provider barrier before this
    // admission guard existed. Preserve the actual old immutable row shape.
    sqlx::query(
        "INSERT INTO taskflow_effect_dispatch_attempts (
            owner_agent_id, run_id, step_id, attempt, intent_digest, payload_digest,
            binding_digest, destination_id, authority_epoch, grant_id,
            grant_nonce_digest, record_command_id, started_at_ms, provider_effect_key
         ) SELECT owner_agent_id, run_id, step_id, 2, ?, payload_digest,
            binding_digest, destination_id, authority_epoch, 'grant-2', ?,
            'record-effect-2', 22, provider_effect_key
           FROM taskflow_effect_dispatch_attempts
           WHERE owner_agent_id = ? AND run_id = 'effect-run' AND step_id = 'work' AND attempt = 1",
    )
    .bind(second_intent.as_str())
    .bind(Sha256Digest::for_bytes(b"effect-nonce-2").as_str())
    .bind(store.taskflow_owner_agent_id().as_str())
    .execute(store.taskflow_pool())
    .await
    .expect("legacy second barrier");
    store.close().await;
    let store = AutomationStore::open(&layout)
        .await
        .expect("migrate actual pre-profile barriers through the current owner");
    let run = store
        .taskflow_run("effect-run")
        .await
        .expect("read")
        .expect("run");
    store
        .apply_taskflow_command(
            &TaskFlowCommand::new(
                "effect-run",
                "cancel-legacy-effects",
                fence.clone(),
                run.revision,
                TaskFlowTransition::Cancel {
                    reason: "user_cancelled".to_string(),
                },
                /*now_ms*/ 23,
            )
            .expect("cancel command"),
        )
        .await
        .expect("retain cancel intent");
    store.close().await;
    let reopened = AutomationStore::open(&layout)
        .await
        .expect("reopen legacy barriers");
    for (attempt, recovery) in [
        (
            1,
            AuthorizedEffectRecovery::ProvenAbsent {
                proof_digest: Sha256Digest::for_bytes(b"provider-absence-1"),
            },
        ),
        (
            2,
            AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                provider_ack: None,
                outcome: AuthorizedEffectOutcome::Succeeded,
                receipt_digest: Sha256Digest::for_bytes(b"provider-success-2"),
            }),
        ),
    ] {
        assert!(matches!(
            reopened
                .recover_authorized_taskflow_effect(
                    "effect-run",
                    "work",
                    attempt,
                    &fence,
                    recovery,
                    /*observed_at_ms*/ 10_030,
                )
                .await,
            Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Conflict(_))),
        ));
    }
    let retained = reopened
        .taskflow_run("effect-run")
        .await
        .expect("read")
        .expect("run");
    assert_eq!(retained.state, TaskFlowRunState::Indeterminate);
    assert!(retained.cancel_requested);
    assert_eq!(retained.owner_id.as_ref(), Some(&fence.owner_id));
    assert_eq!(retained.generation, Some(fence.generation));
    assert_eq!(retained.fencing_token.as_ref(), Some(&fence.fencing_token));
    let pending = reopened
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("discover both");
    assert_eq!(
        pending
            .iter()
            .map(|effect| effect.attempt)
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    for effect in pending {
        assert!(
            reopened
                .effect_dispatch_attempt(&effect.run_id, &effect.step_id, effect.attempt)
                .await
                .expect("attempt")
                .expect("present")
                .observation
                .is_some()
        );
    }
}

#[tokio::test]
async fn cancellation_waits_for_projection_of_persisted_terminal_provider_evidence() {
    for kind in [
        EffectDispatchObservationKind::ProvenAbsent,
        EffectDispatchObservationKind::Succeeded,
        EffectDispatchObservationKind::Failed,
    ] {
        let intent = Sha256Digest::for_bytes(b"effect-intent");
        let payload = Sha256Digest::for_bytes(b"effect-payload");
        let (_temp, layout, store, fence) = prepared_store(&intent, &payload).await;
        admitted_attempt(&store, &fence).await;
        let evidence = Sha256Digest::for_bytes(b"provider-terminal-evidence");
        store
            .record_effect_dispatch_observation(
                "effect-run",
                "work",
                /*attempt*/ 1,
                kind,
                &evidence,
                /*observed_at_ms*/ 22,
            )
            .await
            .expect("provider observation before step/run projection");
        let run = store
            .taskflow_run("effect-run")
            .await
            .expect("read")
            .expect("run");
        let cancelled = store
            .apply_taskflow_command(
                &TaskFlowCommand::new(
                    "effect-run",
                    "cancel-before-projection",
                    fence.clone(),
                    run.revision,
                    TaskFlowTransition::Cancel {
                        reason: "user_cancelled".to_string(),
                    },
                    /*now_ms*/ 23,
                )
                .expect("cancel command"),
            )
            .await
            .expect("retain cancellation intent");
        assert_eq!(cancelled.state, TaskFlowRunState::Indeterminate);
        store.close().await;
        let reopened = AutomationStore::open(&layout).await.expect("reopen store");
        let pending = reopened
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("restart discovers unprojected terminal observation");
        assert_eq!(pending.len(), 1);
        assert_eq!(
            (
                pending[0].run_id.as_str(),
                pending[0].step_id.as_str(),
                pending[0].attempt
            ),
            ("effect-run", "work", 1)
        );
        let (recovery, expected_state) = match kind {
            EffectDispatchObservationKind::ProvenAbsent => (
                AuthorizedEffectRecovery::ProvenAbsent {
                    proof_digest: evidence,
                },
                TaskFlowRunState::Cancelled,
            ),
            EffectDispatchObservationKind::Succeeded => (
                AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                    provider_ack: None,
                    outcome: AuthorizedEffectOutcome::Succeeded,
                    receipt_digest: evidence,
                }),
                TaskFlowRunState::Succeeded,
            ),
            EffectDispatchObservationKind::Failed => (
                AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                    provider_ack: None,
                    outcome: AuthorizedEffectOutcome::Failed,
                    receipt_digest: evidence,
                }),
                TaskFlowRunState::Failed,
            ),
            EffectDispatchObservationKind::Indeterminate => unreachable!(),
        };
        reopened
            .recover_authorized_taskflow_effect(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                recovery,
                /*observed_at_ms*/ 10_030,
            )
            .await
            .expect("finish the exact durable provider observation after expiry");
        let terminal = reopened
            .taskflow_run("effect-run")
            .await
            .expect("read")
            .expect("run");
        assert_eq!(terminal.state, expected_state);
        assert!(terminal.cancel_requested);
        assert!(
            reopened
                .pending_authorized_taskflow_effects(/*limit*/ 8)
                .await
                .expect("completed projection leaves the recovery scan")
                .is_empty()
        );
    }
}

#[tokio::test]
async fn completed_absence_does_not_quarantine_a_later_cancellation() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    let (_temp, _layout, store, fence) = prepared_store(&intent, &payload).await;
    admitted_attempt(&store, &fence).await;
    let recovery = AuthorizedEffectRecovery::ProvenAbsent {
        proof_digest: Sha256Digest::for_bytes(b"provider-proved-absence"),
    };
    store
        .recover_authorized_taskflow_effect(
            "effect-run",
            "work",
            /*attempt*/ 1,
            &fence,
            recovery.clone(),
            /*observed_at_ms*/ 22,
        )
        .await
        .expect("complete absence projections");
    let mut new_fence = fence.clone();
    new_fence.generation += 1;
    new_fence.fencing_token = "effect-fence-2".to_string();
    let run = store
        .claim_taskflow_run(
            "effect-run",
            &new_fence,
            /*now_ms*/ 23,
            /*lease_duration_ms*/ 1_000,
        )
        .await
        .expect("claim safely requeued run");
    // Replaying the exact completed old attempt must not mutate the new lease.
    assert_eq!(
        store
            .recover_authorized_taskflow_effect(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                recovery,
                /*observed_at_ms*/ 24,
            )
            .await
            .expect("historical recovery"),
        AuthorizedEffectRecoveryResult::ProvenAbsent,
    );
    let cancelled = store
        .apply_taskflow_command(
            &TaskFlowCommand::new(
                "effect-run",
                "cancel-after-completed-absence",
                new_fence,
                run.revision,
                TaskFlowTransition::Cancel {
                    reason: "user_cancelled".to_string(),
                },
                /*now_ms*/ 25,
            )
            .expect("cancel command"),
        )
        .await
        .expect("no unresolved effect remains");
    assert_eq!(cancelled.state, TaskFlowRunState::Cancelled);
}

#[tokio::test]
async fn reconciled_provider_absence_allows_a_new_fenced_owner() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    let (_temp, layout, store, fence) = prepared_store(&intent, &payload).await;
    admitted_attempt(&store, &fence).await;
    for recovery in [
        AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
            provider_ack: None,
            outcome: AuthorizedEffectOutcome::Indeterminate,
            receipt_digest: Sha256Digest::for_bytes(b"provider-unknown"),
        }),
        AuthorizedEffectRecovery::ProvenAbsent {
            proof_digest: Sha256Digest::for_bytes(b"provider-proved-absence"),
        },
    ] {
        store
            .recover_authorized_taskflow_effect(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                recovery,
                /*observed_at_ms*/ 22,
            )
            .await
            .expect("settle provider evidence");
    }
    store.close().await;
    let reopened = AutomationStore::open(&layout)
        .await
        .expect("reopen reconciled absence");
    let mut new_fence = fence.clone();
    new_fence.generation += 1;
    new_fence.fencing_token = "effect-fence-2".to_string();
    let run = reopened
        .claim_taskflow_run(
            "effect-run",
            &new_fence,
            /*now_ms*/ 23,
            /*lease_duration_ms*/ 1_000,
        )
        .await
        .expect("effective reconciliation permits a fresh lease");
    assert_eq!(run.state, TaskFlowRunState::Queued);
    assert_eq!(run.generation, Some(new_fence.generation));
    assert!(
        reopened
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("old effect is fully projected")
            .is_empty()
    );
}

#[tokio::test]
async fn legacy_two_non_absent_observations_keep_the_original_recovery_owner() {
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let payload = Sha256Digest::for_bytes(b"effect-payload");
    let (_temp, layout, store, fence) = prepared_current_v25_store(&intent, &payload).await;
    let second_intent = claim_second_attempt(&store, &fence).await;
    legacy_admitted_attempt(&store).await;
    // Use the same historical row fixture as the existing legacy test. This
    // models persisted old data, not fresh admission or real provider contact.
    sqlx::query(
        "INSERT INTO taskflow_effect_dispatch_attempts (
            owner_agent_id, run_id, step_id, attempt, intent_digest, payload_digest,
            binding_digest, destination_id, authority_epoch, grant_id,
            grant_nonce_digest, record_command_id, started_at_ms, provider_effect_key
         ) SELECT owner_agent_id, run_id, step_id, 2, ?, payload_digest,
            binding_digest, destination_id, authority_epoch, 'grant-2', ?,
            'record-effect-2', 22, provider_effect_key
           FROM taskflow_effect_dispatch_attempts
           WHERE owner_agent_id = ? AND run_id = 'effect-run' AND step_id = 'work' AND attempt = 1",
    )
    .bind(second_intent.as_str())
    .bind(Sha256Digest::for_bytes(b"effect-nonce-2").as_str())
    .bind(store.taskflow_owner_agent_id().as_str())
    .execute(store.taskflow_pool())
    .await
    .expect("legacy second barrier");
    store.close().await;
    let store = AutomationStore::open(&layout)
        .await
        .expect("migrate actual pre-profile barriers through the current owner");
    let original = store
        .taskflow_run("effect-run")
        .await
        .expect("read original owner")
        .expect("run");
    store.close().await;
    let reopened = AutomationStore::open(&layout)
        .await
        .expect("cold legacy history");
    for attempt in [1, 2] {
        let evidence = Sha256Digest::for_bytes(format!("provider-success-{attempt}").as_bytes());
        assert!(matches!(
            reopened
                .recover_authorized_taskflow_effect(
                    "effect-run",
                    "work",
                    attempt,
                    &fence,
                    AuthorizedEffectRecovery::Observed(AuthorizedEffectProviderReceipt {
                        provider_ack: None,
                        outcome: AuthorizedEffectOutcome::Succeeded,
                        receipt_digest: evidence.clone(),
                    }),
                    /*observed_at_ms*/ 10_030,
                )
                .await,
            Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Conflict(_))),
        ));
        let durable = reopened
            .effect_dispatch_attempt("effect-run", "work", attempt)
            .await
            .expect("retained attempt")
            .expect("present");
        let observation = durable.observation.expect("actual retained observation");
        assert_eq!(observation.kind, EffectDispatchObservationKind::Succeeded);
        assert_eq!(observation.evidence_digest, evidence);
        let step = reopened
            .read_taskflow_step("effect-run", "work", attempt, &fence)
            .await
            .expect("original step")
            .expect("present");
        assert_eq!(step.state, crate::TaskFlowStepState::Claimed);
        assert!(step.receipt_digest.is_none());
        assert!(step.final_outcome.is_none());
    }
    let retained = reopened
        .taskflow_run("effect-run")
        .await
        .expect("retained owner")
        .expect("run");
    assert_eq!(retained.state, TaskFlowRunState::Indeterminate);
    assert!(!retained.cancel_requested);
    assert_eq!(
        (
            &retained.owner_id,
            retained.owner_epoch,
            retained.generation,
            &retained.fencing_token,
            retained.lease_expires_at_ms,
        ),
        (
            &original.owner_id,
            original.owner_epoch,
            original.generation,
            &original.fencing_token,
            original.lease_expires_at_ms,
        )
    );
    assert_eq!(
        reopened
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("both unresolved projections")
            .iter()
            .map(|effect| effect.attempt)
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
}
