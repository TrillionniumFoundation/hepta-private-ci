//! Complete derived Policy material from the actual admitted Tool worker.
//! A material value is historical data; publishing still needs a fresh source
//! scope and a separately admitted native Artifact writer.
use super::*;
use crate::policy_tool_state_codec as codec;
use codex_hepta_learning_artifacts::{ArtifactKind, LearningArtifactManifestV2, ProvenanceModeV1, validate_artifact_manifest_v2};
use codex_hepta_types::Generation;
use serde_json::json;

pub(crate) const PROFILE: &str = "hepta.native-conditional-tool-state-artifact.v1";

pub(crate) struct PolicyToolStateArtifactMaterialV1 {
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    proof: Vec<u8>,
    descriptor: Vec<u8>,
    proposal: Digest32,
    parameter_scope: String,
    journal: PathBuf,
}
impl PolicyToolStateArtifactMaterialV1 {
    pub(crate) fn manifest(&self) -> &LearningArtifactManifestV2 { &self.manifest }
    pub(crate) fn payload(&self) -> &[u8] { &self.payload }
    pub(crate) fn original_proof(&self) -> &[u8] { &self.proof }
    pub(crate) fn publication_journal(&self) -> &std::path::Path { &self.journal }
    pub(crate) fn check_current(&self, current: &FrozenToolStateDatasetEntryV1<'_>) -> Result<()> {
        current.check_current()?;
        if current.descriptor_bytes() != self.descriptor || current.proposal_digest() != self.proposal
            || current.parameter_scope() != self.parameter_scope
            || self.manifest.source_dataset_digests != [current.digest()] {
            return Err("actual Tool material differs from its original complete current Dataset".into());
        }
        current.check_current()
    }
}

impl CapturedPolicyToolStateAttemptV1 {
    /// The complete prior pin is taken from the independently signed, actual
    /// source proposal. Callers cannot substitute generation, ancestry, labels
    /// or an allegedly DatasetIndependent checkpoint.
    pub(crate) fn prepare_artifact(&self, current: &FrozenToolStateDatasetEntryV1<'_>,
        config: &PolicyToolStateProcessConfigV1, clock: &HostAnchoredAuthorityClockV1,
        artifact_id: StableId, producer_id: StableId) -> Result<PolicyToolStateArtifactMaterialV1> {
        current.check_current()?;
        if current.digest() != self.dataset || current.descriptor_bytes() != self.descriptor
            || current.proposal_digest() != self.request.proposal_digest()
            || current.parameter_scope() != self.request.parameter_scope() {
            return Err("candidate differs from the exact Dataset admitted to the original ModelUpdate".into());
        }
        let completed = self.checked_completion(config)?;
        let process = self.original_process()?.original();
        let descriptor: Value = serde_json::from_slice(&self.descriptor)?;
        let proposal: Value = serde_json::from_str(codec::text(&descriptor["complete_proposal_utf8"])?)?;
        let prior = &proposal["immutable_artifact_pin"]["manifest"];
        let request: Value = serde_json::from_slice(self.request.bytes())?;
        let prior_bytes = codec::canonical_line(&request["prior_artifact"])?;
        let prior_digest = Digest32::of_bytes(&prior_bytes);
        let prior_id = StableId::new(codec::text(&prior["artifact_id"])?)?;
        if request["mode"] == "restore" || completed.artifact() == prior_bytes
            || prior["kind"] != "policy" || prior["content_digest"] != prior_digest.to_string()
            || prior["encoded_size_bytes"].as_u64() != Some(prior_bytes.len() as u64)
            || artifact_id == prior_id {
            return Err("new complete Tool state and its actual distinct Policy ancestor required; restore is not a new candidate".into());
        }
        let generation = codec::count(&prior["generation"])?.checked_add(1).ok_or("Tool generation overflow")?;
        let proof = serde_json::to_vec(&json!({"schema":"hepta.actual-tool-state-update-original-proof.v1","profile":PROFILE,
            "original_dataset_utf8":std::str::from_utf8(&self.descriptor)?,"original_request_utf8":std::str::from_utf8(&process.request)?,
            "original_preparation_utf8":std::str::from_utf8(&process.preparation)?,"original_terminal_utf8":std::str::from_utf8(&process.terminal)?,
            "original_stdout_utf8":std::str::from_utf8(&process.stdout)?,"original_stderr_bytes":process.stderr,
            "original_model_admitted_utf8":std::str::from_utf8(&self.admitted)?,"actual_model_lease":self.lease,
            "original_capture":self.report(),"prior_artifact_sha256":prior_digest.to_string(),
            "result_artifact_sha256":completed.artifact_digest().to_string(),
            "historical_tool_execution_custody":false,"native_dataset_v3":false,
            "independent_goal_error_labels":0,"independent_science_n":0,"adoption_status":"NO_ADOPTION"}))?;
        if proof.len() > 64 * 1024 * 1024 { return Err("complete bounded Tool proof exceeds publication archive limit".into()); }
        let identity=codec::PolicyToolStateIdentityV1::from_process(config,request["expected_identity"].clone())?;
        let transition=crate::policy_tool_state_history::OriginalToolStateTransitionV1::decode(&proof,Digest32::of_bytes(&proof),
            &prior_bytes,completed.artifact(),config,&identity)?;
        if transition.dataset_digest()!=self.dataset {return Err("complete historical Tool proof differs from the actual live Dataset".into());}
        let now = clock.now_unix_ms()? / 1000;
        let manifest = LearningArtifactManifestV2 { artifact_id, kind:ArtifactKind::Policy, generation:Generation::new(generation)?,
            provenance_mode:ProvenanceModeV1::DatasetDerived, source_dataset_digests:vec![self.dataset],
            lineage_digests:vec![Digest32::of_bytes(&proof)], predecessor_ids:vec![prior_id.clone()], rollback_predecessor:Some(prior_id),
            bytes_digest:completed.artifact_digest(), encoded_size_bytes:completed.artifact().len() as u64,
            training_code_digest:Digest32::of_bytes(&config.common().manifest_bytes()?),
            runtime_tuple_digest:config.common().runtime_sha256, device_profile_digest:config.common().runtime_sha256,
            objective_class_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),
            compatibility_digest:Digest32::of_bytes(self.request.parameter_scope().as_bytes()),
            schema_profile_digest:Digest32::of_bytes(PROFILE.as_bytes()),
            normalization_digest:Digest32::of_bytes(b"no-normalization-or-probabilistic-calibration"), producer_id,
            created_at:now, expires_at:now.checked_add(180).ok_or("Tool artifact expiry overflow")? };
        validate_artifact_manifest_v2(manifest.clone(), now)?;
        let material = PolicyToolStateArtifactMaterialV1 { manifest, payload:completed.artifact().to_vec(), proof,
            descriptor:self.descriptor.clone(), proposal:self.request.proposal_digest(),
            parameter_scope:self.request.parameter_scope().into(), journal:self.directory.join("tool-artifact-publication") };
        material.check_current(current)?;
        Ok(material)
    }
}
