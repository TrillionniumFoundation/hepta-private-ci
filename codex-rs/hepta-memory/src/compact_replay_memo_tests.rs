//! Independent uncached replay body is frozen from 44ffada's parent source.
//! The tests compare complete snapshots, derived maps and original errors.
use std::cell::Cell;

use pretty_assertions::assert_eq;

use super::super::*;
use super::MAX_INPUT_PAYLOAD_BYTES;
use super::MAX_RETAINED_PAYLOAD_BYTES;
use super::Memo;

fn fixture() -> CompactPersistenceSnapshot {
    let mut journal = CompactPersistenceJournal::new(CompactFence {
        authority_epoch: 7,
        owner_epoch: 11,
        generation: 13,
        fencing_token: "memo-fence".to_string(),
    })
    .expect("fixture fence");
    let checkpoint = Sha256Digest::for_bytes(b"checkpoint");
    let kinds = [
        CompactPersistenceEventKind::Intent {
            checkpoint_id: "memo-checkpoint".to_string(),
            checkpoint_revision: 3,
            checkpoint_sha256: checkpoint.clone(),
            parent_sha256: Sha256Digest::for_bytes(b"parent"),
        },
        CompactPersistenceEventKind::CheckpointCommitted {
            checkpoint_sha256: checkpoint.clone(),
        },
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: checkpoint,
            expected_revision: 3,
        },
    ];
    for kind in kinds {
        let mut entry = CompactPersistenceEvent {
            schema_version: COMPACT_PERSISTENCE_SCHEMA_VERSION,
            namespace: COMPACT_PERSISTENCE_NAMESPACE.to_string(),
            sequence: journal.entries.len() as u64 + 1,
            operation_id: "operation:memo".to_string(),
            authority_epoch: journal.fence.authority_epoch,
            owner_epoch: journal.fence.owner_epoch,
            generation: journal.fence.generation,
            fencing_token: journal.fence.fencing_token.clone(),
            kind,
            previous_sha256: journal.head_sha256.clone(),
            event_sha256: empty_digest(),
        };
        entry.event_sha256 = calculate_event_digest(&entry);
        journal
            .replay_uncached_reference(entry)
            .expect("original fixture replay");
    }
    journal.snapshot()
}

#[test]
fn exact_json_hits_do_not_reuse_changed_or_invalid_payloads() {
    let original = fixture().entries.remove(/*index*/ 0);
    let text = serde_json::to_string(&original).expect("fixture JSON");
    let mut memo = Memo::default();
    assert_eq!(memo.decode(&text).expect("initial parse"), original);
    assert_eq!(memo.decode(&text).expect("exact hit"), original);
    let mut changed = original.clone();
    changed.operation_id.push_str(":changed");
    let changed_text = serde_json::to_string(&changed).expect("changed JSON");
    assert_eq!(memo.decode(&changed_text).expect("changed parse"), changed);
    assert_eq!(
        memo.decode(&text).expect("original is still exact"),
        original
    );
    for invalid in ["", "{", "null", "[]", "{\"sequence\":\"wrong\"}"] {
        let expected = serde_json::from_str::<CompactPersistenceEvent>(invalid)
            .expect_err("original parse error");
        for _ in 0..2 {
            let actual = memo.decode(invalid).expect_err("no negative cache");
            assert_eq!(
                (
                    actual.to_string(),
                    actual.line(),
                    actual.column(),
                    actual.classify()
                ),
                (
                    expected.to_string(),
                    expected.line(),
                    expected.column(),
                    expected.classify()
                ),
            );
        }
    }
}

#[test]
fn digest_hits_compare_every_event_field() {
    let original = fixture().entries.remove(/*index*/ 0);
    let mut mutations = Vec::new();
    let mut changed = original.clone();
    changed.schema_version += 1;
    mutations.push(changed);
    let mut changed = original.clone();
    changed.namespace.push('x');
    mutations.push(changed);
    let mut changed = original.clone();
    changed.sequence += 1;
    mutations.push(changed);
    let mut changed = original.clone();
    changed.operation_id.push('x');
    mutations.push(changed);
    let mut changed = original.clone();
    changed.authority_epoch += 1;
    mutations.push(changed);
    let mut changed = original.clone();
    changed.owner_epoch += 1;
    mutations.push(changed);
    let mut changed = original.clone();
    changed.generation += 1;
    mutations.push(changed);
    let mut changed = original.clone();
    changed.fencing_token.push('x');
    mutations.push(changed);
    let mut changed = original.clone();
    changed.previous_sha256 = Sha256Digest::for_bytes(b"changed previous");
    mutations.push(changed);
    let mut changed = original.clone();
    changed.event_sha256 = Sha256Digest::for_bytes(b"changed stored hint");
    mutations.push(changed);
    for kind in [
        CompactPersistenceEventKind::Intent {
            checkpoint_id: "changed".to_string(),
            checkpoint_revision: u64::MAX,
            checkpoint_sha256: Sha256Digest::for_bytes(b"changed checkpoint"),
            parent_sha256: Sha256Digest::for_bytes(b"changed parent"),
        },
        CompactPersistenceEventKind::CheckpointCommitted {
            checkpoint_sha256: Sha256Digest::for_bytes(b"changed"),
        },
        CompactPersistenceEventKind::Indeterminate {
            reason_code: "unknown".to_string(),
        },
        CompactPersistenceEventKind::Reconciled {
            outcome: CompactReconcileOutcome::StillIndeterminate,
        },
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: Sha256Digest::for_bytes(b"changed"),
            expected_revision: u64::MAX,
        },
    ] {
        let mut changed = original.clone();
        changed.kind = kind;
        mutations.push(changed);
    }
    for changed in mutations {
        let calls = Cell::new(/*value*/ 0);
        let mut memo = Memo::default();
        let expected = calculate_event_digest(&original);
        assert_eq!(
            memo.expected_digest(&original, || {
                calls.set(calls.get() + 1);
                expected.clone()
            }),
            expected
        );
        assert_eq!(
            memo.expected_digest(&original, || panic!("exact full event is a hit")),
            expected
        );
        let expected_changed = calculate_event_digest(&changed);
        assert_eq!(
            memo.expected_digest(&changed, || {
                calls.set(calls.get() + 1);
                expected_changed.clone()
            }),
            expected_changed
        );
        assert_eq!(
            calls.get(),
            2,
            "any event-field change requires original calculation"
        );
    }
}

#[test]
fn cache_limits_keep_original_decode_and_digest_results() {
    let original = fixture().entries.remove(/*index*/ 0);
    let text = serde_json::to_string(&original).expect("fixture JSON");
    let mut exhausted = Memo {
        retained_bytes: MAX_RETAINED_PAYLOAD_BYTES,
        ..Memo::default()
    };
    assert_eq!(
        exhausted
            .decode(&text)
            .expect("original decode on full cache"),
        original
    );
    assert_eq!(
        exhausted.expected_digest(&original, || calculate_event_digest(&original)),
        calculate_event_digest(&original)
    );
    assert!(exhausted.decoded.is_empty());
    assert!(exhausted.calculated.is_empty());

    // Replay's original private domain accepts this complete operation ID.
    // The optimization cap must not become a new input-validation limit.
    let mut large = fixture();
    large.entries.truncate(/*len*/ 1);
    large.entries[0].operation_id = "x".repeat(MAX_INPUT_PAYLOAD_BYTES + 1);
    large.entries[0].event_sha256 = calculate_event_digest(&large.entries[0]);
    large.head_sha256 = large.entries[0].event_sha256.clone();
    let large_text = serde_json::to_string(&large.entries[0]).expect("large complete JSON");
    let mut memo = Memo::default();
    assert_eq!(
        memo.decode(&large_text).expect("large original decode"),
        large.entries[0]
    );
    assert_eq!(
        memo.expected_digest(&large.entries[0], || calculate_event_digest(
            &large.entries[0]
        )),
        calculate_event_digest(&large.entries[0])
    );
    assert!(memo.decoded.is_empty());
    assert!(memo.calculated.is_empty());
    assert_eq!(
        CompactPersistenceJournal::reopen(large.clone())
            .expect("large original domain")
            .snapshot(),
        CompactPersistenceJournal::reopen_uncached_reference(large)
            .expect("uncached original domain")
            .snapshot()
    );
}

#[test]
fn warm_memo_replay_matches_uncached_full_contract_and_error_order() {
    let good = fixture();
    CompactPersistenceJournal::reopen(good.clone()).expect("warm exact entries");
    let mut cases = vec![good.clone()];
    let mut bad = good.clone();
    bad.entries[0].sequence = 2;
    bad.entries[0].namespace.clear();
    cases.push(bad);
    let mut bad = good.clone();
    bad.entries[0].namespace.clear();
    cases.push(bad);
    let mut bad = good.clone();
    bad.entries[0].event_sha256 = Sha256Digest::for_bytes(b"tampered stored digest");
    cases.push(bad);
    let mut bad = good.clone();
    bad.entries[1].previous_sha256 = Sha256Digest::for_bytes(b"tampered previous");
    cases.push(bad);
    let mut bad = good.clone();
    bad.entries[1].kind = bad.entries[0].kind.clone();
    bad.entries[1].event_sha256 = calculate_event_digest(&bad.entries[1]);
    cases.push(bad);
    let mut bad = good.clone();
    bad.entries[1].kind = CompactPersistenceEventKind::Reconciled {
        outcome: CompactReconcileOutcome::Committed,
    };
    bad.entries[1].event_sha256 = calculate_event_digest(&bad.entries[1]);
    cases.push(bad);
    let mut bad = good.clone();
    bad.entries[2].kind = CompactPersistenceEventKind::Rehydrated {
        checkpoint_sha256: Sha256Digest::for_bytes(b"checkpoint"),
        expected_revision: 99,
    };
    bad.entries[2].event_sha256 = calculate_event_digest(&bad.entries[2]);
    bad.head_sha256 = bad.entries[2].event_sha256.clone();
    cases.push(bad);
    let mut bad = good.clone();
    bad.head_sha256 = Sha256Digest::for_bytes(b"tampered head");
    cases.push(bad);
    let mut bad = good;
    bad.fence.owner_epoch += 1;
    cases.push(bad);
    let observe = |result: Result<CompactPersistenceJournal, CompactPersistenceError>| {
        result.map(|journal| {
            (
                journal.snapshot(),
                journal.bindings,
                journal.states,
                journal.rehydrations,
            )
        })
    };
    for snapshot in cases {
        assert_eq!(
            observe(CompactPersistenceJournal::reopen(snapshot.clone())),
            observe(CompactPersistenceJournal::reopen_uncached_reference(
                snapshot
            ))
        );
    }
}

// Frozen original uncached contract. Only the private function names and the
// digest helper name differ from the fixed parent; all branch ordering stays.
impl CompactPersistenceJournal {
    fn reopen_uncached_reference(
        snapshot: CompactPersistenceSnapshot,
    ) -> Result<Self, CompactPersistenceError> {
        if snapshot.schema_version != COMPACT_PERSISTENCE_SCHEMA_VERSION
            || snapshot.namespace != COMPACT_PERSISTENCE_NAMESPACE
        {
            return Err(corrupt("snapshot schema or namespace mismatch"));
        }
        let mut journal = Self::new(snapshot.fence)?;
        for entry in snapshot.entries {
            journal.replay_uncached_reference(entry)?;
        }
        if journal.head_sha256 != snapshot.head_sha256 {
            return Err(corrupt("snapshot head digest mismatch"));
        }
        Ok(journal)
    }

    fn replay_uncached_reference(
        &mut self,
        entry: CompactPersistenceEvent,
    ) -> Result<(), CompactPersistenceError> {
        let expected = self.entries.len() as u64 + 1;
        if entry.sequence != expected {
            return Err(corrupt("journal sequence is not contiguous"));
        }
        if entry.schema_version != COMPACT_PERSISTENCE_SCHEMA_VERSION
            || entry.namespace != COMPACT_PERSISTENCE_NAMESPACE
            || entry.authority_epoch != self.fence.authority_epoch
            || entry.owner_epoch != self.fence.owner_epoch
            || entry.generation != self.fence.generation
            || entry.fencing_token != self.fence.fencing_token
            || entry.previous_sha256 != self.head_sha256
            || entry.event_sha256 != calculate_event_digest(&entry)
        {
            return Err(corrupt("event binding or digest mismatch"));
        }
        match &entry.kind {
            CompactPersistenceEventKind::Intent {
                checkpoint_id,
                checkpoint_revision,
                checkpoint_sha256,
                parent_sha256,
            } => {
                if self.bindings.contains_key(&entry.operation_id) {
                    return Err(corrupt("duplicate intent"));
                }
                validate_text(checkpoint_id, "checkpoint id", /*max_bytes*/ 512)
                    .map_err(|e| corrupt(e.to_string()))?;
                self.bindings.insert(
                    entry.operation_id.clone(),
                    Binding {
                        sequence: entry.sequence,
                        checkpoint_id: checkpoint_id.clone(),
                        checkpoint_revision: *checkpoint_revision,
                        checkpoint_sha256: checkpoint_sha256.clone(),
                        parent_sha256: parent_sha256.clone(),
                    },
                );
                self.states
                    .insert(entry.operation_id.clone(), CompactPersistenceState::Pending);
            }
            CompactPersistenceEventKind::CheckpointCommitted { checkpoint_sha256 } => {
                let binding = self.binding(&entry.operation_id)?;
                if binding.checkpoint_sha256 != *checkpoint_sha256
                    || self.states.get(&entry.operation_id)
                        != Some(&CompactPersistenceState::Pending)
                {
                    return Err(corrupt("commit transition is invalid"));
                }
                self.states.insert(
                    entry.operation_id.clone(),
                    CompactPersistenceState::Committed,
                );
            }
            CompactPersistenceEventKind::Indeterminate { reason_code } => {
                let _ = self.binding(&entry.operation_id)?;
                validate_text(reason_code, "reason code", /*max_bytes*/ 256)
                    .map_err(|e| corrupt(e.to_string()))?;
                if !matches!(
                    self.states.get(&entry.operation_id),
                    Some(CompactPersistenceState::Pending)
                        | Some(CompactPersistenceState::Indeterminate)
                ) {
                    return Err(corrupt("indeterminate transition is invalid"));
                }
                self.states.insert(
                    entry.operation_id.clone(),
                    CompactPersistenceState::Indeterminate,
                );
            }
            CompactPersistenceEventKind::Reconciled { outcome } => {
                let _ = self.binding(&entry.operation_id)?;
                if self.states.get(&entry.operation_id)
                    != Some(&CompactPersistenceState::Indeterminate)
                {
                    return Err(corrupt("reconcile transition is invalid"));
                }
                let state = match outcome {
                    CompactReconcileOutcome::Committed => CompactPersistenceState::Committed,
                    CompactReconcileOutcome::Rejected => CompactPersistenceState::Rejected,
                    CompactReconcileOutcome::StillIndeterminate => {
                        CompactPersistenceState::Indeterminate
                    }
                };
                self.states.insert(entry.operation_id.clone(), state);
            }
            CompactPersistenceEventKind::Rehydrated {
                checkpoint_sha256,
                expected_revision,
            } => {
                let binding = self.binding(&entry.operation_id)?;
                if binding.checkpoint_sha256 != *checkpoint_sha256
                    || binding.checkpoint_revision != *expected_revision
                    || self.states.get(&entry.operation_id)
                        != Some(&CompactPersistenceState::Committed)
                {
                    return Err(corrupt("rehydration transition is invalid"));
                }
                if self.rehydrations.contains_key(&entry.operation_id) {
                    return Err(corrupt("duplicate rehydration witness"));
                }
                self.rehydrations.insert(
                    entry.operation_id.clone(),
                    CompactRehydrationRecord {
                        sequence: entry.sequence,
                        checkpoint_sha256: checkpoint_sha256.clone(),
                        expected_revision: *expected_revision,
                    },
                );
            }
        }
        self.head_sha256 = entry.event_sha256.clone();
        self.entries.push(entry);
        Ok(())
    }
}
