//! Signing-frame regressions use actual Prompt/SQLite joins and explicit test
//! historical labels. No opaque preparation or production learning grant is minted.

use super::*;
use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_ne;

async fn binding() -> crate::CanonicalProviderOutputCaptureBindingV1 {
    let fixture = Fixture::new().await;
    let owner = Arc::new(fixture.open());
    stage_labelled(&fixture, &owner, labelled_checkpoint(&fixture));
    owner
        .record_dispatch(fixture.dispatch())
        .expect("actual Prompt dispatch");
    owner
        .record(terminal(&fixture))
        .expect("actual Prompt completion");
    fixture
        .evidence
        .append_provider_receipt(&ProviderInvocationReceipt::new(
            fixture.intent.clone(),
            physical(),
        ))
        .await
        .expect("actual SQLite evidence");
    let observed = observe(&fixture, &owner);
    let original_policy = observed
        .original_policy_acknowledgement()
        .expect("test history");
    let (selected_candidate_id, selected_propensity) = observed
        .selected_decision()
        .expect("actual canonical selection");
    let agent = AgentId::parse("00000000-0000-4000-8000-000000000009").expect("fixture identity");
    let output = crate::CanonicalProviderOutputFactsV1 {
        agent_id: agent.clone(),
        spawn_generation: 9,
        snapshot: observed.snapshot(),
        run_revision: observed.context_attached_revision() + 1,
        context_attached_revision: observed.context_attached_revision(),
        publication: fixture.publication.clone(),
        context_digest: observed.context_digest().parse().expect("context"),
        compilation_receipt_digest: observed
            .compilation_receipt_digest()
            .parse()
            .expect("envelope"),
        selected_candidate_id,
        selected_propensity,
        original_policy: original_policy.clone(),
        dispatch: observed.dispatch().clone(),
        terminal: observed.terminal().clone(),
        provider_receipt: observed
            .read_original_provider_receipt(&fixture.evidence)
            .await
            .expect("actual complete physical join"),
        observed_unix_ms: 11,
        deadline_unix_ms: observed.deadline_unix_ms(),
    };
    crate::CanonicalProviderOutputCaptureBindingV1 {
        decision_record_id: original_policy.production_record_id.clone(),
        decision_event_digest: original_policy.append.event_digest,
        decision_support_digest: digest("qualification Decision support"),
        decision_snapshot_digest: output
            .snapshot
            .artifact_set_digest
            .parse()
            .expect("snapshot"),
        output,
        source_owner: agent.clone(),
        source_policy_id: digest("qualification Replay policy"),
        source_policy_revision: 1,
        source_support_digest: digest("qualification Replay support"),
        consumer: agent.clone(),
        consumer_workspace_digest: digest("qualification workspace"),
        parameter_scope: "qualification.parameters".to_owned(),
        artifact_consumer: agent,
    }
}

fn payload(value: &crate::CanonicalProviderOutputCaptureBindingV1) -> Vec<u8> {
    crate::canonical_provider_output_capture_payload_v1(value).expect("complete signing material")
}

#[path = "prompt_runtime_learning_reader_tests.rs"]
mod learning_reader_tests;

#[tokio::test]
async fn canonical_output_frame_binds_exact_original_policy_ack_and_each_output_digest() {
    let original = binding().await;
    let expected = payload(&original);
    assert!(expected.starts_with(b"hepta.agentd.canonical-provider-output-capture.v1\0"));
    for field in 0..12 {
        let mut changed = original.clone();
        match field {
            0 => {
                changed.output.original_policy.admission_binding_digest =
                    digest("changed admission")
            }
            1 => changed.output.original_policy.service_receipt_digest = digest("changed service"),
            2 => changed.output.original_policy.host_binding_digest = digest("changed host"),
            3 => {
                changed.output.original_policy.authentication_digest =
                    digest("changed authentication")
            }
            4 => {
                changed.output.original_policy.append.chain_digest = digest("changed append chain")
            }
            5 => {
                changed.output.original_policy.append.sequence =
                    LogicalSequence::new(8).expect("distinct original append")
            }
            6 => {
                changed.output.original_policy.append.disposition =
                    AppendDisposition::IdempotentReplay
            }
            7 => changed.output.provider_receipt.seq += 1,
            8 => changed.output.publication.chain_digest = digest("changed publication"),
            9 => changed.output.context_digest = digest("changed context"),
            10 => changed.output.compilation_receipt_digest = digest("changed envelope"),
            _ => changed.source_policy_revision += 1,
        }
        assert_ne!(payload(&changed), expected, "changed bound field {field}");
    }
    for field in 0..3 {
        let mut changed = original.clone();
        let output = changed
            .output
            .terminal
            .completed_output
            .as_mut()
            .expect("output");
        let ProviderTerminal::Completed {
            response_id_sha256,
            response_items_sha256,
            token_usage_sha256,
            ..
        } = &mut changed.output.provider_receipt.receipt.terminal
        else {
            panic!("original streaming completion");
        };
        let digest = digest("a different actual output digest");
        let contract = Sha256Digest::for_bytes(b"a different actual output digest");
        match field {
            0 => {
                output.response_id_digest = digest;
                *response_id_sha256 = contract;
            }
            1 => {
                output.response_items_digest = digest;
                *response_items_sha256 = contract;
            }
            _ => {
                output.token_usage_digest = digest;
                *token_usage_sha256 = contract;
            }
        }
        assert_ne!(payload(&changed), expected);
    }
}

#[tokio::test]
async fn canonical_output_frame_rejects_cross_ack_wrong_physical_binding_and_deadline() {
    let original = binding().await;
    for field in 0..10 {
        let mut changed = original.clone();
        match field {
            0 => changed.decision_record_id = id("another.original.decision"),
            1 => changed.decision_event_digest = digest("another Decision event"),
            2 => changed.decision_snapshot_digest = digest("another canonical snapshot"),
            3 => changed.output.terminal.completed_output = None,
            4 => {
                changed
                    .output
                    .terminal
                    .completed_output
                    .as_mut()
                    .expect("output")
                    .response_items_digest = digest("Prompt output disagrees with SQLite")
            }
            5 => {
                changed.output.provider_receipt.receipt.intent.binding.model =
                    "another-model".to_owned()
            }
            6 => changed.output.observed_unix_ms = changed.output.deadline_unix_ms,
            7 => changed.output.run_revision = changed.output.context_attached_revision,
            8 => changed.output.provider_receipt.seq = 0,
            _ => changed.output.original_policy.admission_binding_digest = Digest32::ZERO,
        }
        assert!(
            crate::canonical_provider_output_capture_payload_v1(&changed).is_err(),
            "changed field {field}"
        );
    }
}
