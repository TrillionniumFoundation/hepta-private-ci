//! Reproducible opt-in actual model -> independent fixed program -> original
//! signed feedback -> new target fit -> fresh-process next-source scoring.
//! No hand-authored transport or outcome fixture is installed in this entry.

use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::development_final_use;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use crate::RegisteredSoftwareProcessConfigV1;
use crate::RegisteredVerificationControllerV1;
use crate::RegisteredVerificationIntentV1;
use crate::RegisteredVerificationPlanV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionProcessConfigV1;
use crate::SoftwarePredictionProcessV1;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use std::collections::BTreeMap;
use std::fs::File;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct HostInputs {
    pub(super) python: PathBuf,
    pub(super) project_root: PathBuf,
    pub(super) assets: PathBuf,
    pub(super) assets_sha256: String,
    pub(super) checkpoint: PathBuf,
    pub(super) checkpoint_sha256: String,
    pub(super) readout_sha256: String,
    pub(super) source_manifest: PathBuf,
    pub(super) source_manifest_sha256: String,
    pub(super) workload: PathBuf,
    pub(super) workload_sha256: String,
    pub(super) output: PathBuf,
}

impl HostInputs {
    pub(super) fn sources(&self) -> TestResult<BTreeMap<PathBuf, Digest32>> {
        let raw = read_pinned(
            &self.source_manifest,
            self.source_manifest_sha256.parse()?,
            65536,
        )?;
        let values: BTreeMap<PathBuf, String> = serde_json::from_slice(&raw)?;
        values
            .into_iter()
            .map(|(path, digest)| Ok((path, digest.parse()?)))
            .collect()
    }
    pub(super) fn predictor(&self) -> TestResult<SoftwarePredictionProcessV1> {
        SoftwarePredictionProcessV1::new(SoftwarePredictionProcessConfigV1 {
            python: self.python.clone(),
            project_root: self.project_root.clone(),
            assets: self.assets.clone(),
            assets_digest: self.assets_sha256.parse()?,
            checkpoint: self.checkpoint.clone(),
            checkpoint_digest: self.checkpoint_sha256.parse()?,
            source_pins: self.sources()?,
            maximum_elapsed: Duration::from_secs(600),
        })
    }
}

fn cold_next_source(config: &HostInputs) -> TestResult {
    let first: serde_json::Value = serde_json::from_slice(&std::fs::read(
        config.output.join("ACTUAL_OBSERVED_RISK_RESULT.json"),
    )?)?;
    let completion: Digest32 = first["research"]["completion_sha256"]
        .as_str()
        .ok_or("actual fit did not complete")?
        .parse()?;
    let workload: serde_json::Value = serde_json::from_slice(&read_pinned(
        &config.workload,
        config.workload_sha256.parse()?,
        1024 * 1024,
    )?)?;
    let mut request: SoftwareInferenceRequestV1 =
        serde_json::from_value(workload["episodes"][1]["public_request"].clone())?;
    request.request_id = "native-observed-risk-next-1".into();
    let predictor = config.predictor()?;
    let prediction =
        predictor.predict_in_new_directory(request, &config.output.join("next-live-perception"))?;
    let result =
        score_cold_observed_goal_error_v1(&config.output.join("fit"), completion, &prediction)?;
    let candidate =
        recover_observed_goal_error_candidate_v1(&config.output.join("fit"), completion)?;
    assert_eq!(
        result["candidate_parameters_sha256"],
        first["research"]["candidate_parameters_sha256"]
    );
    assert_eq!(prediction.cost().forward_passes, 2);
    assert!(
        result["predictions"]
            .as_array()
            .ok_or("next scores missing")?
            .iter()
            .any(|p| p["actual_numerical_change"]
                .as_f64()
                .is_some_and(|v| v != 0.0))
    );
    assert_eq!(result["authority"], "NO_ADOPTION");
    assert_eq!(result["executed_next_programs"], 0);
    let original = std::fs::read(config.output.join("fit/completion.json"))?;
    assert_eq!(Digest32::of_bytes(&original), completion);
    let report = serde_json::json!({"schema":"hepta.actual-observed-goal-cold-next-process.v1","pid":std::process::id(),
        "parent_pid":first["pid"],"fresh_process":true,"actual_new_feature_forwards":2,"actual_new_program_executions":0,
        "all_parameters_recovered_from_original_f64le":true,"generation":candidate.model().generation(),
        "candidate_numerical_sha256":candidate.model().numerical_digest().to_string(),"score_receipt":result,
        "original_completion_unchanged":true,"authority":"NO_ADOPTION","independent_qualification_cases":0});
    write_new(
        &config.output.join("ACTUAL_COLD_NEXT_RESULT.json"),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires original pinned model assets; performs four actual model forwards, one program and a real cold process"]
async fn actual_registered_program_feedback_and_cold_next_scores() -> TestResult {
    let config_path = std::env::var("HEPTA_OBSERVED_GOAL_LIVE_CONFIG")?;
    let config_bytes = std::fs::read(&config_path)?;
    let config: HostInputs = serde_json::from_slice(&config_bytes)?;
    if std::env::var_os("HEPTA_OBSERVED_GOAL_COLD_PHASE").as_deref()
        == Some(std::ffi::OsStr::new("1"))
    {
        return cold_next_source(&config);
    }
    if !config.output.is_absolute() {
        return Err("explicit new actual experiment directory required".into());
    }
    std::fs::create_dir(&config.output)?;
    let checkpoint = read_pinned(
        &config.checkpoint,
        config.checkpoint_sha256.parse()?,
        1024 * 1024,
    )?;
    let parent = ObservedGoalErrorModelV1::from_frozen_readout(
        &checkpoint,
        config.checkpoint_sha256.parse()?,
        config.readout_sha256.parse()?,
    )?;
    let realm = Realm::new_retained(&config.output.join("realm"), &parent).await?;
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
            run_id: "native-observed-risk-actual-0".into(),
            episode_id: "registered-software/0".into(),
            objective: digest("observed-test-objective"),
            workload: config.workload_sha256.parse()?,
            sources: config.sources()?,
        },
        &parent,
    )?);
    let update = ObservedGoalErrorUpdatePlanV1 {
        steps: 1,
        learning_rate: 0.00001,
        parent_anchor_l2: 0.01,
        maximum_elapsed_micros: 10_000_000,
    };
    let protocol = serde_json::json!({"schema":"hepta.actual-observed-program-development-protocol.v1",
        "host_inputs_sha256":Digest32::of_bytes(&config_bytes).to_string(),"controller_plan_sha256":plan.source_digest().to_string(),
        "initial_readout_sha256":config.readout_sha256,"parent_model_sha256":parent.digest()?.to_string(),
        "parent_numerical_sha256":parent.numerical_digest().to_string(),"update":update,
        "actual_perception_operations_planned":4,"actual_selected_programs_planned":1,
        "next_programs_executed":0,"new_independent_qualification_cases":0,"authority":"NO_ADOPTION",
        "scope":"explicit operator-authorized fixed registered left program; not the failed learned selector",
        "source_disclosure":"controlled previously registered fixtures; no claim of previously unexposed independent evaluation"});
    write_new(
        &config.output.join("PROTOCOL.json"),
        &serde_json::to_vec_pretty(&protocol)?,
    )?;
    write_new(
        &config.output.join("CONTROLLER_PLAN.json"),
        plan.source_bytes(),
    )?;
    write_new(&config.output.join("HOST_INPUTS.json"), &config_bytes)?;
    File::open(&config.output)?.sync_all()?;
    let feedback = Arc::new(ObservedGoalErrorFeedbackConsumerV1::new(
        ObservedGoalErrorFeedbackConfigV1 {
            run_id: plan.request().request_id.clone(),
            parent: parent.clone(),
            original_checkpoint: checkpoint,
            freeze: DatasetFreezePlanV2 {
                snapshot_id: id("actual-observed-risk-snapshot"),
                objective_digest: digest("observed-test-objective"),
                inclusion_policy_digest: Digest32::of_bytes(model::RECIPE.as_bytes()),
            },
            update,
            attempt: ObservedGoalErrorTrainingAttemptV1 {
                attempt_id: "actual-observed-risk-fit".into(),
                model_lease_id: "actual-observed-risk-fit-lease".into(),
                directory: config.output.join("fit"),
                lease_lifetime_ms: 30_000,
                replay_budget: SharedReplayConsumerBudgetV1 {
                    maximum_content_bytes: 4 * 1024 * 1024,
                    maximum_elapsed_micros: 10_000_000,
                },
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
    let predictor = config.predictor()?;
    let prediction = predictor.predict_in_new_directory(
        plan.request().clone(),
        &config.output.join("initial-live-perception"),
    )?;
    assert_eq!(prediction.cost().forward_passes, 2);
    let semantic = prediction.source_digest();
    let perception_cost = serde_json::json!({"forwards":prediction.cost().forward_passes,"prompt_tokens":prediction.cost().input_tokens,
        "process_elapsed_nanos":prediction.process_elapsed_nanos()});
    let (authority, issuer) = development_final_use(&realm, plan.clone(), semantic)?;
    let authority_observer = authority.clone();
    let issuer_observer = issuer.clone();
    let controller = RegisteredVerificationControllerV1::new(
        plan.clone(),
        realm.signer(LearningEvidenceRoleV1::Generator)?,
        outcomes.clone(),
        authority,
        issuer,
        feedback.clone(),
    )?;
    let mut result = controller.execute_once(prediction).await?;
    result["pid"] = serde_json::json!(std::process::id());
    result["initial_perception_cost"] = perception_cost;
    write_new(
        &config.output.join("ACTUAL_OBSERVED_RISK_RESULT.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    assert_eq!(result["research"]["status"], "research_completed");
    assert!(result["research"]["source_postcheck_error"].is_null());
    assert_eq!(result["research"]["measured"]["observed_programs"], 1);
    assert_eq!(
        result["research"]["measured"]["fabricated_counterfactual_targets"],
        0
    );
    let measured = &result["research"]["measured"];
    assert!(
        measured["coefficient_l2_change"]
            .as_f64()
            .is_some_and(|v| v > 0.0)
    );
    let after = measured["candidate_observed_log_loss"]
        .as_f64()
        .ok_or("measured candidate loss absent")?;
    let before_loss = measured["parent_observed_log_loss"]
        .as_f64()
        .ok_or("measured parent loss absent")?;
    assert!(after < before_loss);
    let report_path = config.output.join("ACTUAL_OBSERVED_RISK_RESULT.json");
    let before = std::fs::read(&report_path)?;
    let actual_recovered = predictor.recover_completed(
        plan.request().clone(),
        &config.output.join("initial-live-perception"),
    )?;
    assert!(controller.execute_once(actual_recovered).await.is_err());
    assert_eq!(before, std::fs::read(report_path)?);
    let actor = config.output.join("actor-attempts").join(
        result["request_sha256"]
            .as_str()
            .ok_or("actor request receipt absent")?,
    );
    let grant: codex_hepta_contracts::SignedFinalUseGrant =
        serde_json::from_slice(&std::fs::read(actor.join("signed-grant.json"))?)?;
    assert!(
        codex_hepta_contracts::claim_final_use(&authority_observer, &grant, &grant.grant.binding)
            .is_err()
    );
    let mut foreign = grant.grant.binding.clone();
    foreign.payload_sha256[0] ^= 1;
    assert!(issuer_observer.signed_grant(&foreign).is_err());
    let model_lease = realm
        .admin
        .read_lease("actual-observed-risk-fit-lease")?
        .ok_or("actual fit lease absent")?;
    realm.admin.revoke(
        "actual-observed-risk-fit-lease",
        /*expected_revision*/ 1,
        digest("actual post-fit research lease revocation").into_array(),
    )?;
    assert!(
        realm
            .admin
            .verifier()
            .verify_use(
                "actual-observed-risk-fit-lease",
                /*expected_revision*/ 1,
                &model_lease.lease.binding
            )
            .is_err()
    );
    write_new(
        &config.output.join("ACTUAL_AUTHORITY_NEGATIVES.json"),
        &serde_json::to_vec_pretty(&serde_json::json!({
        "schema":"hepta.actual-observed-risk-authority-negatives.v1","original_final_use_replay_refused":true,
        "substituted_program_issuer_request_refused":true,"same_controller_reexecution_refused":true,
        "actual_model_lease_revoked_before_cold_process":true,"new_fit_permission_after_revocation":false,
        "additional_actor_executions":0,"authority":"NO_ADOPTION"}))?,
    )?;
    let status=Command::new(std::env::current_exe()?).args(["--exact","observed_goal_error::live_tests::actual_registered_program_feedback_and_cold_next_scores","--ignored","--nocapture"])
        .env("HEPTA_OBSERVED_GOAL_LIVE_CONFIG",&config_path).env("HEPTA_OBSERVED_GOAL_COLD_PHASE","1")
        .stdin(Stdio::null()).stdout(Stdio::from(File::create(config.output.join("cold-process-stdout.log"))?))
        .stderr(Stdio::from(File::create(config.output.join("cold-process-stderr.log"))?)).status()?;
    write_new(
        &config.output.join("COLD_PROCESS_TERMINAL.json"),
        &serde_json::to_vec(
            &serde_json::json!({"exit_code":status.code(),"parent_pid":std::process::id()}),
        )?,
    )?;
    assert!(status.success());
    let cold: serde_json::Value = serde_json::from_slice(&std::fs::read(
        config.output.join("ACTUAL_COLD_NEXT_RESULT.json"),
    )?)?;
    assert_ne!(cold["pid"], result["pid"]);
    assert_eq!(
        cold["candidate_numerical_sha256"],
        result["research"]["candidate_parameters_sha256"]
    );
    drop(controller);
    drop(outcomes);
    drop(feedback);
    realm.close().await?;
    println!(
        "actual registered program -> original signed Outcome -> shared GoalError fit -> separate-process new-source scores; NO_ADOPTION"
    );
    Ok(())
}
