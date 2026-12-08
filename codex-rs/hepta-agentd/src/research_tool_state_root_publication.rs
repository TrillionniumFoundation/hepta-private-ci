//! First real publication through the enrolled Tool owner. Only authored empty
//! constants enter here. Derived learning needs its separate typed source gate.
use super::*;
use crate::policy_tool_artifact_lineage::{ToolArtifactLineageV1,decode_tool_manifest,encode_tool_manifest,projection};
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use serde_json::{Value,json};

pub(crate) struct ResearchToolStatePublicationV1 {
    manifest:ValidatedArtifactManifestV2,returned:Result<ArtifactPublicationReceiptV1>,dispatched:bool,
    archive:Result<()>,floor:Result<()>,postcheck:Result<()>,
}
impl ResearchToolStatePublicationV1 {
    pub(crate) fn checked(&self) -> Result<&ArtifactPublicationReceiptV1> {
        for result in [&self.archive,&self.floor,&self.postcheck] {if let Err(error)=result {return Err(format!("original Tool publication retained; current use refused: {error}").into());}}
        self.returned.as_ref().map_err(|error|format!("original Tool publication failed: {error}").into())
    }
    pub(crate) fn report(&self) -> Value {
        json!({"schema":"hepta.research-tool-state-root-publication-result.v1","manifest_sha256":self.manifest.manifest_digest.to_string(),
            "payload_sha256":self.manifest.manifest.bytes_digest.to_string(),"dispatched":self.dispatched,
            "original_receipt":self.returned.as_ref().ok().map(receipt),"original_error":self.returned.as_ref().err().map(ToString::to_string),
            "archive_error":self.archive.as_ref().err().map(ToString::to_string),"floor_error":self.floor.as_ref().err().map(ToString::to_string),
            "postcheck_error":self.postcheck.as_ref().err().map(ToString::to_string),"provenance":"authored empty conditional state only",
            "new_workers":0,"independent_goal_error_labels":0,"independent_science_n":0,"adoption":"NO_ADOPTION","retry_authorized":false})
    }
}
pub(super) fn receipt(value:&ArtifactPublicationReceiptV1) -> Value {
    json!({"operation_id":value.operation_id.as_str(),"admission_digest":value.admission_digest.to_string(),"registry_head_digest":value.registry_head_digest.to_string(),
        "witness_digest":value.witness_digest.to_string(),"state_digest":value.state_digest.to_string(),"acknowledged_at":value.acknowledged_at,"grants_any":value.authority.grants_any()})
}

impl ResearchToolStateArtifactOwnerV1<'_> {
    pub(crate) fn publish_authored_tool_root(&mut self,root:&AuthoredToolStateRootV1) -> Result<ResearchToolStatePublicationV1> {
        let owner=&mut self.0;let names=owner.profile.names();let now=owner.current()?;
        if owner.profile!=profile::ArtifactProfile::ToolState || owner.identity.readout_root!=root.digest().to_string()
            || owner.expected.current.is_some() || owner.expected.pending.is_some() || !owner.owner.registry().records().is_empty() {
            return Err("only the exact absent authored Tool root can initialize this profile".into());
        }
        let expires=now.checked_add(180).ok_or("Tool root time overflow")?.min(owner.identity.expires_at);
        let full=root.manifest(owner.identity.id("conditional-tool-state-root")?,owner.identity.id(names.producer)?,now,expires)?;
        let operation=owner.identity.id("publish-authored-tool-root")?;
        let predecessor=owner.owner.registry().snapshot().head_digest;
        let admission=admit_manifest_at_withdrawal_head_v3(owner.owner.withdrawal_registry(),owner.owner.withdrawal_registry().head_digest(),full,now)?;
        let manifest=admission.validated_manifest.clone();
        let preview=ArtifactPublicationTransactionV1::begin(operation.clone(),admission.clone(),owner.owner.withdrawal_registry(),owner.owner.registry(),predecessor,now)?;
        let mut staged=owner.owner.registry().clone();
        staged.append(ArtifactEvent::Register {event_id:StableId::new(format!("artifact-publication:{}",preview.intent().intent_digest))?,manifest:projection(&manifest)})?;
        let key=owner.signing_key("head",owner.identity.head_key)?;
        let mut signed=SignedCurrentArtifactHeadV1 {withdrawal_scope_digest:admission.withdrawal_scope_digest,binding:owner.identity.storage_binding.parse()?,witness:RegistryHeadWitnessV1 {
            registry_id:owner.identity.id(names.registry)?,generation:Generation::new(staged.records().len() as u64)?,head_digest:staged.snapshot().head_digest,
            predecessor_head_digest:predecessor,authority_epoch:1,signer_id:owner.identity.id(names.head)?,signing_key_digest:Digest32::of_bytes(&owner.identity.head_key),
            issued_at:owner.current()?,expires_at:owner.identity.expires_at},signature:[0;64]};
        signed.signature=key.sign(&signed.signing_bytes()).to_bytes();
        files::write_new(&owner.data,"GENERATION-1-MANIFEST.json",&encode_tool_manifest(&manifest)?)?;
        files::write_new(&owner.data,"GENERATION-1-PUBLICATION-INTENT.json",&serde_json::to_vec(&json!({
            "schema":"hepta.research-tool-state-publication-intent.v1","operation_id":operation.as_str(),"admission_sha256":admission.admission_digest.to_string(),
            "manifest_sha256":manifest.manifest_digest.to_string(),"payload_sha256":manifest.manifest.bytes_digest.to_string(),
            "predecessor_head_sha256":predecessor.to_string(),"signed_head":wire::Head::of(&signed),"status":"PENDING; no automatic replay"}))?)?;
        owner.current()?;let floor_owner=format!("{}:{}",owner.namespace.pin.namespace,names.floor_owner);
        let mut pending=owner.expected.clone();pending.pending=Some(wire::Head::of(&signed));
        owner.floor.compare_and_set(&floor_owner,&owner.expected,&pending)?;owner.expected=pending;
        let admission_time=owner.current();let dispatched=admission_time.is_ok();
        let returned:Result<ArtifactPublicationReceiptV1>=match admission_time {
            Ok(now)=>owner.owner.publish(LearningArtifactPublishRequestV1 {operation_id:operation.clone(),admission,payload:root.payload().to_vec(),
                signed_current_head:signed.clone(),expected_registry_predecessor_head:predecessor,now}).map_err(Into::into),
            Err(error)=>Err(error),
        };
        // Capture the original effect before any failing trailing check. Even
        // uncertainty after an ACK never creates permission for another write.
        let archive=(|| -> Result<()> {
            files::write_new(&owner.data,"GENERATION-1-PUBLICATION-RETURN.json",&serde_json::to_vec(&json!({
                "schema":"hepta.research-tool-state-original-publication-return.v1","dispatched":dispatched,
                "original_receipt":returned.as_ref().ok().map(receipt),"original_error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?)?;Ok(())
        })();
        let floor=(|| -> Result<()> {
            let ack=returned.as_ref().map_err(|error|format!("original Tool publication has no ACK: {error}"))?;
            if archive.is_err() || ack.operation_id!=operation || ack.admission_digest!=preview.intent().admission.admission_digest || ack.registry_head_digest!=signed.witness.head_digest {
                return Err("Tool original ACK or its durable return differs; pending floor remains closed".into());
            }
            owner.namespace.roots.current()?;owner.roots.current()?;
            let mut committed=owner.expected.clone();committed.current=Some(wire::Head::of(&signed));committed.pending=None;
            owner.floor.compare_and_set(&floor_owner,&owner.expected,&committed)?;owner.expected=committed;Ok(())
        })();
        let postcheck=owner.require_tool_manifest_current(&manifest);
        Ok(ResearchToolStatePublicationV1 {manifest,returned,dispatched,archive,floor,postcheck})
    }

    pub(crate) fn cold_authored_tool_root(&self,root:&AuthoredToolStateRootV1) -> Result<(CurrentArtifactReplaySourceV1,ToolArtifactLineageV1)> {
        let owner=&self.0;
        if owner.identity.readout_root!=root.digest().to_string() || owner.profile!=profile::ArtifactProfile::ToolState {return Err("exact enrolled Tool root required".into());}
        let full=decode_tool_manifest(&files::read(&owner.data,"GENERATION-1-MANIFEST.json",128*1024)?,owner.current()?)?;
        if full.manifest.artifact_id!=owner.identity.id("conditional-tool-state-root")? {return Err("original authored Tool identity changed".into());}
        let lineage=ToolArtifactLineageV1::from_manifests(root,vec![full.manifest.clone()])?;
        owner.require_tool_manifest_current(&full)?;
        let reader=ArtifactOwnerCurrentReaderV1::open_existing(&owner.root,owner.identity.trust()?,owner.expected.current.as_ref().ok_or("Tool CURRENT floor absent")?.native()?,owner.current()?)?;
        let view=reader.current_registry_view(owner.current()?)?;let receipt=view.receipt();
        let store=files::open_directory(&owner.data,"store")?;
        let registries=files::open_directory(&store,"registries")?;let payloads=files::open_directory(&store,"payloads")?;
        let loaded=load_pinned_candidate(files::open_file(&registries,&format!("{}-{}.snapshot",receipt.head_digest,receipt.file_digest))?,
            files::open_file(&payloads,&format!("{}-{}.bin",full.manifest.artifact_id,full.manifest.bytes_digest))?,
            PinnedCandidateSpec {registry_receipt:receipt,manifest:projection(&full)})?;
        if loaded.bytes()!=root.payload() {return Err("cold Tool root differs from its full authored empty bytes".into());}
        reader.revalidate_current_registry_view(&view,owner.current()?)?;owner.owner.revalidate_current_registry_view(&view,owner.current()?)?;
        owner.require_tool_manifest_current(&full)?;
        Ok((CurrentArtifactReplaySourceV1::new(reader,loaded),lineage))
    }
}

impl ResearchArtifactOwnerV1<'_> {
    pub(super) fn require_tool_manifest_current(&self,full:&ValidatedArtifactManifestV2) -> Result<()> {
        let view=self.owner.current_registry_view(self.current()?)?;
        if full.manifest.kind!=ArtifactKind::Policy || view.registry().manifest(&full.manifest.artifact_id)!=Some(&projection(full))
            || !view.registry().is_eligible(&full.manifest.artifact_id)
            || self.owner.withdrawal_registry().admit_manifest(full.manifest.clone(),self.current()?)?!=*full {
            return Err("complete Tool manifest or original source withdrawal differs".into());
        }
        let now=self.current()?;self.owner.revalidate_current_registry_view(&view,now)?;
        if now<full.manifest.created_at || now>full.manifest.expires_at {return Err("Tool manifest expired during full verification".into());}Ok(())
    }
}

#[cfg(test)]
#[path="research_tool_state_root_publication_tests.rs"]
mod tests;
