//! The production physical callbacks re-read the original SQLite owner after
//! external material callbacks. The material policy/tokenizer stays a fixture;
//! these tests qualify neither that policy nor cross-owner atomic custody.

use std::sync::atomic::AtomicUsize;

use codex_hepta_memory::ForgetMemoryDraft;
use codex_hepta_memory::StableMemoryId;
use pretty_assertions::assert_eq;

use super::*;

#[derive(Clone, Copy, Debug)]
enum Mutation {
    Source,
    Correction,
    Tombstone,
}

fn mutate_original_store(
    test: &InputFixture,
    selected: crate::ObjectiveMemoryCandidateV1,
    mutation: Mutation,
    trigger_on: usize,
) -> (Box<dyn FnMut() + Send>, Arc<AtomicUsize>) {
    let store = test._fixture.cognitive.clone();
    let access = CognitiveAccess::agent_private(test._fixture.state.identity().agent_id.clone());
    let committed = Arc::new(AtomicUsize::new(/*v*/ 0));
    let observed = Arc::clone(&committed);
    let mut calls = 0;
    let callback = Box::new(move || {
        calls += 1;
        if calls != trigger_on {
            return;
        }
        // The callback is synchronous, while the original owner is asynchronous.
        // Run its actual transactional API; never edit a receipt or substitute
        // source bytes in the adapter fixture.
        tokio::task::block_in_place(|| {
            tokio::runtime::Handle::current().block_on(async {
                let now = i64::try_from(now_ms().expect("clock") / 1_000).expect("seconds");
                let source = SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "last-material-callback".to_owned(),
                    content: match mutation {
                        Mutation::Source => "actual final callback source event",
                        Mutation::Correction => "lemon corrected by the actual final callback",
                        Mutation::Tombstone => "actual final callback withdrawal",
                    }
                    .as_bytes()
                    .to_vec(),
                    observed_at_unix_seconds: now,
                };
                match mutation {
                    Mutation::Source => {
                        store
                            .append_source(&access, &source)
                            .await
                            .expect("actual source-only commit");
                    }
                    Mutation::Correction => {
                        let cut = store
                            .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
                            .await
                            .expect("current owner cut");
                        store
                            .publish_engram_source(
                                &access,
                                &cut,
                                CognitiveEngramMutationV1::Correct {
                                    memory_id: &StableMemoryId::parse(&selected.memory_id)
                                        .expect("original selected identity"),
                                    expected_revision: selected.revision,
                                    source: &source,
                                    draft: &MemoryRevisionDraft {
                                        scope: CognitiveScope::AgentPrivate,
                                        content: "lemon corrected by the actual final callback"
                                            .to_owned(),
                                        verification: MemoryVerification::Verified,
                                        lifecycle: MemoryLifecycleState::Active,
                                        valid_from_unix_seconds: 0,
                                        valid_to_unix_seconds: None,
                                        citations: Vec::new(),
                                    },
                                    facts: &KgFactSetDraft {
                                        entities: Vec::new(),
                                        relations: Vec::new(),
                                    },
                                },
                                now,
                            )
                            .await
                            .expect("actual selected-revision CAS correction");
                    }
                    Mutation::Tombstone => {
                        store
                            .forget_with_kg(
                                &access,
                                &StableMemoryId::parse(&selected.memory_id)
                                    .expect("original selected identity"),
                                selected.revision,
                                &source,
                                &ForgetMemoryDraft {
                                    scope: CognitiveScope::AgentPrivate,
                                    reason: "actual final callback withdrawal".to_owned(),
                                    valid_from_unix_seconds: 0,
                                    citations: Vec::new(),
                                },
                            )
                            .await
                            .expect("actual selected-revision CAS tombstone");
                    }
                }
            });
        });
        observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
    });
    (callback, committed)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_guard_rechecks_sqlite_after_last_admission_verifier() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let adapters = Arc::new(Adapters::new());
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::clone(&adapters),
        )
        .expect("original source");
    let (proposal, evidence) = contributor
        .prepare_attempt(host.input("guard-final-sqlite"))
        .await
        .expect("real proposal");
    let original = evidence.memory_observations().expect("original receipt")[0].clone();
    let (callback, committed) = mutate_original_store(
        &test,
        original.candidates[0].clone(),
        Mutation::Source,
        /*trigger_on*/ 1,
    );
    *adapters.after_record_verification.lock().expect("boundary") = Some(callback);
    let attempt = prepared(proposal, "fixture instruction");
    let error = attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding)
        .await
        .expect_err("a source-only owner frontier change must reject the guard");
    assert_eq!(
        error.reason_code(),
        "objective_memory_physical_input_unavailable"
    );
    assert!(
        error
            .detail()
            .contains("final CognitiveStore owner cut changed"),
        "{}",
        error.detail()
    );
    assert_eq!(committed.load(Ordering::SeqCst), 1);
    let current = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .expect("original owner remains readable");
    assert_eq!(current.observation().candidates, original.candidates);
    assert_ne!(
        current.observation().memory_cut_digest,
        original.memory_cut_digest
    );
    assert!(evidence.final_request_proof().expect("readback").is_none());
    assert!(evidence.terminal_observation().expect("readback").is_none());
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_body_rechecks_sqlite_after_last_admission_successor() {
    for mutation in [Mutation::Source, Mutation::Correction, Mutation::Tombstone] {
        let (test, _model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let adapters = Arc::new(Adapters::new());
        let contributor = source
            .physical_input(
                host.scope(),
                "lemon".to_owned(),
                /*limit*/ 4,
                Arc::clone(&adapters),
            )
            .expect("original source");
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input("body-final-sqlite"))
            .await
            .expect("real proposal");
        let original = evidence.memory_observations().expect("original receipt")[0].clone();
        let attempt = prepared(proposal, "fixture instruction");
        attempt
            .guard
            .revalidate_for_provider_attempt(attempt.binding)
            .await
            .expect("original unmodified source guard");
        let (callback, committed) = mutate_original_store(
            &test,
            original.candidates[0].clone(),
            mutation,
            /*trigger_on*/ 2,
        );
        *adapters.after_successor_read.lock().expect("boundary") = Some(callback);
        let error = attempt
            .observer
            .observe_encoded_body(&attempt.body)
            .await
            .expect_err("the last admission callback changed the original SQLite owner");
        assert!(
            error.contains("final CognitiveStore owner cut changed"),
            "{mutation:?}: {error}"
        );
        assert_eq!(committed.load(Ordering::SeqCst), 1);
        assert!(evidence.final_request_proof().expect("readback").is_none());
        assert!(evidence.provider_preparation().expect("readback").is_none());
        assert!(evidence.terminal_observation().expect("readback").is_none());
        assert!(
            attempt
                .observer
                .observe_terminal(EncodedRequestTerminal::Completed {
                    response_id: "not-sent".to_owned(),
                })
                .await
                .is_err()
        );
        assert_eq!(committed.load(Ordering::SeqCst), 1);
        test.stop().await;
    }
}
