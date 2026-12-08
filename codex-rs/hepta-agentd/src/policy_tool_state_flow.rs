//! Source preview and actual dispatch use the same existing owners twice.
//! No source lock crosses process preparation; every executed result survives
//! all outer postchecks without turning a later refusal into retry permission.
use super::*;
use crate::{HostCurrentCutMemoryV1, PolicyToolStageReadEvidenceV2};
use crate::cognitive_current_cut_host::HostCurrentReplaySourceEntryV1;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use crate::file_learning_custody::FrozenToolStateDatasetV1;
use crate::policy_tool_state_dataset::with_policy_tool_state_lineage_dataset_v1;
use crate::policy_tool_artifact_lineage::ToolArtifactLineageV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use std::cell::RefCell;
use codex_hepta_memory::{FederationConsumerAccess, SharedExperiencePurposeV1, SharedExperienceUseV1};
use serde_json::json;

pub(crate) struct PolicyToolStateSourcePlanV1<'a> {
    pub(crate) memory: &'a HostCurrentCutMemoryV1,
    pub(crate) consumer: &'a FederationConsumerAccess,
    pub(crate) purpose: &'a SharedExperiencePurposeV1,
    pub(crate) uses: &'a [SharedExperienceUseV1],
    pub(crate) artifact: &'a mut CurrentArtifactReplaySourceV1,
    pub(crate) lineage: &'a ToolArtifactLineageV1,
    pub(crate) artifact_owner: &'a RefCell<LearningArtifactOwnerService>,
    pub(crate) windows: &'a [&'a PolicyToolStageReadEvidenceV2],
    pub(crate) frozen: &'a FrozenToolStateDatasetV1,
}

pub(crate) struct ToolStateSourceOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) dataset_postcheck: Result<()>,
    pub(crate) artifact_postcheck: Result<()>,
    pub(crate) cost: Value,
}
pub(crate) fn with_tool_state_source_v1<T>(live: &HostCurrentReplaySourceEntryV1<'_>, artifact: &mut CurrentArtifactReplaySourceV1,
    lineage: &ToolArtifactLineageV1, owner: &RefCell<LearningArtifactOwnerService>, parameter_scope: &str,
    windows: &[&PolicyToolStageReadEvidenceV2], consume: impl FnOnce(&PolicyToolStateDatasetEntryV1<'_>) -> T) -> Result<ToolStateSourceOutcomeV1<T>> {
    let read = artifact.with_current_source(live, |entry| with_policy_tool_state_lineage_dataset_v1(entry, lineage, owner, parameter_scope, windows, consume))?;
    let data = read.outcome?;
    let cost = json!({"artifact":read.cost,"dataset_admission_nanos":data.source_admission_nanos,"dataset_callback_nanos":data.callback_scope_nanos});
    Ok(ToolStateSourceOutcomeV1 { outcome:data.outcome, dataset_postcheck:data.source_postcheck,
        artifact_postcheck:read.source_postcheck.map_err(Into::into), cost })
}

pub(crate) async fn update_policy_tool_state_v1(
    source: PolicyToolStateSourcePlanV1<'_>, config: &PolicyToolStateProcessConfigV1,
    identity: &PolicyToolStateIdentityV1, mode: PolicyToolStateModeV1, admin: &AuthorityLeaseRegistry,
    clock: &HostAnchoredAuthorityClockV1, attempt: LearningModelAttemptV1,
) -> Result<CapturedPolicyToolStateAttemptV1> {
    let PolicyToolStateSourcePlanV1 { memory, consumer, purpose, uses, artifact, lineage, artifact_owner, windows, frozen } = source;
    let started = std::time::Instant::now();
    let operation = attempt.transaction_id.clone();
    let budget = attempt.replay_budget;
    let preview = memory.with_current_replay_sources_v1(consumer, purpose, uses, budget, |live| {
        with_tool_state_source_v1(live, artifact, lineage, artifact_owner, identity.parameter_scope(), windows, |entry| {
            frozen.with_current(entry, |live| PolicyToolStateUpdatePreviewV1::from_current(entry, live, config, operation.clone(), identity, mode))
        })
    }).await?;
    preview.source_postcheck?;
    let preview = preview.outcome?;
    preview.dataset_postcheck?; preview.artifact_postcheck?;
    let frozen_preview = preview.outcome?;
    frozen_preview.source_and_role_postcheck?;
    let preview_cost = json!({"scope":preview.cost,"roles_admission_nanos":frozen_preview.admission_elapsed_nanos,
        "roles_callback_nanos":frozen_preview.callback_elapsed_nanos,"roles_current_calls":frozen_preview.current_check_calls,
        "roles_current_nanos":frozen_preview.current_check_elapsed_nanos,"full_preview_nanos":started.elapsed().as_nanos()});
    let prepared = PreparedPolicyToolStateDispatchV1::prepare(frozen_preview.outcome?, config, admin, clock, attempt, started)?;
    let output = memory.with_current_replay_sources_v1(consumer, purpose, uses, budget, |live| {
        with_tool_state_source_v1(live, artifact, lineage, artifact_owner, identity.parameter_scope(), windows, |entry| {
            frozen.with_current(entry, |live| prepared.submit(entry, live))
        })
    }).await?;
    let source = output.outcome?;
    let roles = source.outcome?;
    let cost = json!({"preview":preview_cost,"execution_scope":source.cost,"roles_admission_nanos":roles.admission_elapsed_nanos,
        "roles_callback_nanos":roles.callback_elapsed_nanos,"roles_current_calls":roles.current_check_calls,
        "roles_current_nanos":roles.current_check_elapsed_nanos,"timing_scope":"nested actual durations; overlapping fields must not be added"});
    Ok(roles.outcome?.finish(ToolStatePostchecksV1 { roles:roles.source_and_role_postcheck,
        dataset:source.dataset_postcheck, artifact:source.artifact_postcheck, memory:output.source_postcheck.map_err(Into::into) }, cost))
}
