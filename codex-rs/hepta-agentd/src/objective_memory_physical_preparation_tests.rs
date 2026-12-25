//! Real Objective/SQLite/ranker boundaries; warm lifecycle is an explicit
//! qualification fixture, not production tokenizer/admission qualification.

use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_api::EncodedRequestTerminal;
use pretty_assertions::assert_eq;

use super::*;

#[path = "objective_memory_physical_preparation_fixture.rs"]
mod fixture;
use fixture::WarmAdapter;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_attempt_prepares_before_the_first_one_second_memory_read() {
    let (test, model, source) = physical_probe(/*extra*/ None).await;
    let publication = test
        .owner
        .get(&id(&test.request.body.run_id))
        .expect("original publication owner")
        .expect("actual signed publication");
    let host = Host::new();
    let adapters = WarmAdapter::template(Duration::from_millis(1100));
    let state = Arc::clone(&adapters.state);
    let read_state = Arc::clone(&state);
    let reads = Arc::new(AtomicUsize::new(0));
    let counted = Arc::clone(&reads);
    *test
        ._fixture
        .state
        .objective_candidates_after_observation
        .lock()
        .expect("original read boundary") = Some(Box::new(move || {
        assert_eq!(read_state.calls.load(Ordering::SeqCst), 1);
        assert!(read_state.finished_unix_ms.load(Ordering::SeqCst) > 0);
        counted.fetch_add(1, Ordering::SeqCst);
    }));
    let contributor = source
        .physical_input(host.scope(), "lemon".to_owned(), /*limit*/ 4, adapters)
        .expect("source");
    let before = cut_digest(&test).await;
    let started = std::time::Instant::now();
    let (proposal, evidence) = contributor
        .prepare_attempt(host.input("warm-actual-1"))
        .await
        .expect("prepare before fresh read");
    assert!(started.elapsed() >= Duration::from_secs(1));
    assert_eq!(reads.load(Ordering::SeqCst), 1);
    assert_eq!(evidence.rank_predictions().model_pin(), &model.pin);
    let observations = evidence
        .memory_observations()
        .expect("actual immutable reads");
    assert!(
        observations[0].observed_at_unix_seconds
            >= i64::try_from(state.finished_unix_ms.load(Ordering::SeqCst) / 1000)
                .expect("clock seconds")
    );
    assert_eq!(
        observations[0].input.deadline_unix_ms,
        publication
            .record()
            .admission
            .deadline_unix_micros
            .div_ceil(1000)
    );
    let attempt = prepared(proposal, "qualification independent instruction");
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding.clone())
        .await
        .expect("same prepared owner at final guard");
    attempt
        .observer
        .observe_encoded_body(&attempt.body)
        .await
        .expect("same prepared owner at exact bytes");
    attempt
        .observer
        .observe_terminal(EncodedRequestTerminal::Completed {
            response_id: "qualification-warm-response".to_owned(),
        })
        .await
        .expect("same attempt terminal");
    assert!(evidence.terminal_observation().expect("readback").is_some());
    assert_eq!(state.calls.load(Ordering::SeqCst), 1);
    assert!(
        !state
            .cancelled
            .lock()
            .expect("preparation cancellation")
            .as_ref()
            .expect("original token")
            .load(Ordering::SeqCst)
    );
    assert!(state.ready_checks.load(Ordering::SeqCst) >= 6);
    assert!(state.prepared_counts.load(Ordering::SeqCst) >= 2);
    assert_eq!(cut_digest(&test).await, before);
    assert!(
        test._fixture
            .state
            .cognitive_retrieval_learning
            .get()
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn failed_or_changed_preparation_cannot_begin_an_actual_memory_read() {
    for fault in ["startup", "attempt", "publication", "configuration"] {
        let (test, _model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let adapters = WarmAdapter::template(Duration::ZERO);
        let state = Arc::clone(&adapters.state);
        match fault {
            "startup" => state.fail.store(true, Ordering::SeqCst),
            "attempt" => state.wrong_attempt.store(true, Ordering::SeqCst),
            "publication" => {
                let owner = Arc::clone(&test.owner);
                let run = id(&test.request.body.run_id);
                *state
                    .after_preparation
                    .lock()
                    .expect("preparation callback") = Some(Box::new(move || {
                    owner
                        .take(&run)
                        .expect("withdraw original signed publication");
                }));
            }
            "configuration" => {
                let owner = host.owner.clone();
                let mut changed = host.selected.clone();
                changed.tools_sha256 =
                    physical_fixture::sha("configuration changed during preparation");
                *state
                    .after_preparation
                    .lock()
                    .expect("preparation callback") = Some(Box::new(move || {
                    owner
                        .observe(changed)
                        .expect("actual model client configuration change");
                }));
            }
            _ => unreachable!(),
        }
        let reads = Arc::new(AtomicUsize::new(0));
        let counted = Arc::clone(&reads);
        *test
            ._fixture
            .state
            .objective_candidates_after_observation
            .lock()
            .expect("actual read boundary") = Some(Box::new(move || {
            counted.fetch_add(1, Ordering::SeqCst);
        }));
        let contributor = source
            .physical_input(host.scope(), "lemon".to_owned(), /*limit*/ 4, adapters)
            .expect("original source before preparation");
        let before = cut_digest(&test).await;
        assert!(
            contributor
                .prepare_attempt(host.input("failed-warm"))
                .await
                .is_err(),
            "{fault}"
        );
        assert_eq!(reads.load(Ordering::SeqCst), 0, "{fault}");
        assert_eq!(state.calls.load(Ordering::SeqCst), 1, "{fault}");
        assert_eq!(state.prepared_counts.load(Ordering::SeqCst), 0, "{fault}");
        assert_eq!(cut_digest(&test).await, before);
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn prepared_owner_expiry_at_guard_or_final_bytes_refuses_without_restart() {
    for boundary in ["guard", "before-bytes", "after-exact-count"] {
        let (test, _model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let adapters = WarmAdapter::template(Duration::ZERO);
        let state = Arc::clone(&adapters.state);
        let contributor = source
            .physical_input(
                host.scope(),
                "lemon".to_owned(),
                /*limit*/ 4,
                Arc::clone(&adapters),
            )
            .expect("source");
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input("expiring-warm"))
            .await
            .expect("prepared source");
        let attempt = prepared(proposal, "qualification independent instruction");
        if boundary == "guard" {
            state.live.store(false, Ordering::SeqCst);
            assert!(
                attempt
                    .guard
                    .revalidate_for_provider_attempt(attempt.binding)
                    .await
                    .is_err()
            );
        } else {
            attempt
                .guard
                .revalidate_for_provider_attempt(attempt.binding)
                .await
                .expect("ready original guard");
            if boundary == "before-bytes" {
                state.live.store(false, Ordering::SeqCst);
            } else {
                let expiring = Arc::clone(&state);
                *adapters
                    .inner
                    .after_provider_tokenization
                    .lock()
                    .expect("actual count boundary") = Some(Box::new(move || {
                    expiring.live.store(false, Ordering::SeqCst);
                }));
            }
        }
        assert!(
            attempt
                .observer
                .observe_encoded_body(&attempt.body)
                .await
                .is_err(),
            "{boundary}"
        );
        assert!(
            evidence
                .final_request_proof()
                .expect("no admitted bytes")
                .is_none()
        );
        assert!(
            evidence
                .terminal_observation()
                .expect("no invented terminal")
                .is_none()
        );
        assert_eq!(state.calls.load(Ordering::SeqCst), 1, "{boundary}");
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn each_physical_retry_obtains_its_own_prepared_attempt_identity() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let adapters = WarmAdapter::template(Duration::ZERO);
    let state = Arc::clone(&adapters.state);
    let contributor = source
        .physical_input(host.scope(), "lemon".to_owned(), /*limit*/ 4, adapters)
        .expect("source");
    for (index, attempt_id) in ["warm-retry-1", "warm-retry-2"].into_iter().enumerate() {
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input(attempt_id))
            .await
            .expect("fresh actual attempt");
        assert_eq!(evidence.attempt_id(), attempt_id);
        let attempt = prepared(proposal, "qualification independent instruction");
        attempt
            .guard
            .revalidate_for_provider_attempt(attempt.binding)
            .await
            .expect("matching prepared identity");
        attempt
            .observer
            .observe_encoded_body(&attempt.body)
            .await
            .expect("matching exact bytes");
        attempt
            .observer
            .observe_terminal(EncodedRequestTerminal::Indeterminate {
                reason_code: "qualification_disconnect".to_owned(),
            })
            .await
            .expect("actual per-attempt outcome");
        assert_eq!(state.calls.load(Ordering::SeqCst), index + 1);
        assert_eq!(
            evidence
                .terminal_observation()
                .expect("readback")
                .expect("retained terminal")
                .provider_attempt_id()
                .as_str(),
            attempt_id
        );
    }
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancellation_during_preparation_reaches_the_owner_before_any_memory_read() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let adapters = WarmAdapter::template(Duration::ZERO);
    let state = Arc::clone(&adapters.state);
    state.hang.store(true, Ordering::SeqCst);
    let reads = Arc::new(AtomicUsize::new(0));
    let counted = Arc::clone(&reads);
    *test
        ._fixture
        .state
        .objective_candidates_after_observation
        .lock()
        .expect("original read boundary") = Some(Box::new(move || {
        counted.fetch_add(1, Ordering::SeqCst);
    }));
    let contributor = source
        .physical_input(host.scope(), "lemon".to_owned(), /*limit*/ 4, adapters)
        .expect("source");
    let mut preparation = Box::pin(contributor.prepare_attempt(host.input("cancelled-warm")));
    tokio::select! {
        _result = preparation.as_mut() => panic!("preparation must remain pending"),
        () = state.entered.notified() => {}
    }
    assert!(
        !state
            .cancelled
            .lock()
            .expect("original cancellation")
            .as_ref()
            .expect("owner received token")
            .load(Ordering::SeqCst)
    );
    drop(preparation);
    assert!(
        state
            .cancelled
            .lock()
            .expect("original cancellation")
            .as_ref()
            .expect("owner received token")
            .load(Ordering::SeqCst)
    );
    assert_eq!(state.calls.load(Ordering::SeqCst), 1);
    assert_eq!(reads.load(Ordering::SeqCst), 0);
    assert_eq!(state.prepared_counts.load(Ordering::SeqCst), 0);
    test.stop().await;
}
