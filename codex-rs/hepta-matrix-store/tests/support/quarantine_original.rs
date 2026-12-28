use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn tombstone_refuses_to_orphan_an_active_dispatch() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent()?;
    let room_id = room("!active-dispatch:example.test")?;
    let store = store_and_room(&temp, &room_id).await?;
    store
        .bind_room_thread(&RoomThreadBindingDraft {
            room_id: room_id.clone(),
            binding_revision: 1,
            generation: 1,
            project_id: room_project_idempotency_key(&agent_id, &room_id),
            thread_id: Some("thread-active".to_string()),
            changed_at_ms: 2,
        })
        .await?;
    let target = event("$active-target")?;
    let timeline = mutation(
        target.clone(),
        room_id.clone(),
        MatrixSyncMutationBodyV2::Timeline {
            event_type: "m.room.message".to_string(),
            payload: b"active".to_vec(),
        },
        /*at_ms*/ 10,
    )?;
    store
        .apply_sync_decision_v2(&commit(
            /*expected*/ None,
            "s1",
            /*observed_at_ms*/ 11,
            vec![timeline],
        ))
        .await?;
    let begun = store
        .begin_inbox_dispatch(&target, /*begun_at_ms*/ 12)
        .await?;
    let redaction_source = event("$active-redaction")?;
    let redaction = mutation(
        redaction_source.clone(),
        room_id.clone(),
        MatrixSyncMutationBodyV2::Redaction {
            target_event_id: target.clone(),
        },
        /*at_ms*/ 13,
    )?;
    // Quarantine preserves the dispatched identity while committing the deletion
    // and sync cursor; it neither settles the external turn nor orphans its record.
    assert_eq!(
        dispositions(
            store
                .apply_sync_decision_v2(&commit(
                    Some("s1"),
                    "s2",
                    /*observed_at_ms*/ 14,
                    vec![redaction],
                ))
                .await?
        )?,
        vec![MatrixSyncMutationDispositionV2::Applied]
    );
    assert!(store.inbox(&target).await?.is_none());
    assert_eq!(store.inbox_dispatch(&target).await?, Some(begun));
    assert_eq!(
        store
            .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1)
            .await?
            .ok_or("checkpoint")?
            .next_batch,
        "s2"
    );
    assert_eq!(
        store
            .ingest_inbox(&inbox_draft(
                redaction_source,
                room_id,
                b"failed decision left no ledger",
                /*at_ms*/ 15,
            )?)
            .await,
        Err(MatrixDurableError::AccessDenied)
    );
    Ok(())
}

#[tokio::test]
async fn quarantine_retains_binding_and_blocks_fresh_claim_phases_but_allows_release() -> TestResult
{
    use codex_hepta_matrix_store::MatrixDispatchAttemptEventKind;
    use codex_hepta_matrix_store::MatrixOutboxAuthorityWitness;

    for prepared in [false, true] {
        let temp = TempDir::new()?;
        let agent_id = agent()?;
        let room_id = room("!quarantine-phases:example.test")?;
        let store = store_and_room(&temp, &room_id).await?;
        store
            .bind_room_thread(&RoomThreadBindingDraft {
                room_id: room_id.clone(),
                binding_revision: 1,
                generation: 1,
                project_id: room_project_idempotency_key(&agent_id, &room_id),
                thread_id: Some("thread-quarantine-phases".to_string()),
                changed_at_ms: 2,
            })
            .await?;
        let target = event("$quarantine-phases-target")?;
        store
            .ingest_inbox(&inbox_draft(
                target.clone(),
                room_id.clone(),
                b"retained input",
                /*at_ms*/ 10,
            )?)
            .await?;
        let dispatch = store
            .begin_inbox_dispatch(&target, /*begun_at_ms*/ 12)
            .await?;
        let draft = OutboxDraft {
            logical_outbox_id: "quarantine-phases-outbox".to_string(),
            revision: 1,
            txn_id: transaction_id("quarantine-phases-outbox", /*revision*/ 1)?,
            room_id: room_id.clone(),
            kind: OutboxKind::Final,
            payload: b"unentered output".to_vec(),
            binding_revision: 1,
            generation: 1,
            created_at_ms: 13,
        };
        store.enqueue_outbox(&draft).await?;
        let claim = store
            .claim_outbox_fenced(/*now_ms*/ 14, /*lease_ms*/ 100, /*limit*/ 1)
            .await?
            .pop()
            .ok_or("missing exact fenced claim")?;
        if prepared {
            store
                .record_outbox_prepared(&claim, /*recorded_at_ms*/ 15)
                .await?;
        }
        store
            .apply_sync_decision_v2(&commit(
                /*expected*/ None,
                "quarantined-phases",
                /*observed_at_ms*/ 21,
                vec![mutation(
                    event("$quarantine-phases-redaction")?,
                    room_id.clone(),
                    MatrixSyncMutationBodyV2::Redaction {
                        target_event_id: target.clone(),
                    },
                    /*at_ms*/ 20,
                )?],
            ))
            .await?;
        let events = store.dispatch_attempt_events(&draft.txn_id).await?;
        let original_binding = store
            .bind_room(&RoomBindingDraft {
                room_id: room_id.clone(),
                agent_user_id: user(AGENT_USER_ID)?,
                expected_revision: Some(1),
                generation: 1,
                changed_at_ms: 22,
            })
            .await?;
        assert_eq!(
            (original_binding.revision, original_binding.generation),
            (1, 1)
        );
        let next_generation = RoomBindingDraft {
            room_id: room_id.clone(),
            agent_user_id: user(AGENT_USER_ID)?,
            expected_revision: Some(1),
            generation: 2,
            changed_at_ms: 22,
        };
        assert_eq!(
            store.bind_room(&next_generation).await,
            Err(MatrixDurableError::AccessDenied)
        );
        assert_eq!(
            store
                .record_outbox_prepared(&claim, /*recorded_at_ms*/ 22)
                .await,
            Err(MatrixDurableError::AccessDenied),
        );
        // These validly shaped fixture fields are not a verified grant. The
        // original quarantine check must reject before any witness is stored.
        let witness = MatrixOutboxAuthorityWitness {
            authority_epoch: 1,
            revocation_revision: 1,
            grant_id: "quarantined-store-fixture".to_string(),
            verified_use_witness_sha256: "a".repeat(/*n*/ 64),
            revocation_head_sha256: "b".repeat(/*n*/ 64),
        };
        assert_eq!(
            store
                .record_outbox_authorized(&claim, &witness, /*recorded_at_ms*/ 22)
                .await,
            Err(MatrixDurableError::AccessDenied),
        );
        assert_eq!(
            store
                .record_outbox_dispatching(&claim, /*recorded_at_ms*/ 22)
                .await,
            Err(MatrixDurableError::AccessDenied),
        );
        assert_eq!(store.dispatch_attempt_events(&draft.txn_id).await?, events);
        assert_eq!(store.inbox_dispatch(&target).await?, Some(dispatch.clone()));
        assert!(
            store
                .claim_outbox_fenced(/*now_ms*/ 23, /*lease_ms*/ 100, /*limit*/ 1)
                .await?
                .is_empty()
        );
        // Releasing this exact unentered owner after its lease expires is an
        // observation/cleanup path, not permission to dispatch in quarantine.
        store
            .release_outbox_claim_canceled(&claim, /*recorded_at_ms*/ 115)
            .await?;
        let released = store.dispatch_attempt_events(&draft.txn_id).await?;
        assert_eq!(released.len(), events.len() + 2);
        assert_eq!(
            released[events.len()].event_kind,
            MatrixDispatchAttemptEventKind::Canceled
        );
        assert_eq!(
            released[events.len() + 1].event_kind,
            MatrixDispatchAttemptEventKind::RetryScheduled
        );
        store.close().await;
        let reopened =
            MatrixDurableStore::open(&layout(&temp, &agent_id)?, MatrixDurableConfig::default())
                .await?;
        assert!(
            reopened
                .is_scope_quarantined(&room_id, /*binding_revision*/ 1, /*generation*/ 1)
                .await?
        );
        assert_eq!(
            reopened.bind_room(&next_generation).await,
            Err(MatrixDurableError::AccessDenied)
        );
        assert_eq!(reopened.inbox_dispatch(&target).await?, Some(dispatch));
        assert!(
            reopened
                .claim_outbox_fenced(/*now_ms*/ 116, /*lease_ms*/ 100, /*limit*/ 1)
                .await?
                .is_empty()
        );
        reopened.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn quarantine_refuses_fresh_inbox_admission_but_preserves_exact_entered_replay() -> TestResult
{
    for phase in ["begun", "queued", "admitted"] {
        let temp = TempDir::new()?;
        let agent_id = agent()?;
        let room_id = room("!quarantine-admission:example.test")?;
        let store = store_and_room(&temp, &room_id).await?;
        let project_id = room_project_idempotency_key(&agent_id, &room_id);
        store
            .bind_room_thread(&RoomThreadBindingDraft {
                room_id: room_id.clone(),
                binding_revision: 1,
                generation: 1,
                project_id: project_id.clone(),
                thread_id: None,
                changed_at_ms: 2,
            })
            .await?;
        let target = event("$quarantine-admission-target")?;
        store
            .ingest_inbox(&inbox_draft(
                target.clone(),
                room_id.clone(),
                b"retained admission input",
                /*at_ms*/ 10,
            )?)
            .await?;
        let begun = store
            .begin_inbox_dispatch(&target, /*begun_at_ms*/ 12)
            .await?;
        let queued = InboxQueuedDraft {
            event_id: target.clone(),
            client_user_message_id: begun.client_user_message_id.clone(),
            project_id: project_id.clone(),
            thread_id: "thread-quarantine-admission".to_string(),
            queued_submission_id: "queue-quarantine-admission".to_string(),
            queued_at_ms: 13,
        };
        if phase != "begun" {
            store.record_inbox_queued(&queued).await?;
        }
        let mut admission = InboxAdmissionDraft {
            event_id: target.clone(),
            client_user_message_id: begun.client_user_message_id.clone(),
            project_id: project_id.clone(),
            thread_id: queued.thread_id.clone(),
            queued_submission_id: (phase != "begun").then(|| queued.queued_submission_id.clone()),
            turn_id: "turn-quarantine-admission".to_string(),
            admitted_at_ms: 14,
        };
        if phase == "admitted" {
            store.record_inbox_admitted(&admission).await?;
        }
        store
            .apply_sync_decision_v2(&commit(
                /*expected*/ None,
                "quarantine-admission",
                /*observed_at_ms*/ 21,
                vec![mutation(
                    event("$quarantine-admission-redaction")?,
                    room_id.clone(),
                    MatrixSyncMutationBodyV2::Redaction {
                        target_event_id: target.clone(),
                    },
                    /*at_ms*/ 20,
                )?],
            ))
            .await?;
        assert!(
            store
                .is_scope_quarantined(&room_id, /*binding_revision*/ 1, /*generation*/ 1)
                .await?
        );
        let retained = store
            .inbox_dispatch(&target)
            .await?
            .ok_or("retained dispatch")?;
        let binding = store
            .room_thread(&room_id, /*binding_revision*/ 1, /*generation*/ 1)
            .await?;
        let cursor = store
            .read_changes(/*after_cursor*/ 0, /*limit*/ 100)
            .await?
            .latest_cursor;
        assert_eq!(
            store
                .bind_room_thread(&RoomThreadBindingDraft {
                    room_id: room_id.clone(),
                    binding_revision: 1,
                    generation: 1,
                    project_id,
                    thread_id: Some(queued.thread_id.clone()),
                    changed_at_ms: 22,
                })
                .await,
            Err(MatrixDurableError::AccessDenied),
        );
        if phase == "begun" {
            assert_eq!(
                store.record_inbox_queued(&queued).await,
                Err(MatrixDurableError::AccessDenied)
            );
        } else {
            assert_eq!(store.record_inbox_queued(&queued).await?, retained);
        }
        admission.admitted_at_ms = 22;
        if phase == "admitted" {
            assert_eq!(store.record_inbox_admitted(&admission).await?, retained);
            let mut different_turn = admission.clone();
            different_turn.turn_id = "different-quarantined-turn".to_string();
            assert_eq!(
                store.record_inbox_admitted(&different_turn).await,
                Err(MatrixDurableError::Conflict)
            );
        } else {
            assert_eq!(
                store.record_inbox_admitted(&admission).await,
                Err(MatrixDurableError::AccessDenied)
            );
        }
        assert_eq!(
            store
                .begin_inbox_dispatch(&target, /*begun_at_ms*/ 23)
                .await,
            Err(MatrixDurableError::AccessDenied)
        );
        assert_eq!(store.inbox_dispatch(&target).await?, Some(retained.clone()));
        assert_eq!(
            store
                .room_thread(&room_id, /*binding_revision*/ 1, /*generation*/ 1)
                .await?,
            binding
        );
        assert_eq!(
            store
                .read_changes(/*after_cursor*/ 0, /*limit*/ 100)
                .await?
                .latest_cursor,
            cursor
        );
        store.close().await;
        let reopened =
            MatrixDurableStore::open(&layout(&temp, &agent_id)?, MatrixDurableConfig::default())
                .await?;
        if phase == "admitted" {
            assert_eq!(reopened.record_inbox_admitted(&admission).await?, retained);
        } else {
            assert_eq!(
                reopened.record_inbox_admitted(&admission).await,
                Err(MatrixDurableError::AccessDenied)
            );
        }
        assert_eq!(reopened.inbox_dispatch(&target).await?, Some(retained));
        assert_eq!(
            reopened
                .read_changes(/*after_cursor*/ 0, /*limit*/ 100)
                .await?
                .latest_cursor,
            cursor
        );
        reopened.close().await;
    }
    Ok(())
}
