//! A newly authored empty conditional state; no observations, summaries or
//! learned parameters can be supplied by a caller or imported into this root.
use crate::SemanticPredictionResultV1 as Result;
use crate::policy_tool_state_codec::{self as codec, PolicyToolStateIdentityV1};
use codex_hepta_learning_artifacts::{ArtifactKind, LearningArtifactManifestV2, ProvenanceModeV1, validate_artifact_manifest_v2};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::{Value, json};

pub(crate) const PROFILE: &str = "hepta.authored-empty-conditional-tool-state.v1";
const LAW: &[u8] = b"hepta.authored-empty-tool-state-initialization.v1;sources=[];contexts=[];facts=0;counts=0;no-calibration;no-learned-mapping;explicit-v2-to-v3-migration";

pub(crate) struct AuthoredToolStateRootV1 {
    payload: Vec<u8>,
    identity: Value,
    parameter_scope: String,
}
impl AuthoredToolStateRootV1 {
    pub(crate) fn initialize(identity: &PolicyToolStateIdentityV1) -> Result<Self> {
        let value = json!({"schema":codec::ARTIFACT, "identity":codec::identity_for_state(identity.value(), codec::LEGACY)?,
            "checkpoint":{"schema":codec::LEGACY,"sources":[],"derived":{
                "hypothesis_profile":"hepta.closed-eight-integer-transforms.stage-cas.v2","contexts":[],"quarantined_requests":[],
                "ambiguous_source_ids":[],"source_identities":0,"exposure_body_variants":0,"functional_facts":0,
                "arithmetic_function_evaluations":0,"enumeration_nodes":0,
                "statement_scope":"conditional deterministic bijections supported by supplied public v2 probe bodies",
                "native_authority":false,"qualified_risk":null,"adoption_status":"NO_ADOPTION","independent_science_n":0}}});
        let payload = codec::canonical_line(&value)?;
        codec::artifact(&payload, identity.value(), codec::LEGACY)?;
        Ok(Self { payload, identity:identity.value().clone(), parameter_scope:identity.parameter_scope().into() })
    }
    pub(crate) fn from_original_bytes(bytes: &[u8], expected: Digest32, identity: &PolicyToolStateIdentityV1) -> Result<Self> {
        let value = Self::initialize(identity)?;
        if Digest32::of_bytes(bytes) != expected || value.payload != bytes {
            return Err("complete authored empty root differs; learned or old state cannot become DatasetIndependent".into());
        }
        Ok(value)
    }
    pub(crate) fn payload(&self) -> &[u8] { &self.payload }
    pub(crate) fn digest(&self) -> Digest32 { Digest32::of_bytes(&self.payload) }
    pub(crate) fn identity(&self) -> &Value { &self.identity }
    pub(crate) fn parameter_scope(&self) -> &str { &self.parameter_scope }

    /// Metadata only. The actual independent Artifact writer must separately
    /// authorize and publish this complete payload under its exact Tool profile.
    pub(crate) fn manifest(&self, artifact_id: StableId, producer_id: StableId, created_at: u64, expires_at: u64) -> Result<LearningArtifactManifestV2> {
        let runtime = Digest32::of_bytes(&codec::canonical(&self.identity["runtime"])?);
        let scope = Digest32::of_bytes(self.parameter_scope.as_bytes());
        let manifest = LearningArtifactManifestV2 { artifact_id, kind:ArtifactKind::Policy, generation:Generation::new(1)?,
            provenance_mode:ProvenanceModeV1::DatasetIndependent, source_dataset_digests:vec![],
            lineage_digests:vec![Digest32::of_bytes(LAW), Digest32::of_bytes(&codec::canonical(&self.identity)?)],
            predecessor_ids:vec![], rollback_predecessor:None, bytes_digest:self.digest(), encoded_size_bytes:self.payload.len() as u64,
            training_code_digest:Digest32::of_bytes(&serde_json::to_vec(&(
                include_bytes!("authored_tool_state_root.rs").as_slice(),include_bytes!("policy_tool_state_codec.rs").as_slice()))?),
            runtime_tuple_digest:runtime, device_profile_digest:runtime,
            objective_class_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),
            compatibility_digest:scope, schema_profile_digest:Digest32::of_bytes(PROFILE.as_bytes()),
            normalization_digest:Digest32::of_bytes(b"no-normalization-or-probabilistic-calibration"), producer_id, created_at, expires_at };
        Ok(validate_artifact_manifest_v2(manifest, created_at)?.manifest)
    }
}

#[cfg(test)]
#[path = "authored_tool_state_root_tests.rs"]
mod tests;
