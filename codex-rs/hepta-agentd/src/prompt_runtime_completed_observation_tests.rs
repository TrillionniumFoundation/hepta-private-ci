//! Real Prompt and SQLite storage regression tests; these qualification ports
//! do not attest a production model, an Observer label or Objective completion.

use super::*;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderInvocationReceipt;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use std::sync::Arc;

fn physical() -> ProviderTerminal {
    ProviderTerminal::Completed {
        response_id_sha256: Sha256Digest::for_bytes(b"physical response"),
        response_items_sha256: Sha256Digest::for_bytes(b"physical output items"),
        token_usage_sha256: Sha256Digest::for_bytes(b"physical token usage"),
        end_turn: Some(true),
    }
}

fn terminal(fixture: &Fixture) -> PromptRuntimeTerminalRecordV1 {
    let dispatch = fixture.dispatch();
    let ProviderTerminal::Completed {
        response_id_sha256,
        response_items_sha256,
        token_usage_sha256,
        end_turn,
    } = physical()
    else {
        unreachable!("explicit streaming terminal fixture");
    };
    PromptRuntimeTerminalRecordV1 {
        compilation_id: dispatch.compilation_id.clone(),
        context_attachment_digest: dispatch.context_attachment_digest,
        context_payload_digest: dispatch.context_payload_digest,
        source_binding_digest: dispatch.source_binding_digest,
        thread_id: dispatch.thread_id,
        turn_id: dispatch.turn_id,
        attempt_id: dispatch.attempt_id,
        request_binding_id: dispatch.request_binding_id,
        provider_request_digest: dispatch.provider_request_digest,
        outcome: PromptRuntimeTerminalOutcomeV1::Delivered,
        end_turn,
        terminal_reason_code: None,
        delivery_observation: Some(PromptDeliveryObservationV1 {
            compilation_id: dispatch.compilation_id,
            provider_request_digest: dispatch.provider_request_digest,
            delivered: true,
            rejected_reason: None,
            observed_token_positions: None,
            truncation_observed: false,
        }),
        completed_output: Some(PromptRuntimeCompletedOutputV1 {
            response_id_digest: response_id_sha256
                .as_str()
                .parse()
                .expect("response digest"),
            response_items_digest: response_items_sha256
                .as_str()
                .parse()
                .expect("items digest"),
            token_usage_digest: token_usage_sha256.as_str().parse().expect("usage digest"),
        }),
        observed_unix_ms: 10,
    }
}

fn original_prompt(fixture: &Fixture) -> Arc<AgentdPromptRuntimeOwner> {
    let owner = Arc::new(fixture.open());
    fixture.stage(&owner, true);
    owner
        .record_dispatch(fixture.dispatch())
        .expect("original dispatch");
    owner.record(terminal(fixture)).expect("original terminal");
    owner
}

fn observe(
    fixture: &Fixture,
    owner: &Arc<AgentdPromptRuntimeOwner>,
) -> OwnedPromptCompletedOutputV1 {
    owner
        .observe_canonical_completed_output(&fixture.record, &fixture.publication, "attempt:one")
        .expect("original canonical output")
}

#[tokio::test]
async fn completed_observation_joins_original_output_and_never_writes_or_finishes_objective() {
    let fixture = Fixture::new().await;
    let owner = original_prompt(&fixture);
    let receipt = ProviderInvocationReceipt::new(fixture.intent.clone(), physical());
    fixture
        .evidence
        .append_provider_receipt(&receipt)
        .await
        .expect("actual SQLite writer");
    let before = fixture.state_bytes();
    let before_evidence = fixture
        .evidence
        .read_provider_turn_snapshot("thread:one", "turn:one", 1_000)
        .await
        .expect("original whole turn");
    let observed = observe(&fixture, &owner);
    observed
        .require_current(&owner, &fixture.record, &fixture.publication)
        .expect("same owner");
    let stored = observed
        .read_original_provider_receipt(&fixture.evidence)
        .await
        .expect("exact join");
    assert_eq!(stored.receipt, receipt);
    assert_eq!(
        observed
            .selected_decision()
            .expect("original selected decision")
            .0,
        id("recovery.qualification.candidate")
    );
    assert_eq!(observed.terminal(), &terminal(&fixture));
    assert_eq!(fixture.state_bytes(), before);
    assert_eq!(
        fixture
            .evidence
            .read_provider_turn_snapshot("thread:one", "turn:one", 1_000)
            .await
            .expect("unchanged SQLite"),
        before_evidence
    );
    let recovered = coordinator()
        .recover_canonical_checkpoint(fixture.recovery(&owner).await)
        .expect("original recovery boundary");
    assert_eq!(recovered.phase, RunPhase::Indeterminate);
    assert!(!recovered.terminal_observed);
}

#[tokio::test]
async fn completed_observation_rejects_legacy_delivery_without_physical_digests() {
    let fixture = Fixture::new().await;
    let owner = Arc::new(fixture.open());
    fixture.stage(&owner, true);
    owner
        .record_dispatch(fixture.dispatch())
        .expect("original dispatch");
    let mut old = terminal(&fixture);
    old.completed_output = None;
    owner.record(old).expect("legacy delivery remains readable");
    fixture
        .evidence
        .append_provider_receipt(&ProviderInvocationReceipt::new(
            fixture.intent.clone(),
            physical(),
        ))
        .await
        .expect("separate physical receipt");
    let before = fixture.state_bytes();
    assert!(
        owner
            .observe_canonical_completed_output(
                &fixture.record,
                &fixture.publication,
                "attempt:one",
            )
            .is_err(),
        "SQLite must not silently backfill a legacy Prompt record"
    );
    assert_eq!(fixture.state_bytes(), before);
}

#[tokio::test]
async fn completed_observation_rejects_each_output_digest_and_end_turn_mismatch() {
    for field in 0..4 {
        let fixture = Fixture::new().await;
        let owner = original_prompt(&fixture);
        let mut value = physical();
        let ProviderTerminal::Completed {
            response_id_sha256,
            response_items_sha256,
            token_usage_sha256,
            end_turn,
        } = &mut value
        else {
            unreachable!("explicit streaming terminal fixture");
        };
        match field {
            0 => *response_id_sha256 = Sha256Digest::for_bytes(b"another response"),
            1 => *response_items_sha256 = Sha256Digest::for_bytes(b"another output"),
            2 => *token_usage_sha256 = Sha256Digest::for_bytes(b"another usage"),
            _ => *end_turn = Some(false),
        }
        fixture
            .evidence
            .append_provider_receipt(&ProviderInvocationReceipt::new(
                fixture.intent.clone(),
                value,
            ))
            .await
            .expect("actual distinct evidence fixture");
        let before = fixture.state_bytes();
        assert!(
            observe(&fixture, &owner)
                .read_original_provider_receipt(&fixture.evidence)
                .await
                .is_err()
        );
        assert_eq!(fixture.state_bytes(), before);
    }
}

#[tokio::test]
async fn completed_observation_requires_one_full_original_intent_and_receipt() {
    let original = fixture_material::provider_intent();
    let mut wrong = original.binding.clone();
    wrong.model = "another-model".to_owned();
    let different = ProviderInvocationIntent::for_host_attempt_id("attempt:one", wrong);
    for intents in [
        vec![],
        vec![different.clone()],
        vec![original.clone(), different],
    ] {
        let fixture = Fixture::with_intents(intents).await;
        let owner = original_prompt(&fixture);
        let before = fixture.state_bytes();
        assert!(
            observe(&fixture, &owner)
                .read_original_provider_receipt(&fixture.evidence)
                .await
                .is_err()
        );
        assert_eq!(fixture.state_bytes(), before);
    }
    let fixture = Fixture::new().await;
    let owner = original_prompt(&fixture);
    assert!(
        observe(&fixture, &owner)
            .read_original_provider_receipt(&fixture.evidence)
            .await
            .is_err(),
        "an intent alone is not physical completion"
    );
}

#[tokio::test]
async fn completed_observation_preserves_full_provider_binding_rejection() {
    for field in 0..6 {
        let mut binding = fixture_material::provider_intent().binding;
        match field {
            0 => binding.provider_id = "another-provider".to_owned(),
            1 => binding.model = "another-model".to_owned(),
            2 => {
                binding.host_request_binding_id_sha256 = Sha256Digest::for_bytes(b"another request")
            }
            3 => binding.wire_semantic_sha256 = Sha256Digest::for_bytes(b"another wire"),
            4 => {
                binding.ephemeral_input_sha256 = None;
                binding.ephemeral_input_witness_sha256 = None;
            }
            _ => binding.generate = false,
        }
        let intent = ProviderInvocationIntent::for_host_attempt_id("attempt:one", binding);
        let fixture = Fixture::with_intents(vec![intent.clone()]).await;
        let owner = original_prompt(&fixture);
        fixture
            .evidence
            .append_provider_receipt(&ProviderInvocationReceipt::new(intent, physical()))
            .await
            .expect("actual evidence for the changed fixture binding");
        let before = fixture.state_bytes();
        assert!(
            observe(&fixture, &owner)
                .read_original_provider_receipt(&fixture.evidence)
                .await
                .is_err()
        );
        assert_eq!(fixture.state_bytes(), before);
    }
}

#[tokio::test]
async fn completed_observation_cannot_adopt_a_new_or_cold_reopened_prompt_owner() {
    let fixture = Fixture::new().await;
    let owner = original_prompt(&fixture);
    let observed = observe(&fixture, &owner);
    let another = tempfile::tempdir().expect("independent owner directory");
    let other =
        Arc::new(AgentdPromptRuntimeOwner::open_state_dir(another.path()).expect("other owner"));
    assert!(
        observed
            .require_current(&other, &fixture.record, &fixture.publication)
            .is_err()
    );
    drop(owner);
    let reopened = Arc::new(fixture.open());
    let before = fixture.state_bytes();
    assert!(
        observed
            .require_current(&reopened, &fixture.record, &fixture.publication)
            .is_err(),
        "durable bytes do not resurrect a retired live observation"
    );
    assert_eq!(fixture.state_bytes(), before);
}

#[tokio::test]
async fn completed_observation_rejects_changed_publication_and_original_writer_poison() {
    let fixture = Fixture::new().await;
    let owner = original_prompt(&fixture);
    let observed = observe(&fixture, &owner);
    let mut changed = fixture.publication.clone();
    changed.chain_digest = digest("another durable publication");
    assert!(
        observed
            .require_current(&owner, &fixture.record, &changed)
            .is_err()
    );
    fixture.stage(&owner, true);
    let before = fixture.state_bytes();
    owner.fail_directory_sync_after_rename_once();
    assert!(owner.clear_turn("thread:one", "turn:one").is_err());
    assert!(owner.requires_reopen());
    assert!(
        observed
            .require_current(&owner, &fixture.record, &fixture.publication)
            .is_err()
    );
    assert!(
        !before.is_empty(),
        "the original evidence existed before the real post-rename fault"
    );
}

#[path = "prompt_runtime_policy_receipt_tests.rs"]
mod policy_receipt_tests;
