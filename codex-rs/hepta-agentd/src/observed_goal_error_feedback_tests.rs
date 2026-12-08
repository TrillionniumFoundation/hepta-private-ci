//! Owner callback tests use labeled artificial transport only. The opt-in
//! actual-model/program experiment lives in the separate live test module.

use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use std::sync::Arc;

fn configuration(
    realm: &Realm,
    parent: ObservedGoalErrorModelV1,
    checkpoint: Vec<u8>,
) -> ObservedGoalErrorFeedbackConfigV1 {
    ObservedGoalErrorFeedbackConfigV1 {
        run_id: "observed-test-run".into(),
        parent,
        original_checkpoint: checkpoint,
        freeze: DatasetFreezePlanV2 {
            snapshot_id: id("feedback-callback-snapshot"),
            objective_digest: digest("observed-test-objective"),
            inclusion_policy_digest: codex_hepta_types::Digest32::of_bytes(
                model::RECIPE.as_bytes(),
            ),
        },
        update: math_tests::plan(),
        attempt: ObservedGoalErrorTrainingAttemptV1 {
            attempt_id: "callback-fit".into(),
            model_lease_id: "callback-model".into(),
            directory: realm.root.join("callback-fit"),
            lease_lifetime_ms: 30_000,
            replay_budget: SharedReplayConsumerBudgetV1 {
                maximum_content_bytes: 4 * 1024 * 1024,
                maximum_elapsed_micros: 10_000_000,
            },
        },
    }
}

#[tokio::test]
async fn original_feedback_callback_binds_actual_owner_and_request_then_fits_only_once()
-> TestResult {
    let (checkpoint, parent) = math_tests::original();
    let realm = Realm::new(&parent).await?;
    let other = Realm::new(&parent).await?;
    let source = test_sources::install(&realm, &parent).await?;
    let feedback = Arc::new(ObservedGoalErrorFeedbackConsumerV1::new(
        configuration(&realm, parent, checkpoint),
        realm.source.clone(),
        realm.signer(LearningEvidenceRoleV1::Evaluator)?,
        realm.consumer.clone(),
        realm.admin.clone(),
    )?);
    let original = RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(),
        realm.access.clone(),
        realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?,
        realm.clock.clone(),
    )?;
    original.require_feedback_owner(&feedback)?;
    let foreign = RegisteredSoftwareOutcomeOwnerV1::new(
        other.memory.clone(),
        other.access.clone(),
        other.learning.clone(),
        other.signer(LearningEvidenceRoleV1::Observer)?,
        other.clock.clone(),
    )?;
    assert!(foreign.require_feedback_owner(&feedback).is_err());
    let mut changed = source.request.clone();
    changed.public_evidence_sha256 = digest("substituted-program").to_string();
    assert!(
        feedback
            .consume_original(&changed, &source.receipt)
            .await
            .is_err()
    );
    let result = feedback
        .consume_original(&source.request, &source.receipt)
        .await?;
    let wire = serde_json::to_value(result)?;
    assert_eq!(wire["status"], "research_completed");
    assert_eq!(wire["authority"], "NO_ADOPTION");
    assert!(wire["source_postcheck_error"].is_null());
    assert_eq!(wire["measured"]["observed_programs"], 1);
    assert_eq!(wire["measured"]["fabricated_counterfactual_targets"], 0);
    let cold = recover_observed_goal_error_candidate_v1(
        &realm.root.join("callback-fit"),
        wire["completion_sha256"]
            .as_str()
            .ok_or("completion missing")?
            .parse()?,
    )?;
    assert!(cold.measurements().coefficient_l2_change > 0.0);
    assert!(
        feedback
            .consume_original(&source.request, &source.receipt)
            .await
            .is_err()
    );
    drop(foreign);
    drop(original);
    drop(feedback);
    other.close().await?;
    realm.close().await?;
    Ok(())
}
