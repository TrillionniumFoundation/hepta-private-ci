//! Actual durable owners; fixture-native claims are not live model-use evidence.
use std::time::Duration;

use codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::NativeRetrievalAssignmentSelectorV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde::Serialize;

use crate::CognitiveRetrievalAssignmentSelectorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::cognitive_retrieval_learning::tests::sink_with_binding;
use crate::decode_native_retrieval_terminal_capture_payload_v2;
use crate::decode_native_terminal_capture_payload_v1;
use crate::native_retrieval_terminal_capture_payload_v2;
use crate::native_terminal_capture_payload_v1;

#[path = "native_retrieval_terminal_capture_test_support.rs"]
mod support;
use support::RetrievalCapture;
use support::assignment;
use support::digest;
use support::rebind;

#[derive(Serialize)]
struct OriginalBinding<'a, S: Serialize> {
    schema_version: u32,
    request_id: &'a str,
    dispatch_revision: u64,
    native_request_digest: &'a str,
    native_dispatch_digest: &'a str,
    owner_context_digest: &'a str,
    selector: &'a S,
}

fn original_bytes<S: Serialize>(selector: &S, request: &str, revision: u64) -> Vec<u8> {
    let binding = OriginalBinding {
        schema_version: 1,
        request_id: request,
        dispatch_revision: revision,
        native_request_digest: &"1".repeat(64),
        native_dispatch_digest: &"2".repeat(64),
        owner_context_digest: &"3".repeat(64),
        selector,
    };
    let mut bytes = b"hepta.native.retrieval-selector-binding.v1\0".to_vec();
    bytes.extend_from_slice(&serde_json::to_vec(&binding).expect("original serde framing"));
    bytes
}

fn golden_selector() -> CognitiveRetrievalAssignmentSelectorV1 {
    CognitiveRetrievalAssignmentSelectorV1 {
        schema_version: 1,
        owner_agent_id: AgentId::parse("00000000-0000-4000-8000-000000000032").expect("owner"),
        owner_generation: 7,
        publication_id: "4".repeat(64),
        original_request_id: 3,
        ledger_binding_digest: "5".repeat(64),
        record_id: "retrieval-assignment-v2:562d331bbb8041aba85f0eb7ff01440d6774e8c6cae32899c0ed23ebcdc26c14".into(),
        episode_id: format!("retrieval-episode-v2:3:{}", "4".repeat(64)),
        sequence: 1,
        event_digest: "6".repeat(64),
        predecessor_chain_digest: "0".repeat(64),
        chain_digest: "7".repeat(64),
        context_exposed: true,
        published_context_digest: Some("3".repeat(64)),
    }
}

#[test]
fn actual_agent_and_inference_selector_types_preserve_original_canonical_golden() {
    let selector = golden_selector();
    selector.validate().expect("actual protocol selector");
    let agent = serde_json::to_vec(&selector).expect("Agent protocol bytes");
    let native: NativeRetrievalAssignmentSelectorV1 =
        serde_json::from_slice(&agent).expect("actual core selector");
    assert_eq!(serde_json::to_vec(&native).expect("core bytes"), agent);
    let bytes = original_bytes(&native, "golden-native-request", 2);
    assert_eq!(bytes, original_bytes(&selector, "golden-native-request", 2));
    let expected = Digest32::of_bytes(&bytes);
    assert_eq!(
        expected.to_string(),
        "53ed13b18db41816db69f89c7d3868d814a160c961226cdd8bafa908e865471c"
    );
    for observed in [
        native_retrieval_selector_binding_digest_v1(
            "golden-native-request",
            2,
            &"1".repeat(64),
            &"2".repeat(64),
            &"3".repeat(64),
            &native,
        ),
        native_retrieval_selector_binding_digest_v1(
            "golden-native-request",
            2,
            &"1".repeat(64),
            &"2".repeat(64),
            &"3".repeat(64),
            &selector,
        ),
    ] {
        assert_eq!(observed.expect("shared canonical digest"), expected);
    }
}

#[test]
fn original_native_identity_and_integer_boundaries_fit_the_shared_codec() {
    let mut selector = golden_selector();
    selector.owner_generation = u64::MAX;
    selector.original_request_id = u64::MAX;
    selector.sequence = u64::MAX;
    selector.predecessor_chain_digest = "9".repeat(64);
    selector.episode_id = format!(
        "retrieval-episode-v2:{}:{}",
        u64::MAX,
        selector.publication_id
    );
    selector.validate().expect("protocol maximum integer shape");
    let request = "r".repeat(128);
    let mut native: NativeRetrievalAssignmentSelectorV1 =
        serde_json::from_slice(&serde_json::to_vec(&selector).expect("agent bytes"))
            .expect("core shape");
    // Native identity validation allows 128 ASCII identifier bytes; AgentId
    // is narrower at 36 canonical UUID bytes. These are the original limits.
    native.owner_agent_id = "a".repeat(128);
    for (json, observed) in [
        (
            original_bytes(&selector, &request, u64::MAX),
            native_retrieval_selector_binding_digest_v1(
                &request,
                u64::MAX,
                &"1".repeat(64),
                &"2".repeat(64),
                &"3".repeat(64),
                &selector,
            ),
        ),
        (
            original_bytes(&native, &request, u64::MAX),
            native_retrieval_selector_binding_digest_v1(
                &request,
                u64::MAX,
                &"1".repeat(64),
                &"2".repeat(64),
                &"3".repeat(64),
                &native,
            ),
        ),
    ] {
        assert!(json.len() < 4096);
        assert_eq!(
            observed.expect("maximum legal original shape"),
            Digest32::of_bytes(&json)
        );
    }
    assert!(
        native_retrieval_selector_binding_digest_v1(
            &"r".repeat(257),
            2,
            &"1".repeat(64),
            &"2".repeat(64),
            &"3".repeat(64),
            &selector
        )
        .is_err()
    );
    assert!(
        native_retrieval_selector_binding_digest_v1(
            "request",
            2,
            &"1".repeat(64),
            &"2".repeat(64),
            &"3".repeat(64),
            &"oversized".repeat(1024)
        )
        .is_err()
    );
}

#[tokio::test]
async fn prepare_v2_keeps_distinct_ledgers_contexts_and_v1_wire_without_writes() {
    let mut fixture = RetrievalCapture::new(true).await;
    let task = fixture.capture.fixture.start();
    let before = fixture.bytes();
    let original = fixture.capture.prepare().await;
    let original_bytes =
        native_terminal_capture_payload_v1(original.binding()).expect("ordinary v1 bytes");
    let prepared = fixture.prepare().await;
    let binding = prepared.binding();
    assert_eq!(binding.terminal, *original.binding());
    assert_ne!(
        binding.learning_ledger_binding_digest.to_string(),
        binding.retrieval.selector.ledger_binding_digest
    );
    assert_ne!(
        binding.terminal.observation.context_digest.to_string(),
        binding.native_use.owner_context_digest
    );
    assert_ne!(
        binding.terminal.observation.context_digest.to_string(),
        binding.native_use.additional_context_digest
    );
    assert_ne!(
        binding.native_use.owner_context_digest,
        binding.native_use.additional_context_digest
    );
    assert_eq!(
        native_terminal_capture_payload_v1(&binding.terminal).expect("unchanged v1"),
        original_bytes
    );
    let encoded = native_retrieval_terminal_capture_payload_v2(binding).expect("v2 payload");
    assert_eq!(
        decode_native_retrieval_terminal_capture_payload_v2(&encoded).expect("v2 roundtrip"),
        *binding
    );
    assert!(decode_native_terminal_capture_payload_v1(&encoded).is_err());
    assert!(decode_native_retrieval_terminal_capture_payload_v2(&original_bytes).is_err());
    let mut trailing = encoded.clone();
    trailing.push(0);
    assert!(decode_native_retrieval_terminal_capture_payload_v2(&trailing).is_err());
    assert!(
        decode_native_retrieval_terminal_capture_payload_v2(&encoded[..encoded.len() - 1]).is_err()
    );
    assert_eq!(fixture.bytes(), before);
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("owner join").expect("owner shutdown");
}

#[tokio::test]
async fn changed_request_dispatch_or_selector_digest_is_rejected_before_owner_writes() {
    let mut fixture = RetrievalCapture::new(true).await;
    let task = fixture.capture.fixture.start();
    let before = fixture.bytes();
    for index in 0..3 {
        let mut input = fixture.input.clone();
        match index {
            0 => input.native_use.native_request_digest = digest("foreign-request").to_string(),
            1 => input.native_use.native_dispatch_digest = digest("foreign-dispatch").to_string(),
            _ => {
                input.native_use.selector_binding_digest =
                    digest("foreign-selector-binding").to_string()
            }
        }
        assert!(input.validate(&fixture.capture.observation).is_err());
        assert!(
            fixture
                .capture
                .fixture
                .handle
                .call(fixture.prepare_request(input))
                .await
                .is_err()
        );
        assert_eq!(fixture.bytes(), before);
    }
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn owner_generation_missing_started_and_changed_published_context_refuse_prepare() {
    let mut fixture = RetrievalCapture::new(true).await;
    let task = fixture.capture.fixture.start();
    let before = fixture.bytes();
    for index in 0..4 {
        let mut input = fixture.input.clone();
        match index {
            0 => input.selector.owner_generation += 1,
            1 => input.native_use.started_revision = input.native_use.dispatch_revision,
            2 => {
                input.native_use.owner_context_digest = digest("foreign-owner-context").to_string()
            }
            _ => {
                input.selector.owner_agent_id =
                    AgentId::parse("00000000-0000-4000-8000-000000000142").expect("other owner")
            }
        }
        rebind(&mut input);
        assert!(
            fixture
                .capture
                .fixture
                .handle
                .call(fixture.prepare_request(input))
                .await
                .is_err()
        );
        assert_eq!(fixture.bytes(), before);
    }
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn real_foreign_retrieval_ledger_cannot_replace_the_configured_owner() {
    let mut fixture = RetrievalCapture::new(true).await;
    let (other_root, other) = sink_with_binding(64, digest("different-physical-retrieval-ledger"));
    let other_selector = assignment(
        &other,
        &fixture.capture.fixture.identity.agent_id,
        fixture.capture.fixture.identity.spawn_generation,
        7,
        "first-publication",
        true,
    );
    assert_eq!(other_selector.record_id, fixture.input.selector.record_id);
    assert_eq!(
        other_selector.event_digest,
        fixture.input.selector.event_digest
    );
    assert_ne!(
        other_selector.ledger_binding_digest,
        fixture.input.selector.ledger_binding_digest
    );
    let foreign_bytes =
        std::fs::read(other_root.path().join("learning.ledger")).expect("foreign ledger");
    let task = fixture.capture.fixture.start();
    let before = fixture.bytes();
    let mut input = fixture.input.clone();
    input.selector = other_selector;
    rebind(&mut input);
    input
        .validate(&fixture.capture.observation)
        .expect("well formed foreign coordinates");
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(fixture.prepare_request(input))
            .await
            .is_err()
    );
    assert_eq!(fixture.bytes(), before);
    assert_eq!(
        std::fs::read(other_root.path().join("learning.ledger")).expect("foreign bytes"),
        foreign_bytes
    );
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn configured_retrieval_owner_is_required_without_changing_ordinary_prepare() {
    let retrieval = RetrievalCapture::new(true).await;
    let mut ordinary = super::support::Capture::new().await;
    let task = ordinary.fixture.start();
    let before = ordinary.records();
    ordinary.prepare().await;
    let result = ordinary
        .fixture
        .handle
        .call(Request::PrepareNativeRetrievalTerminal {
            policy_id: ordinary.source.policy_id().clone(),
            observation: Box::new(ordinary.observation.clone()),
            decision: Box::new(ordinary.original.clone()),
            retrieval: Box::new(retrieval.input.clone()),
        })
        .await;
    assert!(matches!(
        result,
        Err(Error::Binding("retrieval capture owner not configured"))
    ));
    assert_eq!(ordinary.records(), before);
    ordinary.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn unrelated_retrieval_append_advances_witness_without_replacing_the_signed_assignment() {
    let mut fixture = RetrievalCapture::new(true).await;
    let task = fixture.capture.fixture.start();
    let prepared = fixture.prepare().await;
    let original = prepared.binding().clone();
    let signed = fixture.signed(&original);
    let later = assignment(
        &fixture.sink,
        &fixture.capture.fixture.identity.agent_id,
        fixture.capture.fixture.identity.spawn_generation,
        8,
        "second-publication",
        true,
    );
    let current = fixture
        .sink
        .current_assignment_selector(
            &fixture.capture.fixture.identity.agent_id,
            &fixture.input.selector,
        )
        .expect("fresh original owner read");
    assert_eq!(current.selector, original.retrieval.selector);
    assert!(current.witness_sequence > original.retrieval.witness_sequence);
    assert_ne!(later.record_id, original.retrieval.selector.record_id);
    let before_retrieval = fixture.bytes()[..2].to_vec();
    let Reply::Append(receipt) = fixture
        .capture
        .fixture
        .handle
        .call(Request::CommitNativeRetrievalTerminal {
            prepared,
            signed: Box::new(signed.clone()),
        })
        .await
        .expect("same original assignment remains current")
    else {
        panic!("append receipt");
    };
    let records = fixture.capture.records();
    assert_eq!(records.len(), 2);
    assert_eq!(receipt.event_digest, records[1].event_digest);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[1].event else {
        panic!("original Outcome variant");
    };
    let expected = &signed.outcome;
    assert_eq!(outcome.record_id, expected.record_id);
    assert_eq!(outcome.outcome_id, expected.outcome_id);
    assert_eq!(outcome.episode_id, expected.episode_id);
    assert_eq!(outcome.observer_id, expected.observer.principal_id);
    assert_eq!(
        outcome.observer_credential_chain_digest,
        expected.observer.credential_chain_digest
    );
    assert_eq!(
        outcome.observer_signing_key_digest,
        expected.observer.signing_key_digest
    );
    assert_eq!(
        outcome.observer_scope_digest,
        expected.observer.scope_digest
    );
    assert_eq!(
        outcome.observer_authority_epoch,
        expected.observer.authority_epoch
    );
    assert_eq!(outcome.observed_at, expected.observed_at);
    assert_eq!(outcome.value, expected.value);
    assert_eq!(outcome.unit_profile_digest, expected.unit_profile_digest);
    assert_eq!(outcome.support_digest, expected.support_digest);
    assert_eq!(
        outcome.latest_observable_at,
        expected.watermark.latest_observable_at
    );
    assert_eq!(
        outcome.expected_delay_profile_digest,
        expected.watermark.expected_delay_profile_digest
    );
    let expected_terminality = match expected.watermark.terminality {
        codex_hepta_learning_ledger::OutcomeTerminalityV1::Pending => {
            codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality::Pending
        }
        codex_hepta_learning_ledger::OutcomeTerminalityV1::Censored => {
            codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality::Censored
        }
        codex_hepta_learning_ledger::OutcomeTerminalityV1::Terminal => {
            codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality::Terminal
        }
    };
    assert_eq!(outcome.terminality, expected_terminality);
    assert_eq!(
        outcome.censoring_reason,
        expected.watermark.censoring_reason
    );
    assert_eq!(
        outcome.correction_predecessor,
        expected.watermark.correction_predecessor
    );
    assert_eq!(outcome.finalized_at, expected.watermark.finalized_at);
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);
    assert_eq!(
        outcome.support_digest,
        original
            .outcome_support_digest()
            .expect("original signed frontier")
    );
    assert_eq!(fixture.bytes()[..2].to_vec(), before_retrieval);
    assert_eq!(fixture.sink.append_attempt_count(), 2);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn empty_ack_stays_unexposed_and_a_censored_observer_never_manufactures_reward() {
    let mut fixture = RetrievalCapture::new(false).await;
    let task = fixture.capture.fixture.start();
    let prepared = fixture.prepare().await;
    assert!(!prepared.binding().retrieval.selector.context_exposed);
    assert_eq!(
        prepared
            .binding()
            .retrieval
            .selector
            .published_context_digest,
        None
    );
    let signed = fixture.signed(prepared.binding());
    let original_retrieval = fixture.bytes()[..2].to_vec();
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::CommitNativeRetrievalTerminal {
                prepared,
                signed: Box::new(signed)
            },)
            .await,
        Ok(Reply::Append(_))
    ));
    let records = fixture.capture.records();
    assert_eq!(records.len(), 2);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[1].event else {
        panic!("censored Outcome");
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);
    let snapshot = fixture.sink.snapshot_for_test();
    assert_eq!(snapshot.records().len(), 1);
    assert!(
        matches!(&snapshot.records()[0].event, LedgerEvent::RetrievalAssignment(fact)
        if !fact.context_exposed && fact.published_context_digest.is_none())
    );
    assert_eq!(fixture.bytes()[..2].to_vec(), original_retrieval);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn altered_signed_learning_binding_physical_record_or_additional_context_is_not_admitted() {
    let mut fixture = RetrievalCapture::new(true).await;
    let task = fixture.capture.fixture.start();
    let prepared = fixture.prepare().await;
    let before = fixture.bytes();
    for field in 0..3 {
        let mut changed = prepared.binding().clone();
        match field {
            0 => changed.learning_ledger_binding_digest = digest("different-learning-ledger"),
            1 => {
                changed.native_use.physical_record_digest =
                    digest("different-physical-record").to_string()
            }
            _ => {
                changed.native_use.additional_context_digest =
                    digest("different-additional-context").to_string()
            }
        }
        let signed = fixture.signed(&changed);
        assert!(matches!(
            fixture
                .capture
                .fixture
                .handle
                .call(Request::CommitNativeRetrievalTerminal {
                    prepared: prepared.clone(),
                    signed: Box::new(signed),
                },)
                .await,
            Err(Error::CaptureRefused(_))
        ));
        assert_eq!(fixture.bytes(), before);
    }
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn prepared_v2_cannot_cross_live_runtime_owners_even_with_equal_learning_binding() {
    let mut first = RetrievalCapture::new(true).await;
    let mut second = RetrievalCapture::new(true).await;
    let a = first.capture.fixture.start();
    let b = second.capture.fixture.start();
    let prepared = first.prepare().await;
    let other = second.prepare().await;
    assert_eq!(
        prepared.ledger_binding_digest(),
        other.ledger_binding_digest()
    );
    let signed = first.signed(prepared.binding());
    let before = second.bytes();
    assert!(matches!(
        second
            .capture
            .fixture
            .handle
            .call(Request::CommitNativeRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await,
        Err(Error::Binding("retrieval capture runtime owner"))
    ));
    assert_eq!(second.bytes(), before);
    assert_eq!(first.capture.records().len(), 1);
    first.capture.fixture.cancellation.cancel();
    second.capture.fixture.cancellation.cancel();
    a.await.expect("join").expect("shutdown");
    b.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn authorized_memory_source_revision_or_revocation_after_prepare_refuses_outcome() {
    for revoke in [false, true] {
        let mut fixture = RetrievalCapture::new(true).await;
        let task = fixture.capture.fixture.start();
        let prepared = fixture.prepare().await;
        let signed = fixture.signed(prepared.binding());
        let before = fixture.bytes();
        if revoke {
            fixture
                .capture
                .fixture
                .source
                .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
                .await
                .expect("actual Memory owner's revocation");
        } else {
            fixture.capture.grant.expires_at_unix_seconds += 1;
            fixture
                .capture
                .fixture
                .source
                .grant_shared_experience(
                    &fixture.capture.access,
                    &fixture.capture.grant,
                    fixture.capture.source.policy_revision(),
                )
                .await
                .expect("actual Memory policy revision");
        }
        assert!(matches!(
            fixture
                .capture
                .fixture
                .handle
                .call(Request::CommitNativeRetrievalTerminal {
                    prepared,
                    signed: Box::new(signed)
                },)
                .await,
            Err(Error::CaptureRefused(_))
        ));
        assert_eq!(fixture.bytes(), before);
        assert_eq!(fixture.capture.records().len(), 1);
        fixture.capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn actual_retrieval_witness_append_failure_after_prepare_refuses_learning_append() {
    let mut fixture = RetrievalCapture::new(true).await;
    let task = fixture.capture.fixture.start();
    let prepared = fixture.prepare().await;
    let signed = fixture.signed(prepared.binding());
    fixture.fail_retrieval_witness_with_real_append();
    let after_fault = fixture.bytes();
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::CommitNativeRetrievalTerminal {
                prepared,
                signed: Box::new(signed)
            },)
            .await,
        Err(Error::CaptureRefused(_))
    ));
    assert_eq!(fixture.capture.records().len(), 1);
    assert_eq!(
        fixture.bytes(),
        after_fault,
        "read refusal does not repair the witness"
    );
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn post_append_cancel_source_revoke_or_witness_failure_retains_the_real_acknowledgement() {
    for fault in 0..3 {
        let mut fixture = RetrievalCapture::new(true).await;
        let (entered, release) = fixture
            .capture
            .fixture
            .owner
            .as_ref()
            .expect("unstarted owner")
            .pause_next_retrieval_append_for_test();
        let task = fixture.capture.fixture.start();
        let prepared = fixture.prepare().await;
        let signed = fixture.signed(prepared.binding());
        let handle = fixture.capture.fixture.handle.clone();
        let caller = tokio::spawn(async move {
            handle
                .call(Request::CommitNativeRetrievalTerminal {
                    prepared,
                    signed: Box::new(signed),
                })
                .await
        });
        tokio::time::timeout(Duration::from_secs(5), entered.notified())
            .await
            .expect("the original append reached its durable pause");
        assert_eq!(fixture.capture.records().len(), 2);
        match fault {
            0 => fixture.capture.fixture.cancellation.cancel(),
            1 => {
                fixture
                    .capture
                    .fixture
                    .source
                    .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
                    .await
                    .expect("source revoked after real append");
            }
            _ => fixture.fail_retrieval_witness_with_real_append(),
        }
        let after_fault = fixture.bytes();
        release.notify_one();
        let reply = caller.await.expect("caller join");
        let error = match reply {
            Err(error @ Error::AdmissionChanged { .. }) => error,
            _ => panic!("post-append admission refusal must carry a real receipt"),
        };
        let Some(Recovery::LedgerAcknowledged(receipt)) = error.recovery() else {
            panic!("missing exact original durable receipt");
        };
        let records = fixture.capture.records();
        assert_eq!(records.len(), 2);
        assert_eq!(receipt.event_digest, records[1].event_digest);
        assert_eq!(receipt.chain_digest, records[1].chain_digest);
        assert_eq!(fixture.bytes(), after_fault);
        fixture.capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn aborting_the_caller_after_append_leaves_one_exact_queryable_historical_outcome() {
    let mut fixture = RetrievalCapture::new(true).await;
    let (entered, release) = fixture
        .capture
        .fixture
        .owner
        .as_ref()
        .expect("unstarted owner")
        .pause_next_retrieval_append_for_test();
    let task = fixture.capture.fixture.start();
    let prepared = fixture.prepare().await;
    let signed = fixture.signed(prepared.binding());
    let predecessor = prepared.expected_predecessor();
    let intent = signed.clone();
    let handle = fixture.capture.fixture.handle.clone();
    let caller = tokio::spawn(async move {
        handle
            .call(Request::CommitNativeRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), entered.notified())
        .await
        .expect("actual append completed before cancellation");
    caller.abort();
    let cancellation = match caller.await {
        Err(error) => error,
        Ok(_) => panic!("caller was not cancelled"),
    };
    assert!(cancellation.is_cancelled());
    fixture
        .capture
        .fixture
        .source
        .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
        .await
        .expect("subsequent authorization withdrawal");
    let after_append = fixture.bytes();
    release.notify_one();
    let Reply::HistoricalAppend(Some(receipt)) = fixture
        .capture
        .fixture
        .handle
        .call(Request::HistoricalOutcome {
            predecessor,
            outcome: Box::new(intent.outcome),
            evidence: Box::new(intent.outcome_evidence),
        })
        .await
        .expect("historical query is not another append")
    else {
        panic!("historical receipt");
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    let records = fixture.capture.records();
    assert_eq!(records.len(), 2);
    assert_eq!(receipt.append.event_digest, records[1].event_digest);
    assert_eq!(fixture.bytes(), after_append);
    assert_eq!(fixture.sink.append_attempt_count(), 1);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[path = "shared_terminal_retrieval_candidate_tests.rs"]
mod candidate;
