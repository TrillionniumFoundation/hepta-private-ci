use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::ProductionCognitiveMutationError;
use codex_hepta_memory::ProductionCognitiveReadbackError;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use pretty_assertions::assert_eq;
use serde_json::json;

use super::AgentdObservedTextIngressV1;
use super::MAX_OBSERVED_SOURCE_BYTES;
use super::ObservedTextIngressErrorV1;
use super::socket_test_support::binding;
use super::socket_test_support::capture;
use super::test_support::INPUT;
use super::test_support::OUTPUT;
use super::test_support::OwnerFixture;
use super::test_support::now_seconds;
use super::test_support::trace;

#[tokio::test]
async fn c07_expected_owner_and_hmi_mismatch() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let cut = fixture.cut().await;
    let before_calls = fixture.verifier_calls.load(Ordering::SeqCst);
    let wrong_owner = CognitiveAccess::agent_private(
        AgentId::parse("00000000-0000-4000-8000-00000000d832").expect("other fixture identity"),
    );
    assert!(matches!(
        AgentdObservedTextIngressV1::bind(fixture.host(), wrong_owner, binding()),
        Err(ObservedTextIngressErrorV1::OwnerMismatch)
    ));
    let mut wrong_hmi = binding();
    wrong_hmi.device_generation += 1;
    let ingress =
        AgentdObservedTextIngressV1::bind(fixture.host(), fixture.access.clone(), wrong_hmi)
            .expect("expected identity itself is only caller data");
    assert!(matches!(
        ingress.prepare(&observation).await,
        Err(ObservedTextIngressErrorV1::HmiBindingMismatch)
    ));
    assert_eq!(fixture.verifier_calls.load(Ordering::SeqCst), before_calls);
    assert_eq!(fixture.cut().await, cut);
    trace(
        "C07",
        json!({"typed_owner_mismatch":true,"typed_hmi_mismatch":true,
        "write_verifier_invocations_during_rejected_preparation":0,
        "authentication_claimed":false,"unchanged_cut":cut}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c08_complete_encoded_payload_bound() {
    let fixture = OwnerFixture::new().await;
    // Each raw input/output is valid for HMI. Escaping and complete duplicate
    // item/output representations make the combined source exceed 64 KiB.
    let input = "\"".repeat(30_000);
    let output = "答".repeat(2_000);
    let observation = capture(&input, &output).await;
    let ingress = fixture.ingress();
    let cut = fixture.cut().await;
    let before_calls = fixture.verifier_calls.load(Ordering::SeqCst);
    let actual = match ingress.prepare(&observation).await {
        Err(ObservedTextIngressErrorV1::PayloadTooLarge { actual, maximum }) => {
            assert_eq!(maximum, MAX_OBSERVED_SOURCE_BYTES);
            assert!(actual > maximum);
            actual
        }
        Err(other) => panic!("wrong full-content rejection: {other}"),
        Ok(_) => panic!("oversized complete source accepted"),
    };
    assert_eq!(fixture.verifier_calls.load(Ordering::SeqCst), before_calls);
    assert_eq!(fixture.cut().await, cut);
    trace(
        "C08",
        json!({"input_raw_bytes":input.len(),"output_raw_bytes":output.len(),
        "full_encoded_bytes":actual,"maximum_bytes":MAX_OBSERVED_SOURCE_BYTES,
        "write_verifier_invocations_during_rejected_preparation":0,
        "truncation_performed":false,"unchanged_cut":cut}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c09_retained_verifier_revoked_after_prepare() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let prepared = ingress
        .prepare(&observation)
        .await
        .expect("prepare under actual live verifier");
    let query = prepared.query().clone();
    let cut = fixture.cut().await;
    fixture.authority_live.store(false, Ordering::SeqCst);
    let refusal = prepared
        .commit()
        .await
        .expect_err("live revoked verifier must reject");
    assert!(matches!(
        &refusal,
        ObservedTextIngressErrorV1::Mutation(ProductionCognitiveMutationError::Authority(_))
    ));
    assert!(
        refusal
            .to_string()
            .contains("test source authority revoked")
    );
    let read_refusal = ingress
        .read_commit(&query)
        .await
        .expect_err("read requires current authority");
    assert!(matches!(
        &read_refusal,
        ObservedTextIngressErrorV1::Readback(ProductionCognitiveReadbackError::Authority(_))
    ));
    fixture.authority_live.store(true, Ordering::SeqCst);
    // Restoring this fixture verifier permits observation only; no retry follows.
    assert_eq!(
        ingress
            .read_commit(&query)
            .await
            .expect("original query after refusal"),
        None
    );
    assert_eq!(fixture.cut().await, cut);
    fixture.assert_no_memory(&query.memory_id).await;
    trace(
        "C09",
        json!({"original_query":query,"commit_refusal":refusal.to_string(),
        "revoked_read_refusal":read_refusal.to_string(),"restored_read_absent":true,
        "commit_attempts":1,"retry_attempts":0,"unchanged_cut":cut}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c10_provisional_replay_remains_ineligible() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let receipt = ingress
        .prepare(&observation)
        .await
        .expect("prepare")
        .commit()
        .await
        .expect("provisional source");
    let cut = fixture.cut().await;
    let consumer_id =
        AgentId::parse("00000000-0000-4000-8000-00000000d832").expect("test consumer");
    let grant = SharedExperienceGrantV1 {
        memory_id: receipt.write.memory.id.memory_id.clone(),
        memory_revision: receipt.write.memory.id.revision,
        consumer: FederationConsumerAccess::new(
            consumer_id.clone(),
            fixture
                .access
                .workspace_sha256()
                .expect("actual fixture workspace")
                .clone(),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "memory:observed-source-control".into(),
            artifact_consumer: consumer_id,
        },
        expires_at_unix_seconds: now_seconds() + 60,
    };
    let error = fixture
        .store()
        .grant_shared_experience(&fixture.access, &grant, /*expected_revision*/ 0)
        .await
        .expect_err("provisional evidence cannot receive existing Replay grant");
    assert!(matches!(&error, CognitiveStoreError::Conflict(message)
        if message == "shared source is not current verified evidence"));
    assert_eq!(fixture.cut().await, cut);
    assert_eq!(
        fixture
            .store()
            .latest_memory(&fixture.access, &receipt.write.memory.id.memory_id)
            .await
            .expect("original provisional memory"),
        receipt.write.memory
    );
    trace(
        "C10",
        json!({"memory":receipt.write.memory.id,"verification":receipt.write.memory.verification,
        "replay_refusal":error.to_string(),"policy_created":false,"promotion_performed":false,
        "unchanged_cut":cut}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c11_released_writer_rejects_prepared_commit() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let prepared = ingress
        .prepare(&observation)
        .await
        .expect("prepare before release");
    let query = prepared.query().clone();
    let before_release = fixture.cut().await;
    fixture
        .host()
        .writer()
        .release()
        .await
        .expect("actual lease release");
    let after_release = fixture.cut().await;
    assert_ne!(before_release, after_release);
    let error = prepared
        .commit()
        .await
        .expect_err("released writer must refuse original prepared input");
    assert!(matches!(
        &error,
        ObservedTextIngressErrorV1::Mutation(ProductionCognitiveMutationError::Authority(_))
    ));
    assert_eq!(fixture.cut().await, after_release);
    fixture.assert_no_memory(&query.memory_id).await;
    trace(
        "C11",
        json!({"original_query":query,"before_release":before_release,"after_release":after_release,
        "commit_refusal":error.to_string(),"source_mutation_occurred":false,
        "actual_release_journal_change_preserved":true}),
    );
    drop(ingress);
    fixture.close().await;
}
