//! Real mutable-row checks against the complete frozen parent loader.

use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_contracts::Sha256Digest;
use tempfile::TempDir;

use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::framing::frame_part;

enum ExpectedLoad {
    Accept,
    Reject(&'static str),
}

fn fixture(fence: &CompactFence) -> Vec<CompactPersistenceEvent> {
    let checkpoint = Sha256Digest::for_bytes(b"metadata-checkpoint");
    let kinds = [
        CompactPersistenceEventKind::Intent {
            checkpoint_id: "metadata-checkpoint".to_string(),
            checkpoint_revision: 3,
            checkpoint_sha256: checkpoint.clone(),
            parent_sha256: Sha256Digest::for_bytes(b"metadata-parent"),
        },
        CompactPersistenceEventKind::CheckpointCommitted {
            checkpoint_sha256: checkpoint.clone(),
        },
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: checkpoint,
            expected_revision: 3,
        },
    ];
    let mut previous = Sha256Digest::for_bytes(b"hepta-memory:compact-persistence:empty:v1");
    let mut entries = Vec::new();
    for kind in kinds {
        let mut entry = CompactPersistenceEvent {
            schema_version: crate::COMPACT_PERSISTENCE_SCHEMA_VERSION,
            namespace: crate::COMPACT_PERSISTENCE_NAMESPACE.to_string(),
            sequence: entries.len() as u64 + 1,
            operation_id: "metadata-operation".to_string(),
            authority_epoch: fence.authority_epoch,
            owner_epoch: fence.owner_epoch,
            generation: fence.generation,
            fencing_token: fence.fencing_token.clone(),
            kind,
            previous_sha256: previous,
            event_sha256: Sha256Digest::for_bytes(b"placeholder"),
        };
        entry.event_sha256 = original_fixture_event_digest(&entry);
        previous = entry.event_sha256.clone();
        entries.push(entry);
    }
    entries
}

async fn compare_current_rows(executor: &LocalCompactExecutor, expectation: ExpectedLoad) {
    let mut transaction = executor.store.pool.begin().await.expect("read transaction");
    let original = executor
        .original_load_journal(&mut transaction)
        .await
        .map(|journal| journal.snapshot())
        .map_err(|error| error.to_string());
    let current = executor
        .load_journal(&mut transaction)
        .await
        .map(|journal| journal.snapshot())
        .map_err(|error| error.to_string());
    assert_eq!(current, original);
    match expectation {
        ExpectedLoad::Accept => assert!(current.is_ok()),
        ExpectedLoad::Reject(fragment) => {
            assert!(
                current
                    .expect_err("the current row is corrupt")
                    .contains(fragment)
            );
        }
    }
    transaction.rollback().await.expect("read rollback");
}

async fn restore_second_row(executor: &LocalCompactExecutor, original: &CompactPersistenceEvent) {
    sqlx::query(
        "UPDATE cognitive_compact_events
         SET owner_agent_id = ?, authority_epoch = ?, owner_epoch = ?,
             generation = ?, fencing_token = ?, event_json = ?,
             previous_sha256 = ?, event_sha256 = ?,
             lease_id = NULL, lease_head_sha256 = NULL,
             compact_previous_sha256 = NULL, compact_event_binding_sha256 = NULL
         WHERE journal_id = ? AND sequence = 2",
    )
    .bind(executor.store.owner_agent_id().as_str())
    .bind(i64::try_from(executor.fence.authority_epoch).expect("fixture epoch"))
    .bind(i64::try_from(executor.fence.owner_epoch).expect("fixture epoch"))
    .bind(i64::try_from(executor.fence.generation).expect("fixture generation"))
    .bind(&executor.fence.fencing_token)
    .bind(serde_json::to_string(original).expect("original complete JSON"))
    .bind(original.previous_sha256.as_str())
    .bind(original.event_sha256.as_str())
    .bind(&executor.journal_id)
    .execute(&executor.store.pool)
    .await
    .expect("restore exact original metadata and JSON");
}

#[tokio::test]
async fn warm_position_hints_recheck_mutated_current_rows_and_recover_exactly() {
    let temp = TempDir::new().expect("temp");
    let owner = agent_id(/*suffix*/ 239);
    let agent_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&agent_layout).await.expect("store");
    let fence = CompactFence {
        authority_epoch: 7,
        owner_epoch: 11,
        generation: 13,
        fencing_token: "metadata-fence".to_string(),
    };
    let executor = store
        .open_local_compact_executor("metadata-journal", fence.clone())
        .await
        .expect("executor");
    let entries = fixture(&fence);
    let mut transaction = store.pool.begin().await.expect("insert transaction");
    for entry in &entries {
        executor
            .insert_event(&mut transaction, entry)
            .await
            .expect("original insert");
    }
    transaction.commit().await.expect("fixture commit");
    compare_current_rows(&executor, ExpectedLoad::Accept).await;
    compare_current_rows(&executor, ExpectedLoad::Accept).await;

    let trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
         WHERE type = 'trigger' AND name = 'cognitive_compact_events_no_update'",
    )
    .fetch_one(&store.pool)
    .await
    .expect("original trigger");
    sqlx::query("DROP TRIGGER cognitive_compact_events_no_update")
        .execute(&store.pool)
        .await
        .expect("controlled corruption fixture");

    // The invalid payload coexists with earlier metadata faults. The complete
    // original loader must still choose the same earlier error after a hit.
    let changes = [
        (
            "authority_epoch = NULL, event_json = '{'",
            "missing a valid authority epoch",
        ),
        (
            "owner_epoch = NULL, event_json = '{'",
            "missing a valid owner epoch",
        ),
        (
            "owner_agent_id = '00000000-0000-4000-8000-0000000000ee', event_json = '{'",
            "owner or fence does not match",
        ),
        (
            "generation = 14, event_json = '{'",
            "owner or fence does not match",
        ),
        (
            "fencing_token = 'foreign-fence', event_json = '{'",
            "owner or fence does not match",
        ),
        ("event_json = '{'", "serialization failed"),
        (
            "previous_sha256 = '0000000000000000000000000000000000000000000000000000000000000000'",
            "metadata does not match",
        ),
        (
            "event_sha256 = '0000000000000000000000000000000000000000000000000000000000000000'",
            "metadata does not match",
        ),
        ("lease_id = 'orphan-binding'", "partially populated"),
    ];
    for (assignment, error) in changes {
        let sql = format!(
            "UPDATE cognitive_compact_events SET {assignment}
             WHERE journal_id = ? AND sequence = 2"
        );
        sqlx::query(sqlx::AssertSqlSafe(sql))
            .bind(&executor.journal_id)
            .execute(&store.pool)
            .await
            .expect("persist changed current row");
        compare_current_rows(&executor, ExpectedLoad::Reject(error)).await;
        restore_second_row(&executor, &entries[1]).await;
        compare_current_rows(&executor, ExpectedLoad::Accept).await;
    }

    let mut changed = entries[1].clone();
    changed.operation_id.push_str(":different-complete-input");
    sqlx::query(
        "UPDATE cognitive_compact_events SET event_json = ?
         WHERE journal_id = ? AND sequence = 2",
    )
    .bind(serde_json::to_string(&changed).expect("changed but parseable JSON"))
    .bind(&executor.journal_id)
    .execute(&store.pool)
    .await
    .expect("persist JSON change");
    compare_current_rows(
        &executor,
        ExpectedLoad::Reject("event binding or digest mismatch"),
    )
    .await;
    restore_second_row(&executor, &entries[1]).await;
    compare_current_rows(&executor, ExpectedLoad::Accept).await;
    sqlx::query(sqlx::AssertSqlSafe(trigger))
        .execute(&store.pool)
        .await
        .expect("restore original trigger");

    let expected = executor
        .read_verified_journal()
        .await
        .expect("complete final journal")
        .snapshot();
    store.pool.close().await;
    drop(executor);
    drop(store);
    let reopened_store = CognitiveStore::open(&agent_layout)
        .await
        .expect("original full reopen checks");
    let reopened_executor = reopened_store
        .open_local_compact_executor("metadata-journal", fence)
        .await
        .expect("reopened executor");
    assert_eq!(
        reopened_executor
            .read_verified_journal()
            .await
            .expect("reopened complete journal")
            .snapshot(),
        expected,
    );
}

// The complete parent loader and hash below are appended mechanically by the
// source preparer. The loader changes only its name and replaces the prior
// memo decode with serde_json::from_str to keep an independent parser oracle.

impl LocalCompactExecutor {
    async fn original_load_journal(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
    ) -> Result<CompactPersistenceJournal, LocalCompactExecutorError> {
        let rows = sqlx::query(
            "SELECT sequence, owner_agent_id, authority_epoch, owner_epoch,
                    generation, fencing_token,
                    event_json, previous_sha256, event_sha256,
                    lease_id, lease_head_sha256, compact_previous_sha256,
                    compact_event_binding_sha256
             FROM cognitive_compact_events
             WHERE journal_id = ?
             ORDER BY sequence",
        )
        .bind(&self.journal_id)
        .fetch_all(&mut **transaction)
        .await
        .map_err(crate::cognitive_store::unavailable)?;
        if rows.len() > MAX_JOURNAL_EVENTS {
            return Err(LocalCompactExecutorError::Corrupt(format!(
                "journal exceeds {MAX_JOURNAL_EVENTS} event reopen limit"
            )));
        }
        let mut entries = Vec::with_capacity(rows.len());
        for row in rows {
            let sequence: i64 = row
                .try_get("sequence")
                .map_err(crate::cognitive_store::unavailable)?;
            let owner_agent_id: &str = row
                .try_get("owner_agent_id")
                .map_err(crate::cognitive_store::unavailable)?;
            let authority_epoch: Option<i64> = row
                .try_get("authority_epoch")
                .map_err(crate::cognitive_store::unavailable)?;
            let owner_epoch: Option<i64> = row
                .try_get("owner_epoch")
                .map_err(crate::cognitive_store::unavailable)?;
            let generation: i64 = row
                .try_get("generation")
                .map_err(crate::cognitive_store::unavailable)?;
            let fencing_token: &str = row
                .try_get("fencing_token")
                .map_err(crate::cognitive_store::unavailable)?;
            let event_json: &str = row
                .try_get("event_json")
                .map_err(crate::cognitive_store::unavailable)?;
            let previous_sha256: &str = row
                .try_get("previous_sha256")
                .map_err(crate::cognitive_store::unavailable)?;
            let event_sha256: &str = row
                .try_get("event_sha256")
                .map_err(crate::cognitive_store::unavailable)?;
            let lease_id: Option<String> = row
                .try_get("lease_id")
                .map_err(crate::cognitive_store::unavailable)?;
            let lease_head_sha256: Option<String> = row
                .try_get("lease_head_sha256")
                .map_err(crate::cognitive_store::unavailable)?;
            let compact_previous_sha256: Option<String> = row
                .try_get("compact_previous_sha256")
                .map_err(crate::cognitive_store::unavailable)?;
            let compact_event_binding_sha256: Option<String> = row
                .try_get("compact_event_binding_sha256")
                .map_err(crate::cognitive_store::unavailable)?;
            let authority_epoch = authority_epoch
                .and_then(|value| u64::try_from(value).ok())
                .ok_or_else(|| {
                    LocalCompactExecutorError::Corrupt(
                        "event row is missing a valid authority epoch".to_string(),
                    )
                })?;
            let owner_epoch = owner_epoch
                .and_then(|value| u64::try_from(value).ok())
                .ok_or_else(|| {
                    LocalCompactExecutorError::Corrupt(
                        "event row is missing a valid owner epoch".to_string(),
                    )
                })?;
            if owner_agent_id != self.store.owner_agent_id().as_str()
                || authority_epoch != self.fence.authority_epoch
                || owner_epoch != self.fence.owner_epoch
                || generation != i64::try_from(self.fence.generation).unwrap_or(i64::MAX)
                || fencing_token != self.fence.fencing_token
            {
                return Err(LocalCompactExecutorError::Corrupt(
                    "event owner or fence does not match executor".to_string(),
                ));
            }
            let entry: CompactPersistenceEvent = serde_json::from_str(event_json)
                .map_err(|error| LocalCompactExecutorError::Serialization(error.to_string()))?;
            if sequence != i64::try_from(entry.sequence).unwrap_or(i64::MAX)
                || authority_epoch != entry.authority_epoch
                || owner_epoch != entry.owner_epoch
                || previous_sha256 != entry.previous_sha256.as_str()
                || event_sha256 != entry.event_sha256.as_str()
            {
                return Err(LocalCompactExecutorError::Corrupt(
                    "event row metadata does not match its serialized event".to_string(),
                ));
            }
            match (
                &self.lease_binding,
                lease_id,
                lease_head_sha256,
                compact_previous_sha256,
                compact_event_binding_sha256,
            ) {
                (None, None, None, None, None) => {}
                (
                    Some(binding),
                    Some(lease_id),
                    Some(lease_head_sha256),
                    Some(compact_previous_sha256),
                    Some(compact_event_binding_sha256),
                ) => {
                    let lease_head_sha256 = codex_hepta_contracts::Sha256Digest::parse(
                        lease_head_sha256,
                    )
                    .map_err(|_| {
                        LocalCompactExecutorError::Corrupt(
                            "compact lease head digest is invalid".to_string(),
                        )
                    })?;
                    let compact_previous_sha256 =
                        codex_hepta_contracts::Sha256Digest::parse(compact_previous_sha256)
                            .map_err(|_| {
                                LocalCompactExecutorError::Corrupt(
                                    "compact previous digest is invalid".to_string(),
                                )
                            })?;
                    let stored_binding =
                        codex_hepta_contracts::Sha256Digest::parse(compact_event_binding_sha256)
                            .map_err(|_| {
                                LocalCompactExecutorError::Corrupt(
                                    "compact event binding digest is invalid".to_string(),
                                )
                            })?;
                    if lease_id != binding.lease_id
                        || lease_head_sha256 != binding.lease_head_sha256
                        || compact_previous_sha256.as_str() != previous_sha256
                    {
                        return Err(LocalCompactExecutorError::Corrupt(
                            "compact lease/head binding mismatch".to_string(),
                        ));
                    }
                    let expected_binding = compact_event_binding_digest(
                        &lease_id,
                        &lease_head_sha256,
                        &compact_previous_sha256,
                        &entry.event_sha256,
                    );
                    if stored_binding != expected_binding {
                        return Err(LocalCompactExecutorError::Corrupt(
                            "compact event binding digest mismatch".to_string(),
                        ));
                    }
                    verify_historical_compact_lease_binding(
                        transaction,
                        self.store.owner_agent_id(),
                        &lease_id,
                        &lease_head_sha256,
                        authority_epoch,
                        owner_epoch,
                        fencing_token,
                        self.fence.generation,
                    )
                    .await?;
                }
                _ => {
                    return Err(LocalCompactExecutorError::Corrupt(
                        "compact lease binding columns are partially populated".to_string(),
                    ));
                }
            }
            entries.push(entry);
        }
        let head_sha256 = entries
            .last()
            .map(|entry| entry.event_sha256.clone())
            .unwrap_or_else(|| {
                codex_hepta_contracts::Sha256Digest::for_bytes(
                    b"hepta-memory:compact-persistence:empty:v1",
                )
            });
        let snapshot = CompactPersistenceSnapshot {
            schema_version: crate::COMPACT_PERSISTENCE_SCHEMA_VERSION,
            namespace: crate::COMPACT_PERSISTENCE_NAMESPACE.to_string(),
            fence: self.fence.clone(),
            entries,
            head_sha256,
        };
        CompactPersistenceJournal::reopen(snapshot).map_err(Into::into)
    }
}

fn original_fixture_event_digest(entry: &CompactPersistenceEvent) -> Sha256Digest {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, b"hepta-memory:compact-persistence:event:v1");
    frame_part(&mut hasher, &entry.sequence.to_be_bytes());
    frame_part(&mut hasher, entry.operation_id.as_bytes());
    frame_part(&mut hasher, &entry.authority_epoch.to_be_bytes());
    frame_part(&mut hasher, &entry.owner_epoch.to_be_bytes());
    frame_part(&mut hasher, &entry.generation.to_be_bytes());
    frame_part(&mut hasher, entry.fencing_token.as_bytes());
    frame_part(&mut hasher, entry.previous_sha256.as_str().as_bytes());
    match &entry.kind {
        CompactPersistenceEventKind::Intent {
            checkpoint_id,
            checkpoint_revision,
            checkpoint_sha256,
            parent_sha256,
        } => {
            frame_part(&mut hasher, b"intent");
            frame_part(&mut hasher, checkpoint_id.as_bytes());
            frame_part(&mut hasher, &checkpoint_revision.to_be_bytes());
            frame_part(&mut hasher, checkpoint_sha256.as_str().as_bytes());
            frame_part(&mut hasher, parent_sha256.as_str().as_bytes());
        }
        CompactPersistenceEventKind::CheckpointCommitted { checkpoint_sha256 } => {
            frame_part(&mut hasher, b"checkpoint-committed");
            frame_part(&mut hasher, checkpoint_sha256.as_str().as_bytes());
        }
        CompactPersistenceEventKind::Indeterminate { reason_code } => {
            frame_part(&mut hasher, b"indeterminate");
            frame_part(&mut hasher, reason_code.as_bytes());
        }
        CompactPersistenceEventKind::Reconciled { outcome } => {
            frame_part(&mut hasher, b"reconciled");
            frame_part(
                &mut hasher,
                match outcome {
                    CompactReconcileOutcome::Committed => b"committed",
                    CompactReconcileOutcome::Rejected => b"rejected",
                    CompactReconcileOutcome::StillIndeterminate => b"still-indeterminate",
                },
            );
        }
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256,
            expected_revision,
        } => {
            frame_part(&mut hasher, b"rehydrated");
            frame_part(&mut hasher, checkpoint_sha256.as_str().as_bytes());
            frame_part(&mut hasher, &expected_revision.to_be_bytes());
        }
    }
    Sha256Digest::from_sha256_output(hasher.finalize())
}
