//! Tool-state data and the shared original ModelUpdate/worker boundary.
//! Current typed source and independently frozen Dataset must meet at dispatch.
use crate::SemanticPredictionResultV1 as Result;
use crate::file_learning_custody::FrozenToolStateDatasetEntryV1;
use crate::learning_model_dispatch::{LearningModelAttemptV1, PreparedLearningModelV1, RegisteredLearningUpdateV1};
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_dataset::PolicyToolStateDatasetEntryV1;
use crate::policy_tool_state_process::{CapturedPolicyToolStateUpdateV1, PolicyToolStateProcessConfigV1, PreparedPolicyToolStateWorkerV1};
use crate::policy_tool_state_request::{PolicyToolStateModeV1, PolicyToolStateRequestV1};
use codex_hepta_contracts::{AuthorityClock, HostAnchoredAuthorityClockV1};
use codex_hepta_contracts::authority_lease::{AuthorityLease, AuthorityLeaseRegistry};
use codex_hepta_types::{Digest32, StableId};
use serde_json::Value;
use std::path::PathBuf;

#[path = "policy_tool_state_flow.rs"]
mod flow;
pub(crate) use flow::{PolicyToolStateSourcePlanV1, update_policy_tool_state_v1, with_tool_state_source_v1};
#[path = "policy_tool_state_artifact.rs"]
mod artifact;
pub(crate) use artifact::{PolicyToolStateArtifactMaterialV1, PROFILE as POLICY_TOOL_STATE_ARTIFACT_PROFILE};

/// A past preview, never current authority. It can stage a waiting process;
/// actual stdin requires a new opaque source/freeze entry inside submit.
pub(crate) struct PolicyToolStateUpdatePreviewV1<'a> {
    identity: &'a PolicyToolStateIdentityV1,
    operation: StableId,
    mode: PolicyToolStateModeV1,
    request: PolicyToolStateRequestV1,
    descriptor: Vec<u8>,
    dataset: Digest32,
    principal: String,
}
impl<'a> PolicyToolStateUpdatePreviewV1<'a> {
    pub(crate) fn from_current(source: &PolicyToolStateDatasetEntryV1<'_>, frozen: &FrozenToolStateDatasetEntryV1<'_>,
        config: &PolicyToolStateProcessConfigV1, operation: StableId, identity: &'a PolicyToolStateIdentityV1, mode: PolicyToolStateModeV1) -> Result<Self> {
        frozen.check_current()?;
        let request = source.request(config, &operation, identity, mode)?;
        if request.proposal_digest() != frozen.proposal_digest() || request.parameter_scope() != frozen.parameter_scope() {
            return Err("complete live request differs from its independently frozen proposal".into());
        }
        let proposal: Value = serde_json::from_slice(source.signing_payload())?;
        let owners = proposal["sources"].as_array().ok_or("complete owner source list")?.iter()
            .map(|s| Ok(s["owner"].as_str().ok_or("actual source owner")?.to_owned())).collect::<Result<std::collections::BTreeSet<_>>>()?;
        if owners.len() != 1 { return Err("one original current Memory owner required".into()); }
        let principal = owners.into_iter().next().ok_or("original Memory owner missing")?;
        source.check_current()?; frozen.check_current()?;
        Ok(Self { identity, operation, mode, request, descriptor:frozen.descriptor_bytes().to_vec(), dataset:frozen.digest(), principal })
    }
    pub(crate) fn request(&self) -> &PolicyToolStateRequestV1 { &self.request }
    pub(crate) fn descriptor_bytes(&self) -> &[u8] { &self.descriptor }
    pub(crate) fn dataset_digest(&self) -> Digest32 { self.dataset }
}

pub(crate) struct PreparedPolicyToolStateDispatchV1<'a> {
    config: &'a PolicyToolStateProcessConfigV1,
    preview: PolicyToolStateUpdatePreviewV1<'a>,
    worker: PreparedPolicyToolStateWorkerV1<'a>,
    model: PreparedLearningModelV1,
    directory: PathBuf,
    started: std::time::Instant,
}
pub(crate) struct PolicyToolStateDispatchOutcomeV1 {
    process: Result<CapturedPolicyToolStateUpdateV1>,
    model_postcheck: Result<()>,
    preview_request: PolicyToolStateRequestV1,
    descriptor: Vec<u8>,
    dataset: Digest32,
    lease: AuthorityLease,
    admitted: Vec<u8>,
    directory: PathBuf,
    started: std::time::Instant,
}
impl<'a> PreparedPolicyToolStateDispatchV1<'a> {
    pub(crate) fn prepare(preview: PolicyToolStateUpdatePreviewV1<'a>, config: &'a PolicyToolStateProcessConfigV1,
        admin: &AuthorityLeaseRegistry, clock: &HostAnchoredAuthorityClockV1, attempt: LearningModelAttemptV1,
        started: std::time::Instant) -> Result<Self> {
        if attempt.transaction_id != preview.operation { return Err("original tool operation differs from its actual attempt".into()); }
        let model = PreparedLearningModelV1::prepare(RegisteredLearningUpdateV1::tool_state(&preview)?, &preview.principal,
            || Ok(clock.now_unix_ms()?), admin, &attempt, config.common().maximum_elapsed)?;
        // No Memory/Artifact live scope is held when this waiting child starts.
        let worker = PreparedPolicyToolStateWorkerV1::prepare(config, &attempt.directory.join("worker"))?;
        Ok(Self { config, preview, worker, model, directory:attempt.directory, started })
    }
    pub(crate) fn submit(self, source: &PolicyToolStateDatasetEntryV1<'_>, frozen: &FrozenToolStateDatasetEntryV1<'_>) -> Result<PolicyToolStateDispatchOutcomeV1> {
        let Self { config, preview, worker, model, directory, started } = self;
        let actual = PolicyToolStateUpdatePreviewV1::from_current(source, frozen, config, preview.operation.clone(), preview.identity, preview.mode)?;
        if actual.request.bytes() != preview.request.bytes() || actual.descriptor != preview.descriptor
            || actual.dataset != preview.dataset || actual.principal != preview.principal {
            return Err("actual Tool stdin or complete frozen Dataset changed from its ModelUpdate grant".into());
        }
        let current = || -> Result<()> { source.check_current()?; frozen.check_current() };
        let admitted = model.admit(&current)?;
        let process = worker.submit(actual.request.bytes(), || model.check(&current));
        let model_postcheck = model.verify();
        Ok(PolicyToolStateDispatchOutcomeV1 { process, model_postcheck, preview_request:preview.request,
            descriptor:preview.descriptor, dataset:preview.dataset, lease:model.lease().clone(), admitted, directory, started })
    }
}

/// Only the real outer source orchestration finishes this capture. Every failed
/// postcheck remains alongside original executed bytes and cannot earn adoption.
pub(crate) struct CapturedPolicyToolStateAttemptV1 {
    process: Result<CapturedPolicyToolStateUpdateV1>,
    model_postcheck: Result<()>,
    checks: ToolStatePostchecksV1,
    actual_elapsed_nanos: u128,
    scope_cost: Value,
    request: PolicyToolStateRequestV1,
    descriptor: Vec<u8>,
    dataset: Digest32,
    lease: AuthorityLease,
    admitted: Vec<u8>,
    directory: PathBuf,
    process_digest: Option<Digest32>,
}
struct ToolStatePostchecksV1 {
    roles: Result<()>,
    dataset: Result<()>,
    artifact: Result<()>,
    memory: Result<()>,
}
pub(crate) fn original_bytes_digest(p: &crate::event_memory_process::CapturedEventMemoryUpdateV1) -> Digest32 {
    let mut bytes = b"hepta.conditional-tool-state-actual-process.v1".to_vec();
    for part in [&p.request, &p.stdout, &p.stderr, &p.terminal, &p.preparation] {
        bytes.extend_from_slice(&(part.len() as u64).to_le_bytes()); bytes.extend_from_slice(part);
    }
    Digest32::of_bytes(&bytes)
}
impl CapturedPolicyToolStateAttemptV1 {
    pub(crate) fn original_process(&self) -> Result<&CapturedPolicyToolStateUpdateV1> {
        let process = self.process.as_ref().map_err(|e| format!("original Tool process capture failed: {e}"))?;
        if self.process_digest != Some(original_bytes_digest(process.original())) { return Err("original process changed after actual ModelUpdate return".into()); }
        Ok(process)
    }
    pub(crate) fn checked_completion(&self, config: &PolicyToolStateProcessConfigV1) -> Result<crate::policy_tool_state_completed::CompletedPolicyToolStateUpdateV1> {
        for (name, value) in [("model", &self.model_postcheck), ("roles", &self.checks.roles),
            ("dataset", &self.checks.dataset), ("artifact", &self.checks.artifact), ("memory", &self.checks.memory)] {
            if let Err(error) = value { return Err(format!("original {name} postcheck failed; executed output is retained without candidate eligibility: {error}").into()); }
        }
        self.original_process()?.completed(config, &self.request)
    }
    pub(crate) fn report(&self) -> Value {
        let check = |value: &Result<()>| value.as_ref().map(|_| serde_json::json!({"status":"PASSED"}))
            .unwrap_or_else(|error| serde_json::json!({"status":"FAILED","error":error.to_string()}));
        serde_json::json!({"schema":"hepta.captured-tool-state-model-update.v1","dataset_sha256":self.dataset.to_string(),
            "request_sha256":self.request.digest().to_string(),"process_sha256":self.process_digest.map(|d|d.to_string()),
            "capture_error":self.process.as_ref().err().map(ToString::to_string),"actual_elapsed_nanos":self.actual_elapsed_nanos,
            "scope_cost":self.scope_cost,"postchecks":{"model":check(&self.model_postcheck),"roles":check(&self.checks.roles),
                "dataset":check(&self.checks.dataset),"artifact":check(&self.checks.artifact),"memory":check(&self.checks.memory)},
            "independent_goal_error_labels":0,"independent_science_n":0,"adoption":"NO_ADOPTION","retry_authorized":false})
    }
}
impl PolicyToolStateDispatchOutcomeV1 {
    fn finish(self, checks: ToolStatePostchecksV1, scope_cost: Value) -> CapturedPolicyToolStateAttemptV1 {
        let process_digest = self.process.as_ref().ok().map(|process| original_bytes_digest(process.original()));
        CapturedPolicyToolStateAttemptV1 { process:self.process, model_postcheck:self.model_postcheck,
            checks, actual_elapsed_nanos:self.started.elapsed().as_nanos(), scope_cost,
            request:self.preview_request, descriptor:self.descriptor, dataset:self.dataset, lease:self.lease,
            admitted:self.admitted, directory:self.directory, process_digest }
    }
}
