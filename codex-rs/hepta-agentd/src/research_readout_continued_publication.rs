//! Closed gen3 publication under the same enrolled sole Artifact owner.
//! Neither the original ACK nor a failed source postcheck can authorize retry.
use super::*;
use crate::registered_software_outcome::fresh::{ContinuedReadoutArtifactMaterialV2,ContinuedReadoutLiveV2,IssuedContinuedReadoutSourcesV2};
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use std::cell::RefCell;

const LABEL:&str="GENERATION-3";
struct Prepared {request:LearningArtifactPublishRequestV1,manifest:ValidatedArtifactManifestV2}
pub(crate) struct ResearchContinuedReadoutPublicationV2 {
    manifest:ValidatedArtifactManifestV2,dispatched:bool,returned:Result<ArtifactPublicationReceiptV1>,
    archive:Result<()>,floor:Result<()>,artifact_postcheck:Result<()>,source_postcheck:Result<()>,
}
impl ResearchContinuedReadoutPublicationV2 {
    pub(crate) fn manifest_digest(&self) -> Digest32 {self.manifest.manifest_digest}
    pub(crate) fn checked(&self) -> Result<&ArtifactPublicationReceiptV1> {
        for gate in [&self.archive,&self.floor,&self.artifact_postcheck,&self.source_postcheck] {
            if let Err(error)=gate {return Err(format!("gen3 original publication retained but unavailable: {error}").into());}
        }
        self.returned.as_ref().map_err(|error|format!("gen3 original publication failed or is unknown: {error}").into())
    }
    pub(crate) fn report(&self) -> serde_json::Value {
        serde_json::json!({"schema":"hepta.research-readout.gen3-publication-result.v2","manifest_sha256":self.manifest.manifest_digest.to_string(),
            "payload_sha256":self.manifest.manifest.bytes_digest.to_string(),"artifact_id":self.manifest.manifest.artifact_id.as_str(),
            "dispatched":self.dispatched,"original_receipt":self.returned.as_ref().ok().map(receipt),"publication_error":self.returned.as_ref().err().map(ToString::to_string),
            "archive_error":self.archive.as_ref().err().map(ToString::to_string),"floor_error":self.floor.as_ref().err().map(ToString::to_string),
            "artifact_postcheck_error":self.artifact_postcheck.as_ref().err().map(ToString::to_string),"source_postcheck_error":self.source_postcheck.as_ref().err().map(ToString::to_string),
            "authority":"registry publication only; no selection or activation","adoption":"NO_ADOPTION"})
    }
}
pub(crate) struct ResearchContinuedReadoutPublicationAttemptV2 {
    pub(crate) publication:Result<ResearchContinuedReadoutPublicationV2>,pub(crate) dataset_postcheck:Result<()>,
    pub(crate) memory_postcheck:Result<()>,pub(crate) source_archive:Result<()>,pub(crate) elapsed_nanos:u128,
}
impl ResearchContinuedReadoutPublicationAttemptV2 {
    pub(crate) fn checked(&self) -> Result<&ArtifactPublicationReceiptV1> {
        for gate in [&self.dataset_postcheck,&self.memory_postcheck,&self.source_archive] {
            if let Err(error)=gate {return Err(format!("gen3 publication outer source completion unavailable: {error}").into());}
        }
        self.publication.as_ref().map_err(|error|format!("gen3 publication preparation refused: {error}"))?.checked()
    }
    pub(crate) fn report(&self) -> serde_json::Value {
        serde_json::json!({"schema":"hepta.research-readout.gen3-publication-source-result.v2",
            "publication":self.publication.as_ref().ok().map(ResearchContinuedReadoutPublicationV2::report),
            "preparation_error":self.publication.as_ref().err().map(ToString::to_string),
            "dataset_postcheck_error":self.dataset_postcheck.as_ref().err().map(ToString::to_string),
            "memory_postcheck_error":self.memory_postcheck.as_ref().err().map(ToString::to_string),
            "source_archive_error":self.source_archive.as_ref().err().map(ToString::to_string),"actual_elapsed_nanos":self.elapsed_nanos,"adoption":"NO_ADOPTION"})
    }
}
fn receipt(value:&ArtifactPublicationReceiptV1) -> serde_json::Value {
    serde_json::json!({"operation_id":value.operation_id.as_str(),"admission_digest":value.admission_digest.to_string(),
        "registry_head_digest":value.registry_head_digest.to_string(),"witness_digest":value.witness_digest.to_string(),
        "state_digest":value.state_digest.to_string(),"acknowledged_at":value.acknowledged_at,"authority":"DENY_ALL"})
}

pub(crate) async fn publish_continued_readout_v2(owner:&RefCell<ResearchReadoutArtifactOwnerV1<'_>>,
    sources:&IssuedContinuedReadoutSourcesV2<'_, '_, '_>,material:&ContinuedReadoutArtifactMaterialV2,budget:SharedReplayConsumerBudgetV1)
    -> Result<ResearchContinuedReadoutPublicationAttemptV2> {
    let started=std::time::Instant::now();
    let used=sources.with_live(budget,|live| -> Result<_> {
        let mut actual=owner.try_borrow_mut().map_err(|_|"actual readout publisher already borrowed")?;
        material.require_live_source(live)?;live.check_current_for_owner(&actual)?;
        let prepared=actual.prepare_continued_publication(material,live)?;
        Ok(actual.finish_continued_publication(prepared,material,live))
    }).await?;
    let mut attempt=ResearchContinuedReadoutPublicationAttemptV2 {publication:used.outcome,dataset_postcheck:used.dataset_postcheck,
        memory_postcheck:used.source_postcheck,source_archive:Err("outer source return not yet archived".into()),elapsed_nanos:started.elapsed().as_nanos()};
    attempt.source_archive=(|| -> Result<()> {
        let actual=owner.try_borrow().map_err(|_|"actual original publication owner is borrowed")?;
        actual.namespace.roots.current()?;actual.roots.current()?;
        files::write_new(&actual.data,&format!("{LABEL}-SOURCE-POSTCHECK.json"),&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.readout.gen3-original-outer-source-return.v2","publication":attempt.publication.as_ref().ok().map(ResearchContinuedReadoutPublicationV2::report),
            "preparation_error":attempt.publication.as_ref().err().map(ToString::to_string),
            "dataset_postcheck_error":attempt.dataset_postcheck.as_ref().err().map(ToString::to_string),
            "memory_postcheck_error":attempt.memory_postcheck.as_ref().err().map(ToString::to_string),"source_scope_elapsed_before_archive_nanos":attempt.elapsed_nanos,
            "retry_authorized":false,"adoption":"NO_ADOPTION"}))?)?;Ok(())
    })();attempt.elapsed_nanos=started.elapsed().as_nanos();Ok(attempt)
}

impl ResearchReadoutArtifactOwnerV1<'_> {
    fn prepare_continued_publication(&mut self,material:&ContinuedReadoutArtifactMaterialV2,live:&ContinuedReadoutLiveV2<'_, '_, '_, '_, '_>) -> Result<Prepared> {
        self.current()?;material.require_live_source(live)?;live.check_current_for_owner(self)?;
        if self.expected.pending.is_some() || self.owner.registry().records().len()!=2 || material.root().digest().to_string()!=self.identity.readout_root {
            return Err("exact gen2 sole owner with no unresolved publication required".into());
        }
        for (index,node) in material.parent_manifests().iter().enumerate() {
            let id=self.identity.id(if index==0 {"authored-readout-root"} else {"fresh-readout-generation-2"})?;
            if node.manifest.artifact_id!=id || node.manifest.producer_id!=self.identity.id("fresh-readout-learner")? {
                return Err("full gen3 parents differ from this original enrolled issuer".into());
            }
            self.require_manifest_current(node)?;
        }
        let now=self.current()?;let full=material.derived_manifest(self.identity.id("fresh-readout-generation-3")?,self.identity.id("fresh-readout-learner")?,now,self.identity.expires_at)?;
        let operation=self.identity.id("publish-GENERATION-3")?;let predecessor=self.owner.registry().snapshot().head_digest;
        let admission=admit_manifest_at_withdrawal_head_v3(self.owner.withdrawal_registry(),self.owner.withdrawal_registry().head_digest(),full,now)?;
        let manifest=admission.validated_manifest.clone();
        let preview=ArtifactPublicationTransactionV1::begin(operation.clone(),admission.clone(),self.owner.withdrawal_registry(),self.owner.registry(),predecessor,now)?;
        let mut staged=self.owner.registry().clone();
        staged.append(ArtifactEvent::Register {event_id:StableId::new(format!("artifact-publication:{}",preview.intent().intent_digest))?,manifest:manifest::projection(&manifest)})?;
        let key=self.signing_key("head",self.identity.head_key)?;
        let mut signed=SignedCurrentArtifactHeadV1 {withdrawal_scope_digest:admission.withdrawal_scope_digest,binding:self.identity.storage_binding.parse()?,
            witness:RegistryHeadWitnessV1 {registry_id:self.identity.id("fresh-readout-artifacts")?,generation:Generation::new(3)?,head_digest:staged.snapshot().head_digest,
                predecessor_head_digest:predecessor,authority_epoch:1,signer_id:self.identity.id("artifact-head")?,signing_key_digest:Digest32::of_bytes(&self.identity.head_key),
                issued_at:self.current()?,expires_at:self.identity.expires_at},signature:[0;64]};
        signed.signature=key.sign(&signed.signing_bytes()).to_bytes();
        files::write_new(&self.data,&format!("{LABEL}-MANIFEST.json"),&manifest::encode(&manifest.manifest)?)?;
        files::write_new(&self.data,&format!("{LABEL}-ORIGINAL-PROOF.json"),material.original_proof())?;
        files::write_new(&self.data,&format!("{LABEL}-PUBLICATION-INTENT.json"),&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout.gen3-publication-intent.v2","operation_id":operation.as_str(),"admission_sha256":admission.admission_digest.to_string(),
            "manifest_sha256":manifest.manifest_digest.to_string(),"payload_sha256":material.digest().to_string(),"predecessor_head_sha256":predecessor.to_string(),
            "signed_head":wire::Head::of(&signed),"status":"PENDING; never retry automatically"}))?)?;
        self.current()?;let mut pending=self.expected.clone();pending.pending=Some(wire::Head::of(&signed));
        self.floor.compare_and_set(&format!("{}:readout-artifact-floor",self.namespace.pin.namespace),&self.expected,&pending)?;self.expected=pending;
        Ok(Prepared {request:LearningArtifactPublishRequestV1 {operation_id:operation,admission,payload:material.payload().to_vec(),signed_current_head:signed,
            expected_registry_predecessor_head:predecessor,now},manifest})
    }
    fn finish_continued_publication(&mut self,prepared:Prepared,material:&ContinuedReadoutArtifactMaterialV2,live:&ContinuedReadoutLiveV2<'_, '_, '_, '_, '_>)
        -> ResearchContinuedReadoutPublicationV2 {
        let Prepared {mut request,manifest}=prepared;let signed=request.signed_current_head.clone();
        let operation=request.operation_id.clone();let admission_digest=request.admission.admission_digest;
        let effect=(|| -> Result<(bool,Result<ArtifactPublicationReceiptV1>)> {
            self.current()?;material.require_live_source(live)?;live.check_current_for_owner(self)?;
            if self.expected.pending.as_ref()!=Some(&wire::Head::of(&signed)) || self.owner.registry().snapshot().head_digest!=request.expected_registry_predecessor_head {
                return Err("gen3 pending floor or actual sole owner predecessor changed".into());
            }
            self.namespace.roots.current()?;self.roots.current()?;
            live.with_publication_source(|gate| {
                let final_source=(|| -> Result<u64> {
                    let fresh=gate.current_time()?;live.recheck_parent_time_for_owner(self,fresh)?;let seconds=fresh/1000;
                    if seconds<manifest.manifest.created_at || seconds>manifest.manifest.expires_at
                        || seconds<signed.witness.issued_at || seconds>signed.witness.expires_at {
                        return Err("gen3 original manifest or signed head window ended before publication".into());
                    }Ok(seconds)
                })();
                match final_source {
                    Ok(now)=> {request.now=now;(true,self.owner.publish(request).map_err(Into::into))},
                    Err(error)=>(false,Err(error)),
                }
            })
        })();
        let (dispatched,returned)=match effect {Ok(value)=>value,Err(error)=>(false,Err(error))};
        let archive=(|| -> Result<()> {
            files::write_new(&self.data,&format!("{LABEL}-PUBLICATION-RETURN.json"),&serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.research-readout.original-gen3-publication-return.v2","dispatched":dispatched,
                "original_receipt":returned.as_ref().ok().map(receipt),"error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?)?;Ok(())
        })();
        let floor=(|| -> Result<()> {
            let ack=returned.as_ref().map_err(|error|format!("original gen3 ACK unavailable: {error}"))?;
            if archive.is_err() || ack.operation_id!=operation || ack.admission_digest!=admission_digest || ack.registry_head_digest!=signed.witness.head_digest {
                return Err("gen3 original ACK or archive differs; pending floor retained".into());
            }
            self.namespace.roots.current()?;self.roots.current()?;
            let mut committed=self.expected.clone();committed.current=Some(wire::Head::of(&signed));committed.pending=None;
            self.floor.compare_and_set(&format!("{}:readout-artifact-floor",self.namespace.pin.namespace),&self.expected,&committed)?;self.expected=committed;Ok(())
        })();
        let artifact_postcheck=(|| -> Result<()> {self.require_manifest_current(&manifest)?;
            for parent in material.parent_manifests() {self.require_manifest_current(parent)?;}
            let now=self.current()?;
            if now<manifest.manifest.created_at || now>manifest.manifest.expires_at || material.parent_manifests().iter().any(|m|now<m.manifest.created_at || now>m.manifest.expires_at) {
                return Err("new or inherited gen3 manifest expired during full postcheck".into());
            }Ok(())})();
        let source_postcheck=live.check_current_for_owner(self);
        ResearchContinuedReadoutPublicationV2 {manifest,dispatched,returned,archive,floor,artifact_postcheck,source_postcheck}
    }
}
