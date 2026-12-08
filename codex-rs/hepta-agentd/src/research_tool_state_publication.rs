//! Typed derived publication through the same enrolled sole writer. Source
//! checks never reenter a held mutable RefCell; every actual ACK is retained.
use super::*;
use crate::file_learning_custody::FrozenToolStateDatasetEntryV1;
use crate::policy_tool_artifact_lineage::{ToolArtifactLineageV1,encode_tool_manifest,projection};
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_history::OriginalToolStateTransitionV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::policy_tool_state_update::PolicyToolStateArtifactMaterialV1;
use std::cell::RefCell;
use serde_json::{Value,json};
use super::tool_root_publication::receipt;

pub(crate) struct ResearchToolStateDerivedPublicationV1 {
    manifest:ValidatedArtifactManifestV2,dispatched:bool,returned:Result<ArtifactPublicationReceiptV1>,
    archive:Result<()>,floor:Result<()>,artifact_postcheck:Result<()>,source_postcheck:Result<()>,
    source_archive:Result<()>,elapsed_nanos:u128,
}
impl ResearchToolStateDerivedPublicationV1 {
    pub(crate) fn checked(&self) -> Result<&ArtifactPublicationReceiptV1> {
        for result in [&self.archive,&self.floor,&self.artifact_postcheck,&self.source_postcheck,&self.source_archive] {
            if let Err(error)=result {return Err(format!("original Tool publication retained; current use refused: {error}").into());}
        }
        self.returned.as_ref().map_err(|error|format!("original Tool writer returned: {error}").into())
    }
    pub(crate) fn report(&self) -> Value {
        json!({"schema":"hepta.research-tool-state-derived-publication.v1","manifest_sha256":self.manifest.manifest_digest.to_string(),
            "artifact_id":self.manifest.manifest.artifact_id.as_str(),"generation":self.manifest.manifest.generation.get(),
            "payload_sha256":self.manifest.manifest.bytes_digest.to_string(),"dispatched":self.dispatched,
            "original_receipt":self.returned.as_ref().ok().map(receipt),"original_error":self.returned.as_ref().err().map(ToString::to_string),
            "return_archive_error":self.archive.as_ref().err().map(ToString::to_string),"floor_error":self.floor.as_ref().err().map(ToString::to_string),
            "artifact_postcheck_error":self.artifact_postcheck.as_ref().err().map(ToString::to_string),
            "source_postcheck_error":self.source_postcheck.as_ref().err().map(ToString::to_string),
            "source_postcheck_archive_error":self.source_archive.as_ref().err().map(ToString::to_string),"actual_elapsed_nanos":self.elapsed_nanos,
            "historical_tool_execution_custody":false,"native_dataset_v3":false,"independent_goal_error_labels":0,
            "independent_science_n":0,"adoption":"NO_ADOPTION","retry_authorized":false})
    }
}
struct Prepared {
    request:LearningArtifactPublishRequestV1,manifest:ValidatedArtifactManifestV2,label:String,
}

/// Only the actual captured worker's typed material and opaque live Dataset can
/// call this entry. Historical proof bytes alone cannot publish a descendant.
pub(crate) fn publish_derived_tool_state_v1(owner:&RefCell<ResearchToolStateArtifactOwnerV1<'_>>,
    root:&AuthoredToolStateRootV1,history:&ResearchToolStateHistoryV1,material:&PolicyToolStateArtifactMaterialV1,
    config:&PolicyToolStateProcessConfigV1,identity:&PolicyToolStateIdentityV1,current:&FrozenToolStateDatasetEntryV1<'_>,
) -> Result<ResearchToolStateDerivedPublicationV1> {
    let started=std::time::Instant::now();material.check_current(current)?;
    let prepared={
        let mut writer=owner.try_borrow_mut().map_err(|_|"sole enrolled Tool writer is already borrowed before preparation")?;
        writer.0.prepare_tool_derived(root,history,material,config,identity)?
    };
    // All complete manifest/proof hashing, journal fsyncs and pending-floor I/O
    // precede this fresh actual source/role gate; no owner borrow is held here.
    let source_admission=material.check_current(current);
    let mut captured={
        let mut writer=owner.try_borrow_mut().map_err(|_|"sole enrolled Tool writer is already borrowed before effect; pending intent retained")?;
        writer.0.finish_tool_derived(prepared,history,source_admission,current)
    };
    // The original native return and floor result already exist independently.
    captured.source_postcheck=material.check_current(current);
    captured.source_archive=(|| -> Result<()> {
        let writer=owner.try_borrow().map_err(|_|"sole enrolled Tool owner unavailable for original postcheck archive")?;
        files::write_new(&writer.0.data,&format!("GENERATION-{}-SOURCE-POSTCHECK.json",captured.manifest.manifest.generation.get()),
            &serde_json::to_vec(&json!({"schema":"hepta.tool-original-publication-source-postcheck.v1",
                "original_receipt":captured.returned.as_ref().ok().map(receipt),"original_error":captured.returned.as_ref().err().map(ToString::to_string),
                "source_postcheck_error":captured.source_postcheck.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?)?;Ok(())
    })();
    captured.elapsed_nanos=started.elapsed().as_nanos();Ok(captured)
}

impl ResearchToolStateArtifactOwnerV1<'_> {
    pub(crate) fn next_tool_artifact_ids(&self,history:&ResearchToolStateHistoryV1) -> Result<(StableId,StableId)> {
        self.0.require_tool_history_current(history)?;
        Ok((self.0.tool_artifact_id(history.leaf().manifest.generation.get().checked_add(1).ok_or("Tool generation overflow")?)?,
            self.0.identity.id(self.0.profile.names().producer)?))
    }
}
impl ResearchArtifactOwnerV1<'_> {
    fn prepare_tool_derived(&mut self,root:&AuthoredToolStateRootV1,history:&ResearchToolStateHistoryV1,
        material:&PolicyToolStateArtifactMaterialV1,config:&PolicyToolStateProcessConfigV1,identity:&PolicyToolStateIdentityV1) -> Result<Prepared> {
        self.require_tool_history_current(history)?;
        let full=validate_artifact_manifest_v2(material.manifest().clone(),self.current()?)?;let m=&full.manifest;
        let generation=history.leaf().manifest.generation.get().checked_add(1).ok_or("Tool generation overflow")?;
        let registered=self.owner.registry().records().iter().filter(|record|matches!(record.event,ArtifactEvent::Register {..})).count();
        if self.expected.pending.is_some() || root.digest()!=history.root || root.identity()!=identity.value() || registered!=history.nodes.len()
            || m.artifact_id!=self.tool_artifact_id(generation)? || m.generation.get()!=generation
            || m.producer_id!=self.identity.id(self.profile.names().producer)? || m.provenance_mode!=ProvenanceModeV1::DatasetDerived
            || m.lineage_digests!=[Digest32::of_bytes(material.original_proof())]
            || m.bytes_digest!=Digest32::of_bytes(material.payload()) || m.encoded_size_bytes!=material.payload().len() as u64 {
            return Err("new exact typed Tool descendant and original sole parent required".into());
        }
        let transition=OriginalToolStateTransitionV1::decode(material.original_proof(),m.lineage_digests[0],history.payload(),material.payload(),config,identity)?;
        transition.require_complete_prior_lineage(history.lineage())?;
        let pin=transition.prior_spec()?;
        if pin.manifest!=projection(history.leaf()) || m.source_dataset_digests!=[transition.dataset_digest()] {
            return Err("derived Tool Dataset and full numerical prior do not join their actual parent".into());
        }
        let view=self.owner.current_registry_view(self.current()?)?;let prior=pin.registry_receipt;
        if prior.binding!=view.receipt().binding || prior.records==0
            || view.registry().records().get(prior.records-1).map(|record|record.chain_digest)!=Some(prior.head_digest) {
            return Err("actual typed Tool material came from another Artifact owner or forked prior registry".into());
        }
        let store=files::open_directory(&self.data,"store")?;let registries=files::open_directory(&store,"registries")?;
        let payloads=files::open_directory(&store,"payloads")?;let parent=&history.leaf().manifest;
        let original_prior=load_pinned_candidate(files::open_file(&registries,&format!("{}-{}.snapshot",prior.head_digest,prior.file_digest))?,
            files::open_file(&payloads,&format!("{}-{}.bin",parent.artifact_id,parent.bytes_digest))?,pin)?;
        if original_prior.bytes()!=history.payload() {return Err("complete original Tool parent bytes differ at publication".into());}
        self.owner.revalidate_current_registry_view(&view,self.current()?)?;
        let mut ancestors=history.nodes.iter().map(|node|node.manifest.clone()).collect::<Vec<_>>();ancestors.push(m.clone());
        ToolArtifactLineageV1::from_manifests(root,ancestors)?;
        let names=self.profile.names();let now=self.current()?;let operation=self.identity.id(&format!("publish-conditional-tool-state-generation-{generation}"))?;
        let predecessor=self.owner.registry().snapshot().head_digest;
        let admission=admit_manifest_at_withdrawal_head_v3(self.owner.withdrawal_registry(),self.owner.withdrawal_registry().head_digest(),m.clone(),now)?;
        let preview=ArtifactPublicationTransactionV1::begin(operation.clone(),admission.clone(),self.owner.withdrawal_registry(),self.owner.registry(),predecessor,now)?;
        let mut staged=self.owner.registry().clone();
        staged.append(ArtifactEvent::Register {event_id:StableId::new(format!("artifact-publication:{}",preview.intent().intent_digest))?,manifest:projection(&full)})?;
        let key=self.signing_key("head",self.identity.head_key)?;
        let mut signed=SignedCurrentArtifactHeadV1 {withdrawal_scope_digest:admission.withdrawal_scope_digest,binding:self.identity.storage_binding.parse()?,witness:RegistryHeadWitnessV1 {
            registry_id:self.identity.id(names.registry)?,generation:Generation::new(staged.records().len() as u64)?,head_digest:staged.snapshot().head_digest,
            predecessor_head_digest:predecessor,authority_epoch:1,signer_id:self.identity.id(names.head)?,signing_key_digest:Digest32::of_bytes(&self.identity.head_key),
            issued_at:self.current()?,expires_at:self.identity.expires_at},signature:[0;64]};
        signed.signature=key.sign(&signed.signing_bytes()).to_bytes();let label=format!("GENERATION-{generation}");
        files::write_new(&self.data,&format!("{label}-MANIFEST.json"),&encode_tool_manifest(&full)?)?;
        files::write_new(&self.data,&format!("{label}-ORIGINAL-PROOF.json"),material.original_proof())?;
        files::write_new(&self.data,&format!("{label}-PUBLICATION-INTENT.json"),&serde_json::to_vec(&json!({
            "schema":"hepta.research-tool-state-derived-publication-intent.v1","operation_id":operation.as_str(),"admission_sha256":admission.admission_digest.to_string(),
            "manifest_sha256":full.manifest_digest.to_string(),"payload_sha256":m.bytes_digest.to_string(),"original_proof_sha256":m.lineage_digests[0].to_string(),
            "complete_prior_history":history.report(),"signed_head":wire::Head::of(&signed),"status":"PENDING; no automatic replay"}))?)?;
        self.current()?;let mut pending=self.expected.clone();pending.pending=Some(wire::Head::of(&signed));
        self.floor.compare_and_set(&format!("{}:{}",self.namespace.pin.namespace,names.floor_owner),&self.expected,&pending)?;self.expected=pending;
        Ok(Prepared {request:LearningArtifactPublishRequestV1 {operation_id:operation,admission,payload:material.payload().to_vec(),
            signed_current_head:signed,expected_registry_predecessor_head:predecessor,now},manifest:full,label})
    }
    fn finish_tool_derived(&mut self,prepared:Prepared,history:&ResearchToolStateHistoryV1,source_admission:Result<()>,
        current:&FrozenToolStateDatasetEntryV1<'_>) -> ResearchToolStateDerivedPublicationV1 {
        let Prepared {mut request,manifest,label}=prepared;
        let signed=request.signed_current_head.clone();let operation=request.operation_id.clone();let admission=request.admission.admission_digest;
        let effect=source_admission.and_then(|()| -> Result<(bool,Result<ArtifactPublicationReceiptV1>)> {
            self.current()?;
            if self.expected.pending.as_ref()!=Some(&wire::Head::of(&signed)) || self.owner.registry().snapshot().head_digest!=request.expected_registry_predecessor_head {
                return Err("prepared Tool effect differs from actual pending floor or sole writer predecessor".into());
            }
            current.with_verified_roles(|gate| {
                // Actual Artifact I/O, actual role verification and actual
                // Memory authority I/O have finished. Only bounded in-memory
                // window checks follow the final protected clock observation.
                let final_admission=(|| -> Result<u64> {
                    let fresh=self.namespace.clock.now_unix_ms()?;
                    self.recheck_tool_observed_time(fresh)?;
                    history.lineage().recheck_observed_time(fresh/1000)?;
                    gate.recheck_observed_time(fresh)?;
                    Ok(fresh/1000)
                })();
                match final_admission {
                    Ok(now)=>{request.now=now;(true,self.owner.publish(request).map_err(Into::into))},
                    Err(error)=>(false,Err(error)),
                }
            })
        });
        let (dispatched,returned)=match effect { Ok(value)=>value,Err(error)=>(false,Err(error)) };
        let archive=(|| -> Result<()> {
            files::write_new(&self.data,&format!("{label}-PUBLICATION-RETURN.json"),&serde_json::to_vec(&json!({
                "schema":"hepta.research-tool-state-original-publication-return.v1","dispatched":dispatched,
                "original_receipt":returned.as_ref().ok().map(receipt),"original_error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?)?;Ok(())
        })();
        let floor=(|| -> Result<()> {
            let ack=returned.as_ref().map_err(|error|format!("original Tool writer has no ACK: {error}"))?;
            if archive.is_err() || ack.operation_id!=operation || ack.admission_digest!=admission || ack.registry_head_digest!=signed.witness.head_digest {
                return Err("actual Tool ACK or durable return differs; pending floor retained".into());
            }
            self.namespace.roots.current()?;self.roots.current()?;
            let mut committed=self.expected.clone();committed.current=Some(wire::Head::of(&signed));committed.pending=None;
            self.floor.compare_and_set(&format!("{}:{}",self.namespace.pin.namespace,self.profile.names().floor_owner),&self.expected,&committed)?;
            self.expected=committed;Ok(())
        })();
        let artifact_postcheck=(|| -> Result<()> {
            self.require_tool_manifest_current(&manifest)?;self.require_tool_history_current(history)?;
            let fresh=self.namespace.clock.now_unix_ms()?;self.recheck_tool_observed_time(fresh)?;
            if fresh/1000<manifest.manifest.created_at || fresh/1000>manifest.manifest.expires_at {
                return Err("new Tool manifest expired during full ancestor postcheck".into());
            }Ok(())
        })();
        ResearchToolStateDerivedPublicationV1 {manifest,dispatched,returned,archive,floor,artifact_postcheck,
            source_postcheck:Err("original source postcheck not yet observed".into()),source_archive:Err("original source postcheck not yet archived".into()),elapsed_nanos:0}
    }
}
