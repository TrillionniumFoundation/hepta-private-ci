use std::cell::Cell;

use pretty_assertions::assert_eq;

use super::*;

#[derive(Debug, Eq, PartialEq)]
struct CompleteJournal {
    snapshot: CompactPersistenceSnapshot,
    bindings: BTreeMap<String, Binding>,
    states: BTreeMap<String, CompactPersistenceState>,
    rehydrations: BTreeMap<String, CompactRehydrationRecord>,
}

fn complete(journal: &CompactPersistenceJournal) -> CompleteJournal {
    CompleteJournal {
        snapshot: journal.snapshot(),
        bindings: journal.bindings.clone(),
        states: journal.states.clone(),
        rehydrations: journal.rehydrations.clone(),
    }
}

fn empty_journal() -> CompactPersistenceJournal {
    CompactPersistenceJournal::new(CompactFence {
        authority_epoch: u64::MAX,
        owner_epoch: u64::MAX - 1,
        generation: 7,
        fencing_token: "original-full-fence".to_string(),
    })
    .unwrap()
}

fn raw_digest(text: &str) -> Sha256Digest {
    serde_json::from_value(serde_json::Value::String(text.to_string())).unwrap()
}

fn intent() -> CompactPersistenceEventKind {
    CompactPersistenceEventKind::Intent {
        checkpoint_id: "checkpoint-完整".to_string(),
        checkpoint_revision: u64::MAX,
        checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
        parent_sha256: raw_digest("complete-parent-digest"),
    }
}

fn kinds() -> Vec<CompactPersistenceEventKind> {
    vec![
        intent(),
        CompactPersistenceEventKind::CheckpointCommitted {
            checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
        },
        CompactPersistenceEventKind::Indeterminate {
            reason_code: "known-unknown".to_string(),
        },
        CompactPersistenceEventKind::Reconciled {
            outcome: CompactReconcileOutcome::Committed,
        },
        CompactPersistenceEventKind::Reconciled {
            outcome: CompactReconcileOutcome::Rejected,
        },
        CompactPersistenceEventKind::Reconciled {
            outcome: CompactReconcileOutcome::StillIndeterminate,
        },
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
            expected_revision: u64::MAX,
        },
    ]
}

fn history(events: Vec<(String, CompactPersistenceEventKind)>) -> CompactPersistenceSnapshot {
    // Construct only the original outer hash chain. Neither replay branch is
    // used to decide whether these fixtures are legal or to form its maps.
    let mut chain = empty_journal();
    for (operation, kind) in events {
        let entry = chain.make_entry(&operation, kind);
        chain.head_sha256 = entry.event_sha256.clone();
        chain.entries.push(entry);
    }
    chain.snapshot()
}

fn compare_event(journal: CompactPersistenceJournal, entry: CompactPersistenceEvent) {
    let mut reference = journal.clone();
    let mut native = journal;
    let expected = reference.replay_reference(entry.clone());
    let observed = native.replay(entry);
    assert_eq!(observed, expected);
    assert_eq!(complete(&native), complete(&reference));
}

#[test]
fn native_reopen_matches_frozen_original_complete_histories() {
    let mut histories = vec![Vec::new()];
    for outcome in [
        CompactReconcileOutcome::Committed,
        CompactReconcileOutcome::Rejected,
        CompactReconcileOutcome::StillIndeterminate,
    ] {
        let mut events = vec![
            ("alpha".to_string(), intent()),
            ("beta".to_string(), intent()),
            (
                "alpha".to_string(),
                CompactPersistenceEventKind::Indeterminate {
                    reason_code: "interrupted".to_string(),
                },
            ),
            (
                "alpha".to_string(),
                CompactPersistenceEventKind::Reconciled { outcome },
            ),
            (
                "beta".to_string(),
                CompactPersistenceEventKind::CheckpointCommitted {
                    checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
                },
            ),
            (
                "beta".to_string(),
                CompactPersistenceEventKind::Rehydrated {
                    checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
                    expected_revision: u64::MAX,
                },
            ),
        ];
        if outcome == CompactReconcileOutcome::Committed {
            events.push((
                "alpha".to_string(),
                CompactPersistenceEventKind::Rehydrated {
                    checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
                    expected_revision: u64::MAX,
                },
            ));
        }
        histories.push(events);
    }
    for events in histories {
        let snapshot = history(events);
        let native = CompactPersistenceJournal::reopen(snapshot.clone()).unwrap();
        let reference = CompactPersistenceJournal::reopen_reference(snapshot.clone()).unwrap();
        assert_eq!(complete(&native), complete(&reference));
        let mut wrong_head = snapshot;
        wrong_head.head_sha256 = raw_digest("wrong-head");
        assert_eq!(
            CompactPersistenceJournal::reopen(wrong_head.clone()).unwrap_err(),
            CompactPersistenceJournal::reopen_reference(wrong_head).unwrap_err(),
        );
    }
}

#[test]
fn native_replay_matches_private_domain_and_original_error_priority() {
    let states = [
        None,
        Some(CompactPersistenceState::Pending),
        Some(CompactPersistenceState::Indeterminate),
        Some(CompactPersistenceState::Committed),
        Some(CompactPersistenceState::Rejected),
    ];
    let mut events = kinds();
    for text in ["", "\u{2003}", "bad\0text"] {
        let mut invalid_intent = intent();
        if let CompactPersistenceEventKind::Intent { checkpoint_id, .. } = &mut invalid_intent {
            *checkpoint_id = text.to_string();
        }
        events.push(invalid_intent);
        events.push(CompactPersistenceEventKind::Indeterminate {
            reason_code: text.to_string(),
        });
    }
    events.extend([
        CompactPersistenceEventKind::CheckpointCommitted {
            checkpoint_sha256: raw_digest("wrong"),
        },
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: raw_digest("wrong"),
            expected_revision: 0,
        },
        CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
            expected_revision: 0,
        },
    ]);
    for binding_present in [false, true] {
        for state in states {
            for witness_present in [false, true] {
                let mut journal = empty_journal();
                if binding_present {
                    journal.bindings.insert(
                        "op".to_string(),
                        Binding {
                            sequence: u64::MAX,
                            checkpoint_id: "complete-binding".to_string(),
                            checkpoint_revision: u64::MAX,
                            checkpoint_sha256: raw_digest("complete-checkpoint-digest"),
                            parent_sha256: raw_digest("complete-parent-digest"),
                        },
                    );
                }
                if let Some(state) = state {
                    journal.states.insert("op".to_string(), state);
                }
                if witness_present {
                    journal.rehydrations.insert(
                        "op".to_string(),
                        CompactRehydrationRecord {
                            sequence: u64::MAX,
                            checkpoint_sha256: raw_digest("existing"),
                            expected_revision: 0,
                        },
                    );
                }
                for kind in &events {
                    compare_event(journal.clone(), journal.make_entry("op", kind.clone()));
                }
            }
        }
    }
    let journal = empty_journal();
    let mut bad = journal.make_entry("op", intent());
    bad.sequence = 2;
    bad.schema_version = 0;
    bad.event_sha256 = raw_digest("wrong");
    let before = complete(&journal);
    let mut native = journal.clone();
    let observed = native.replay_with(bad.clone(), |_, _, _| {
        panic!("outer checks must precede ABI")
    });
    let mut reference = journal;
    assert_eq!(observed, reference.replay_reference(bad));
    assert_eq!(complete(&native), before);
}

#[test]
fn native_replay_preserves_complete_large_keys_digests_and_revision() {
    let prefix = "x".repeat(/*n*/ 1_048_577);
    let operation_a = format!("{prefix}a");
    let operation_b = format!("{prefix}b");
    let digest_a = raw_digest(&format!("{prefix}A"));
    let digest_b = raw_digest(&format!("{prefix}B"));
    let mut first = intent();
    if let CompactPersistenceEventKind::Intent {
        checkpoint_id,
        checkpoint_sha256,
        ..
    } = &mut first
    {
        *checkpoint_id = "é".repeat(/*n*/ 256);
        *checkpoint_sha256 = digest_a.clone();
    }
    let mut second = first.clone();
    if let CompactPersistenceEventKind::Intent {
        checkpoint_sha256, ..
    } = &mut second
    {
        *checkpoint_sha256 = digest_b.clone();
    }
    let snapshot = history(vec![
        (operation_a.clone(), first),
        (operation_b.clone(), second),
        (
            operation_a.clone(),
            CompactPersistenceEventKind::CheckpointCommitted {
                checkpoint_sha256: digest_a.clone(),
            },
        ),
        (
            operation_a.clone(),
            CompactPersistenceEventKind::Rehydrated {
                checkpoint_sha256: digest_a,
                expected_revision: u64::MAX,
            },
        ),
    ]);
    let native = CompactPersistenceJournal::reopen(snapshot.clone()).unwrap();
    let reference = CompactPersistenceJournal::reopen_reference(snapshot).unwrap();
    assert_eq!(complete(&native), complete(&reference));
    let entry = native.make_entry(
        &operation_b,
        CompactPersistenceEventKind::CheckpointCommitted {
            checkpoint_sha256: raw_digest(&format!("{prefix}A")),
        },
    );
    compare_event(native, entry);
}

#[test]
fn native_replay_rejects_bad_early_and_late_replies_before_mutation() {
    #[derive(Clone, Copy)]
    enum Fault {
        Length,
        Echo,
        Phase,
        State,
        Rejected,
    }
    for fail_at in [1, 2] {
        for fault in [
            Fault::Length,
            Fault::Echo,
            Fault::Phase,
            Fault::State,
            Fault::Rejected,
        ] {
            let mut journal = empty_journal();
            let entry = journal.make_entry("unchanged-on-rejection", intent());
            let before = complete(&journal);
            let calls = Cell::new(/*value*/ 0);
            let result = journal.replay_with(entry, |source, output, workspace| {
                calls.set(calls.get() + 1);
                let status =
                    codex_utils_hia_native::memory_compact_replay(source, output, workspace)?;
                if calls.get() == fail_at {
                    match fault {
                        Fault::Length => return Ok(87),
                        Fault::Echo => output[56] ^= 1,
                        Fault::Phase => {
                            let wrong_code = if fail_at == 1 { 3_u64 } else { 1_u64 };
                            output[72..80].copy_from_slice(&wrong_code.to_le_bytes());
                        }
                        Fault::State => output[80..88].copy_from_slice(&9_u64.to_le_bytes()),
                        Fault::Rejected => return Err(NativeAbiError::InvalidRequest),
                    }
                }
                Ok(status)
            });
            assert!(result.is_err());
            assert_eq!(calls.get(), fail_at);
            assert_eq!(complete(&journal), before);
        }
    }
}
