//! Actual configured shared owner; assertions concern new persistent boundaries.

use super::*;
use crate::CellCircuitSharedAdvanceResultV1;
use pretty_assertions::assert_eq;

#[path = "cell_circuit_shared_tests_support.rs"]
mod fixture;
use fixture::*;

async fn observed_pair(f: &SharedRunning, prefix: &str) -> Vec<CellCircuitAdvanceRequestV1> {
    let mut decisions = Vec::new();
    for member in 0..2 {
        let run = format!("{prefix}-{member}");
        let observe = f.new_run(member, &run).await;
        assert!(matches!(
            f.handle.observe(member, observe).await.unwrap(),
            CellCircuitAdvanceResultV1::Advanced(_)
        ));
        decisions.push(f.claim(&run).await);
    }
    decisions
}

#[tokio::test]
async fn previously_used_batch_cannot_relabel_cached_cost_as_a_new_circuit_attempt() {
    let fixture = runtime_fixture();
    let mut journal = journal(fixture._temp.path(), Arc::new(AtomicBool::new(false)));
    let checkpoint = seed(&mut journal);
    let (_evidence, source) = Bootstrap::new(&fixture.identity, scope(), journal, 1).unwrap();
    let calls = Arc::new(AtomicUsize::new(0));
    let mut batch = cold_shared(Arc::clone(&calls), EncoderMode::Ready);
    let values = checkpoint.activation_q24().unwrap().to_vec();
    let request = CellActionHeadBatchRequestV1 {
        request_id: id("previous-direct-numerical-call"),
        binding_digest: batch.binding().binding_digest,
        source: batch.binding().source.clone(),
        source_evidence_digest: checkpoint.receipt.checkpoint_after,
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_q24: values,
    };
    assert!(batch.execute(&request).outcome.is_ok());
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(
        crate::AgentdSharedCellCircuitBootstrapV1::new(
            &fixture.identity,
            source,
            batch,
            vec![plan(), plan()],
            1
        )
        .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_shared_owner_retains_one_forward_and_history_replay_does_not_use_last_key_cache() {
    let mut f = SharedRunning::start().await;
    let mut wrong_source = f.lookup.clone();
    wrong_source.checkpoint_digest = d("not the actual source checkpoint").into_array();
    let bad = f
        .new_run_with_lookup(0, "wrong-source-commitment", &wrong_source)
        .await;
    let reads_before = f.witness_reads.load(Ordering::SeqCst);
    assert!(matches!(
        f.handle.observe(0, bad).await.unwrap(),
        CellCircuitAdvanceResultV1::RecordedFailure { .. }
    ));
    assert!(
        f.witness_reads.load(Ordering::SeqCst) > reads_before,
        "real evidence owner was queried"
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 0);
    let pair = observed_pair(&f, "shared-first").await;
    let mut reversed = pair.clone();
    reversed.reverse();
    assert!(
        f.handle.advance(reversed).await.is_err(),
        "ordered head/definition binding must reject first"
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 0);
    for request in &pair {
        assert!(
            f.store
                .circuit_computation_v2(&request.run_id, request.activation_id)
                .await
                .unwrap()
                .is_none()
        );
    }
    let reads = f.witness_reads.load(Ordering::SeqCst);
    f.fault.store(true, Ordering::SeqCst);
    let CellCircuitSharedAdvanceResultV1::Advanced {
        shared_work_digest,
        members,
        ..
    } = f.handle.advance(pair.clone()).await.unwrap()
    else {
        panic!("shared decisions");
    };
    assert!(members.iter().all(Result::is_ok));
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    assert_eq!(
        f.witness_reads.load(Ordering::SeqCst),
        reads,
        "Decide reads frozen SQLite observations only"
    );
    let stored = f
        .store
        .shared_circuit_computation_v2(&shared_work_digest)
        .await
        .unwrap()
        .unwrap();
    let body: serde_json::Value =
        serde_json::from_slice(stored.response_bytes.as_ref().unwrap()).unwrap();
    assert_eq!(
        body["binding_digest"],
        serde_json::json!(f.binding.binding_digest.into_array())
    );
    let request_body: serde_json::Value = serde_json::from_slice(&stored.request_bytes).unwrap();
    assert_eq!(
        request_body[3]["checkpoint_digest"],
        serde_json::json!(f.expected.receipt.checkpoint_after.into_array())
    );
    assert_eq!(body["cost"]["encoder_owner_attempts"], 1);
    assert_eq!(body["cost"]["head_attempts"], 2);
    assert_eq!(
        body["members"][0]["success"]["action_logits_q24"],
        serde_json::json!([Q])
    );
    assert_eq!(
        body["members"][1]["success"]["action_logits_q24"],
        serde_json::json!([2 * Q])
    );
    for (index, request) in pair.iter().enumerate() {
        let member = f
            .store
            .circuit_computation_v2(&request.run_id, request.activation_id)
            .await
            .unwrap()
            .unwrap();
        assert_eq!(&member, &stored.members[index].computation);
        assert_ne!(
            member.response_bytes, stored.response_bytes,
            "only the group owns the full response/cost"
        );
        assert!(
            body["members"][index]
                .get("encoder_owner_attempts")
                .is_none()
        );
        assert_eq!(
            body["members"][index]["shared_work_digest"],
            body["shared_work_digest"]
        );
    }
    f.fault.store(false, Ordering::SeqCst);
    let second = observed_pair(&f, "shared-second").await;
    let CellCircuitSharedAdvanceResultV1::Advanced {
        members: second_members,
        ..
    } = f.handle.advance(second).await.unwrap()
    else {
        panic!("second group");
    };
    assert!(second_members.iter().all(Result::is_ok));
    assert_eq!(f.forwards.load(Ordering::SeqCst), 2);
    let CellCircuitSharedAdvanceResultV1::Advanced {
        members: replay, ..
    } = f.handle.advance(pair.clone()).await.unwrap()
    else {
        panic!("history replay");
    };
    let completions = members
        .into_iter()
        .map(|r| r.unwrap().completed)
        .collect::<Vec<_>>();
    assert_eq!(
        replay
            .into_iter()
            .map(|r| r.unwrap().completed)
            .collect::<Vec<_>>(),
        completions
    );
    assert_eq!(
        f.forwards.load(Ordering::SeqCst),
        2,
        "first work is no longer the numerical last-key"
    );
    assert_eq!(
        f.store
            .shared_circuit_computation_v2(&shared_work_digest)
            .await
            .unwrap(),
        Some(stored.clone())
    );
    let cold = AutomationStore::open(&f.identity.layout).await.unwrap();
    assert_eq!(
        cold.shared_circuit_computation_v2(&shared_work_digest)
            .await
            .unwrap(),
        Some(stored)
    );
    cold.close().await;
    f.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_shared_indeterminate_is_retained_without_completion_or_new_dispatch() {
    let mut f = SharedRunning::start_with_encoder(EncoderMode::IndeterminateOnce).await;
    let pair = observed_pair(&f, "shared-unknown").await;
    let CellCircuitSharedAdvanceResultV1::RecordedIndeterminate {
        shared_work_digest,
        response_digest,
    } = f.handle.advance(pair.clone()).await.unwrap()
    else {
        panic!("unknown must not become abstention");
    };
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    let original = f
        .store
        .shared_circuit_computation_v2(&shared_work_digest)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(original.response_digest.as_ref(), Some(&response_digest));
    for request in &pair {
        assert_eq!(
            f.store
                .circuit_activation_v2(&request.run_id, request.activation_id)
                .await
                .unwrap()
                .unwrap()
                .state,
            CircuitActivationStateV2::Claimed
        );
    }
    assert!(matches!(f.handle.reconcile(pair).await.unwrap(),
        CellCircuitSharedAdvanceResultV1::RecordedIndeterminate { shared_work_digest: ref work, .. } if work == &shared_work_digest));
    // The evidence owner is distinct and may answer exact lookups. The numerical
    // owner remains permanently fenced by its unresolved original dispatch.
    let fresh = observed_pair(&f, "shared-after-unknown").await;
    assert!(f.handle.advance(fresh.clone()).await.is_err());
    for request in &fresh {
        assert!(
            f.store
                .circuit_computation_v2(&request.run_id, request.activation_id)
                .await
                .unwrap()
                .is_none()
        );
    }
    assert_eq!(
        f.forwards.load(Ordering::SeqCst),
        1,
        "driver would succeed on another call, but none is issued"
    );
    assert_eq!(
        f.store
            .shared_circuit_computation_v2(&shared_work_digest)
            .await
            .unwrap(),
        Some(original)
    );
    f.stop().await;
}
