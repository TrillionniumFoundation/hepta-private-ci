use codex_hepta_contracts::PROVIDER_EVIDENCE_SCHEMA_VERSION;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderInvocationReceipt;
use codex_hepta_contracts::ProviderRequestBinding;
use codex_hepta_contracts::ProviderRequestKind;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_contracts::ProviderTransport;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use tempfile::TempDir;

use crate::EvidenceError;
use crate::HeptaEvidenceStore;
use crate::ProviderTurnEvidenceSnapshot;
use crate::StoredProviderAttemptEvidence;
use crate::StoredProviderIntent;
use crate::StoredProviderReceipt;
use crate::canonical::canonical_json;
use crate::provider_store::load_provider_turn_snapshot_in_transaction;

async fn fixture() -> (TempDir, SqliteConfig, HeptaEvidenceStore) {
    let temp = TempDir::new().expect("temp dir");
    let sqlite = SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).expect("absolute temp path"),
    );
    let store = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("open evidence");
    (temp, sqlite, store)
}

fn intent(
    fixture: &TempDir,
    attempt: u8,
    thread_id: &str,
    turn_id: &str,
) -> ProviderInvocationIntent {
    // Stable within this isolated store, distinct across fixture instances and attempts.
    let mut identity = fixture.path().as_os_str().as_encoded_bytes().to_vec();
    identity.push(attempt);
    let digest = Digest32::of_bytes(&identity);
    let mut nonce = [0; 16];
    nonce.copy_from_slice(&digest.as_array()[..16]);
    ProviderInvocationIntent::new(
        nonce,
        ProviderRequestBinding {
            schema_version: PROVIDER_EVIDENCE_SCHEMA_VERSION,
            thread_id: thread_id.to_string(),
            turn_id: turn_id.to_string(),
            host_request_binding_id_sha256: Sha256Digest::for_bytes(&identity),
            request_kind: ProviderRequestKind::Turn,
            provider_id: "snapshot-provider".to_string(),
            provider_config_sha256: Sha256Digest::for_bytes(b"provider"),
            model: "snapshot-model".to_string(),
            transport: ProviderTransport::Http,
            endpoint_sha256: Sha256Digest::for_bytes(b"/responses"),
            logical_request_sha256: Sha256Digest::for_bytes(b"logical"),
            wire_semantic_sha256: Sha256Digest::for_bytes(b"wire"),
            ephemeral_input_sha256: None,
            ephemeral_input_witness_sha256: None,
            previous_response_id_sha256: None,
            generate: true,
        },
    )
}

#[tokio::test]
async fn turn_snapshot_preserves_all_terminals_pending_and_exact_scope() {
    let (temp, _sqlite, store) = fixture().await;
    let terminals = [
        None,
        Some(ProviderTerminal::Completed {
            response_id_sha256: Sha256Digest::for_bytes(b"response"),
            response_items_sha256: Sha256Digest::for_bytes(b"items"),
            token_usage_sha256: Sha256Digest::for_bytes(b"null"),
            end_turn: Some(true),
        }),
        Some(ProviderTerminal::CompletedUnary {
            response_items_sha256: Sha256Digest::for_bytes(b"unary"),
        }),
        Some(ProviderTerminal::Rejected {
            reason_code: "rejected".to_string(),
        }),
        Some(ProviderTerminal::NotDispatched {
            reason_code: "not_dispatched".to_string(),
        }),
        Some(ProviderTerminal::Indeterminate {
            reason_code: "indeterminate".to_string(),
            partial_response_sha256: Some(Sha256Digest::for_bytes(b"partial")),
        }),
    ];
    let mut attempts = Vec::new();
    for (index, terminal) in terminals.into_iter().enumerate() {
        let intent = intent(
            &temp,
            u8::try_from(index).expect("fixture index"),
            "thread",
            "turn",
        );
        store.append_provider_intent(&intent).await.expect("intent");
        let receipt =
            terminal.map(|terminal| ProviderInvocationReceipt::new(intent.clone(), terminal));
        if let Some(receipt) = receipt.as_ref() {
            store
                .append_provider_receipt(receipt)
                .await
                .expect("terminal");
        }
        attempts.push(StoredProviderAttemptEvidence {
            intent: StoredProviderIntent {
                seq: i64::try_from(index + 1).expect("sequence"),
                intent,
            },
            receipt: receipt.map(|receipt| StoredProviderReceipt {
                seq: i64::try_from(index).expect("terminal sequence"),
                receipt,
            }),
        });
    }
    for unrelated in [
        intent(&temp, /*attempt*/ 90, "other-thread", "turn"),
        intent(&temp, /*attempt*/ 91, "thread", "other-turn"),
    ] {
        store
            .append_provider_intent(&unrelated)
            .await
            .expect("other scope");
    }
    let expected = ProviderTurnEvidenceSnapshot {
        thread_id: "thread".to_string(),
        turn_id: "turn".to_string(),
        intent_high_water_seq: Some(8),
        terminal_high_water_seq: Some(5),
        attempts,
    };
    assert_eq!(
        store
            .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 6)
            .await
            .expect("snapshot"),
        expected,
    );
    assert_eq!(
        store
            .read_provider_turn_snapshot("absent", "turn", /*max_attempts*/ 1)
            .await
            .expect("empty query"),
        ProviderTurnEvidenceSnapshot {
            thread_id: "absent".to_string(),
            attempts: Vec::new(),
            ..expected
        },
    );
}

#[tokio::test]
async fn turn_snapshot_rejects_invalid_query_and_limit_without_writes() {
    let (_temp, sqlite, writer) = fixture().await;
    writer.close().await;
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("read-only store");
    for (thread, turn, limit) in [
        ("", "turn", 1),
        ("thread", " \t", 1),
        ("thread", "turn", 0),
        ("thread", "turn", 1001),
    ] {
        assert!(matches!(
            reader
                .read_provider_turn_snapshot(thread, turn, limit)
                .await
                .expect_err("invalid query"),
            EvidenceError::InvalidRecord(_),
        ));
    }
    assert_eq!(
        reader
            .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 1000)
            .await
            .expect("empty store"),
        ProviderTurnEvidenceSnapshot {
            thread_id: "thread".to_string(),
            turn_id: "turn".to_string(),
            intent_high_water_seq: None,
            terminal_high_water_seq: None,
            attempts: Vec::new(),
        },
    );
}

#[tokio::test]
async fn turn_snapshot_rejects_overflow_instead_of_returning_a_prefix() {
    let (temp, _sqlite, store) = fixture().await;
    let mut attempts = Vec::new();
    for nonce in 1..=2 {
        let intent = intent(&temp, nonce, "thread", "turn");
        store.append_provider_intent(&intent).await.expect("intent");
        attempts.push(StoredProviderAttemptEvidence {
            intent: StoredProviderIntent {
                seq: i64::from(nonce),
                intent,
            },
            receipt: None,
        });
    }
    assert!(matches!(
        store
            .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 1)
            .await
            .expect_err("overflow"),
        EvidenceError::InvalidRecord(_),
    ));
    assert_eq!(
        store
            .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 2)
            .await
            .expect("exact bound"),
        ProviderTurnEvidenceSnapshot {
            thread_id: "thread".to_string(),
            turn_id: "turn".to_string(),
            intent_high_water_seq: Some(2),
            terminal_high_water_seq: None,
            attempts,
        },
    );
}

#[tokio::test]
async fn turn_snapshot_reopen_preserves_pending_without_creating_a_terminal() {
    let (temp, sqlite, store) = fixture().await;
    let intent = intent(&temp, /*attempt*/ 1, "thread", "turn");
    store
        .append_provider_intent(&intent)
        .await
        .expect("durable intent");
    store.close().await;
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("reopen existing");
    let expected = ProviderTurnEvidenceSnapshot {
        thread_id: "thread".to_string(),
        turn_id: "turn".to_string(),
        intent_high_water_seq: Some(1),
        terminal_high_water_seq: None,
        attempts: vec![StoredProviderAttemptEvidence {
            intent: StoredProviderIntent { seq: 1, intent },
            receipt: None,
        }],
    };
    for _ in 0..2 {
        assert_eq!(
            reader
                .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 1)
                .await
                .expect("pending snapshot"),
            expected,
        );
    }
}

#[tokio::test]
async fn turn_snapshot_wal_reader_does_not_mix_later_terminal_or_intent() {
    let (temp, sqlite, writer) = fixture().await;
    let first = intent(&temp, /*attempt*/ 1, "thread", "turn");
    writer
        .append_provider_intent(&first)
        .await
        .expect("first intent");
    let reader = HeptaEvidenceStore::open_existing_read_only(&sqlite)
        .await
        .expect("independent reader");
    let mut transaction = reader.pool.begin().await.expect("read transaction");
    let before = load_provider_turn_snapshot_in_transaction(
        &mut transaction,
        "thread",
        "turn",
        /*max_attempts*/ 2,
    )
    .await
    .expect("establish real snapshot");
    let pending = StoredProviderAttemptEvidence {
        intent: StoredProviderIntent {
            seq: 1,
            intent: first.clone(),
        },
        receipt: None,
    };
    assert_eq!(
        before,
        ProviderTurnEvidenceSnapshot {
            thread_id: "thread".to_string(),
            turn_id: "turn".to_string(),
            intent_high_water_seq: Some(1),
            terminal_high_water_seq: None,
            attempts: vec![pending.clone()],
        }
    );
    let receipt = ProviderInvocationReceipt::new(
        first,
        ProviderTerminal::NotDispatched {
            reason_code: "cancelled_before_send".to_string(),
        },
    );
    writer
        .append_provider_receipt(&receipt)
        .await
        .expect("commit while read transaction remains open");
    let second = intent(&temp, /*attempt*/ 2, "thread", "turn");
    writer
        .append_provider_intent(&second)
        .await
        .expect("commit later intent");
    assert_eq!(
        load_provider_turn_snapshot_in_transaction(
            &mut transaction,
            "thread",
            "turn",
            /*max_attempts*/ 2
        )
        .await
        .expect("same real SQLite transaction"),
        before,
    );
    transaction.commit().await.expect("end old snapshot");
    assert_eq!(
        reader
            .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 2)
            .await
            .expect("fresh public snapshot"),
        ProviderTurnEvidenceSnapshot {
            intent_high_water_seq: Some(2),
            terminal_high_water_seq: Some(1),
            attempts: vec![
                StoredProviderAttemptEvidence {
                    receipt: Some(StoredProviderReceipt { seq: 1, receipt }),
                    ..pending
                },
                StoredProviderAttemptEvidence {
                    intent: StoredProviderIntent {
                        seq: 2,
                        intent: second
                    },
                    receipt: None
                },
            ],
            ..before
        },
    );
}

#[tokio::test]
async fn turn_snapshot_reuses_canonical_and_authoritative_row_validation() {
    #[derive(Debug)]
    enum Corruption {
        Canonical,
        IntentIndex,
        TerminalIndex,
    }
    for corruption in [
        Corruption::Canonical,
        Corruption::IntentIndex,
        Corruption::TerminalIndex,
    ] {
        let (temp, _sqlite, store) = fixture().await;
        let intent = intent(&temp, /*attempt*/ 1, "thread", "turn");
        store.append_provider_intent(&intent).await.expect("intent");
        let receipt = ProviderInvocationReceipt::new(
            intent.clone(),
            ProviderTerminal::Rejected {
                reason_code: "fixture_rejected".to_string(),
            },
        );
        store
            .append_provider_receipt(&receipt)
            .await
            .expect("terminal");
        // Deliberately corrupt only this owned fixture DB after normal creation.
        // Keep the query keys intact so the selected row must reach its decoder.
        sqlx::query("DROP TRIGGER provider_invocation_intents_no_update")
            .execute(&store.pool)
            .await
            .expect("fixture intent mutation");
        sqlx::query("DROP TRIGGER provider_invocation_terminals_no_update")
            .execute(&store.pool)
            .await
            .expect("fixture terminal mutation");
        match corruption {
            Corruption::Canonical => {
                let payload = format!(
                    " {}",
                    String::from_utf8(canonical_json(&intent).expect("canonical bytes"))
                        .expect("UTF-8")
                );
                sqlx::query(
                    "UPDATE provider_invocation_intents SET payload_json = ?, payload_sha256 = ?",
                )
                .bind(&payload)
                .bind(Sha256Digest::for_bytes(payload.as_bytes()).as_str())
                .execute(&store.pool)
                .await
                .expect("same value, noncanonical bytes");
            }
            Corruption::IntentIndex => {
                sqlx::query("UPDATE provider_invocation_intents SET model = 'wrong-model'")
                    .execute(&store.pool)
                    .await
                    .expect("mismatched intent index");
            }
            Corruption::TerminalIndex => {
                sqlx::query(
                    "UPDATE provider_invocation_terminals SET terminal_kind = 'indeterminate'",
                )
                .execute(&store.pool)
                .await
                .expect("mismatched terminal index");
            }
        }
        assert!(
            matches!(
                store
                    .read_provider_turn_snapshot("thread", "turn", /*max_attempts*/ 1)
                    .await
                    .expect_err("corrupt evidence must not be projected"),
                EvidenceError::Corrupt(_),
            ),
            "{corruption:?}"
        );
    }
}
