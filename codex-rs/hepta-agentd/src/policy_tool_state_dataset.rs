//! Conditional state Dataset proposals from real live Memory/Artifact sources.
//! Current read rights are not execution custody, independent GoalError labels,
//! DatasetSnapshotV3, a ModelUpdate lease, or permission to adopt an Artifact.
use crate::PolicyEligibleToolExposureV2;
use crate::PolicyToolStageReadEvidenceV2;
use crate::SemanticPredictionResultV1 as Result;
use crate::current_artifact_replay_source::CurrentArtifactReplayEntryV1;
use crate::policy_tool_artifact_lineage::ToolArtifactLineageV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_types::Digest32;
use serde_json::{Value, json};
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};

#[path="policy_tool_artifact_owner.rs"]
mod artifact_owner;
pub(crate) use artifact_owner::PolicyToolArtifactOwnerV1;

const MAX_BYTES: usize = 6 * 1024 * 1024;

/// Private construction keeps the actual original owner checks in this bounded
/// synchronous scope. Serialized proposal bytes cannot recreate this entry.
pub(crate) struct PolicyToolStateDatasetEntryV1<'a> {
    public_inputs: Vec<u8>,
    owner_proposal: Vec<u8>,
    prior_payload: &'a [u8],
    parameter_scope: &'a str,
    prior_lineage: Option<&'a ToolArtifactLineageV1>,
    current: &'a dyn Fn() -> Result<()>,
    memory_current: &'a dyn Fn() -> Result<u64>,
    immutable_time: &'a dyn Fn(u64) -> Result<()>,
}
impl PolicyToolStateDatasetEntryV1<'_> {
    /// Only complete public bodies and public window descriptors; no owner
    /// citation/receipt/attempt hashes, permissions, private config, or goals.
    pub(crate) fn public_inputs(&self) -> &[u8] { &self.public_inputs }
    /// Owner-only proposal for a later independent freeze, not signed evidence.
    pub(crate) fn signing_payload(&self) -> &[u8] { &self.owner_proposal }
    pub(crate) fn check_current(&self) -> Result<()> { (self.current)() }
    pub(crate) fn current_memory_unix_ms(&self) -> Result<u64> { (self.memory_current)() }
    pub(crate) fn recheck_immutable_time(&self, now: u64) -> Result<()> { (self.immutable_time)(now) }
    pub(crate) fn prior_payload(&self) -> &[u8] { self.prior_payload }
    pub(crate) fn parameter_scope(&self) -> &str { self.parameter_scope }
    pub(crate) fn require_artifact_lineage(&self) -> Result<()> {
        let lineage = self.prior_lineage.ok_or("full current Tool Artifact ancestry required before a learning request")?;
        if lineage.parameter_scope() != self.parameter_scope { return Err("Tool Artifact ancestry scope differs".into()); }
        self.check_current()
    }
}

/// A failed trailing check retains the original callback result and cost; it
/// must not be treated as proof that no computation ran or as retry authority.
pub(crate) struct PolicyToolStateDatasetOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) source_postcheck: Result<()>,
    pub(crate) proposal_digest: Digest32,
    pub(crate) source_admission_nanos: u128,
    pub(crate) callback_scope_nanos: u128,
}

/// Failed admission retains actual elapsed work, before any consumer is entered.
#[derive(Debug, thiserror::Error)]
#[error("conditional tool Dataset admission failed after {elapsed_nanos} ns: {source}")]
pub(crate) struct PolicyToolStateDatasetAdmissionErrorV1 {
    pub(crate) elapsed_nanos: u128,
    #[source]
    source: Box<dyn std::error::Error + Send + Sync>,
}

fn public_material(rows: &[Vec<u8>], windows: &[&PolicyToolStageReadEvidenceV2]) -> Result<Vec<u8>> {
    if !(1..=256).contains(&rows.len()) || windows.len() > 128 {
        return Err("bounded complete current tool source/window lists required".into());
    }
    let mut originals = BTreeMap::new();
    for raw in rows {
        let digest = Digest32::of_bytes(raw);
        PolicyEligibleToolExposureV2::from_original_bytes(raw, digest)?;
        if originals.insert(digest.to_string(), raw).is_some_and(|old| old != raw) {
            return Err("distinct complete source bytes cannot share one digest".into());
        }
    }
    let mut descriptors = BTreeSet::new();
    for window in windows {
        let pins = window.fact().public_body_sha256().map(|digest| digest.to_string());
        for (pin, raw) in pins.iter().zip(window.original_public_bytes()) {
            if originals.get(pin).copied() != Some(raw) {
                return Err("typed window must bind complete currently granted public bytes".into());
            }
        }
        if !descriptors.insert(pins) { return Err("duplicate window is not another state observation".into()); }
    }
    let value = json!({"schema":"hepta.conditional-tool-state-public-inputs.v1",
        "sources":originals.iter().map(|(digest,raw)| Ok(json!({"body_sha256":digest,"body_utf8":std::str::from_utf8(raw)?})))
            .collect::<Result<Vec<Value>>>()?,
        "stage_windows":descriptors.iter().map(|pins| json!({"schema":"hepta.public-stage-read-window.v1",
            "public_body_sha256":pins})).collect::<Vec<_>>()});
    let bytes = serde_json::to_vec(&value)?;
    if bytes.len() > MAX_BYTES { return Err("complete public source material exceeds the child input bound".into()); }
    Ok(bytes)
}

/// Build a read-only conditional-state proposal while the real protected-clock
/// Memory cut, SQLite writer exclusion, Replay grants and signed Artifact
/// CURRENT checks remain live. The Artifact payload is deliberately not sent to
/// the learner here: its state codec/ModelUpdate handoff is a separate owner gate.
pub(crate) fn with_policy_tool_state_dataset_v1<T>(
    source: &CurrentArtifactReplayEntryV1<'_>,
    parameter_scope: &str,
    windows: &[&PolicyToolStageReadEvidenceV2],
    consume: impl FnOnce(&PolicyToolStateDatasetEntryV1<'_>) -> T,
) -> Result<PolicyToolStateDatasetOutcomeV1<T>> {
    with_dataset(source, parameter_scope, windows, /*lineage*/ None, consume)
}

/// Learning uses this exact full-ancestry entry. The RefCell wraps the same
/// existing sole writer; each current check borrows it only for that check,
/// releasing it before a separately authorized publication can mutate it.
pub(crate) fn with_policy_tool_state_lineage_dataset_v1<T>(
    source: &CurrentArtifactReplayEntryV1<'_>, lineage: &ToolArtifactLineageV1,
    owner: PolicyToolArtifactOwnerV1<'_,'_>, parameter_scope: &str,
    windows: &[&PolicyToolStageReadEvidenceV2], consume: impl FnOnce(&PolicyToolStateDatasetEntryV1<'_>) -> T,
) -> Result<PolicyToolStateDatasetOutcomeV1<T>> {
    with_dataset(source, parameter_scope, windows, Some((lineage, owner)), consume)
}

fn with_dataset<T>(source: &CurrentArtifactReplayEntryV1<'_>, parameter_scope: &str,
    windows: &[&PolicyToolStageReadEvidenceV2], lineage: Option<(&ToolArtifactLineageV1, PolicyToolArtifactOwnerV1<'_,'_>)>,
    consume: impl FnOnce(&PolicyToolStateDatasetEntryV1<'_>) -> T,
) -> Result<PolicyToolStateDatasetOutcomeV1<T>> {
    let started = std::time::Instant::now();
    let current = || -> Result<()> {
        match lineage {
            Some((bound, owner)) => {
                if bound.parameter_scope() != parameter_scope { return Err("actual Tool ancestry scope differs".into()); }
                owner.check_current(source,bound)
            }
            None => source.check_current().map_err(Into::into),
        }
    };
    let (public_inputs, owner_proposal) = (|| -> Result<_> {
    current()?;
    if parameter_scope.is_empty() || parameter_scope.len() > 256 || source.spec().manifest.kind != ArtifactKind::Policy
        || !(1..=256).contains(&source.memory_sources().len()) {
        return Err("explicit bounded Replay state scope and actual Policy Artifact required".into());
    }
    let mut rows = Vec::new();
    let mut metadata = Vec::new();
    for evidence in source.memory_sources() {
        let usage = evidence.usage();
        let memory = usage.memory();
        let SharedExperiencePurposeV1::Replay { parameter_scope: actual, artifact_consumer } = usage.purpose()
            else { return Err("actual live Replay purpose required".into()); };
        if actual != parameter_scope { return Err("state source uses another parameter scope".into()); }
        rows.push(memory.content.as_bytes().to_vec());
        metadata.push(json!({"owner":usage.owner_id().as_str(),"policy_id":usage.policy_id().as_str(),
            "policy_revision":usage.policy_revision(),"consumer":usage.consumer().agent_id().as_str(),
            "consumer_workspace":usage.consumer().workspace_sha256().as_str(),
            "artifact_consumer":artifact_consumer.as_str(),"expires_at_unix_seconds":usage.expires_at_unix_seconds(),
            "source_support_sha256":usage.source_support_digest().as_str(),"citations_sha256":evidence.citations_digest().as_str(),
            "memory":memory}));
    }
    let public_inputs = public_material(&rows, windows)?;
    let spec = source.spec();
    let m = &spec.manifest;
    let r = spec.registry_receipt;
    let mut proposal = json!({"schema":"hepta.conditional-tool-state-dataset-proposal.v1",
        "target":"conditional_state_function_constraint","parameter_scope":parameter_scope,
        "source_origin":"content-bound-external-unanchored","native_execution_custody":false,
        "native_dataset_v3":false,"independent_goal_error_labels":0,"independent_science_n":0,
        "adoption_status":"NO_ADOPTION","public_inputs_sha256":Digest32::of_bytes(&public_inputs).to_string(),
        "complete_public_inputs_utf8":std::str::from_utf8(&public_inputs)?,"sources":metadata,
        "immutable_artifact_pin":{"registry":{"binding":r.binding.to_string(),"head_digest":r.head_digest.to_string(),
            "file_digest":r.file_digest.to_string(),"records":r.records,"encoded_bytes":r.encoded_bytes},
            "manifest":{"artifact_id":m.artifact_id.as_str(),"kind":"policy","generation":m.generation.get(),
                "predecessor_id":m.predecessor_id.as_ref().map(|id| id.as_str()),"content_digest":m.content_digest.to_string(),
                "objective_digest":m.objective_digest.to_string(),"support_digest":m.support_digest.to_string(),
                "producer_id":m.producer_id.as_str(),"compatibility_digest":m.compatibility_digest.to_string(),
                "encoded_size_bytes":m.encoded_size_bytes}},
        "statement_scope":"live read-only source proposal; no historical custody, independent goal label, frozen Dataset, model update or adoption"});
    if let Some((bound, _)) = lineage {
        proposal["schema"] = json!("hepta.conditional-tool-state-dataset-proposal.v2");
        proposal["complete_artifact_lineage_utf8"] = json!(std::str::from_utf8(bound.descriptor_bytes())?);
    }
    let owner_proposal = serde_json::to_vec(&proposal)?;
    if owner_proposal.len() > MAX_BYTES { return Err("complete owner Dataset proposal exceeds its bound".into()); }
    current()?;
    Ok((public_inputs, owner_proposal))
    })().map_err(|source| PolicyToolStateDatasetAdmissionErrorV1 { elapsed_nanos:started.elapsed().as_nanos(), source })?;
    let memory_current = || source.current_memory_unix_ms().map_err(Into::into);
    let immutable_time = |now| -> Result<()> {
        source.recheck_memory_time(now)?;
        if let Some((bound, _)) = lineage { bound.recheck_observed_time(now / 1000)?; }
        Ok(())
    };
    let entry = PolicyToolStateDatasetEntryV1 { public_inputs, owner_proposal,
        prior_payload:source.payload(), parameter_scope, prior_lineage:lineage.map(|(bound, _)| bound), current: &current,
        memory_current:&memory_current, immutable_time:&immutable_time };
    let source_admission_nanos = started.elapsed().as_nanos();
    let proposal_digest = Digest32::of_bytes(entry.signing_payload());
    let consuming = std::time::Instant::now();
    let outcome = consume(&entry);
    let source_postcheck = entry.check_current();
    Ok(PolicyToolStateDatasetOutcomeV1 { outcome, source_postcheck, proposal_digest,
        source_admission_nanos, callback_scope_nanos: consuming.elapsed().as_nanos() })
}

#[cfg(test)]
#[path = "policy_tool_state_dataset_tests.rs"]
mod tests;
