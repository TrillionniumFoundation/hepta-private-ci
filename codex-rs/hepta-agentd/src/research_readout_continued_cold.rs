//! Complete gen3 cold read under the original signed CURRENT and independent
//! floor. This restores historical bytes; it grants no new numerical use.
use super::*;
use crate::registered_software_outcome::fresh::DecodedContinuedReadoutArtifactV2;

pub(crate) struct ResearchContinuedColdReadoutV2 {
    decoded:DecodedContinuedReadoutArtifactV2,manifest:ValidatedArtifactManifestV2,report:serde_json::Value,
}
impl ResearchContinuedColdReadoutV2 {
    pub(crate) fn payload_digest(&self) -> Digest32 {self.decoded.digest()}
    pub(crate) fn readout_digest(&self) -> Digest32 {self.decoded.readout_digest()}
    pub(crate) fn native_dataset_digest(&self) -> Result<Digest32> {self.decoded.native_dataset_digest()}
    pub(crate) fn manifest_digest(&self) -> Digest32 {self.manifest.manifest_digest}
    pub(crate) fn original_readout_bytes(&self) -> &[u8] {self.decoded.original_model().payload()}
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
}
impl ResearchReadoutArtifactOwnerV1<'_> {
    pub(crate) fn load_current_continued_readout(&self) -> Result<ResearchContinuedColdReadoutV2> {
        let started=std::time::Instant::now();let now=self.current()?;
        if self.expected.pending.is_some() || self.owner.registry().records().len()!=3 {return Err("completed original gen3 floor and exact registry required".into());}
        let root=manifest::decode(&files::read(&self.data,"ROOT-MANIFEST.json",128*1024)?,now)?;
        let parent=manifest::decode(&files::read(&self.data,"TRAINED-MANIFEST.json",128*1024)?,now)?;
        let full=manifest::decode(&files::read(&self.data,"GENERATION-3-MANIFEST.json",128*1024)?,now)?;
        if root.manifest.artifact_id!=self.identity.id("authored-readout-root")? || parent.manifest.artifact_id!=self.identity.id("fresh-readout-generation-2")?
            || full.manifest.artifact_id!=self.identity.id("fresh-readout-generation-3")? || root.manifest.bytes_digest.to_string()!=self.identity.readout_root
            || [&root,&parent,&full].iter().any(|node|node.manifest.producer_id!=full.manifest.producer_id)
            || full.manifest.producer_id!=self.identity.id("fresh-readout-learner")? {
            return Err("exact original gen3 enrolled readout ancestry required".into());
        }
        for node in [&root,&parent,&full] {self.require_manifest_current(node)?;}
        let reader=ArtifactOwnerCurrentReaderV1::open_existing(&self.root,self.identity.trust()?,
            self.expected.current.as_ref().ok_or("independent original gen3 CURRENT floor absent")?.native()?,self.current()?)?;
        let view=reader.current_registry_view(self.current()?)?;
        let fresh=self.current()?;reader.revalidate_current_registry_view(&view,fresh)?;self.owner.revalidate_current_registry_view(&view,fresh)?;
        let store=files::open_directory(&self.data,"store")?;
        let registries=files::open_directory(&store,"registries")?;let payloads=files::open_directory(&store,"payloads")?;
        let receipt=view.receipt();
        let load=|node:&ValidatedArtifactManifestV2| -> Result<LoadedPinnedCandidate> {
            Ok(load_pinned_candidate(files::open_file(&registries,&format!("{}-{}.snapshot",receipt.head_digest,receipt.file_digest))?,
                files::open_file(&payloads,&format!("{}-{}.bin",node.manifest.artifact_id,node.manifest.bytes_digest))?,
                PinnedCandidateSpec {registry_receipt:receipt,manifest:manifest::projection(node)})?)
        };
        let original_root=load(&root)?;let original_parent=load(&parent)?;let loaded=load(&full)?;
        let decoded=DecodedContinuedReadoutArtifactV2::decode(loaded.bytes(),full.manifest.bytes_digest)?;
        if original_root.bytes()!=decoded.root().payload() || decoded.parent_manifests()!=[root.clone(),parent.clone()]
            || decoded.parent_artifact_bytes()!=original_parent.bytes() {
            return Err("cold gen3 does not preserve the full actual published parent and root bytes".into());
        }
        decoded.validate_lineage(&full)?;
        // Hashing and complete payload reconstruction occurred above. Re-read
        // actual CURRENT and all inherited withdrawals, then tighten time at
        // the final real owner clock without hashing the payload again.
        let current=reader.current_registry_view(self.current()?)?;
        let now=self.current()?;reader.revalidate_current_registry_view(&current,now)?;self.owner.revalidate_current_registry_view(&current,now)?;
        let withdrawal=self.owner.withdrawal_registry().head_digest();
        for node in [&root,&parent,&full] {
            if self.owner.withdrawal_registry().admit_manifest(node.manifest.clone(),now)?!=*node
                || current.registry().manifest(&node.manifest.artifact_id)!=Some(&manifest::projection(node))
                || !current.registry().is_eligible(&node.manifest.artifact_id) {return Err("an actual gen3 ancestor or Dataset is withdrawn".into());}
        }
        let final_view=reader.current_registry_view(self.current()?)?;
        let fresh=self.current()?;reader.revalidate_current_registry_view(&final_view,fresh)?;self.owner.revalidate_current_registry_view(&final_view,fresh)?;
        if current.receipt()!=final_view.receipt() || current.trust_digest()!=final_view.trust_digest() || current.witness_digest()!=final_view.witness_digest()
            || self.owner.withdrawal_registry().head_digest()!=withdrawal || [&root,&parent,&full].iter().any(|node|fresh<node.manifest.created_at || fresh>node.manifest.expires_at) {
            return Err("gen3 current head, trust, withdrawals or ancestor time changed during cold read".into());
        }
        let report=serde_json::json!({"schema":"hepta.research-readout.actual-gen3-cold-read.v2","artifact_owner_identity_sha256":self.expected.identity_sha256,
            "artifact_payload_sha256":decoded.digest().to_string(),"readout_sha256":decoded.readout_digest().to_string(),"full_manifest_sha256":full.manifest_digest.to_string(),
            "full_ancestor_manifest_sha256":[root.manifest_digest.to_string(),parent.manifest_digest.to_string(),full.manifest_digest.to_string()],
            "native_dataset_union":decoded.original_model().described_native_dataset_union().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "parent_readout_sha256":decoded.original_model().parent_readout_digest().map(|d|d.to_string()),"numerical_continuation_depth":decoded.original_model().continuation_depth(),
            "generation":3,"current_registry_head_sha256":final_view.receipt().head_digest.to_string(),"current_registry_file_sha256":final_view.receipt().file_digest.to_string(),
            "current_trust_sha256":final_view.trust_digest().to_string(),"current_witness_sha256":final_view.witness_digest().to_string(),
            "withdrawal_head_sha256":withdrawal.to_string(),"observed_unix_seconds":fresh,"actual_elapsed_nanos":started.elapsed().as_nanos(),
            "restored_trainable_parameters":1025,"restored_stored_parameters":3073,"numerical_calls":0,"grants_created":0,"encoder_forwards":0,"adoption":"NO_ADOPTION"});
        Ok(ResearchContinuedColdReadoutV2 {decoded,manifest:full,report})
    }
}
