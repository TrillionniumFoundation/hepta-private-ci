//! Complete enrolled Tool history, including every parent payload and original
//! update proof. This data never substitutes for the live source scope.
use super::*;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use crate::policy_tool_artifact_lineage::{ToolArtifactLineageV1,decode_tool_manifest,projection};
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_history::OriginalToolStateTransitionV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;

const MAX_COMPLETE_BYTES:usize=64*1024*1024;
pub(crate) struct ResearchToolStateHistoryV1 {
    pub(super) enrollment:String,pub(super) root:Digest32,pub(super) nodes:Vec<ValidatedArtifactManifestV2>,
    payloads:Vec<Vec<u8>>,proofs:Vec<Vec<u8>>,lineage:ToolArtifactLineageV1,
}
impl ResearchToolStateHistoryV1 {
    pub(crate) fn lineage(&self) -> &ToolArtifactLineageV1 {&self.lineage}
    pub(crate) fn leaf(&self) -> &ValidatedArtifactManifestV2 {self.nodes.last().expect("checked nonempty Tool history")}
    pub(crate) fn payload(&self) -> &[u8] {self.payloads.last().expect("checked nonempty Tool payload history")}
    pub(crate) fn report(&self) -> serde_json::Value {
        serde_json::json!({"schema":"hepta.complete-cold-tool-history.v1","enrollment_sha256":self.enrollment,"root_sha256":self.root.to_string(),
            "full_manifest_sha256":self.nodes.iter().map(|node|node.manifest_digest.to_string()).collect::<Vec<_>>(),
            "payload_sha256":self.payloads.iter().map(|bytes|Digest32::of_bytes(bytes).to_string()).collect::<Vec<_>>(),
            "original_proof_sha256":self.proofs.iter().map(|bytes|Digest32::of_bytes(bytes).to_string()).collect::<Vec<_>>(),
            "native_authority":false,"independent_science_n":0,"independent_goal_error_labels":0,"adoption":"NO_ADOPTION"})
    }
}

impl ResearchToolStateArtifactOwnerV1<'_> {
    /// Select only the latest registered generation in this closed linear
    /// profile. A failed/ineligible descendant never falls back to an old root.
    pub(crate) fn cold_tool_state(&self,root:&AuthoredToolStateRootV1,config:&PolicyToolStateProcessConfigV1,
        identity:&PolicyToolStateIdentityV1) -> Result<(CurrentArtifactReplaySourceV1,ResearchToolStateHistoryV1)> {
        let owner=&self.0;let now=owner.current()?;
        if owner.profile!=profile::ArtifactProfile::ToolState || owner.identity.readout_root!=root.digest().to_string()
            || root.identity()!=identity.value() {return Err("complete original enrolled Tool root and producer identity required".into());}
        let reader=ArtifactOwnerCurrentReaderV1::open_existing(&owner.root,owner.identity.trust()?,
            owner.expected.current.as_ref().ok_or("independent Tool CURRENT floor absent")?.native()?,now)?;
        let view=reader.current_registry_view(now)?;
        let registered=view.registry().records().iter().filter_map(|record|match &record.event {
            ArtifactEvent::Register {manifest,..}=>Some(manifest),ArtifactEvent::Quarantine(_)|ArtifactEvent::Revoke(_)=>None,
        }).collect::<Vec<_>>();
        if !(1..=64).contains(&registered.len()) {return Err("complete bounded enrolled Tool generation list required".into());}
        let store=files::open_directory(&owner.data,"store")?;let registries=files::open_directory(&store,"registries")?;
        let payload_dir=files::open_directory(&store,"payloads")?;let receipt=view.receipt();
        let mut nodes:Vec<ValidatedArtifactManifestV2>=Vec::new();let mut payloads:Vec<Vec<u8>>=Vec::new();let mut proofs=Vec::new();
        let mut grant_cuts=Vec::new();
        let mut total=0_usize;let mut loaded_leaf=None;
        for (index,registered) in registered.into_iter().enumerate() {
            let generation=index as u64+1;
            let raw=files::read(&owner.data,&format!("GENERATION-{generation}-MANIFEST.json"),128*1024)?;
            total=account(total,raw.len())?;let full=decode_tool_manifest(&raw,now)?;
            if projection(&full)!=*registered || full.manifest.generation.get()!=generation
                || full.manifest.artifact_id!=owner.tool_artifact_id(generation)?
                || full.manifest.producer_id!=owner.identity.id(owner.profile.names().producer)?
                || !view.registry().is_eligible(&full.manifest.artifact_id)
                || owner.owner.withdrawal_registry().admit_manifest(full.manifest.clone(),now)?!=full {
                return Err("complete Tool manifest or actual ancestor eligibility/withdrawal differs".into());
            }
            total=account(total,usize::try_from(full.manifest.encoded_size_bytes)?)?;
            let loaded=load_pinned_candidate(files::open_file(&registries,&format!("{}-{}.snapshot",receipt.head_digest,receipt.file_digest))?,
                files::open_file(&payload_dir,&format!("{}-{}.bin",full.manifest.artifact_id,full.manifest.bytes_digest))?,
                PinnedCandidateSpec {registry_receipt:receipt,manifest:projection(&full)})?;
            if index==0 {
                if loaded.bytes()!=root.payload() {return Err("full empty authored Tool root changed".into());}
            } else {
                let proof=files::read(&owner.data,&format!("GENERATION-{generation}-ORIGINAL-PROOF.json"),MAX_COMPLETE_BYTES-total)?;
                total=account(total,proof.len())?;
                if full.manifest.lineage_digests.len()!=1 {return Err("one complete original Tool transition proof required".into());}
                let parent=&nodes[index-1];let prior=&payloads[index-1];
                let transition=OriginalToolStateTransitionV1::decode(&proof,full.manifest.lineage_digests[0],prior,loaded.bytes(),config,identity)?;
                if full.manifest.source_dataset_digests!=[transition.dataset_digest()] {
                    return Err("original Tool update Dataset differs from its complete registered manifest".into());
                }
                let prefix=ToolArtifactLineageV1::from_manifests(root,nodes.iter().map(|node|node.manifest.clone()).collect())?;
                transition.require_complete_prior_lineage(&prefix)?;
                let pin=transition.prior_spec()?;let historical=pin.registry_receipt;
                if pin.manifest!=projection(parent) || historical.binding!=receipt.binding || historical.records==0
                    || view.registry().records().get(historical.records-1).map(|record|record.chain_digest)!=Some(historical.head_digest) {
                    return Err("historical Tool prior pin is not the complete original parent in this actual owner prefix".into());
                }
                let old=load_pinned_candidate(files::open_file(&registries,&format!("{}-{}.snapshot",historical.head_digest,historical.file_digest))?,
                    files::open_file(&payload_dir,&format!("{}-{}.bin",parent.manifest.artifact_id,parent.manifest.bytes_digest))?,pin)?;
                if old.bytes()!=prior {return Err("full historical pinned parent bytes changed".into());}
                grant_cuts.push(transition.into_original_grant_cut()?);
                proofs.push(proof);
            }
            payloads.push(loaded.bytes().to_vec());nodes.push(full);loaded_leaf=Some(loaded);
        }
        let lineage=ToolArtifactLineageV1::from_manifests(root,nodes.iter().map(|node|node.manifest.clone()).collect())?
            .with_complete_original_grants(&grant_cuts)?;
        let fresh=owner.current()?;reader.revalidate_current_registry_view(&view,fresh)?;
        owner.owner.revalidate_current_registry_view(&view,fresh)?;
        // No full hashes or filesystem loads follow this final protected clock.
        let fresh=owner.namespace.clock.now_unix_ms()?;
        owner.recheck_tool_observed_time(fresh)?;
        lineage.recheck_observed_time(fresh/1000)?;
        Ok((CurrentArtifactReplaySourceV1::new(reader,loaded_leaf.ok_or("complete Tool leaf absent")?),
            ResearchToolStateHistoryV1 {enrollment:owner.expected.identity_sha256.clone(),root:root.digest(),nodes,payloads,proofs,lineage}))
    }
}
fn account(total:usize,bytes:usize) -> Result<usize> {
    let total=total.checked_add(bytes).ok_or("complete Tool history size overflow")?;
    if total>MAX_COMPLETE_BYTES {return Err("complete Tool history exceeds its fixed total byte bound".into());}Ok(total)
}
impl ResearchArtifactOwnerV1<'_> {
    pub(super) fn tool_artifact_id(&self,generation:u64) -> Result<StableId> {
        if !(1..=64).contains(&generation) {return Err("bounded Tool generation required".into());}
        self.identity.id(&if generation==1 {"conditional-tool-state-root".into()} else {format!("conditional-tool-state-generation-{generation}")})
    }
    pub(super) fn require_tool_history_current(&self,history:&ResearchToolStateHistoryV1) -> Result<()> {
        if history.enrollment!=self.expected.identity_sha256 || history.root.to_string()!=self.identity.readout_root {
            return Err("complete Tool history belongs to another original enrollment".into());
        }
        let now=self.current()?;let view=self.owner.current_registry_view(now)?;
        for full in &history.nodes {
            if view.registry().manifest(&full.manifest.artifact_id)!=Some(&projection(full))
                || !view.registry().is_eligible(&full.manifest.artifact_id)
                || self.owner.withdrawal_registry().admit_manifest(full.manifest.clone(),now)?!=*full {
                return Err("original Tool ancestor or Dataset withdrawal no longer admits the parent".into());
            }
        }
        let now=self.current()?;self.owner.revalidate_current_registry_view(&view,now)?;
        let fresh=self.namespace.clock.now_unix_ms()?;self.recheck_tool_observed_time(fresh)?;
        history.lineage.recheck_observed_time(fresh/1000)
    }
}
