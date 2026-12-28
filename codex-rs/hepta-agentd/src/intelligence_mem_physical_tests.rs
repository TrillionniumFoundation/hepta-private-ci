//! Physical state binding retains the actual MEM checkpoint and cold readback.
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdCellPolicyStateBindingV2;

async fn complete_with_state(
    mut stage: Box<dyn crate::AgentdMemCellStageV1>,
    input: CanonicalPortInputV1,
    template: CalibratedDecisionRequestV1,
    policy_state: AgentdCellPolicyStateBindingV2,
) -> Result<crate::AgentdMemCellStageCompletionV1, CanonicalPortFailureV1> {
    let runtime = tokio::runtime::Handle::current();
    tokio::task::spawn_blocking(move || {
        let deadline = Instant::now()
            .checked_add(Duration::from_micros(input.budget_micros))
            .expect("original input budget");
        let execution = crate::AgentdCellStageExecutionV1::new(runtime, deadline, &input)?;
        stage.complete_in_worker_v2(&input, template, execution, policy_state)
    })
    .await
    .expect("original managed worker")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_mem_policy_binds_original_checkpoint_and_prompt_across_cold_readback() {
    let path = authority_test_directory().expect("original owner directory");
    let value = two_actions();
    let mut native = LiteralMemPort::default();
    let retained = retain(path.path(), &value, [0, MEM_Q24 / 2], &mut native);
    let input = canonical_input(&value);
    let template = value.inputs.intuition_request;
    let policy_state = AgentdCellPolicyStateBindingV2::PromptConditioned {
        prompt_stage_digest: digest("original physical prompt"),
    };
    let other_prompt = AgentdCellPolicyStateBindingV2::PromptConditioned {
        prompt_stage_digest: digest("replacement physical prompt"),
    };
    let capture = Arc::new(Mutex::new(Vec::new()));
    let mut previous = None;
    let mut committed_bytes = None;
    for _ in 0..2 {
        let stage = boxed_stage(
            path.path(),
            &retained,
            retained.operation.clone(),
            original_file(path.path()),
            fixed_clock,
            MemScorer {
                capture: Arc::clone(&capture),
                mode: ScoreMode::Exact,
            },
        );
        let completed = complete_with_state(stage, input.clone(), template.clone(), policy_state)
            .await
            .expect("versioned MEM scorer and original retained result");
        assert!(completed.binds_for_state(&input, &template, policy_state));
        assert!(!completed.binds_for_state(&input, &template, other_prompt));
        assert!(!completed.binds_for_state(
            &input,
            &template,
            AgentdCellPolicyStateBindingV2::Committed,
        ));
        assert_eq!(
            completed.policy.request.state_digest,
            policy_state
                .required_state(
                    completed
                        .features
                        .checkpoint()
                        .partition_snapshot
                        .checkpoint
                        .digest(),
                    completed.features.feature_snapshot_digest(),
                )
                .expect("actual checkpoint and features"),
        );
        let current = (
            completed.policy.request,
            completed.features.checkpoint().clone(),
        );
        if let Some(previous) = previous {
            assert_eq!(current, previous);
        }
        previous = Some(current);
        let bytes = owner_bytes(path.path());
        if let Some(committed_bytes) = committed_bytes {
            assert_eq!(bytes, committed_bytes);
        }
        committed_bytes = Some(bytes);
    }
    assert_eq!(native.calls, 9);
    assert_eq!(
        capture.lock().expect("original checkpoint captures").len(),
        2
    );
}
