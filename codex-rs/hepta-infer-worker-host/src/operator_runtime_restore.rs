//! Explicit cold restoration of original owners and exact existing Replay uses.
//! No initializer, grant issuer, capture decoder, fit or adoption is called here.

use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

use super::operator_action_sample::OperatorResult;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::read_private_config;
use super::operator_runtime_config::OperatorConfigV1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RestoreRequestV1 {
    schema: String,
    original_run_root: PathBuf,
    output_root: PathBuf,
    expected_original_config_sha256: String,
    expected_candidate_sha256: String,
}

pub(crate) async fn verify(path: &Path) -> OperatorResult<Value> {
    let started = Instant::now();
    let bytes = read_private_config(path)?;
    let request: RestoreRequestV1 = serde_json::from_slice(&bytes)?;
    if request.schema != "hepta.operator.current-source-restore.v1"
        || !request.original_run_root.is_absolute()
        || !request.output_root.is_absolute()
        || request.original_run_root.starts_with(&request.output_root)
        || request.output_root.starts_with(&request.original_run_root)
    {
        return Err("invalid isolated original-source restore request".into());
    }
    let data = PrivateOperatorDirectoryV1::open_existing(&request.original_run_root)?;
    let original = data.read_file("original-config.json", 1_048_576)?;
    let pin: Digest32 = request.expected_original_config_sha256.parse()?;
    if pin.is_zero() || Digest32::of_bytes(&original) != pin {
        return Err("original configuration pin differs".into());
    }
    let config: OperatorConfigV1 = serde_json::from_slice(&original)?;
    config.native()?;
    if data.path() != config.run_root {
        return Err("original run was relocated; no authority is reconstructed".into());
    }
    let custody = PrivateOperatorDirectoryV1::open_existing(&config.custody_root)?;
    for original_root in [data.path(), custody.path()] {
        if request.output_root.starts_with(original_root)
            || original_root.starts_with(&request.output_root)
        {
            return Err("restore output overlaps original data or authority custody".into());
        }
    }
    PrivateOperatorDirectoryV1::open_existing(
        request
            .output_root
            .parent()
            .ok_or("restore output parent")?,
    )?;
    let output = PrivateOperatorDirectoryV1::create(&request.output_root)?;
    output.write_new("original-request.json", &bytes)?;
    let result = verify_original(&request, &config, &original, &data, &custody, &output).await;
    let report = match &result {
        Ok(value) => value.clone(),
        Err(error) => json!({
            "schema":"hepta.operator.current-source-restore.result.v1",
            "status":"refused_or_unknown", "error":error.to_string(),
            "automatic_retry":false, "owner_initialized":false,
            "grant_issued_or_renewed":false, "provider_calls":0, "training_calls":0,
            "candidate_adopted":false, "pouw":false
        }),
    };
    output.write_new("result.json", &serde_json::to_vec(&json!({
        "result":report,
        "whole_through_boundary_receipt_elapsed_nanos":started.elapsed().as_nanos().to_string(),
        "time_scope":"entry through original state reads and boundary receipt; excludes final result write"
    }))?)?;
    result
}

async fn verify_original(
    request: &RestoreRequestV1,
    config: &OperatorConfigV1,
    original: &[u8],
    data: &PrivateOperatorDirectoryV1,
    custody: &PrivateOperatorDirectoryV1,
    output: &PrivateOperatorDirectoryV1,
) -> OperatorResult<Value> {
    let original_digest = Digest32::of_bytes(original);
    let expected_candidate: Digest32 = request.expected_candidate_sha256.parse()?;
    let super::operator_original_training::OriginalOperatorTrainingV1 {
        route,
        mut journal,
        rows,
        candidate,
        policy_ids,
        use_digest,
        target,
        owners,
        ..
    } = super::operator_original_training::OriginalOperatorTrainingV1::open(
        config,
        original,
        data,
        custody,
        expected_candidate,
    )
    .await?;
    let result: OperatorResult<Value> = async {
        let registry_before = owners.registry.frontier()?;
        let memory_before = owners.memory.current_anchor().await?;
        let actual = owners.memory.read_current_replay_uses(
            &owners.consumer, &target, &policy_ids,
        ).await?;
        let boundary = owners.memory.with_replay(
            &owners.consumer, &target, &rows, &actual,
            SharedReplayConsumerBudgetV1 {
                // These exact original operator budgets are also committed in
                // each source frontier. Altering them is not a renewal route.
                maximum_content_bytes: 4 * 1_048_576,
                maximum_elapsed_micros: 10_000_000,
            },
            |entry| journal.with_completed_readback(&route.request, |usage, completion| {
                entry.require_training_use(usage)?;
                if usage.digest() != use_digest
                    || completion.artifact.as_ref() != Some(&candidate)
                {
                    return Err(CellHeadTrainingErrorV1::ContextMismatch);
                }
                Ok(())
            })?,
        ).await?;
        // Retain both independently returned boundaries before refusing.
        output.write_new("current-source-boundary.json", &serde_json::to_vec(&json!({
            "callback":format!("{:?}",boundary.outcome),
            "memory_postcheck":format!("{:?}",boundary.source_postcheck),
            "original_use_digest":use_digest.to_string(),
            "actual_policy_ids":actual.iter().map(|u|u.policy_id().as_str()).collect::<Vec<_>>(),
            "actual_policy_revisions":actual.iter().map(codex_hepta_memory::SharedExperienceUseV1::policy_revision).collect::<Vec<_>>(),
            "actual_policy_expiries_unix_seconds":actual.iter().map(codex_hepta_memory::SharedExperienceUseV1::expires_at_unix_seconds).collect::<Vec<_>>()
        }))?)?;
        boundary.outcome?;
        boundary.source_postcheck?;
        let registry_after = owners.registry.frontier()?;
        let memory_after = owners.memory.current_anchor().await?;
        if registry_before != registry_after || memory_before != memory_after {
            return Err("read-only restoration changed registry or Memory current anchor".into());
        }
        data.check()?; custody.check()?;
        Ok(json!({
            "schema":"hepta.operator.current-source-restore.result.v1",
            "status":"original_source_current_at_boundary",
            "original_config_sha256":original_digest.to_string(),
            "candidate_sha256":expected_candidate.to_string(),
            "generation":candidate.head().generation().get(),
            "actual_grants":actual.len(), "registry_frontier_unchanged":true,
            "memory_current_anchor_unchanged":true,
            "owner_initialized":false, "grant_issued_or_renewed":false,
            "provider_calls":0, "training_calls":0, "candidate_adopted":false,
            "current_parent_artifact_verified":false, "pouw":false,
            "scope":"historical observation after this bounded source callback; not a transferable use capability"
        }))
    }.await;
    owners.close().await;
    result
}
