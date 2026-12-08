//! Historical data extracted only from the complete checked transition codec.
//! Construction grants no current right; actual manifest and live source joins
//! are required before this can constrain a later batch consumer.
use crate::SemanticPredictionResultV1 as Result;
use crate::policy_tool_artifact_lineage::projection;
use codex_hepta_learning_artifacts::{ArtifactManifest,ValidatedArtifactManifestV2};
use codex_hepta_types::Digest32;
use serde_json::Value;

pub(crate) struct ToolOriginalGrantCutV1 {
    proof:Digest32,dataset:Digest32,prior:Digest32,prior_bytes:u64,
    payload:Digest32,payload_bytes:u64,prior_manifest:ArtifactManifest,
    sources:Vec<Value>,batched:bool,prior_lineage:Vec<u8>,
}
impl ToolOriginalGrantCutV1 {
    pub(super) fn from_decoded(proof:&[u8],dataset:Digest32,prior:&[u8],payload:&[u8],
        prior_manifest:ArtifactManifest,sources:Vec<Value>,batched:bool,prior_lineage:Vec<u8>) -> Self {
        Self {proof:Digest32::of_bytes(proof),dataset,prior:Digest32::of_bytes(prior),prior_bytes:prior.len() as u64,
            payload:Digest32::of_bytes(payload),payload_bytes:payload.len() as u64,prior_manifest,sources,batched,prior_lineage}
    }
    pub(crate) fn require_complete_node(&self,parent:&ValidatedArtifactManifestV2,node:&ValidatedArtifactManifestV2,prior_lineage:&[u8]) -> Result<()> {
        if node.manifest.lineage_digests!=[self.proof] || node.manifest.source_dataset_digests!=[self.dataset]
            || self.prior_manifest!=projection(parent) || self.prior!=parent.manifest.bytes_digest
            || self.prior_bytes!=parent.manifest.encoded_size_bytes || self.payload!=node.manifest.bytes_digest
            || self.payload_bytes!=node.manifest.encoded_size_bytes || self.prior_lineage!=prior_lineage {
            return Err("original Tool grant cut differs from its full committed transition and predecessor".into());
        }Ok(())
    }
    pub(crate) fn sources(&self) -> (&[Value],bool) {(&self.sources,self.batched)}
}
