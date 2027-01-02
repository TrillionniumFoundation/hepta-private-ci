//! Real socket/App Server consumption with the current retrieval and Ledger owners.

use std::fs::File;
use std::fs::OpenOptions;
use std::sync::Arc;

use codex_hepta_agentd::CognitiveContextSnapshot;
use codex_hepta_agentd::CognitiveRetrievalLearningSink;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::inspect_ledger;
use codex_hepta_types::ProbabilityQ32;
use core_test_support::responses;
use pretty_assertions::assert_eq;

use super::*;

#[path = "native_retrieval_learning_test_support.rs"]
mod fixture;

pub(super) struct ClosedRetrievalEvidence {
    directory: tempfile::TempDir,
    expected_contexts: [Digest32; 2],
}

impl ClosedRetrievalEvidence {
    pub(super) fn verify_closed(self) -> Result<()> {
        let ledger_path = self.directory.path().join("ledger");
        let witness_path = self.directory.path().join("witness");
        let ledger_before = std::fs::read(&ledger_path)?;
        let witness_before = std::fs::read(&witness_path)?;
        let witness = LedgerWitnessStore::recover(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(&witness_path)?,
            fixture::binding(),
        )
        .map_err(|error| format!("closed retrieval witness recover: {error}"))?;
        let anchor = witness.frontier()?.anchor;
        assert_eq!(anchor.sequence, 4);
        drop(witness);
        let snapshot = inspect_ledger(
            File::open(&ledger_path)?,
            fixture::binding(),
            fixture::MAX_RECORDS,
            anchor,
        )
        .map_err(|error| format!("closed retrieval ledger inspection: {error}"))?;
        assert_eq!(snapshot.records().len(), 4);
        let mut facts = Vec::new();
        for (pair, expected_context) in snapshot
            .records()
            .chunks_exact(2)
            .zip(self.expected_contexts)
        {
            let LedgerEvent::RetrievalPrepared(prepared) = &pair[0].event else {
                return Err("response preparation created an unexpected learning event".into());
            };
            let LedgerEvent::RetrievalAssignment(fact) = &pair[1].event else {
                return Err("consumer ACK created an unexpected learning event".into());
            };
            prepared.validate()?;
            assert!(!prepared.assignment.context_exposed);
            assert!(prepared.assignment.delivered_candidate_indices.is_empty());
            assert_eq!(prepared.assignment.published_context_digest, None);
            assert_eq!(prepared.prepared_context_digest, Some(expected_context));
            assert!(
                prepared
                    .assignment
                    .record_id
                    .as_str()
                    .starts_with("retrieval-preparation-v2:")
            );
            assert_eq!(
                prepared
                    .assignment
                    .episode_id
                    .as_str()
                    .strip_prefix("retrieval-preparation-v2:")
                    .ok_or("preparation omitted its owner publication identity")?,
                fact.episode_id
                    .as_str()
                    .strip_prefix("retrieval-episode-v2:")
                    .ok_or("ACK omitted its owner publication identity")?
            );
            let mut expected_assignment = prepared.assignment.clone();
            expected_assignment.record_id = fact.record_id.clone();
            expected_assignment.episode_id = fact.episode_id.clone();
            expected_assignment.context_exposed = true;
            expected_assignment.published_context_digest = prepared.prepared_context_digest;
            expected_assignment.delivered_candidate_indices =
                prepared.prepared_candidate_indices.clone();
            expected_assignment
                .delivered_candidate_indices
                .sort_unstable();
            assert_eq!(fact, &expected_assignment);
            assert!(fact.context_exposed);
            assert_eq!(fact.published_context_digest, Some(expected_context));
            assert!(!fact.delivered_candidate_indices.is_empty());
            assert_eq!(fact.delivery_propensity, ProbabilityQ32::ONE);
            facts.push(fact);
        }
        // Both driver calls create a fresh AgentdClient with the same local
        // request sequence. Their owner-issued observations must remain distinct.
        assert_ne!(facts[0].record_id, facts[1].record_id);
        assert_ne!(facts[0].episode_id, facts[1].episode_id);
        let wire_ids: Vec<u64> = facts
            .iter()
            .map(|fact| {
                assert!(
                    fact.record_id
                        .as_str()
                        .starts_with("retrieval-assignment-v2:")
                );
                fact.episode_id
                    .as_str()
                    .strip_prefix("retrieval-episode-v2:")
                    .and_then(|suffix| suffix.split(':').next())
                    .ok_or("owner observation omitted its original wire request ID")?
                    .parse()
                    .map_err(Into::into)
            })
            .collect::<Result<_>>()?;
        assert_eq!(wire_ids[0], wire_ids[1]);
        assert_ne!(self.expected_contexts[0], self.expected_contexts[1]);
        assert_eq!(std::fs::read(&ledger_path)?, ledger_before);
        assert_eq!(std::fs::read(&witness_path)?, witness_before);
        Ok(())
    }
}

/// Extend the existing physical product test inside its one process-bound host.
/// The provider's deterministic response is a transport fixture, not learned efficacy.
pub(super) async fn exercise(
    host: &mut CognitiveTestHost,
    server: &wiremock::MockServer,
) -> Result<ClosedRetrievalEvidence> {
    const CANCELLED: &str = "retrieval-ack-cancelled-before-model";
    const ACCEPTED: &str = "retrieval-ack-real-model-consumer";
    const CONTENT: &str = "verified pomelo orchard retrieval ACK marker";
    let memory = host
        .seed_verified_memory("retrieval-ack-product", CONTENT)
        .await?;
    let current = fixture::current_retrieval(host, &memory).await?;
    let directory = tempfile::tempdir()?;
    let writer = fixture::ledger_writer(directory.path())
        .map_err(|error| format!("retrieval ACK temporary Ledger writer creation: {error}"))?;
    let selector_client = AgentdClient::new(
        host.control_socket().to_path_buf(),
        host.agent_id().clone(),
        1,
    )?;
    assert!(
        !selector_client
            .capabilities()
            .await?
            .capabilities
            .iter()
            .any(|capability| {
                capability.id == COGNITIVE_RETRIEVAL_OWNER_SELECTOR_CAPABILITY
                    && capability.major == 1
            })
    );
    host.attach_retrieval_learning(
        current,
        Arc::new(CognitiveRetrievalLearningSink::new(writer)),
    )?;
    assert!(
        selector_client
            .capabilities()
            .await?
            .capabilities
            .iter()
            .any(|capability| {
                capability.id == COGNITIVE_RETRIEVAL_OWNER_SELECTOR_CAPABILITY
                    && capability.major == 1
            })
    );
    let initial_ledger = std::fs::read(directory.path().join("ledger"))?;
    let initial_witness = std::fs::read(directory.path().join("witness"))?;

    let authority = tempfile::tempdir()?;
    let (authorizer, issuer) =
        crate::final_use_authorizer::tests::independent_test_authorizer(authority.path(), 2)
            .await?;
    let capture = Arc::new(NativeTurnObservationOwnerV1::new(
        host.agent_id().clone(),
        1,
        "mock-model".to_string(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 2,
            maximum_payload_bytes: 1024 * 1024,
        },
    )?);
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: host.control_socket().to_path_buf(),
        agent_id: host.agent_id().clone(),
        generation: 1,
        model: "mock-model".to_string(),
        timeout: Duration::from_secs(20),
    })?
    .with_turn_start_authorizer(Arc::new(authorizer))
    .with_observation_owner(Arc::clone(&capture))?;
    let journal = directory.path().join("inference.journal");
    let mut durable = DurableInferenceControl::open(&journal, 4)
        .map_err(|error| format!("open retrieval product inference journal: {error}"))?;
    let before_count = server
        .received_requests()
        .await
        .unwrap_or_default()
        .iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .count();

    let hook = Arc::new(FinalRevalidationTestHook {
        request_id: CANCELLED,
        reached: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
    });
    install_final_revalidation_test_hook(Arc::clone(&hook));
    let cancellation = CancellationToken::new();
    let pending = driver.run(
        &mut durable,
        NativeAdmission {
            request_id: CANCELLED.to_string(),
            maximum_in_flight: 1,
        },
        "answer using the verified pomelo memory".to_string(),
        Some("pomelo".to_string()),
        &cancellation,
    );
    let cancel_after_receipt = async {
        hook.reached.notified().await;
        // The actual consumer has the response but has not echoed it. Its one
        // durable tag-12 preparation must not become a tag-9 delivery or exposure.
        let snapshot = fixture::inspect_observed_ledger(directory.path())?;
        assert_eq!(snapshot.records().len(), 1);
        let LedgerEvent::RetrievalPrepared(prepared) = &snapshot.records()[0].event else {
            return Err("unacknowledged response appended a delivery".into());
        };
        prepared.validate()?;
        assert!(!prepared.assignment.context_exposed);
        assert!(prepared.assignment.delivered_candidate_indices.is_empty());
        assert_eq!(prepared.assignment.published_context_digest, None);
        assert!(!prepared.prepared_candidate_indices.is_empty());
        assert!(prepared.prepared_context_digest.is_some());
        assert_eq!(prepared.assignment.delivery_propensity, ProbabilityQ32::ONE);
        assert!(std::fs::read(directory.path().join("ledger"))?.starts_with(&initial_ledger));
        assert!(std::fs::read(directory.path().join("witness"))?.starts_with(&initial_witness));
        let prepared = prepared.clone();
        cancellation.cancel();
        hook.release.notify_one();
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(prepared)
    };
    let coordinated = async {
        let (result, observed) = tokio::join!(pending, cancel_after_receipt);
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>((result, observed?))
    };
    let (cancelled, prepared_before_ack) = timeout(Duration::from_secs(30), coordinated).await??;
    assert!(cancelled.is_err());
    let stopped = durable
        .native_record(CANCELLED)
        .cloned()
        .ok_or("missing cancelled worker record")?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.turn_id, None);
    assert_eq!(stopped.observation, None);
    assert_eq!(
        stopped.pre_dispatch_stop.as_deref(),
        Some("cancelled before model dispatch")
    );
    let cancelled_context: Digest32 = stopped
        .dispatch
        .as_ref()
        .and_then(|dispatch| dispatch.owner_context_digest.as_deref())
        .ok_or("cancelled consumer omitted its received context digest")?
        .parse()?;
    assert_eq!(
        prepared_before_ack.prepared_context_digest,
        Some(cancelled_context)
    );
    let after_ack = fixture::inspect_observed_ledger(directory.path())?;
    assert_eq!(after_ack.records().len(), 2);
    assert_eq!(
        after_ack.records()[0].event,
        LedgerEvent::RetrievalPrepared(prepared_before_ack)
    );
    let LedgerEvent::RetrievalAssignment(cancelled_assignment) = &after_ack.records()[1].event
    else {
        return Err("consumer ACK omitted its distinct delivery event".into());
    };
    assert!(cancelled_assignment.context_exposed);
    assert_eq!(
        cancelled_assignment.published_context_digest,
        Some(cancelled_context)
    );
    assert!(capture.get(CANCELLED)?.is_none());
    let cancelled_binding = durable.native_retrieval_selector_binding_digest(CANCELLED)?;
    let cancelled_physical =
        codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1(
            &stopped,
        )?;
    assert!(
        durable
            .current_native_retrieval_assignment_terminal(
                CANCELLED,
                cancelled_physical,
                cancelled_binding,
            )
            .is_err(),
        "an ACK and a pre-effect stop must not manufacture Started"
    );
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        before_count
    );
    assert!(
        std::fs::metadata(directory.path().join("ledger"))?.len() > initial_ledger.len() as u64
    );

    let response = responses::sse(vec![
        responses::ev_response_created("resp-retrieval-ack"),
        responses::ev_message_item_added("msg-retrieval-ack", ""),
        responses::ev_output_text_delta("verified pomelo context accepted"),
        responses::ev_assistant_message("msg-retrieval-ack", "verified pomelo context accepted"),
        responses::ev_completed("resp-retrieval-ack"),
    ]);
    let response_mock = responses::mount_sse_once(server, response).await;
    let accepted = driver
        .run(
            &mut durable,
            NativeAdmission {
                request_id: ACCEPTED.to_string(),
                maximum_in_flight: 1,
            },
            "answer using the verified pomelo memory".to_string(),
            Some("pomelo".to_string()),
            &CancellationToken::new(),
        )
        .await?;
    assert!(accepted.succeeded());
    assert_eq!(response_mock.requests().len(), 1);
    let accepted_record = durable
        .native_record(ACCEPTED)
        .cloned()
        .ok_or("missing started worker record")?;
    assert_eq!(accepted_record.state, NativeReservationState::Released);
    assert!(accepted_record.turn_id.is_some());
    assert_eq!(accepted_record.observation.as_ref(), Some(&accepted));
    let captured = capture
        .get(ACCEPTED)?
        .ok_or("missing exact physical turn capture")?;
    let submitted: TurnStartParams = serde_json::from_slice(captured.request_payload())?;
    let entry = submitted
        .additional_context
        .as_ref()
        .and_then(|entries| entries.get("hepta-cognitive-owner"))
        .ok_or("physical turn did not carry the cognitive context")?;
    let context: CognitiveContextSnapshot = serde_json::from_str(&entry.value)?;
    assert_eq!(context.items.len(), 1);
    assert_eq!(context.items[0].memory_id, memory.memory_id().as_str());
    assert!(entry.value.contains(CONTENT));
    let accepted_context = Digest32::of_bytes(&serde_json::to_vec(&context)?);
    assert_eq!(
        accepted_record
            .dispatch
            .as_ref()
            .and_then(|record| record.owner_context_digest.as_deref()),
        Some(accepted_context.to_string().as_str())
    );
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        before_count + 1
    );
    let requests = server.received_requests().await.unwrap_or_default();
    assert!(
        requests
            .iter()
            .any(|request| request.url.path().ends_with("/responses")
                && String::from_utf8_lossy(&request.body).contains(CONTENT))
    );

    let ledger_before_replay = std::fs::read(directory.path().join("ledger"))?;
    let replay = driver
        .run(
            &mut durable,
            NativeAdmission {
                request_id: ACCEPTED.to_string(),
                maximum_in_flight: 1,
            },
            "answer using the verified pomelo memory".to_string(),
            Some("pomelo".to_string()),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(replay, accepted);
    assert_eq!(response_mock.requests().len(), 1);
    assert_eq!(
        std::fs::read(directory.path().join("ledger"))?,
        ledger_before_replay
    );
    // The serving lease expires, while its historical selector remains usable
    // only through a fresh read of the original configured Ledger owner.
    tokio::time::sleep(Duration::from_millis(1100)).await;
    assert!(
        selector_client
            .revalidate_cognitive_context(&context)
            .await
            .is_err()
    );
    let binding_digest = durable.native_retrieval_selector_binding_digest(ACCEPTED)?;
    let physical_digest =
        codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1(
            &accepted_record,
        )?;
    let ledger_before_relation = std::fs::read(directory.path().join("ledger"))?;
    let witness_before_relation = std::fs::read(directory.path().join("witness"))?;
    let journal_before_relation = std::fs::read(&journal)?;
    let relation = driver
        .current_retrieval_relation_v1(&durable, ACCEPTED, physical_digest, binding_digest)
        .await?;
    assert_eq!(relation.native().terminal().record(), &accepted_record);
    assert_eq!(
        relation.native().terminal().owner_context_digest(),
        accepted_context
    );
    assert_eq!(
        relation.ledger_observation().selector.ledger_binding_digest,
        fixture::binding().to_string()
    );
    assert_eq!(relation.ledger_observation().selector.sequence, 4);
    assert_eq!(relation.ledger_observation().witness_sequence, 4);
    assert_eq!(
        relation
            .ledger_observation()
            .selector
            .published_context_digest,
        Some(accepted_context.to_string())
    );
    let original_selector = relation.ledger_observation().selector.clone();
    drop(relation);
    let mut foreign_ledger = original_selector.clone();
    foreign_ledger.ledger_binding_digest =
        Digest32::of_bytes(b"different-owner-ledger").to_string();
    assert!(
        selector_client
            .current_retrieval_assignment_v1(foreign_ledger)
            .await
            .is_err()
    );
    let mut wrong_event = original_selector;
    wrong_event.event_digest = Digest32::of_bytes(b"wrong-original-event").to_string();
    assert!(
        selector_client
            .current_retrieval_assignment_v1(wrong_event)
            .await
            .is_err()
    );
    assert_eq!(
        std::fs::read(directory.path().join("ledger"))?,
        ledger_before_relation
    );
    assert_eq!(
        std::fs::read(directory.path().join("witness"))?,
        witness_before_relation
    );
    assert_eq!(std::fs::read(&journal)?, journal_before_relation);
    assert_eq!(response_mock.requests().len(), 1);
    issuer.await??;
    drop(durable);
    let reopened = DurableInferenceControl::open(&journal, 4)
        .map_err(|error| format!("reopen retrieval product inference journal: {error}"))?;
    assert_eq!(reopened.native_record(CANCELLED), Some(&stopped));
    assert_eq!(reopened.native_record(ACCEPTED), Some(&accepted_record));
    let recovered_relation = driver
        .current_retrieval_relation_v1(&reopened, ACCEPTED, physical_digest, binding_digest)
        .await?;
    assert_eq!(recovered_relation.native().selector().sequence, 4);
    assert_eq!(recovered_relation.ledger_observation().witness_sequence, 4);
    drop(recovered_relation);
    assert_eq!(std::fs::read(&journal)?, journal_before_relation);
    drop(reopened);
    Ok(ClosedRetrievalEvidence {
        directory,
        expected_contexts: [cancelled_context, accepted_context],
    })
}
