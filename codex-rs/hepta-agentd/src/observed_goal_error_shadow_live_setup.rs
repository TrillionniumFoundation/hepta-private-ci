//! Shared actual-model setup for the shadow lifecycle experiment. Initial
//! supervision comes from one executed registered program and original owners.

use super::live_tests::HostInputs;
use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::development_final_use;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use crate::*;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::sync::Arc;
use std::time::Duration;

pub(super) async fn train(
    config: &HostInputs,
    realm: &Realm,
    parent: &ObservedGoalErrorModelV1,
    checkpoint: Vec<u8>,
) -> TestResult<ObservedGoalErrorCandidateV1> {
    std::fs::create_dir(config.output.join("actor-attempts"))?;
    let plan = Arc::new(RegisteredVerificationPlanV1::new(
        RegisteredSoftwareProcessConfigV1 {
            python: config.python.clone(),
            project_root: config.project_root.clone(),
            workload: config.workload.clone(),
            attempts_root: config.output.join("actor-attempts"),
            maximum_elapsed: Duration::from_secs(30),
        },
        RegisteredVerificationIntentV1 {
            subject: realm.access.agent_id().clone(),
            run_id: request_id(config, "training"),
            episode_id: "registered-software/0".into(),
            objective: digest("observed-test-objective"),
            workload: config.workload_sha256.parse()?,
            sources: config.sources()?,
        },
        parent,
    )?);
    crate::cell_semantic_process::write_new(
        &config.output.join("CONTROLLER_PLAN.json"),
        plan.source_bytes(),
    )?;
    let feedback = Arc::new(ObservedGoalErrorFeedbackConsumerV1::new(
        ObservedGoalErrorFeedbackConfigV1 {
            run_id: plan.request().request_id.clone(),
            parent: parent.clone(),
            original_checkpoint: checkpoint,
            freeze: DatasetFreezePlanV2 {
                snapshot_id: id("shadow-actual-feedback-snapshot"),
                objective_digest: digest("observed-test-objective"),
                inclusion_policy_digest: Digest32::of_bytes(model::RECIPE.as_bytes()),
            },
            update: ObservedGoalErrorUpdatePlanV1 {
                steps: 1,
                learning_rate: 0.00001,
                parent_anchor_l2: 0.01,
                maximum_elapsed_micros: 10_000_000,
            },
            attempt: ObservedGoalErrorTrainingAttemptV1 {
                attempt_id: "shadow-original-fit".into(),
                model_lease_id: "shadow-original-fit-lease".into(),
                directory: config.output.join("fit"),
                lease_lifetime_ms: 30_000,
                replay_budget: budget(),
            },
        },
        realm.source.clone(),
        realm.signer(LearningEvidenceRoleV1::Evaluator)?,
        realm.consumer.clone(),
        realm.admin.clone(),
    )?);
    let outcomes = Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(),
        realm.access.clone(),
        realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?,
        realm.clock.clone(),
    )?);
    let prediction = config.predictor()?.predict_in_new_directory(
        plan.request().clone(),
        &config.output.join("training-perception"),
    )?;
    let cost = serde_json::json!({"forwards":prediction.cost().forward_passes,"tokens":prediction.cost().input_tokens,"process_elapsed_nanos":prediction.process_elapsed_nanos()});
    let (authority, issuer) =
        development_final_use(realm, plan.clone(), prediction.source_digest())?;
    let controller = RegisteredVerificationControllerV1::new(
        plan,
        realm.signer(LearningEvidenceRoleV1::Generator)?,
        outcomes,
        authority,
        issuer,
        feedback,
    )?;
    let mut result = controller.execute_once(prediction).await?;
    result["initial_perception_cost"] = cost;
    let completion: Digest32 = result["research"]["completion_sha256"]
        .as_str()
        .ok_or("actual research fit incomplete")?
        .parse()?;
    assert!(result["research"]["source_postcheck_error"].is_null());
    crate::cell_semantic_process::write_new(
        &config.output.join("ACTUAL_FEEDBACK.json"),
        &serde_json::to_vec(&result)?,
    )?;
    File::open(&config.output)?.sync_all()?;
    let candidate =
        recover_observed_goal_error_candidate_v1(&config.output.join("fit"), completion)?;
    assert_ne!(
        candidate.model().numerical_digest(),
        parent.numerical_digest()
    );
    Ok(candidate)
}

pub(super) fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1024 * 1024,
        maximum_elapsed_micros: 10_000_000,
    }
}

pub(super) async fn source(
    config: &HostInputs,
    realm: &Realm,
    parent: &ObservedGoalErrorModelV1,
    candidate: &ObservedGoalErrorCandidateV1,
) -> TestResult<Arc<ObservedGoalErrorReplayV1>> {
    let directory = config.output.join("fit");
    let checkpoint = crate::cell_semantic_process::read_pinned(
        &config.checkpoint,
        config.checkpoint_sha256.parse()?,
        1024 * 1024,
    )?;
    let descriptor = std::fs::read(directory.join("source-recovery.json"))?;
    let data = Arc::new(
        realm
            .source
            .reopen_dataset(parent, &checkpoint, &descriptor, candidate.dataset_digest())
            .await?,
    );
    let preview = std::fs::read(directory.join("preview.json"))?;
    Ok(Arc::new(
        ObservedGoalErrorReplayV1::open_original(data, realm.consumer.clone(), &preview, budget())
            .await?,
    ))
}

pub(super) fn requests(config: &HostInputs) -> TestResult<Vec<SoftwareInferenceRequestV1>> {
    let workload: serde_json::Value =
        serde_json::from_slice(&crate::cell_semantic_process::read_pinned(
            &config.workload,
            config.workload_sha256.parse()?,
            1024 * 1024,
        )?)?;
    ["warm", "cold", "revoked"]
        .into_iter()
        .enumerate()
        .map(|(index, name)| {
            let mut request: SoftwareInferenceRequestV1 =
                serde_json::from_value(workload["episodes"][index + 1]["public_request"].clone())?;
            request.request_id = request_id(config, name);
            Ok(request)
        })
        .collect()
}

fn request_id(config: &HostInputs, stage: &str) -> String {
    let scope = Digest32::of_bytes(config.output.as_os_str().as_encoded_bytes()).to_string();
    format!("native-shadow-{stage}-{}", &scope[..16])
}

pub(super) fn pins(runtime: &[u8], device: &[u8]) -> ObservedGoalErrorPublicationPinsV1 {
    ObservedGoalErrorPublicationPinsV1 {
        artifact_id: id("observed-goal-candidate"),
        parent_artifact_id: id("observed-goal-parent"),
        predecessor_closure: vec![],
        objective_class_digest: digest("observed-test-objective"),
        runtime_tuple_digest: Digest32::of_bytes(runtime),
        device_profile_digest: Digest32::of_bytes(device),
        producer_id: id("observed-goal-error-learner"),
    }
}
