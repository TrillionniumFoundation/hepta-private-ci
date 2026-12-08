//! Explicit host administration and exact original source/model admission.
//! Completed research candidates remain NO_ADOPTION, including after reload.

use super::fit;
use super::model::ObservedGoalErrorModelV1;
use super::model::ObservedGoalErrorUpdatePlanV1;
use super::model::RECIPE;
use super::source::ObservedGoalErrorDatasetV1;
use super::storage::ObservedGoalErrorCandidateV1;
use super::storage::persist_candidate;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::write_new;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;
use std::time::Instant;

fn implementation_digest() -> Digest32 {
    Digest32::of_parts(&[
        include_bytes!("observed_goal_error_training.rs"),
        include_bytes!("observed_goal_error_fit.rs"),
        include_bytes!("observed_goal_error_model.rs"),
        include_bytes!("observed_goal_error_storage.rs"),
    ])
}

pub struct ObservedGoalErrorTrainingAttemptV1 {
    pub attempt_id: String,
    pub model_lease_id: String,
    pub directory: PathBuf,
    pub lease_lifetime_ms: u64,
    pub replay_budget: SharedReplayConsumerBudgetV1,
}

pub struct ObservedGoalErrorTrainingExecutionV1 {
    pub result:
        SharedReplayConsumerOutcomeV1<SemanticPredictionResultV1<ObservedGoalErrorCandidateV1>>,
    pub elapsed_nanos: u128,
    pub preview_digest: Digest32,
}

/// The exact new parameter meaning that the existing Memory administrator must
/// have frozen in its current-cut lease. This does not widen an older scope.
pub fn observed_goal_error_parameter_scope_v1(
    parent: &ObservedGoalErrorModelV1,
) -> SemanticPredictionResultV1<String> {
    Ok(format!("observed-goal-error:{}", parent.digest()?))
}

/// The operator supplies the real registry administrator, never a model-owned
/// JSON claim. This creates an exact new operation lease after current source
/// preview, and gives only its verified token to bounded numerical work.
pub async fn train_observed_program_goal_error_v1(
    dataset: &ObservedGoalErrorDatasetV1,
    parent: &ObservedGoalErrorModelV1,
    plan: &ObservedGoalErrorUpdatePlanV1,
    consumer: &FederationConsumerAccess,
    model_admin: &AuthorityLeaseRegistry,
    attempt: ObservedGoalErrorTrainingAttemptV1,
) -> SemanticPredictionResultV1<ObservedGoalErrorTrainingExecutionV1> {
    let started = Instant::now();
    plan.validate()?;
    if dataset.parent_digest != parent.digest()?
        || consumer.agent_id() != dataset.owner.memory.owner_agent_id()
        || !attempt.directory.is_absolute()
        || !(1_000..=60_000).contains(&attempt.lease_lifetime_ms)
        || !crate::cell_semantic_wire::identifier(&attempt.attempt_id)
        || !crate::cell_semantic_wire::identifier(&attempt.model_lease_id)
        || model_admin.read_lease(&attempt.model_lease_id)?.is_some()
    {
        return Err(
            "exact original feedback owner, parent, or unused bounded attempt required".into(),
        );
    }
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: observed_goal_error_parameter_scope_v1(parent)?,
        artifact_consumer: consumer.agent_id().clone(),
    };
    // Existing attempts, including interrupted/UNKNOWN ones, never refit.
    std::fs::DirBuilder::new()
        .mode(0o700)
        .create(&attempt.directory)?;
    File::open(
        attempt
            .directory
            .parent()
            .ok_or("feedback attempt parent missing")?,
    )?
    .sync_all()?;
    let parent_bytes = serde_json::to_vec(parent)?;
    let parent_parameters = parent.parameter_bytes();
    let rows_bytes = serde_json::to_vec(&dataset.rows)?;
    let sources_bytes = serde_json::to_vec(&dataset.originals)?;
    let intent = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.observed-program-risk-training-intent.v1", "recipe":RECIPE,
        "training_code_sha256":implementation_digest().to_string(),
        "attempt_id":attempt.attempt_id, "parent_sha256":dataset.parent_digest.to_string(),
        "parent_parameters_sha256":Digest32::of_bytes(&parent_parameters).to_string(),
        "dataset_sha256":dataset.digest.to_string(), "ledger_dataset_sha256":dataset.frozen.snapshot.dataset_digest.to_string(),
        "original_checkpoint_sha256":parent.original_checkpoint()?.to_string(),
        "rows_sha256":Digest32::of_bytes(&rows_bytes).to_string(), "sources_sha256":Digest32::of_bytes(&sources_bytes).to_string(),
        "original_source_archive_sha256":Digest32::of_bytes(&dataset.original_source_archive).to_string(),
        "original_source_archive_bytes":dataset.original_source_archive.len(),
        "source_owner":consumer.agent_id().as_str(), "model_owner":model_admin.owner_id(),
        "model_lease_id":attempt.model_lease_id, "plan":plan,
        "replay_parameter_scope":observed_goal_error_parameter_scope_v1(parent)?,
        "maximum_source_bytes":attempt.replay_budget.maximum_content_bytes,
        "maximum_source_elapsed_micros":attempt.replay_budget.maximum_elapsed_micros,
        "source_preprocessing_elapsed_nanos":dataset.preprocessing_elapsed_nanos,
        "authority":"NO_ADOPTION", "unobserved_program_targets":"absent",
    }))?;
    for (name, bytes) in [
        ("parent.json", &parent_bytes),
        ("parent-parameters.f64le", &parent_parameters),
        ("rows.json", &rows_bytes),
        ("sources.json", &sources_bytes),
        ("original-sources.bin", &dataset.original_source_archive),
        ("original-checkpoint.json", &dataset.original_checkpoint),
        ("intent.json", &intent),
    ] {
        write_new(&attempt.directory.join(name), bytes)?;
    }
    File::open(&attempt.directory)?.sync_all()?;
    let now = dataset.owner.clock.now_unix_ms()?;
    let expires = i64::try_from(now / 1000)?
        .checked_add(120)
        .ok_or("feedback Replay expiry overflow")?;
    let mut uses = Vec::new();
    for original in &dataset.originals {
        uses.push(
            dataset
                .owner
                .memory
                .grant_shared_experience(
                    &dataset.owner.access,
                    &SharedExperienceGrantV1 {
                        memory_id: original.id.memory_id.clone(),
                        memory_revision: original.id.revision,
                        consumer: consumer.clone(),
                        purpose: purpose.clone(),
                        expires_at_unix_seconds: expires,
                    },
                    /*expected_revision*/ 0,
                )
                .await?,
        );
    }
    let preview = dataset.owner.memory.with_observed_goal_error_replay(dataset, consumer, &purpose, &uses,
        attempt.replay_budget, |entry, check| {
            check()?;
            Ok(serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.observed-program-risk-original-preview.v1", "intent_sha256":Digest32::of_bytes(&intent).to_string(),
                "sources":entry.sources().iter().map(|source| serde_json::json!({
                    "owner_id":source.usage().owner_id().as_str(), "policy_id":source.usage().policy_id().as_str(),
                    "policy_revision":source.usage().policy_revision(), "citations_sha256":source.citations_digest().as_str(),
                    "memory":source.usage().memory(),
                })).collect::<Vec<_>>(),
            }))?)
        }).await?;
    let preview_bytes = preview.outcome?;
    write_new(&attempt.directory.join("preview.json"), &preview_bytes)?;
    File::open(&attempt.directory)?.sync_all()?;
    preview.source_postcheck?;
    let preview_digest = Digest32::of_bytes(&preview_bytes);
    let binding = AuthorityLeaseBinding {
        principal_id: consumer.agent_id().to_string(),
        operation_class: "cell.observed-program-risk.fit.signed-f32.v1".into(),
        destination_id: "hepta.agentd.observed-goal-error-research-candidate.v1".into(),
        scope_sha256: Digest32::of_parts(&[
            RECIPE.as_bytes(),
            dataset.parent_digest.as_array(),
            dataset.digest.as_array(),
        ])
        .into_array(),
        payload_sha256: preview_digest.into_array(),
    };
    let issued = dataset.owner.clock.now_unix_ms()?;
    let lease = AuthorityLease {
        schema_version: 1,
        lease_id: attempt.model_lease_id.clone(),
        authority_epoch: model_admin.frontier()?.authority_epoch,
        revision: 1,
        binding: binding.clone(),
        issued_at_unix_ms: issued,
        expires_at_unix_ms: issued
            .checked_add(attempt.lease_lifetime_ms)
            .ok_or("feedback ModelUpdate expiry overflow")?,
    };
    model_admin.put_lease(lease.clone(), /*expected_revision*/ 0)?;
    write_new(
        &attempt.directory.join("model-lease.json"),
        &serde_json::to_vec(&lease)?,
    )?;
    File::open(&attempt.directory)?.sync_all()?;
    let verifier = model_admin.verifier();
    let result = dataset.owner.memory.with_observed_goal_error_replay(dataset, consumer, &purpose, &uses,
        attempt.replay_budget, |_entry, check| {
            check()?;
            let token = verifier.verify_use(&attempt.model_lease_id, /*expected_revision*/ 1, &binding)?;
            verifier.with_verified_use(token, &binding, || -> SemanticPredictionResultV1<_> {
                let check_model = || -> SemanticPredictionResultV1<()> {
                    check()?;
                    verifier.verify_use(&attempt.model_lease_id, /*expected_revision*/ 1, &binding)?;
                    Ok(())
                };
                check_model()?;
                write_new(&attempt.directory.join("admitted.json"), &serde_json::to_vec(&serde_json::json!({
                    "schema":"hepta.observed-program-risk-fit-admitted.v1", "preview_sha256":preview_digest.to_string(),
                    "model_lease_sha256":Digest32::of_bytes(&serde_json::to_vec(&lease)?).to_string(),
                    "authority":"NO_ADOPTION", "unknown_on_missing_completion":true,
                }))?)?;
                File::open(&attempt.directory)?.sync_all()?;
                let (candidate, measured) = fit::fit(parent, &dataset.rows, plan, &check_model)?;
                check_model()?;
                let publication = verifier.verify_use(&attempt.model_lease_id, /*expected_revision*/ 1, &binding)?;
                verifier.with_dispatch_boundary(publication, &binding, || {
                    persist_candidate(&attempt.directory, &intent, preview_digest, parent, candidate, measured)
                })?
            })?
        }).await?;
    Ok(ObservedGoalErrorTrainingExecutionV1 {
        result,
        elapsed_nanos: started.elapsed().as_nanos(),
        preview_digest,
    })
}
