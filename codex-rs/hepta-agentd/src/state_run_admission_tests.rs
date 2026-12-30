//! Run control must share the readiness boundary used by ordinary learning.

use codex_hepta_cognitive_store::DurableCognitiveStore;
use pretty_assertions::assert_eq;

use super::*;
use crate::state::plasticity_admission_test_support::MissingRuntimePrerequisite;
use crate::state::plasticity_admission_test_support::close_runtime_prerequisite;

pub(super) async fn ready_fixture() -> (tempfile::TempDir, FleetRegistry, AgentdState) {
    let fixture = fixture_before_app_server_ready().expect("runtime fixture");
    let state = &fixture.2;
    let cognitive = DurableCognitiveStore::open(&state.identity.layout)
        .await
        .expect("actual cognitive store");
    state
        .attach_cognitive_store(Arc::new(cognitive))
        .expect("attach critical store");
    state
        .mark_runtime_prerequisites_ready()
        .expect("runtime prerequisites");
    state.mark_app_server_ready().expect("app server ready");
    assert!(state.automation_admission_ready().expect("runtime ready"));
    fixture
}

fn snapshot(state: &AgentdState, run_id: &str) -> crate::AgentRunSnapshot {
    crate::AgentRunSnapshot {
        run_id: run_id.to_string(),
        request_digest: digest('1'),
        objective_digest: digest('2'),
        body_digest: digest('3'),
        artifact_set_digest: digest('4'),
        authority_epoch: 7,
        generation: 2,
        fence_digest: run_fence(state, /*current_generation*/ 2),
        deadline_ms: u64::MAX - 1,
    }
}

fn attachment(snapshot: &crate::AgentRunSnapshot) -> crate::AgentContextAttachment {
    crate::AgentContextAttachment {
        run_id: snapshot.run_id.clone(),
        request_digest: snapshot.request_digest.clone(),
        objective_digest: snapshot.objective_digest.clone(),
        body_digest: snapshot.body_digest.clone(),
        artifact_set_digest: snapshot.artifact_set_digest.clone(),
        authority_epoch: snapshot.authority_epoch,
        generation: snapshot.generation,
        fence_digest: snapshot.fence_digest.clone(),
        deadline_ms: snapshot.deadline_ms,
        context_digest: digest('5'),
        compilation_receipt_digest: digest('6'),
    }
}

#[tokio::test]
async fn run_control_rejects_closed_prerequisites_and_preserves_reconciliation() {
    for missing in [
        MissingRuntimePrerequisite::CriticalStores,
        MissingRuntimePrerequisite::Revocation,
        MissingRuntimePrerequisite::RequiredPorts,
        MissingRuntimePrerequisite::AdmissionOpen,
    ] {
        let (_temp, _registry, state) = ready_fixture().await;
        let admitted = snapshot(&state, "run.admission.admitted");
        let attached = snapshot(&state, "run.admission.attached");
        for source in [&admitted, &attached] {
            let response = state
                .response(
                    /*request_id*/ 1,
                    /*spawn_generation*/ 1,
                    crate::AgentdMethod::RunStart {
                        snapshot: source.clone(),
                    },
                )
                .await
                .expect("admit while all prerequisites are ready");
            assert!(matches!(response.payload, AgentdPayload::RunReceipt(_)));
        }
        state
            .response(
                /*request_id*/ 2,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunAttachContext {
                    expected_revision: 1,
                    attachment: attachment(&attached),
                },
            )
            .await
            .expect("attach before prerequisite loss");
        let before = {
            let runs = state.runs.lock().expect("run owner");
            (runs.run(&admitted.run_id), runs.run(&attached.run_id))
        };
        close_runtime_prerequisite(&state, missing);
        let pending = snapshot(&state, "run.admission.new");
        for method in [
            crate::AgentdMethod::RunStart {
                snapshot: pending.clone(),
            },
            crate::AgentdMethod::RunAttachContext {
                expected_revision: 1,
                attachment: attachment(&admitted),
            },
            crate::AgentdMethod::RunMarkDispatched {
                run_id: attached.run_id.clone(),
                expected_revision: 2,
            },
        ] {
            let result = state
                .response(/*request_id*/ 3, /*spawn_generation*/ 1, method)
                .await;
            assert!(
                matches!(&result, Err(AgentdError::Protocol(message))
                    if message == "run admission is unavailable until this Agent generation is ready"),
                "run admission must reject {missing:?}: {result:?}",
            );
            let runs = state.runs.lock().expect("run owner");
            assert_eq!(runs.run(&pending.run_id), None);
            assert_eq!(
                (runs.run(&admitted.run_id), runs.run(&attached.run_id)),
                before,
            );
        }
        let status = state
            .response(
                /*request_id*/ 4,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunStatus {
                    run_id: attached.run_id.clone(),
                },
            )
            .await
            .expect("readback remains available");
        assert!(matches!(
            status.payload,
            AgentdPayload::RunStatus { run: Some(_) }
        ));
        let cancellation = state
            .response(
                /*request_id*/ 5,
                /*spawn_generation*/ 1,
                crate::AgentdMethod::RunCancel {
                    run_id: attached.run_id,
                    expected_revision: 2,
                    reason: "prerequisite_loss".to_string(),
                },
            )
            .await
            .expect("cancel remains available");
        let AgentdPayload::RunCancellation(cancellation) = cancellation.payload else {
            panic!("expected cancellation receipt");
        };
        assert_eq!(
            cancellation.disposition,
            crate::AgentCancellationDisposition::CancelledBeforeDispatch,
        );
        assert_eq!(cancellation.receipt.phase, crate::AgentRunPhase::Cancelled);
    }
}
