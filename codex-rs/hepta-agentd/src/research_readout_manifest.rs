//! Complete V2 metadata for this Model-only research store. A decoded manifest
//! is still descriptive; the signed current registry must bind its full digest.
use super::*;

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    schema:String,artifact:String,kind:String,generation:u64,provenance:String,datasets:Vec<String>,lineage:Vec<String>,predecessors:Vec<String>,rollback:Option<String>,
    payload:String,size:u64,training_code:String,runtime:String,device:String,objective:String,compatibility:String,profile:String,normalization:String,
    producer:String,created_at:u64,expires_at:u64,
}
pub(super) fn encode(value:&LearningArtifactManifestV2) -> Result<Vec<u8>> {
    if value.kind!=ArtifactKind::Model {return Err("this readout store accepts only explicit Model manifests".into());}
    Ok(serde_json::to_vec(&Manifest {schema:"hepta.research-readout.full-artifact-manifest.v1".into(),artifact:value.artifact_id.to_string(),kind:"Model".into(),generation:value.generation.get(),
        provenance:match value.provenance_mode {ProvenanceModeV1::DatasetIndependent=>"DatasetIndependent",ProvenanceModeV1::DatasetDerived=>"DatasetDerived"}.into(),
        datasets:value.source_dataset_digests.iter().map(ToString::to_string).collect(),lineage:value.lineage_digests.iter().map(ToString::to_string).collect(),
        predecessors:value.predecessor_ids.iter().map(ToString::to_string).collect(),rollback:value.rollback_predecessor.as_ref().map(ToString::to_string),
        payload:value.bytes_digest.to_string(),size:value.encoded_size_bytes,training_code:value.training_code_digest.to_string(),runtime:value.runtime_tuple_digest.to_string(),device:value.device_profile_digest.to_string(),
        objective:value.objective_class_digest.to_string(),compatibility:value.compatibility_digest.to_string(),profile:value.schema_profile_digest.to_string(),normalization:value.normalization_digest.to_string(),
        producer:value.producer_id.to_string(),created_at:value.created_at,expires_at:value.expires_at})?)
}
pub(super) fn decode(bytes:&[u8],now:u64) -> Result<ValidatedArtifactManifestV2> {
    if bytes.len()>128*1024 {return Err("bounded full readout manifest required".into());}
    let v:Manifest=serde_json::from_slice(bytes)?;
    if v.schema!="hepta.research-readout.full-artifact-manifest.v1" || v.kind!="Model" {return Err("readout full manifest profile differs".into());}
    let provenance_mode=match v.provenance.as_str() {"DatasetIndependent"=>ProvenanceModeV1::DatasetIndependent,"DatasetDerived"=>ProvenanceModeV1::DatasetDerived,
        _=>return Err("unknown explicit readout provenance".into())};
    let value=LearningArtifactManifestV2 {artifact_id:StableId::new(v.artifact)?,kind:ArtifactKind::Model,generation:Generation::new(v.generation)?,provenance_mode,
        source_dataset_digests:v.datasets.iter().map(|v|v.parse()).collect::<std::result::Result<Vec<_>,_>>()?,lineage_digests:v.lineage.iter().map(|v|v.parse()).collect::<std::result::Result<Vec<_>,_>>()?,
        predecessor_ids:v.predecessors.into_iter().map(StableId::new).collect::<std::result::Result<Vec<_>,_>>()?,rollback_predecessor:v.rollback.map(StableId::new).transpose()?,
        bytes_digest:v.payload.parse()?,encoded_size_bytes:v.size,training_code_digest:v.training_code.parse()?,runtime_tuple_digest:v.runtime.parse()?,device_profile_digest:v.device.parse()?,
        objective_class_digest:v.objective.parse()?,compatibility_digest:v.compatibility.parse()?,schema_profile_digest:v.profile.parse()?,normalization_digest:v.normalization.parse()?,
        producer_id:StableId::new(v.producer)?,created_at:v.created_at,expires_at:v.expires_at};
    let valid=validate_artifact_manifest_v2(value,now)?;
    if encode(&valid.manifest)?!=bytes {return Err("full canonical manifest bytes differ".into());}Ok(valid)
}
pub(super) fn projection(value:&ValidatedArtifactManifestV2) -> ArtifactManifest {
    let m=&value.manifest;
    ArtifactManifest {artifact_id:m.artifact_id.clone(),kind:m.kind,generation:m.generation,predecessor_id:m.predecessor_ids.first().cloned(),content_digest:m.bytes_digest,
        objective_digest:m.objective_class_digest,support_digest:value.manifest_digest,producer_id:m.producer_id.clone(),compatibility_digest:m.compatibility_digest,encoded_size_bytes:m.encoded_size_bytes}
}
