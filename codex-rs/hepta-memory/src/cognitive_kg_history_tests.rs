//! Bounded long-history probe, separate from active-graph capacity measurements.
use super::*;
use crate::ForgetMemoryDraft;

fn history_source(index: usize, content: &str) -> SourceDraft {
    SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: format!("kg-history-event-{index}"),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: 100,
    }
}

fn history_revision(content: String) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
        content,
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: 100,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "qualification: bounded KG history/reopen/deletion probe"]
async fn qualification_kg_history_reopen_no_resurrection() {
    let probe_started = Instant::now();
    let corrections = configured_count(
        "HEPTA_KG_HISTORY_CORRECTIONS",
        /*default*/ 128,
        /*maximum*/ 4096,
    );
    let temp = TempDir::new().expect("history directory");
    let owner = agent_id(/*suffix*/ 186);
    let owner_layout = layout(&temp, &owner);
    let access = CognitiveAccess::agent_private(owner);
    let initial_open_started = Instant::now();
    eprintln!(
        "KG_HISTORY_PHASE phase=initial_open_begin elapsed_ns={}",
        elapsed_ns(probe_started)
    );
    let mut store = CognitiveStore::open(&owner_layout)
        .await
        .expect("history store");
    eprintln!(
        "KG_HISTORY_PHASE phase=initial_open_end elapsed_ns={} phase_ns={}",
        elapsed_ns(probe_started),
        elapsed_ns(initial_open_started)
    );
    let initial = "Benchmark history initial";
    let mut receipt = store
        .remember_with_kg(
            &access,
            &history_source(/*index*/ 0, initial),
            &MemoryDraft {
                stable_key: "kg-history-memory".to_string(),
                revision: history_revision(initial.to_string()),
            },
            &facts(),
        )
        .await
        .expect("initial history write");
    let mut correction_ns = Vec::new();
    let mut query_ns = Vec::new();
    let mut reopen_ns = Vec::new();
    for index in 1..=corrections {
        let content = format!("Benchmark history revision {index}");
        let start = Instant::now();
        receipt = store
            .correct_with_kg(
                &access,
                &receipt.memory.id.memory_id,
                receipt.memory.id.revision,
                &history_source(index, &content),
                &history_revision(content),
                &facts(),
            )
            .await
            .expect("history correction");
        correction_ns.push(elapsed_ns(start));
        if index.is_power_of_two() || index == corrections {
            store.pool.close().await;
            let start = Instant::now();
            store = CognitiveStore::open(&owner_layout)
                .await
                .expect("history reopen");
            reopen_ns.push(elapsed_ns(start));
            let start = Instant::now();
            let batch = store
                .retrieve_memory_candidates(
                    &access,
                    &RetrievalRequest::new("Benchmark Graph", /*now_unix_seconds*/ 10_000),
                )
                .await
                .expect("history retrieval");
            query_ns.push(elapsed_ns(start));
            assert_eq!(batch.candidates.len(), 1);
            assert_eq!(batch.candidates[0].memory.id, receipt.memory.id);
            let generation: i64 = sqlx::query_scalar(
                "SELECT generation FROM kg_projection WHERE projection_scope = 'agent_private'",
            )
            .fetch_one(&store.pool)
            .await
            .expect("current generation");
            assert_eq!(
                generation,
                i64::try_from(index + 1).expect("bounded history")
            );
            eprintln!("KG_HISTORY_CHECKPOINT corrections={index} generation={generation}");
            // Preserve the original checkpoint and report timing immediately:
            // a timeout must not erase all samples held for the final receipt.
            eprintln!(
                "KG_HISTORY_TIMING phase=checkpoint corrections={index} elapsed_ns={} last_correction_ns={} last_reopen_ns={} last_query_ns={}",
                elapsed_ns(probe_started),
                correction_ns.last().expect("completed correction"),
                reopen_ns.last().expect("completed reopen"),
                query_ns.last().expect("completed query"),
            );
        }
    }
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM kg_projection_generation_semantics")
        .fetch_one(&store.pool)
        .await
        .expect("historical semantics");
    assert_eq!(
        rows,
        i64::try_from(corrections + 1).expect("bounded history")
    );
    let reason = "withdraw bounded history fixture";
    let forget_started = Instant::now();
    eprintln!(
        "KG_HISTORY_PHASE phase=forget_begin elapsed_ns={}",
        elapsed_ns(probe_started)
    );
    receipt = store
        .forget_with_kg(
            &access,
            &receipt.memory.id.memory_id,
            receipt.memory.id.revision,
            &history_source(corrections + 1, reason),
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: reason.to_string(),
                valid_from_unix_seconds: 100,
                citations: Vec::new(),
            },
        )
        .await
        .expect("history tombstone");
    eprintln!(
        "KG_HISTORY_PHASE phase=forget_end elapsed_ns={} phase_ns={}",
        elapsed_ns(probe_started),
        elapsed_ns(forget_started)
    );
    for reopen_index in 0..3 {
        let close_started = Instant::now();
        eprintln!(
            "KG_HISTORY_PHASE phase=post_deletion_close_begin iteration={reopen_index} elapsed_ns={}",
            elapsed_ns(probe_started)
        );
        store.pool.close().await;
        eprintln!(
            "KG_HISTORY_PHASE phase=post_deletion_close_end iteration={reopen_index} elapsed_ns={} phase_ns={}",
            elapsed_ns(probe_started),
            elapsed_ns(close_started)
        );
        let reopen_started = Instant::now();
        eprintln!(
            "KG_HISTORY_PHASE phase=post_deletion_reopen_begin iteration={reopen_index} elapsed_ns={}",
            elapsed_ns(probe_started)
        );
        store = CognitiveStore::open(&owner_layout)
            .await
            .expect("post-deletion reopen");
        eprintln!(
            "KG_HISTORY_PHASE phase=post_deletion_reopen_end iteration={reopen_index} elapsed_ns={} phase_ns={}",
            elapsed_ns(probe_started),
            elapsed_ns(reopen_started)
        );
        let query_started = Instant::now();
        eprintln!(
            "KG_HISTORY_PHASE phase=post_deletion_query_begin iteration={reopen_index} elapsed_ns={}",
            elapsed_ns(probe_started)
        );
        let batch = store
            .retrieve_memory_candidates(
                &access,
                &RetrievalRequest::new("Benchmark Graph", /*now_unix_seconds*/ 10_000),
            )
            .await
            .expect("post-deletion query");
        assert!(
            batch.candidates.is_empty(),
            "historical facts must not resurrect"
        );
        eprintln!(
            "KG_HISTORY_PHASE phase=post_deletion_query_end iteration={reopen_index} elapsed_ns={} phase_ns={}",
            elapsed_ns(probe_started),
            elapsed_ns(query_started)
        );
    }
    let attempt = "must not resurrect";
    let rejection_started = Instant::now();
    eprintln!(
        "KG_HISTORY_PHASE phase=resurrection_rejection_begin elapsed_ns={}",
        elapsed_ns(probe_started)
    );
    assert!(
        store
            .correct_with_kg(
                &access,
                &receipt.memory.id.memory_id,
                receipt.memory.id.revision,
                &history_source(corrections + 2, attempt),
                &history_revision(attempt.to_string()),
                &facts(),
            )
            .await
            .is_err()
    );
    eprintln!(
        "KG_HISTORY_PHASE phase=resurrection_rejection_end elapsed_ns={} phase_ns={}",
        elapsed_ns(probe_started),
        elapsed_ns(rejection_started)
    );
    let final_generation: i64 = sqlx::query_scalar(
        "SELECT generation FROM kg_projection WHERE projection_scope = 'agent_private'",
    )
    .fetch_one(&store.pool)
    .await
    .expect("final generation");
    assert_eq!(
        final_generation,
        i64::try_from(corrections + 2).expect("bounded history")
    );
    let relation_rows: (i64, i64) = sqlx::query_as("SELECT node_count, edge_count FROM kg_projection_generation_receipts WHERE generation = ? AND projection_scope = 'agent_private'")
        .bind(final_generation).fetch_one(&store.pool).await.expect("final projection");
    assert_eq!(relation_rows, (0, 0));
    println!(
        "HEPTA_KNOWLEDGE_GRAPH_HISTORY_RECEIPT={}",
        json!({
            "schema": "hepta.knowledge-graph-history.v1", "corrections": corrections,
            "finalGeneration": final_generation, "reopenSamples": reopen_ns.len(),
            "correctionNs": { "p50": percentile_ns(&correction_ns, /*percentile*/ 50), "p95": percentile_ns(&correction_ns, /*percentile*/ 95), "p99": percentile_ns(&correction_ns, /*percentile*/ 99) },
            "queryNs": { "p50": percentile_ns(&query_ns, /*percentile*/ 50), "p95": percentile_ns(&query_ns, /*percentile*/ 95), "p99": percentile_ns(&query_ns, /*percentile*/ 99) },
            "reopenNs": { "p50": percentile_ns(&reopen_ns, /*percentile*/ 50), "p95": percentile_ns(&reopen_ns, /*percentile*/ 95), "p99": percentile_ns(&reopen_ns, /*percentile*/ 99) },
            "peakRssKiB": linux_peak_rss_kib(), "postDeletionReopens": 3,
            "deletedFactsResurrected": false, "activationGranted": false
        })
    );
    store.pool.close().await;
}
