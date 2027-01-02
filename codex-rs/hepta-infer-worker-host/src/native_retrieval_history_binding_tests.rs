//! Local custody and request-identity regressions. These fixtures mint receipts
//! through the real journal; they grant no Agentd, Memory, or FinalUse authority.

use std::path::Path;
use std::time::Duration;

use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CognitiveContextSnapshot;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;

use super::super::NativeWorkerConfig;
use super::super::Result;
use super::*;

const REQUEST_ID: &str = "retrieval-history-binding";
const PROMPT: &str = "retain the original retrieval history mode";

fn driver(root: &Path, persistent: bool) -> Result<AppServerModelDriver> {
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        // Deliberately absent: a matching local identity must still encounter
        // the original Agentd fence instead of acquiring execution authority.
        agentd_socket: root.join("absent-agentd.sock"),
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000141")?,
        generation: 7,
        model: "history-binding-fixture".to_string(),
        timeout: Duration::from_secs(20),
    })?;
    Ok(if persistent {
        driver.with_persistent_thread_history()
    } else {
        driver
    })
}

fn input() -> NativeRetrievalInputV1 {
    NativeRetrievalInputV1 {
        query: "original query".to_string(),
        limit: 1,
        ledger_binding_digest: "b".repeat(64),
        run_id: "history-binding-run".to_string(),
        run_revision: 3,
        run_context_digest: "c".repeat(64),
        run_envelope_digest: "d".repeat(64),
    }
}

fn original_payload(
    driver: &AppServerModelDriver,
    input: &NativeRetrievalInputV1,
) -> Result<String> {
    let binding = NativeIntelligenceRunBinding {
        run_id: input.run_id.clone(),
        expected_revision: input.run_revision,
        context_digest: input.run_context_digest.clone(),
        envelope_digest: input.run_envelope_digest.clone(),
    };
    native_source_payload_digest(
        PROMPT,
        &Some(input.query.clone()),
        &driver.config.agentd_socket,
        driver.config.timeout.as_millis(),
        Some(&binding),
    )
}

fn fresh_custody(
    control: &mut DurableInferenceControl,
    driver: &AppServerModelDriver,
) -> Result<NativeRetrievalObservationV1> {
    let input = input();
    let request = NativeRequest {
        request_id: REQUEST_ID.to_string(),
        principal_id: driver.config.agent_id.to_string(),
        worker_generation: driver.config.generation,
        model: driver.config.model.clone(),
        payload_digest: bind_thread_history(
            original_payload(driver, &input)?,
            driver.persistent_thread_history,
        )?,
    };
    let NativeRetrievalAdmissionV1::Fresh(first) =
        control.reserve_native_retrieval_v1(&request, &input, /*maximum_in_flight*/ 1)?
    else {
        return Err("fresh fixture admission required".into());
    };
    let intent = first.intent().clone();
    let client = AgentdClient::new(
        driver.config.agentd_socket.clone(),
        driver.config.agent_id.clone(),
        driver.config.generation,
    )?;
    let query = recovery_query(&intent).map_err(|error| format!("fixture query: {error:?}"))?;
    let prepared = client.prepare_cognitive_context_with_learning_v2(
        StableId::new(intent.operation_id())?,
        input.query,
        input.limit,
        query.ledger_binding_digest,
    )?;
    let request = prepared.request().clone();
    let ticket =
        control.begin_native_retrieval_exchange_v1(first, serde_json::to_vec(&request)?)?;
    let sequence = ticket.sequence();
    let context = CognitiveContextSnapshot {
        snapshot_digest: "a".repeat(64),
        read_digest: "b".repeat(64),
        omitted_records: 0,
        items: vec![CognitiveContextItem {
            memory_id: "history-binding-memory".to_string(),
            revision: 1,
            content: "local identity fixture".to_string(),
            content_sha256: Digest32::of_bytes(b"local identity fixture").to_string(),
        }],
        plan: None,
    };
    let published = Digest32::of_bytes(&serde_json::to_vec(&context)?).to_string();
    let fixture_digest = Digest32::of_bytes(b"local retrieval history fixture").to_string();
    let reply = NativeRetrievalReplyV1::Initial(wire::CognitiveContextWithLearningV2 {
        context: Some(context),
        learning: wire::RetrievalCommitObservationV2 {
            key: wire::RetrievalCommitKeyV2 {
                owner_agent_id: driver.config.agent_id.clone(),
                ledger_binding_digest: intent.input().ledger_binding_digest.clone(),
                original_body_generation: driver.config.generation,
                operation_id: intent.operation_id().to_string(),
                request_digest: intent.retrieval_request_digest().to_string(),
                record_id: format!("retrieval-assignment-v2:{fixture_digest}"),
                episode_id: format!("retrieval-episode-v2:1:{fixture_digest}"),
            },
            evidence: wire::RetrievalCommitEvidenceV2::Committed {
                assignment: Some(wire::RetrievalAssignmentV2 {
                    cue_digest: fixture_digest.clone(),
                    policy_digest: fixture_digest.clone(),
                    source_completeness_digest: fixture_digest.clone(),
                    candidate_union_digest: fixture_digest.clone(),
                    recall_packet_digest: fixture_digest.clone(),
                    enumerated_candidate_digests: vec![fixture_digest.clone()],
                    legal_candidate_indices: vec![0],
                    selected_candidate_indices: vec![0],
                    delivered_candidate_indices: vec![0],
                    context_exposed: true,
                    published_context_digest: Some(published),
                    omitted_by_policy_limits: 0,
                    assignment_propensity_q32: 1 << 32,
                    downstream_policy_digest: None,
                    delivery_propensity_q32: 1 << 32,
                    candidate_set_complete: true,
                    support_digest: fixture_digest.clone(),
                }),
                append: wire::RetrievalAppendReceiptV2 {
                    sequence: 1,
                    event_digest: fixture_digest.clone(),
                    chain_digest: fixture_digest,
                    idempotent_replay: false,
                },
                witness_acknowledged: true,
            },
        },
        failure: None,
    });
    let custody =
        control.record_native_retrieval_reply_with_receipt_v1(ticket, reply.encode_custody()?)?;
    let digest = context_digest(&reply).map_err(|error| format!("fixture Context: {error:?}"))?;
    let observation = NativeRetrievalObservationV1 {
        intent,
        request,
        sequence,
        reply,
        context_digest: digest,
        custody,
        fresh_window: Some(FreshWindow {
            deadline: Instant::now() + Duration::from_secs(20),
            cancellation: CancellationToken::new(),
        }),
    };
    observation
        .revalidate_fresh_context_custody_v1(control)
        .map_err(|error| format!("fixture custody: {error:?}"))?;
    Ok(observation)
}

async fn changed_mode_is_rejected(original_persistent: bool) -> Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let journal = root.join("control.journal");
    let original = driver(&root, original_persistent)?;
    let changed = driver(&root, !original_persistent)?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 256)?;
    let observation = fresh_custody(&mut control, &original)?;
    let before = std::fs::read(&journal)?;
    let error = changed
        .continue_native_retrieval_v1(&mut control, observation, PROMPT.to_string())
        .await
        .expect_err("changed thread-history policy must not reach the physical driver");
    std::assert_eq!(
        error.cause().to_string(),
        "continuation differs from the complete original native request"
    );
    std::assert!(error.created_thread_id().is_none());
    std::assert!(error.prepared().is_none());
    std::assert!(error.native_acknowledged().is_none());
    std::assert!(error.agentd_dispatch_acknowledged().is_none());
    std::assert!(!error.send_handoff_consumed());
    std::assert_eq!(std::fs::read(&journal)?, before);
    std::assert_eq!(
        control
            .native_record(REQUEST_ID)
            .ok_or("original reservation")?
            .state,
        NativeReservationState::Reserved
    );
    error
        .observation()
        .revalidate_fresh_context_custody_v1(&control)
        .map_err(|error| format!("retained original custody: {error:?}"))?;
    Ok(())
}

#[tokio::test]
async fn ephemeral_retrieval_cannot_continue_with_persistent_history() -> Result<()> {
    changed_mode_is_rejected(false).await
}

#[tokio::test]
async fn persistent_retrieval_cannot_continue_with_ephemeral_history() -> Result<()> {
    changed_mode_is_rejected(true).await
}

#[tokio::test]
async fn matching_history_modes_still_reach_the_original_agentd_fence() -> Result<()> {
    for persistent in [false, true] {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let journal = root.join("control.journal");
        let driver = driver(&root, persistent)?;
        let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 256)?;
        let observation = fresh_custody(&mut control, &driver)?;
        let before = std::fs::read(&journal)?;
        let error = driver
            .continue_native_retrieval_v1(&mut control, observation, PROMPT.to_string())
            .await
            .expect_err("local custody cannot replace the original Agentd owner");
        std::assert!(
            std::error::Error::source(&error)
                .and_then(|cause| cause.downcast_ref::<codex_hepta_agentd::AgentdError>())
                .is_some()
        );
        std::assert!(error.created_thread_id().is_none());
        std::assert!(error.prepared().is_none());
        std::assert!(!error.send_handoff_consumed());
        std::assert_eq!(std::fs::read(&journal)?, before);
    }
    Ok(())
}

#[tokio::test]
async fn typed_admission_uses_the_existing_history_domain_and_refuses_mode_reuse() -> Result<()> {
    for persistent in [false, true] {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let journal = root.join("control.journal");
        let original = driver(&root, persistent)?;
        let changed = driver(&root, !persistent)?;
        let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 256)?;
        let deadline = Instant::now() + Duration::from_secs(20);
        let cancellation = CancellationToken::new();
        let error = original
            .read_native_retrieval_v1(
                &mut control,
                NativeAdmission {
                    request_id: REQUEST_ID.to_string(),
                    maximum_in_flight: 1,
                },
                PROMPT,
                input(),
                deadline,
                &cancellation,
            )
            .await
            .expect_err("fixture has no Agentd transport");
        let intent = error
            .intent()
            .ok_or("original admission must be retained")?;
        let raw = original_payload(&original, &input())?;
        let expected = bind_thread_history(raw.clone(), persistent)?;
        std::assert_eq!(intent.request().payload_digest, expected);
        if persistent {
            std::assert_ne!(expected, raw);
        } else {
            std::assert_eq!(expected, raw);
        }
        let before = std::fs::read(&journal)?;
        let conflict = changed
            .read_native_retrieval_v1(
                &mut control,
                NativeAdmission {
                    request_id: REQUEST_ID.to_string(),
                    maximum_in_flight: 1,
                },
                PROMPT,
                input(),
                deadline,
                &cancellation,
            )
            .await
            .expect_err("changed mode must conflict before any replacement exchange");
        std::assert!(matches!(
            conflict.cause(),
            NativeRetrievalFailureV1::Control(ControlError::Conflict)
        ));
        std::assert!(conflict.request().is_none());
        std::assert_eq!(std::fs::read(&journal)?, before);
    }
    Ok(())
}
