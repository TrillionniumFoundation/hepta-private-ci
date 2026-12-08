//! Same complete Policy node as the lineage descriptor; no Model-wire alias.
use super::*;
use codex_hepta_types::{Generation,StableId};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Stored {schema:String,node:Node}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Node {
    manifest_sha256:String,artifact_id:String,kind:String,generation:u64,provenance:String,
    source_dataset_digests:Vec<String>,lineage_digests:Vec<String>,predecessor_ids:Vec<String>,rollback_predecessor:Option<String>,
    bytes_digest:String,encoded_size_bytes:u64,training_code_digest:String,runtime_tuple_digest:String,device_profile_digest:String,
    objective_class_digest:String,compatibility_digest:String,schema_profile_digest:String,normalization_digest:String,
    producer_id:String,created_at:u64,expires_at:u64,
}
pub(crate) fn encode_tool_manifest(full:&ValidatedArtifactManifestV2) -> Result<Vec<u8>> {
    if full.manifest.kind!=ArtifactKind::Policy || validate_artifact_manifest_v2(full.manifest.clone(),full.manifest.created_at)?!=*full {
        return Err("complete validated Policy manifest required".into());
    }
    Ok(serde_json::to_vec(&json!({"schema":"hepta.full-tool-artifact-node.v1","node":full_manifest(full)}))?)
}
pub(crate) fn decode_tool_manifest(bytes:&[u8],now:u64) -> Result<ValidatedArtifactManifestV2> {
    if !(1..=128*1024).contains(&bytes.len()) {return Err("bounded complete Tool manifest required".into());}
    let original:Stored=serde_json::from_slice(bytes)?;let v=original.node;
    if original.schema!="hepta.full-tool-artifact-node.v1" || v.kind!="Policy" {return Err("explicit Tool Policy manifest wire required".into());}
    let provenance_mode=match v.provenance.as_str() {"DatasetIndependent"=>ProvenanceModeV1::DatasetIndependent,"DatasetDerived"=>ProvenanceModeV1::DatasetDerived,
        _=>return Err("explicit historical provenance required".into())};
    let full=validate_artifact_manifest_v2(LearningArtifactManifestV2 {artifact_id:StableId::new(v.artifact_id)?,kind:ArtifactKind::Policy,
        generation:Generation::new(v.generation)?,provenance_mode,
        source_dataset_digests:v.source_dataset_digests.iter().map(|s|s.parse()).collect::<std::result::Result<Vec<_>,_>>()?,
        lineage_digests:v.lineage_digests.iter().map(|s|s.parse()).collect::<std::result::Result<Vec<_>,_>>()?,
        predecessor_ids:v.predecessor_ids.into_iter().map(StableId::new).collect::<std::result::Result<Vec<_>,_>>()?,rollback_predecessor:v.rollback_predecessor.map(StableId::new).transpose()?,
        bytes_digest:v.bytes_digest.parse()?,encoded_size_bytes:v.encoded_size_bytes,training_code_digest:v.training_code_digest.parse()?,
        runtime_tuple_digest:v.runtime_tuple_digest.parse()?,device_profile_digest:v.device_profile_digest.parse()?,objective_class_digest:v.objective_class_digest.parse()?,
        compatibility_digest:v.compatibility_digest.parse()?,schema_profile_digest:v.schema_profile_digest.parse()?,normalization_digest:v.normalization_digest.parse()?,
        producer_id:StableId::new(v.producer_id)?,created_at:v.created_at,expires_at:v.expires_at},now)?;
    if full.manifest_digest.to_string()!=v.manifest_sha256 || encode_tool_manifest(&full)?!=bytes {return Err("full Tool metadata or canonical digest changed".into());}
    Ok(full)
}
