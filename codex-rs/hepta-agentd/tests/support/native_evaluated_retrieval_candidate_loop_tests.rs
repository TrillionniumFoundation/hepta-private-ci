//! Existing physical request path with an independently selected read ranker.
//! This adds no production writer, fabricated admission token or external retry.
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::CognitiveRankerMetricsV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableCaptureV1;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableTerminalLearningV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use tokio_util::sync::CancellationToken;

use crate::TestResult;
use crate::candidate_loop;
use crate::endpoint;
use crate::evaluated_ranker;
use crate::host;
use crate::ledger_bytes;
use crate::observer;
use crate::owners;
use crate::response;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn publicly_evaluated_ranker_reaches_context_output_learning_and_next_candidate()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host =
        host::DriverHost::start_with_evaluated_ranker(&server.uri(), evaluated_ranker::prepare)
            .await?;
    assert_eq!(host.identity.spawn_generation, 3);
    assert_eq!(host.initial_recall_order.len(), 2);
    assert_eq!(
        host.learned_context_order,
        vec![
            host.initial_recall_order[1].clone(),
            host.initial_recall_order[0].clone(),
        ]
    );
    let ranker = Arc::clone(
        host.evaluated_ranker
            .as_ref()
            .ok_or("missing public ranker")?,
    );
    assert_eq!(ranker.metrics(), CognitiveRankerMetricsV1::default());
    let ranker_payload = host
        .ranker_payload_digest
        .ok_or("missing exact ranker payload")?;
    assert_ne!(ranker_payload, Digest32::ZERO);
    let seed_before = candidate_loop::artifact_bytes(&host.root.path().join("evaluated-ranker"))?;
    let artifacts_before = candidate_loop::artifact_bytes(&host.root.path().join("artifacts"))?;
    let journal = host.root.path().join("evaluated-ranker-loop.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let cancellation = CancellationToken::new();
    let mut relations = Vec::new();
    let mut originals = Vec::new();
    let mut endpoints = Vec::new();
    let mut observers = Vec::new();
    let mut physical = Vec::new();
    for (index, action, target) in [(0, "read", FixedQ32::ONE), (1, "abstain", FixedQ32::ZERO)] {
        if index != 0 {
            host.admit_named_action("evaluated-ranker-abstain", action)
                .await?;
        }
        let response = response::mount_response(&server, &format!("ranked-physical-{index}")).await;
        let observer = observer::Observer::new(
            Arc::clone(&host.signing),
            observer::ObserverMode::ExactOutputFixture {
                expected: "physical durable-capture qualification",
                value: target,
            },
        );
        let endpoint = endpoint::Endpoint::start(
            &host.root.path().join(format!("ranked-observer-{index}")),
            Arc::clone(&observer),
            endpoint::ReplyMode::Immediate,
        )
        .await?;
        let learning = NativeDurableTerminalLearningV1::new(
            host.handle.clone(),
            host.policy.clone(),
            host.original.clone(),
            endpoint.client(host.signing.principals[1].principal_id.clone())?,
            Duration::from_secs(5),
        )?;
        let request_id = host.request().admission.request_id;
        let result = host
            .driver
            .run_intelligence_with_retrieval_durable_learning(
                &mut control,
                host.request(),
                Some(&learning),
                &cancellation,
            )
            .await?;
        assert!(result.output.succeeded());
        assert_eq!(
            result.output.output,
            "physical durable-capture qualification"
        );
        assert!(
            matches!(result.capture, NativeDurableCaptureV1::KnownCommit { .. }),
            "{}",
            response::capture_reason(&result.capture)
        );
        let bytes_before = ledger_bytes(&host)?;
        let journal_before = std::fs::read(&journal)?;
        let (relation, receipt) = learning
            .retained_retrieval_outcome_relation(&control, &request_id, &cancellation)
            .await?;
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(ledger_bytes(&host)?, bytes_before);
        assert_eq!(std::fs::read(&journal)?, journal_before);
        assert_eq!(response.requests().len(), 1);
        relations.push(relation);
        originals.push((learning, request_id, receipt));
        endpoints.push(endpoint);
        observers.push(observer);
        physical.push(response);
    }
    // The actual learned consumer must execute for both requests. A configured
    // model that silently abstains or leaves the original order cannot pass.
    assert_eq!(
        ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 2,
            ..CognitiveRankerMetricsV1::default()
        }
    );
    let requests = server.received_requests().await.unwrap_or_default();
    let requests = requests
        .iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .collect::<Vec<_>>();
    assert_eq!(requests.len(), 2);
    for request in &requests {
        let body = std::str::from_utf8(&request.body)?;
        let mut positions = Vec::new();
        for item in &host.learned_context_order {
            let occurrences = body
                .match_indices(&item.content)
                .map(|(position, _)| position)
                .collect::<Vec<_>>();
            assert_eq!(
                occurrences.len(),
                1,
                "one exact admitted revision in actual provider input"
            );
            positions.push(occurrences[0]);
        }
        assert!(
            positions[0] < positions[1],
            "actual provider input retains learned Context order"
        );
    }
    let records_before = host.records().await?;
    assert_eq!(records_before.len(), 4);
    let final_receipt = &originals
        .last()
        .ok_or("missing final acknowledged outcome")?
        .2;
    assert_eq!(final_receipt.append.sequence.get(), 4);
    assert_eq!(final_receipt.witness.anchor.sequence, 4);
    assert_eq!(
        final_receipt.append.chain_digest,
        final_receipt.witness.anchor.chain_digest
    );
    let expected_witness = final_receipt.witness;
    let ledger_before = ledger_bytes(&host)?;
    let journal_before = std::fs::read(&journal)?;
    let Reply::RetrievalDataset(dataset) = host
        .handle
        .call(candidate_loop::freeze_request(&host, relations).await?)
        .await?
    else {
        return Err("real retained retrieval dataset reply".into());
    };
    let history = dataset.export_history()?;
    drop(control);
    let control = DurableInferenceControl::open(&journal, 8)?;
    let mut cold_relations = Vec::new();
    for (learning, request_id, original) in &originals {
        let (relation, receipt) = learning
            .retained_retrieval_outcome_relation(&control, request_id, &cancellation)
            .await?;
        let mut expected = original.clone();
        expected.witness = expected_witness;
        assert_eq!(receipt, expected);
        cold_relations.push(relation);
    }
    let Reply::RetrievalDataset(cold_dataset) = host
        .handle
        .call(candidate_loop::freeze_request(&host, cold_relations).await?)
        .await?
    else {
        return Err("cold original-owner dataset reply".into());
    };
    assert_eq!(cold_dataset.export_history()?, history);
    let Reply::Candidate(candidate) = host
        .handle
        .call(candidate_loop::train_request(&host, cold_dataset).await?)
        .await?
    else {
        return Err("actual next candidate reply".into());
    };
    let artifact = candidate.artifact();
    assert_eq!(
        artifact.dataset_digest,
        dataset.dataset().snapshot.dataset_digest
    );
    assert_eq!(
        artifact.objective_digest,
        owners::digest("native-objective")
    );
    assert_ne!(candidate.source_use_digest(), Digest32::ZERO);
    let payload = encode_tabular_payload_v1(artifact)?;
    assert_ne!(Digest32::of_bytes(&payload), ranker_payload);
    let loaded = LoadedTabularOperatorV1::from_pinned_payload(
        &payload,
        &TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(&payload),
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        },
    )?;
    for (action, value) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let predicted =
            loaded.predict(&owners::id("native-qualified-state")?, &owners::id(action)?)?;
        assert_eq!(
            (predicted.value, predicted.authority),
            (value, AuthorityPosture::DENY_ALL)
        );
    }
    // Freeze/Train produce a read-only candidate. Neither operation promotes
    // it, mutates the selected ranker registry, or repeats a physical request.
    assert_eq!(host.records().await?, records_before);
    assert_eq!(ledger_bytes(&host)?, ledger_before);
    assert_eq!(std::fs::read(&journal)?, journal_before);
    assert_eq!(
        candidate_loop::artifact_bytes(&host.root.path().join("artifacts"))?,
        artifacts_before
    );
    assert_eq!(
        candidate_loop::artifact_bytes(&host.root.path().join("evaluated-ranker"))?,
        seed_before
    );
    assert_eq!(
        ranker.metrics(),
        CognitiveRankerMetricsV1 {
            rankings_applied: 2,
            ..CognitiveRankerMetricsV1::default()
        }
    );
    for ((endpoint, observer), response) in endpoints.into_iter().zip(observers).zip(physical) {
        assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
        assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
        assert_eq!(response.requests().len(), 1);
        endpoint.stop().await?;
    }
    host.shutdown().await;
    Ok(())
}
