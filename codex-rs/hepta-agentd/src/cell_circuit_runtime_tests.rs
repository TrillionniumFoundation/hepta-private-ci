//! Synthetic model; actual startup, witnessed Cell journal and durable Circuit calls.

use super::*;
use crate::CellCircuitAdvanceRequestV1;
use crate::CellCircuitAdvanceResultV1;
use crate::CellCircuitAttemptV1;
use crate::CellCircuitErrorV1;
use crate::CellCircuitObservationV1;
use crate::cell_circuit_evidence::CellCircuitFailureV1;
use crate::cell_circuit_plan::CELL_CIRCUIT_PROFILE_V1;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitAdvanceV2;
use codex_hepta_automation::CircuitComputationAdmissionV2;
use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitEdgeV2;
use codex_hepta_automation::CircuitFleetLeaseRefV1;
use codex_hepta_automation::CircuitNodeRoleV2;
use codex_hepta_automation::CircuitNodeV2;
use codex_hepta_automation::CircuitPortV2;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;
use std::sync::atomic::AtomicUsize;

#[path = "cell_circuit_runtime_tests_support.rs"]
mod support;
use support::*;

#[derive(Serialize, Deserialize)]
#[serde(tag = "kind", content = "evidence", deny_unknown_fields)]
enum StoredResponse {
    Observed(CellCircuitObservationV1),
    Head(CellCircuitAttemptV1),
}

async fn advance(f: &Running, request: CellCircuitAdvanceRequestV1) -> CircuitAdvanceV2 {
    match f
        .handle
        .advance(request)
        .await
        .expect("actual Circuit owner")
    {
        CellCircuitAdvanceResultV1::Advanced(value) => value,
        value => panic!("expected completed activation, got {value:?}"),
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_run_freezes_observation_executes_head_once_and_cold_reads_exact_response() {
    let mut f = Running::start().await;
    let observe = f.new_run("circuit-success").await;
    let observed = advance(&f, observe.clone()).await;
    assert_eq!(observed.next_activation.as_ref().unwrap().node_id, "decide");
    let frozen = f
        .store
        .circuit_computation_v2(&observe.run_id, observe.activation_id)
        .await
        .unwrap()
        .unwrap();
    let StoredResponse::Observed(projection) =
        serde_json::from_slice(frozen.response_bytes.as_ref().unwrap()).unwrap()
    else {
        panic!("expected stored observation");
    };
    assert_eq!(
        projection.checkpoint_digest,
        f.expected.receipt.checkpoint_after.into_array()
    );
    assert_eq!(
        projection.activation_q24.as_slice(),
        f.expected.activation_q24().unwrap()
    );
    let source_reads = f.witness_reads.load(Ordering::SeqCst);
    f.fault.store(true, Ordering::SeqCst);
    let decide = f.claim("circuit-success").await;
    let decided = advance(&f, decide.clone()).await;
    assert_eq!(decided.next_activation.as_ref().unwrap().node_id, "success");
    let completion = decided.completed.completion.as_ref().unwrap();
    assert_eq!(
        completion.selected_edge_id.as_deref(),
        Some("action-success")
    );
    let recorded = f
        .store
        .circuit_computation_v2(&decide.run_id, decide.activation_id)
        .await
        .unwrap()
        .unwrap();
    let StoredResponse::Head(attempt) =
        serde_json::from_slice(recorded.response_bytes.as_ref().unwrap()).unwrap()
    else {
        panic!("expected stored head attempt");
    };
    attempt.to_bytes().expect("canonical original attempt");
    assert_eq!(attempt.success.as_ref().unwrap().action_logits_q24, vec![Q]);
    assert_eq!(attempt.features.as_ref().unwrap().values_q24, vec![0]);
    assert_eq!(
        (
            attempt.cost.encoder_owner_attempts,
            attempt.cost.head_attempts
        ),
        (1, 1)
    );
    assert_eq!(
        completion
            .decision_receipt
            .as_ref()
            .unwrap()
            .model_receipt_digest,
        recorded.response_digest.clone().unwrap()
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    assert_eq!(f.witness_reads.load(Ordering::SeqCst), source_reads);
    let observed_again = advance(&f, observe.clone()).await;
    let decided_again = advance(&f, decide.clone()).await;
    assert_eq!(
        observed_again.completed.completion,
        observed.completed.completion
    );
    assert_eq!(
        decided_again.completed.completion,
        decided.completed.completion
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    assert_eq!(f.witness_reads.load(Ordering::SeqCst), source_reads);
    f.drain();
    assert!(matches!(
        f.handle.advance(decide.clone()).await,
        Err(CellCircuitErrorV1::NotReady)
    ));
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    f.stop().await;
    f.store.close().await;
    let cold = AutomationStore::open(&f.identity.layout)
        .await
        .expect("cold SQLite owner");
    assert_eq!(
        cold.circuit_computation_v2(&observe.run_id, observe.activation_id)
            .await
            .unwrap(),
        Some(frozen)
    );
    assert_eq!(
        cold.circuit_computation_v2(&decide.run_id, decide.activation_id)
            .await
            .unwrap(),
        Some(recorded)
    );
    assert!(matches!(
        f.handle.advance(decide).await,
        Err(CellCircuitErrorV1::Closed)
    ));
    assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
    cold.close().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn generic_self_consistent_observation_for_wrong_checkpoint_cannot_complete_lookup() {
    let mut f = Running::start().await;
    let observe = f.new_run("circuit-wrong-source").await;
    let request_bytes = f.lookup.to_bytes().unwrap();
    let admission = f
        .store
        .admit_circuit_computation_v2(
            &observe.run_id,
            observe.activation_id,
            &f.lookup.input_digest().unwrap(),
            &Sha256Digest::for_bytes(CELL_CIRCUIT_PROFILE_V1.as_bytes()),
            &request_bytes,
            &observe.fence,
            now(),
        )
        .await
        .unwrap();
    let CircuitComputationAdmissionV2::New(ticket) = admission else {
        panic!("expected new intent");
    };
    let mut wrong = CellCircuitObservationV1::capture(&f.expected).unwrap();
    wrong.checkpoint_digest = d("different checkpoint").into_array();
    wrong.semantic_digest = [0; 32];
    wrong.semantic_digest = Digest32::of_bytes(&serde_json::to_vec(&wrong).unwrap()).into_array();
    wrong
        .to_bytes()
        .expect("self-consistent data, not original lookup");
    let response_bytes = serde_json::to_vec(&StoredResponse::Observed(wrong)).unwrap();
    let record = f
        .store
        .record_circuit_computation_result_v2(
            &observe.run_id,
            observe.activation_id,
            &ticket.record().request_digest,
            &response_bytes,
            now(),
        )
        .await
        .unwrap();
    let reads = f.witness_reads.load(Ordering::SeqCst);
    f.fault.store(true, Ordering::SeqCst);
    assert!(matches!(
        f.handle.advance(observe.clone()).await,
        Err(CellCircuitErrorV1::Invalid(_))
    ));
    let activation = f
        .store
        .circuit_activation_v2(&observe.run_id, observe.activation_id)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(activation.state, CircuitActivationStateV2::Claimed);
    assert_eq!(activation.completion, None);
    assert_eq!(
        f.store
            .circuit_computation_v2(&observe.run_id, observe.activation_id)
            .await
            .unwrap(),
        Some(record)
    );
    assert_eq!(f.witness_reads.load(Ordering::SeqCst), reads);
    assert_eq!(f.forwards.load(Ordering::SeqCst), 0);
    f.stop().await;
    f.store.close().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn indeterminate_attempt_and_live_fence_never_complete_or_repeat_encoder() {
    let mut f = Running::start_with_encoder(EncoderMode::IndeterminateOnce).await;
    // Freeze both observations before the first numerical call becomes unknown.
    // A second physical call would succeed in the fixture; only the real live
    // port's sticky fence prevents it, rather than a permanently failing driver.
    let first_observe = f.new_run("circuit-indeterminate-original").await;
    advance(&f, first_observe).await;
    let first = f.claim("circuit-indeterminate-original").await;
    let other_observe = f.new_run("circuit-indeterminate-other").await;
    advance(&f, other_observe).await;
    let other = f.claim("circuit-indeterminate-other").await;
    let reads = f.witness_reads.load(Ordering::SeqCst);
    f.fault.store(true, Ordering::SeqCst);
    let mut retained = Vec::new();

    for (request, stage, code, owner_attempts) in [(first, 2, 18, 1), (other, 0, 3, 0)] {
        let claimed = f
            .store
            .circuit_activation_v2(&request.run_id, request.activation_id)
            .await
            .unwrap()
            .unwrap();
        let run = f.store.circuit_run_v2(&request.run_id).await.unwrap();
        assert_eq!(claimed.state, CircuitActivationStateV2::Claimed);
        let outcome = f
            .handle
            .advance(request.clone())
            .await
            .expect("retained unknown outcome");
        let record = f
            .store
            .circuit_computation_v2(&request.run_id, request.activation_id)
            .await
            .unwrap()
            .unwrap();
        let expected = CellCircuitAdvanceResultV1::RecordedIndeterminate {
            request_digest: record.request_digest.clone(),
            response_digest: record.response_digest.clone().unwrap(),
        };
        assert_eq!(outcome, expected);
        let StoredResponse::Head(attempt) =
            serde_json::from_slice(record.response_bytes.as_ref().unwrap()).unwrap()
        else {
            panic!("expected the exact retained head attempt");
        };
        attempt
            .to_bytes()
            .expect("canonical indeterminate or fenced attempt");
        assert!(attempt.dispatch_is_unresolved());
        assert_eq!(
            attempt.failure,
            Some(CellCircuitFailureV1 {
                stage,
                code,
                detail: String::new()
            })
        );
        assert!(
            attempt.request_digest.is_some(),
            "valid refused requests retain their exact identity"
        );
        assert_eq!(attempt.success, None);
        assert_eq!(attempt.features, None);
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (owner_attempts, 0)
        );
        assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
        assert_eq!(f.witness_reads.load(Ordering::SeqCst), reads);

        assert_eq!(f.handle.reconcile(request.clone()).await.unwrap(), expected);
        assert_eq!(
            f.store
                .circuit_computation_v2(&request.run_id, request.activation_id)
                .await
                .unwrap(),
            Some(record.clone())
        );
        assert_eq!(
            f.store
                .circuit_activation_v2(&request.run_id, request.activation_id)
                .await
                .unwrap(),
            Some(claimed)
        );
        assert_eq!(f.store.circuit_run_v2(&request.run_id).await.unwrap(), run);
        assert_eq!(f.forwards.load(Ordering::SeqCst), 1);
        assert_eq!(f.witness_reads.load(Ordering::SeqCst), reads);
        retained.push(record);
    }
    // A later refused request must not alter the original persisted unknown.
    for record in retained {
        assert_eq!(
            f.store
                .circuit_computation_v2(&record.run_id, record.activation_id)
                .await
                .unwrap(),
            Some(record)
        );
    }
    // This qualifies one live owner. No cold backend quiescence is assumed.
    f.stop().await;
    f.store.close().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn admitted_head_without_response_remains_pending_and_generation_fence_blocks_dispatch() {
    let mut f = Running::start().await;
    let observe = f.new_run("circuit-pending").await;
    advance(&f, observe.clone()).await;
    let decide = f.claim("circuit-pending").await;
    let frozen = f
        .store
        .circuit_computation_v2(&observe.run_id, observe.activation_id)
        .await
        .unwrap()
        .unwrap();
    let StoredResponse::Observed(observation) =
        serde_json::from_slice(frozen.response_bytes.as_ref().unwrap()).unwrap()
    else {
        panic!("expected stored observation");
    };
    // Persist the exact worker request, then simulate losing the only New ticket
    // before dispatch. An absent response never proves that a forward is safe.
    let key = serde_json::to_vec(&(
        CELL_CIRCUIT_PROFILE_V1,
        &decide.run_id,
        decide.activation_id,
        &f.circuit.definition_digest,
    ))
    .unwrap();
    let head = CellActionHeadRequestV1 {
        request_id: id(&format!("circuit:{}", Digest32::of_bytes(&key))),
        binding_digest: f.binding.binding_digest,
        source_cell_id: scope().cell_id,
        source_evidence_digest: observation.digest(),
        source_profile_digest: Digest32::from_array(observation.definition_digest),
        input_digest: Digest32::from_array(observation.input_digest),
        input_q24: observation.activation_q24.clone(),
    };
    let request_bytes = serde_json::to_vec(&(
        CELL_CIRCUIT_PROFILE_V1,
        head.request_id.as_str(),
        head.digest_for(&f.binding).unwrap().into_array(),
        f.binding.binding_digest.into_array(),
        observation,
    ))
    .unwrap();
    let reads = f.witness_reads.load(Ordering::SeqCst);
    f.fault.store(true, Ordering::SeqCst);
    // Readback cannot manufacture a New ticket even when no admission row exists.
    assert_eq!(
        f.handle.reconcile(decide.clone()).await.unwrap(),
        CellCircuitAdvanceResultV1::Pending {
            request_digest: Sha256Digest::for_bytes(&request_bytes),
        }
    );
    assert_eq!(
        f.store
            .circuit_computation_v2(&decide.run_id, decide.activation_id)
            .await
            .unwrap(),
        None
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 0);
    assert_eq!(f.witness_reads.load(Ordering::SeqCst), reads);
    assert!(matches!(
        f.store
            .admit_circuit_computation_v2(
                &decide.run_id,
                decide.activation_id,
                &frozen.response_digest.clone().unwrap(),
                &Sha256Digest::for_bytes(CELL_CIRCUIT_PROFILE_V1.as_bytes()),
                &request_bytes,
                &decide.fence,
                now()
            )
            .await
            .unwrap(),
        CircuitComputationAdmissionV2::New(_)
    ));
    let pending = f
        .store
        .circuit_computation_v2(&decide.run_id, decide.activation_id)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(pending.response_bytes, None);
    for _ in 0..2 {
        assert_eq!(
            f.handle.advance(decide.clone()).await.unwrap(),
            CellCircuitAdvanceResultV1::Pending {
                request_digest: pending.request_digest.clone(),
            }
        );
    }
    assert_eq!(f.forwards.load(Ordering::SeqCst), 0);
    assert_eq!(f.witness_reads.load(Ordering::SeqCst), reads);
    let fresh = f.new_run("circuit-after-fence").await;
    f.drain();
    assert!(matches!(
        f.handle.advance(fresh.clone()).await,
        Err(CellCircuitErrorV1::NotReady)
    ));
    assert_eq!(
        f.store
            .circuit_computation_v2(&fresh.run_id, fresh.activation_id)
            .await
            .unwrap(),
        None
    );
    assert_eq!(f.forwards.load(Ordering::SeqCst), 0);
    assert_eq!(f.witness_reads.load(Ordering::SeqCst), reads);
    f.stop().await;
    f.store.close().await;
}
