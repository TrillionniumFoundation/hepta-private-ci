//! Physical state binding cannot relabel or rewrite the original fixed readset.
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdCellPolicyStateBindingV2;

async fn complete_with_state(
    mut stage: Box<dyn crate::AgentdSparseMemCellStageV1>,
    input: CanonicalPortInputV1,
    template: CalibratedDecisionRequestV1,
    policy_state: AgentdCellPolicyStateBindingV2,
) -> Result<crate::AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
    let runtime = tokio::runtime::Handle::current();
    tokio::task::spawn_blocking(move || {
        let deadline = Instant::now()
            .checked_add(Duration::from_micros(input.budget_micros))
            .expect("original read budget");
        let execution = crate::AgentdCellStageExecutionV1::new(runtime, deadline, &input)?;
        stage.complete_in_worker_v2(&input, template, execution, policy_state)
    })
    .await
    .expect("original managed worker")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_composite_policy_binds_fixed_readset_without_writing_original_owner() {
    let path = authority_test_directory().expect("original owner directory");
    let value = two_actions();
    let mut native = LiteralMemPort::default();
    let (source, query) = produce(
        path.path(),
        &value,
        /*observation*/ 1,
        MEM_Q24 / 2,
        &mut native,
    );
    let original = read_use(&value, query);
    let input = canonical_input(&value);
    let template = value.inputs.intuition_request;
    let policy_state = AgentdCellPolicyStateBindingV2::PromptConditioned {
        prompt_stage_digest: digest("original fixed-readset prompt"),
    };
    let other_prompt = AgentdCellPolicyStateBindingV2::PromptConditioned {
        prompt_stage_digest: digest("replacement fixed-readset prompt"),
    };
    let capture = Arc::new(Mutex::new(Vec::new()));
    let before = owner_bytes(path.path());
    let native_calls = native.calls;
    let mut previous = None;
    for _ in 0..2 {
        let stage = boxed_stage(
            path.path(),
            &source,
            original.clone(),
            fixed_clock,
            Arc::clone(&capture),
            ScoreMode::Exact,
        );
        let completed = complete_with_state(stage, input.clone(), template.clone(), policy_state)
            .await
            .expect("versioned scorer and original current readset");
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
                    completed.features.state_digest(),
                    completed.features.feature_snapshot_digest(),
                )
                .expect("actual fixed readset and features"),
        );
        let current = (
            completed.policy.request,
            completed.features.readset().clone(),
        );
        if let Some(previous) = previous {
            assert_eq!(current, previous);
        }
        previous = Some(current);
        assert_eq!(owner_bytes(path.path()), before);
        assert_eq!(native.calls, native_calls);
    }
    assert_eq!(capture.lock().expect("original readset captures").len(), 2);
}
