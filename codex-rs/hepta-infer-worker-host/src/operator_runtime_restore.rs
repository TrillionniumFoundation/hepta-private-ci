//! Explicit cold restoration of original owners and exact existing Replay uses.
//! No initializer, grant issuer, capture decoder, fit or adoption is called here.

use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingColdRouteV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

use super::operator_action_sample::OperatorResult;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::read_private_config;
use super::operator_runtime_config::OperatorConfigV1;
use super::operator_runtime_owners::OperatorLearningOwnersV1;
use super::operator_runtime_owners::reopen_operator_clock;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RestoreRequestV1 {
    schema: String,
    original_run_root: PathBuf,
    output_root: PathBuf,
    expected_original_config_sha256: String,
    expected_candidate_sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CustodyScopeV1 {
    schema: String,
    control_id: String,
    run_id: String,
    original_config_sha256: String,
    separate_custody_is_operator_assertion: bool,
    whole_host_rollback_protection: bool,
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
    let retained: CustodyScopeV1 =
        serde_json::from_slice(&custody.read_file("scope.json", 16_384)?)?;
    let original_digest = Digest32::of_bytes(original);
    if retained.schema != "hepta.operator.host-custody.v1"
        || retained.control_id != config.control_id
        || retained.run_id != config.run_id
        || retained.original_config_sha256 != original_digest.to_string()
        || !retained.separate_custody_is_operator_assertion
        || retained.whole_host_rollback_protection
    {
        return Err("original custody identity or explicit trust profile differs".into());
    }
    let expected_candidate: Digest32 = request.expected_candidate_sha256.parse()?;
    if expected_candidate.is_zero() {
        return Err("candidate content pin is empty".into());
    }
    let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(
        &data.read_file("original-route.json", 4 * 1_048_576)?,
    )?;
    let witness = FileAnchorWitnessStore::open(
        custody.open_file("training.witness")?,
        JournalScope {
            scope_digest: original_digest,
            objective_digest: config.profile.objective_class_digest.parse()?,
        },
        Generation::new(1)?,
        2,
    )?;
    let mut journal = CellHeadSourceSetTrainingJournalV1::open(
        data.open_file("training.journal")?,
        witness,
        route.owners,
    )?;
    let (inputs, rows, candidate, policy_ids, use_digest) =
        journal.with_completed_readback(&route.request, |usage, completion| {
            let policies = usage
                .owners()
                .sources
                .iter()
                .map(|source| {
                    if source.owner_id.as_str() != config.agent_id {
                        return Err("original Replay source owner differs".into());
                    }
                    Sha256Digest::parse(source.authorization_id.as_str()).map_err(Into::into)
                })
                .collect::<OperatorResult<Vec<_>>>()?;
            Ok::<_, Box<dyn std::error::Error + Send + Sync>>((
                usage.inputs().clone(),
                usage.source_rows_view()?,
                completion
                    .artifact
                    .clone()
                    .ok_or("original completion has no candidate")?,
                policies,
                usage.digest(),
            ))
        })??;
    let scope = CellScopeV1 {
        agent_id: StableId::new(&config.agent_id)?,
        cell_id: StableId::new(&config.cell_id)?,
        run_id: StableId::new(&config.run_id)?,
        principal_digest: Digest32::of_bytes(config.control_id.as_bytes()),
    };
    if inputs.request.scope != scope || inputs.request.proposal_id.as_str() != config.run_id {
        return Err("original journal scope differs from frozen configuration".into());
    }
    let parent_bytes = data.read_file("parent-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?;
    let candidate_bytes =
        data.read_file("candidate-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?;
    if parent_bytes != inputs.parent.to_bytes()?
        || candidate_bytes != candidate.to_bytes()?
        || Digest32::of_bytes(&candidate_bytes) != expected_candidate
    {
        return Err("original journal parent or candidate content pin differs".into());
    }
    // Derive the exact profile around the authenticated journal parent. Do not
    // reset a continued lineage to a newly constructed generation-one model.
    let profile = CalibratedCellActivationProfileV1::new(config.profile()?)?;
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &parent_bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&parent_bytes),
            source_profile_digest: profile.source_profile_digest(),
            source_input_width: 14,
            candidate_ids: config.profile()?.candidate_ids.to_vec(),
        },
    )?
    .binding()
    .clone();
    if binding != inputs.binding
        || inputs.parent.head().encoder_digest()
            != profile
                .encoder_owner(inputs.parent.head().generation())?
                .encoder_digest()
    {
        return Err("original source profile or ordered action identity differs".into());
    }
    let target = CellHeadMemoryReplayTargetV1::new(&inputs.parent, &inputs.binding, &scope)?;
    let clock = reopen_operator_clock(config, custody)?;
    let owners = OperatorLearningOwnersV1::open_existing(
        config,
        data,
        custody,
        clock,
        &inputs.parent,
        &inputs.binding,
        &scope,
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
