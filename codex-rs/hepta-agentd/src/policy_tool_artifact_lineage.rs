//! Full linear Tool Policy ancestry. V1 eligibility alone does not expand
//! Dataset withdrawal through an ancestor's opaque V2 support digest.
use crate::SemanticPredictionResultV1 as Result;
use crate::authored_tool_state_root::{AuthoredToolStateRootV1, PROFILE as ROOT_PROFILE};
use crate::current_artifact_replay_source::CurrentArtifactReplayEntryV1;
use crate::policy_tool_state_update::POLICY_TOOL_STATE_ARTIFACT_PROFILE;
use codex_hepta_learning_artifacts::{ArtifactKind, ArtifactManifest, LearningArtifactManifestV2,
    LearningArtifactOwnerService, ProvenanceModeV1, ValidatedArtifactManifestV2, validate_artifact_manifest_v2};
use codex_hepta_types::Digest32;
use serde_json::{Value, json};
use std::collections::BTreeSet;

#[path="policy_tool_artifact_manifest.rs"]
mod storage;
pub(crate) use storage::{decode_tool_manifest,encode_tool_manifest};
#[path="policy_tool_grant_obligations.rs"]
mod grants;
use grants::ToolGrantObligationsV1;

/// Immutable descriptive material, not a reusable current grant. Every actual
/// use rechecks the real owner, signed CURRENT, complete support digests, and
/// each ancestor's Dataset withdrawal against that same owner.
pub(crate) struct ToolArtifactLineageV1 {
    nodes: Vec<ValidatedArtifactManifestV2>,
    parameter_scope: String,
    descriptor: Vec<u8>,
    grant_obligations:ToolGrantObligationsV1,
}
impl ToolArtifactLineageV1 {
    pub(crate) fn from_manifests(root: &AuthoredToolStateRootV1, manifests: Vec<LearningArtifactManifestV2>) -> Result<Self> {
        if !(1..=64).contains(&manifests.len()) { return Err("complete bounded Tool root-to-terminal ancestry required".into()); }
        let scope = Digest32::of_bytes(root.parameter_scope().as_bytes());
        let objective = Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1");
        let normalization = Digest32::of_bytes(b"no-normalization-or-probabilistic-calibration");
        let runtime = Digest32::of_bytes(&crate::policy_tool_state_codec::canonical(&root.identity()["runtime"])?);
        let mut ids = BTreeSet::new();
        let mut nodes: Vec<ValidatedArtifactManifestV2> = Vec::new();
        for (index, manifest) in manifests.into_iter().enumerate() {
            let valid = validate_artifact_manifest_v2(manifest.clone(), manifest.created_at)?;
            if valid.manifest != manifest || manifest.kind != ArtifactKind::Policy || manifest.compatibility_digest != scope
                || manifest.objective_class_digest != objective || manifest.normalization_digest != normalization
                || manifest.runtime_tuple_digest != runtime || manifest.device_profile_digest != runtime
                || manifest.generation.get() != index as u64 + 1 || !ids.insert(manifest.artifact_id.clone()) {
                return Err("canonical complete Tool generation, profile and unique ancestry required".into());
            }
            if let Some(previous) = nodes.last() {
                if manifest.provenance_mode != ProvenanceModeV1::DatasetDerived || manifest.source_dataset_digests.len() != 1
                    || manifest.schema_profile_digest != Digest32::of_bytes(POLICY_TOOL_STATE_ARTIFACT_PROFILE.as_bytes())
                    || manifest.predecessor_ids != [previous.manifest.artifact_id.clone()]
                    || manifest.rollback_predecessor.as_ref() != Some(&previous.manifest.artifact_id)
                    || manifest.created_at < previous.manifest.created_at {
                    return Err("every derived Tool generation must retain its exact preceding full manifest".into());
                }
            } else if manifest.provenance_mode != ProvenanceModeV1::DatasetIndependent || !manifest.source_dataset_digests.is_empty()
                || manifest.schema_profile_digest != Digest32::of_bytes(ROOT_PROFILE.as_bytes())
                || !manifest.predecessor_ids.is_empty() || manifest.rollback_predecessor.is_some()
                || manifest.bytes_digest != root.digest() || manifest.encoded_size_bytes != root.payload().len() as u64 {
                return Err("only the exact authored empty Tool bytes may terminate this ancestry".into());
            }
            nodes.push(valid);
        }
        let descriptor = manifest_descriptor(root.parameter_scope(),&nodes)?;
        if descriptor.len() > 4*1024*1024 { return Err("bounded complete Tool lineage descriptor required".into()); }
        let grant_obligations=ToolGrantObligationsV1::unbound(nodes.len());
        Ok(Self { nodes, parameter_scope:root.parameter_scope().into(), descriptor,grant_obligations })
    }
    pub(crate) fn descriptor_bytes(&self) -> &[u8] { &self.descriptor }
    pub(crate) fn parameter_scope(&self) -> &str { &self.parameter_scope }
    /// Every cut comes from the checked complete original transition codec and
    /// must match these full manifests. The old manifest descriptor is unchanged:
    /// its original proof digests already bind the full source metadata.
    pub(crate) fn with_complete_original_grants(mut self,cuts:&[crate::policy_tool_state_history::ToolOriginalGrantCutV1]) -> Result<Self> {
        self.grant_obligations=ToolGrantObligationsV1::from_complete(&self.nodes,cuts,&self.parameter_scope)?;Ok(self)
    }
    pub(crate) fn require_original_grants(&self,rows:&[Value],batched:bool) -> Result<()> {
        self.grant_obligations.require_current_rows(rows,batched)
    }
    /// Full retained descriptions used only to locate actual owner policies.
    /// The caller must read the real store and enter its ordinary live scope.
    pub(crate) fn original_grant_rows(&self) -> Result<(Vec<Value>,bool)> {
        self.grant_obligations.original_rows()
    }
    /// Time component only, after the enrolled owner performs its own final
    /// protected-clock/floor check. This does not grant current ancestry.
    pub(crate) fn recheck_observed_time(&self,now:u64) -> Result<()> {
        if self.nodes.iter().any(|node|now<node.manifest.created_at || now>node.manifest.expires_at) {
            return Err("complete Tool ancestry expired after its enrolled owner check".into());
        }Ok(())
    }

    /// The timestamp, registry and trust come from actual owner observation,
    /// not a caller clock, bool, withdrawal list, or retained checksum.
    pub(crate) fn check_current(&self, source: &CurrentArtifactReplayEntryV1<'_>, owner: &LearningArtifactOwnerService) -> Result<()> {
        let observed = source.current_observation_for_owner(owner)?;
        let terminal = self.nodes.last().ok_or("complete terminal Tool manifest absent")?;
        if source.spec().manifest != projection(terminal) || Digest32::of_bytes(source.payload()) != terminal.manifest.bytes_digest
            || source.payload().len() as u64 != terminal.manifest.encoded_size_bytes {
            return Err("actual current candidate differs from the terminal full Tool manifest".into());
        }
        let now = observed.observed_at().0 / 1000;
        let mut latest_created = 0;
        let mut earliest_expiry = u64::MAX;
        for full in &self.nodes {
            // Registry V1 checks only candidate status/ancestry. The separately
            // bound complete V2 manifest is essential for every Dataset here.
            if owner.withdrawal_registry().admit_manifest(full.manifest.clone(), now)? != *full
                || owner.registry().manifest(&full.manifest.artifact_id) != Some(&projection(full))
                || !owner.registry().is_eligible(&full.manifest.artifact_id) {
                return Err("actual Tool ancestor manifest, Dataset withdrawal, expiry or candidate status differs".into());
            }
            latest_created = latest_created.max(full.manifest.created_at);
            earliest_expiry = earliest_expiry.min(full.manifest.expires_at);
        }
        // Full validation can hash up to 64 complete manifests. Reobserve the
        // same actual owner afterwards; do not reuse its earlier timestamp.
        let fresh = source.current_observation_for_owner(owner)?;
        if fresh.receipt() != observed.receipt() || fresh.trust_digest() != observed.trust_digest()
            || fresh.witness_digest() != observed.witness_digest() || fresh.observed_at().0 < observed.observed_at().0 {
            return Err("actual Tool ancestry owner frontier changed during complete verification".into());
        }
        let now = fresh.observed_at().0 / 1000;
        // These bounds are exactly the conjunction of every immutable node's
        // time window. No hashing or repeated full admission follows this clock.
        if now < latest_created || now > earliest_expiry {
            return Err("full Tool ancestry time window expired during actual current verification".into());
        }
        Ok(())
    }
}

fn manifest_descriptor(scope:&str,nodes:&[ValidatedArtifactManifestV2]) -> Result<Vec<u8>> {
    Ok(serde_json::to_vec(&json!({"schema":"hepta.full-tool-artifact-lineage.v1",
        "parameter_scope":scope,"nodes":nodes.iter().map(full_manifest).collect::<Vec<_>>(),
        "statement":"complete historical manifest closure; actual owner and Dataset withdrawal checks still required"}))?)
}

pub(crate) fn projection(full: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let m = &full.manifest;
    ArtifactManifest { artifact_id:m.artifact_id.clone(), kind:m.kind, generation:m.generation,
        predecessor_id:m.predecessor_ids.first().cloned(), content_digest:m.bytes_digest, objective_digest:m.objective_class_digest,
        support_digest:full.manifest_digest, producer_id:m.producer_id.clone(), compatibility_digest:m.compatibility_digest,
        encoded_size_bytes:m.encoded_size_bytes }
}

fn full_manifest(full: &ValidatedArtifactManifestV2) -> Value {
    let m = &full.manifest;
    json!({"manifest_sha256":full.manifest_digest.to_string(),"artifact_id":m.artifact_id.as_str(),"kind":"Policy",
        "generation":m.generation.get(),"provenance":match m.provenance_mode {ProvenanceModeV1::DatasetIndependent=>"DatasetIndependent",ProvenanceModeV1::DatasetDerived=>"DatasetDerived"},
        "source_dataset_digests":m.source_dataset_digests.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "lineage_digests":m.lineage_digests.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "predecessor_ids":m.predecessor_ids.iter().map(ToString::to_string).collect::<Vec<_>>(),"rollback_predecessor":m.rollback_predecessor.as_ref().map(ToString::to_string),
        "bytes_digest":m.bytes_digest.to_string(),"encoded_size_bytes":m.encoded_size_bytes,"training_code_digest":m.training_code_digest.to_string(),
        "runtime_tuple_digest":m.runtime_tuple_digest.to_string(),"device_profile_digest":m.device_profile_digest.to_string(),
        "objective_class_digest":m.objective_class_digest.to_string(),"compatibility_digest":m.compatibility_digest.to_string(),
        "schema_profile_digest":m.schema_profile_digest.to_string(),"normalization_digest":m.normalization_digest.to_string(),
        "producer_id":m.producer_id.as_str(),"created_at":m.created_at,"expires_at":m.expires_at})
}
