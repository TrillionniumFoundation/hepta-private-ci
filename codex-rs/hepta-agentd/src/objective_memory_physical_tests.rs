//! Real source-owner integration with explicit qualification host materials.
//! These tests do not dispatch a provider or qualify a production value/tokenizer.

use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_api::EncodedRequestTerminal;
use codex_hepta_context_compiler::ProviderBoundTerminalV2;
use codex_hepta_context_compiler::ProviderRequestSegmentKindV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::AgentdInitialMemorySourceV1;

use super::*;

#[path = "objective_memory_physical_fixture.rs"]
mod physical_fixture;
use physical_fixture::Adapters;
use physical_fixture::Host;
use physical_fixture::prepared;

#[path = "objective_memory_physical_core_http_tests.rs"]
mod core_http;

#[path = "objective_memory_canonical_tests.rs"]
mod canonical_turn;

#[path = "objective_memory_physical_preparation_tests.rs"]
mod warm_preparation;

#[path = "objective_memory_physical_materials_tests.rs"]
mod material_read;

#[path = "objective_memory_authority_tests.rs"]
mod authority_record;

#[path = "objective_memory_current_cut_tests.rs"]
mod current_cut;

async fn physical_probe(
    extra: Option<&str>,
) -> (InputFixture, RankFixture, AgentdInitialMemorySourceV1) {
    let (test, source, _) = start_probe().await;
    if let Some(extra) = extra {
        seed_memory_value(&test, "physical-extra-lemon", extra).await;
    }
    let baseline = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .expect("actual full original source");
    let targets: Vec<_> = (0..baseline.observation().candidates.len())
        .map(|index| {
            if index == 0 {
                -(2_i64 << 32)
            } else {
                3_i64 << 32
            }
        })
        .collect();
    let model = RankFixture::new(
        test._fixture.state.identity().agent_id.clone(),
        &items(baseline.observation()),
        &targets,
    );
    assert!(
        test._fixture
            .state
            .cognitive_ranker
            .set(Arc::clone(&model.ranker))
            .is_ok()
    );
    (test, model, source)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_binds_real_owner_rank_text_and_complete_final_bytes() {
    let (test, model, source) =
        physical_probe(Some("lemon quoted \"text\" & <tag> 漢字\nslash \\ end")).await;
    let host = Host::new();
    let adapters = Arc::new(Adapters::new());
    let contributor = source
        .physical_input(host.scope(), "lemon".to_owned(), /*limit*/ 4, adapters)
        .expect("actual source capability");
    let before = cut_digest(&test).await;
    let (proposal, evidence) = contributor
        .prepare_attempt(host.input("physical-1"))
        .await
        .expect("actual Memory compilation");
    assert!(proposal.claimed_token_count() <= 999);
    assert_eq!(evidence.rank_predictions().model_pin(), &model.pin);
    let targets: Vec<_> = evidence
        .rank_predictions()
        .predictions()
        .iter()
        .map(|value| value.value)
        .collect();
    assert!(targets.contains(&FixedQ32::from_raw(-(2_i64 << 32))));
    assert!(targets.contains(&FixedQ32::from_raw(3_i64 << 32)));
    let original = evidence.memory_observations().expect("initial reads")[0].clone();
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        while i64::try_from(now_ms().expect("actual clock") / 1000).expect("seconds")
            <= original.observed_at_unix_seconds
        {
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("actual clock advances under original signed deadline");
    let attempt = prepared(proposal, "qualification independent developer instruction");
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding.clone())
        .await
        .expect("original owner guard");
    attempt
        .observer
        .observe_encoded_body(&attempt.body)
        .await
        .expect("actual UTF-8 exact-byte proof");
    let proof = evidence
        .final_request_proof()
        .expect("readback")
        .expect("typed proof");
    assert_eq!(
        proof.final_request_digest(),
        Digest32::of_bytes(&attempt.body)
    );
    assert_eq!(
        proof.tokenization().token_count(),
        attempt.body.len() as u64
    );
    let selected: Vec<_> = proof
        .segment_map()
        .segments()
        .iter()
        .filter_map(|segment| {
            if let ProviderRequestSegmentKindV2::SelectedContextItem {
                item_id,
                source_content_digest,
            } = &segment.kind
            {
                Some((item_id.to_string(), source_content_digest.to_string()))
            } else {
                None
            }
        })
        .collect();
    assert_eq!(selected.len(), original.candidates.len());
    for item in &original.candidates {
        assert!(selected.contains(&(item.memory_id.clone(), item.content_sha256.clone())));
    }
    let reads = evidence
        .memory_observations()
        .expect("separate immutable reads");
    assert_eq!(reads.len(), 5);
    assert_eq!(reads[0], original);
    for read in &reads {
        assert_eq!(read.candidates, original.candidates);
        assert_eq!(read.input, original.input);
        assert_eq!(
            read.candidate_receipt_digest,
            read.recompute_candidate_receipt()
                .expect("original receipt")
        );
    }
    assert!(reads[3].observed_at_unix_seconds > original.observed_at_unix_seconds);
    assert_ne!(
        reads[3].candidate_receipt_digest,
        original.candidate_receipt_digest
    );
    assert!(
        attempt
            .observer
            .observe_encoded_body(&attempt.body)
            .await
            .is_err()
    );
    attempt
        .observer
        .observe_terminal(EncodedRequestTerminal::Completed {
            response_id: "fixture-response".to_owned(),
        })
        .await
        .expect("actual callback fixture terminal");
    let receipt = evidence
        .terminal_observation()
        .expect("readback")
        .expect("one terminal");
    assert_eq!(receipt.provider_attempt_id().as_str(), "physical-1");
    assert_eq!(
        receipt.final_request_digest(),
        Digest32::of_bytes(&attempt.body)
    );
    assert!(matches!(
        receipt.terminal(),
        ProviderBoundTerminalV2::Completed { .. }
    ));
    assert!(
        evidence
            .provider_preparation()
            .expect("retained preparation")
            .is_some()
    );
    assert!(
        attempt
            .observer
            .observe_terminal(EncodedRequestTerminal::Completed {
                response_id: "duplicate".to_owned()
            })
            .await
            .is_err()
    );
    assert_eq!(cut_digest(&test).await, before);
    assert!(
        test._fixture
            .state
            .cognitive_retrieval_learning
            .get()
            .is_none()
    );
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("original runtime")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_guard_rejects_real_source_and_finalized_scope_changes() {
    for fault in [
        "memory",
        "publication",
        "model",
        "configuration",
        "attempt",
        "missing-binding",
    ] {
        let (test, model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let contributor = source
            .physical_input(
                host.scope(),
                "lemon".to_owned(),
                /*limit*/ 4,
                Arc::new(Adapters::new()),
            )
            .expect("source");
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input("guard-fault"))
            .await
            .expect("actual proposal");
        let mut attempt = prepared(proposal, "fixture instruction");
        match fault {
            "memory" => {
                seed_memory_value(&test, "new-physical-lemon", "lemon changed actual rows").await
            }
            "publication" => {
                test.owner
                    .take(&id(&test.request.body.run_id))
                    .expect("withdraw signed publication");
            }
            "model" => {
                *model.current.0.lock().expect("original CURRENT") = None;
            }
            "configuration" => {
                let mut changed = host.selected.clone();
                changed.tools_sha256 = physical_fixture::sha("changed actual tools");
                host.owner
                    .observe(changed)
                    .expect("real host changes selection");
            }
            "attempt" => attempt.binding.attempt_id = "another-physical-attempt".to_owned(),
            "missing-binding" => {}
            _ => unreachable!(),
        }
        let result = if fault == "missing-binding" {
            attempt.guard.revalidate().await
        } else {
            attempt
                .guard
                .revalidate_for_provider_attempt(attempt.binding)
                .await
        };
        assert!(result.is_err(), "{fault}");
        assert!(
            attempt
                .observer
                .observe_encoded_body(&attempt.body)
                .await
                .is_err(),
            "{fault}"
        );
        assert!(evidence.terminal_observation().expect("readback").is_none());
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_final_body_rechecks_original_owners_after_guard() {
    for fault in [
        "memory",
        "publication",
        "model",
        "configuration",
        "admission",
        "wire-text",
    ] {
        let (test, model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let adapters = Arc::new(Adapters::new());
        let contributor = source
            .physical_input(
                host.scope(),
                "lemon".to_owned(),
                /*limit*/ 4,
                Arc::clone(&adapters),
            )
            .expect("source");
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input("encoding-fault"))
            .await
            .expect("proposal");
        let mut attempt = prepared(proposal, "fixture instruction");
        attempt
            .guard
            .revalidate_for_provider_attempt(attempt.binding.clone())
            .await
            .expect("original guard");
        match fault {
            "memory" => {
                seed_memory_value(
                    &test,
                    "new-final-lemon",
                    "lemon changed between source guard and encoding",
                )
                .await
            }
            "publication" => {
                test.owner
                    .take(&id(&test.request.body.run_id))
                    .expect("withdraw publication");
            }
            "model" => {
                *model.current.0.lock().expect("original CURRENT") = None;
            }
            "configuration" => {
                let mut changed = host.selected.clone();
                changed.model_info_sha256 = physical_fixture::sha("changed actual catalog");
                host.owner.observe(changed).expect("host update");
            }
            "admission" => adapters.revoked.store(true, Ordering::SeqCst),
            "wire-text" => {
                let mut value: serde_json::Value =
                    serde_json::from_slice(&attempt.body).expect("valid body");
                value["input"][0]["content"][0]["text"] =
                    serde_json::Value::String("substituted untrusted bytes".to_owned());
                attempt.body = serde_json::to_vec(&value).expect("changed body");
            }
            _ => unreachable!(),
        }
        assert!(
            attempt
                .observer
                .observe_encoded_body(&attempt.body)
                .await
                .is_err(),
            "{fault}"
        );
        assert!(
            evidence.final_request_proof().expect("readback").is_none(),
            "{fault}"
        );
        assert!(evidence.terminal_observation().expect("readback").is_none());
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_enforces_claim_and_full_request_budgets_without_truncating() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("source");
    for token_limit in [false, true] {
        let mut input = host.input(if token_limit {
            "claim-token-budget"
        } else {
            "claim-byte-budget"
        });
        if token_limit {
            input.max_content_tokens = 1;
        } else {
            input.max_content_bytes = 1;
        }
        assert!(contributor.prepare_attempt(input).await.is_err());
    }
    let (proposal, evidence) = contributor
        .prepare_attempt(host.input("full-budget"))
        .await
        .expect("bounded raw Memory");
    let attempt = prepared(proposal, &"independent prompt content ".repeat(/*n*/ 1000));
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding)
        .await
        .expect("source guard");
    assert!(
        attempt
            .observer
            .observe_encoded_body(&attempt.body)
            .await
            .is_err()
    );
    assert!(evidence.final_request_proof().expect("readback").is_none());
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_keeps_indeterminate_and_abandoned_distinct_from_delivery() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("source");
    for (attempt_id, terminal) in [
        (
            "indeterminate",
            EncodedRequestTerminal::Indeterminate {
                reason_code: "fixture_disconnect".to_owned(),
            },
        ),
        (
            "abandoned",
            EncodedRequestTerminal::Abandoned {
                reason_code: "fixture_consumer_drop".to_owned(),
            },
        ),
    ] {
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input(attempt_id))
            .await
            .expect("fresh attempt");
        let attempt = prepared(proposal, "fixture instruction");
        attempt
            .guard
            .revalidate_for_provider_attempt(attempt.binding)
            .await
            .expect("guard");
        attempt
            .observer
            .observe_encoded_body(&attempt.body)
            .await
            .expect("final proof");
        attempt
            .observer
            .observe_terminal(terminal)
            .await
            .expect("actual outcome callback");
        let receipt = evidence
            .terminal_observation()
            .expect("readback")
            .expect("terminal");
        assert!(matches!(
            receipt.terminal(),
            ProviderBoundTerminalV2::Indeterminate {
                terminal_evidence_digest: None,
                ..
            }
        ));
    }
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_cannot_fallback_from_absent_original_rank_or_retired_owner() {
    let (test, source, _) = start_probe().await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("source");
    assert!(
        contributor
            .prepare_attempt(host.input("unranked"))
            .await
            .is_err()
    );
    test.stop().await;
    assert!(
        contributor
            .prepare_attempt(host.input("retired"))
            .await
            .is_err()
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_rejects_original_owner_payload_above_the_absolute_999_byte_cap() {
    let oversized = "lemon ".repeat(/*n*/ 200);
    let (test, _model, source) = physical_probe(Some(&oversized)).await;
    let actual = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .expect("original complete payload");
    assert!(
        actual
            .observation()
            .candidates
            .iter()
            .any(|item| item.content.len() > 999)
    );
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("source");
    let before = cut_digest(&test).await;
    assert!(
        contributor
            .prepare_attempt(host.input("absolute-byte-budget"))
            .await
            .is_err()
    );
    assert_eq!(cut_digest(&test).await, before);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_requires_the_explicit_same_context_and_provider_tokenizer_identity() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let mut adapters = Adapters::new();
    adapters.context_tokenizer_digest =
        Digest32::of_bytes(b"qualification.other-context-tokenizer");
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(adapters),
        )
        .expect("source");
    assert!(
        contributor
            .prepare_attempt(host.input("split-tokenizer-owner"))
            .await
            .is_err()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_rechecks_original_model_after_tokenizer_and_last_admission_read() {
    for after_last_snapshot in [false, true] {
        let (test, model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let adapters = Arc::new(Adapters::new());
        let contributor = source
            .physical_input(
                host.scope(),
                "lemon".to_owned(),
                /*limit*/ 4,
                Arc::clone(&adapters),
            )
            .expect("source");
        let (proposal, evidence) = contributor
            .prepare_attempt(host.input("late-model-current"))
            .await
            .expect("proposal");
        let attempt = prepared(proposal, "fixture instruction");
        attempt
            .guard
            .revalidate_for_provider_attempt(attempt.binding)
            .await
            .expect("source guard");
        let current = Arc::clone(&model.current);
        if after_last_snapshot {
            let mut reads = 0;
            *adapters.after_successor_read.lock().expect("boundary") = Some(Box::new(move || {
                reads += 1;
                if reads == 2 {
                    *current.0.lock().expect("original CURRENT") = None;
                }
            }));
        } else {
            *adapters
                .after_provider_tokenization
                .lock()
                .expect("boundary") = Some(Box::new(move || {
                *current.0.lock().expect("original CURRENT") = None;
            }));
        }
        assert!(
            attempt
                .observer
                .observe_encoded_body(&attempt.body)
                .await
                .is_err()
        );
        assert!(evidence.final_request_proof().expect("readback").is_none());
        assert!(evidence.terminal_observation().expect("readback").is_none());
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_contributor_is_active_only_for_its_original_thread_and_turn() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("source");
    let input = host.input("original-turn");
    let later_turn = codex_extension_api::ExtensionData::new("later-turn");
    let other_thread = codex_extension_api::ExtensionData::new("other-thread");
    assert!(
        codex_extension_api::EphemeralModelInputContributor::is_active(
            &contributor,
            input.thread_store,
            input.turn_store,
        )
    );
    assert!(
        !codex_extension_api::EphemeralModelInputContributor::is_active(
            &contributor,
            input.thread_store,
            &later_turn,
        )
    );
    assert!(
        !codex_extension_api::EphemeralModelInputContributor::is_active(
            &contributor,
            &other_thread,
            input.turn_store,
        )
    );
    contributor
        .prepare_attempt(input)
        .await
        .expect("original source remains usable only in its pinned scope");
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_keeps_its_reservation_separate_from_complete_request_limits() {
    let (test, _model, source) = physical_probe(None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            4,
            Arc::new(Adapters::new()),
        )
        .expect("original source");
    let before = cut_digest(&test).await;
    for (name, final_cap, window, accepted) in [
        ("separate-memory-budget", 16_384, 65_536, true),
        ("complete-request-budget", 4096, 65_536, false),
        ("actual-model-window", 16_384, 4096, false),
    ] {
        let mut input = host.input(name);
        input.model_context_window = Some(window);
        let read = contributor
            .read_for_materials(input)
            .await
            .expect("original read");
        let mut materials = crate::AgentdMemoryPhysicalAdaptersV1::compilation_materials(
            read.prepared_adapters(),
            read.memory(),
            read.rank_predictions(),
            read.request(),
        )
        .expect("explicit fixture materials");
        materials.request.token_budget = 4096;
        materials.maximum_final_request_tokens = final_cap;
        let (proposal, evidence) = read.compile(materials).await.expect("bounded Memory");
        assert!(proposal.claimed_token_count() <= 999);
        let attempt = prepared(proposal, &"independent host ".repeat(384));
        assert!(attempt.body.len() > 4096);
        assert!(attempt.body.len() < 16_384);
        attempt
            .guard
            .revalidate_for_provider_attempt(attempt.binding.clone())
            .await
            .expect("original final-use guard");
        let observed = attempt.observer.observe_encoded_body(&attempt.body).await;
        if accepted {
            observed.expect("Memory reservation does not cap unrelated host content");
            let proof = evidence
                .final_request_proof()
                .unwrap()
                .expect("complete proof");
            proof
                .validate_for(&attempt.body)
                .expect("exact complete bytes");
            assert_eq!(
                proof.tokenization().token_count(),
                attempt.body.len() as u64
            );
            assert_eq!(evidence.memory_observations().unwrap().len(), 5);
            attempt
                .observer
                .observe_terminal(EncodedRequestTerminal::Completed {
                    response_id: "separate-budget-response".to_owned(),
                })
                .await
                .expect("one actual observer terminal");
            assert!(evidence.terminal_observation().unwrap().is_some());
        } else {
            let error = observed.expect_err("original independent complete request cap");
            assert!(error.to_string().contains("complete token budget"));
            assert!(evidence.final_request_proof().unwrap().is_none());
            assert!(evidence.terminal_observation().unwrap().is_none());
        }
        assert_eq!(cut_digest(&test).await, before);
    }
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_rejects_reservation_and_unadmitted_complete_caps_independently() {
    let (test, _model, source) = physical_probe(None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            4,
            Arc::new(Adapters::new()),
        )
        .expect("original source");
    let before = cut_digest(&test).await;
    for (name, memory_budget, final_cap) in [
        ("memory-reservation-exhausted", 1, 16_384),
        ("empty-complete-cap", 4096, 0),
        ("complete-cap-above-selected-profile", 4096, 65_537),
    ] {
        let read = contributor
            .read_for_materials(host.input(name))
            .await
            .expect("original bounded read");
        let mut materials = crate::AgentdMemoryPhysicalAdaptersV1::compilation_materials(
            read.prepared_adapters(),
            read.memory(),
            read.rank_predictions(),
            read.request(),
        )
        .expect("explicit fixture materials");
        materials.request.token_budget = memory_budget;
        materials.maximum_final_request_tokens = final_cap;
        assert!(read.compile(materials).await.is_err(), "{name}");
        assert_eq!(cut_digest(&test).await, before);
    }
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_source_identity_binds_the_effective_complete_cap() {
    let (test, _model, source) = physical_probe(None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            4,
            Arc::new(Adapters::new()),
        )
        .expect("original physical source");
    let before = cut_digest(&test).await;
    for (name, window, expected_cap, compared_cap, same_binding) in [
        ("source-budget", 65_536, 16_384, 8192, false),
        ("source-window-clamp", 8192, 8192, 8192, true),
    ] {
        let mut input = host.input(name);
        input.model_context_window = Some(window);
        let read = contributor
            .read_for_materials(input)
            .await
            .expect("original read");
        let original_memory = read.memory().observation().clone();
        let mut materials = crate::AgentdMemoryPhysicalAdaptersV1::compilation_materials(
            read.prepared_adapters(),
            read.memory(),
            read.rank_predictions(),
            read.request(),
        )
        .expect("explicit original fixture materials");
        materials.request.token_budget = 4096;
        materials.maximum_final_request_tokens = 16_384;
        let (proposal, evidence) = read.compile(materials).await.expect("original compilation");
        assert_eq!(evidence.memory_observations().unwrap()[0], original_memory);
        let proposed_binding = proposal.source_binding_sha256().clone();
        // No provider use follows. The exclusive test comparison keeps this
        // exact Memory/Context receipt, payload and all other identity inputs.
        drop(proposal);
        let mut original_input = host.input(name);
        original_input.model_context_window = Some(window);
        let (effective_cap, retained_binding, changed_binding) = evidence
            .compare_source_budget_for_test(&original_input, compared_cap)
            .expect("all original final-use handles were dropped");
        assert_eq!(effective_cap, expected_cap);
        assert_eq!(retained_binding, proposed_binding);
        assert_eq!(changed_binding == retained_binding, same_binding);
        assert_eq!(cut_digest(&test).await, before);
    }
    test.stop().await;
}
