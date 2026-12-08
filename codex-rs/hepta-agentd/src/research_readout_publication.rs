//! Actual signed publication. A returned owner ACK survives every later source
//! or authority failure; no failed attempt is automatically repeated.
use super::*;
use crate::registered_software_outcome::fresh::{FreshGoalErrorLiveV1,FreshReadoutArtifactMaterialV1};

enum Source<'a,'b,'c> {Authored,Derived(&'a FreshGoalErrorLiveV1<'b,'c>)}
impl Source<'_, '_, '_> {
    fn current(&self) -> Result<()> {match self {Self::Authored=>Ok(()),Self::Derived(live)=>live.check_current()}}
    fn require_profile(&self,full:&LearningArtifactManifestV2) -> Result<()> {
        let valid=match self {Self::Authored=>full.provenance_mode==ProvenanceModeV1::DatasetIndependent && full.source_dataset_digests.is_empty() && full.generation.get()==1,
            Self::Derived(live)=>full.provenance_mode==ProvenanceModeV1::DatasetDerived && full.source_dataset_digests==vec![live.dataset().native_receipt().snapshot.dataset_digest] && full.generation.get()==2};
        if !valid {return Err("closed original source mode differs from this publication profile".into());}Ok(())
    }
}

pub(crate) struct ResearchReadoutPublicationV1 {
    manifest:ValidatedArtifactManifestV2,dispatched:bool,
    returned:Result<ArtifactPublicationReceiptV1>,floor:Result<()>,archive:Result<()>,postcheck:Result<()>,source_postcheck:Result<()>,
}
impl ResearchReadoutPublicationV1 {
    pub(crate) fn checked(&self) -> Result<&ArtifactPublicationReceiptV1> {
        for value in [&self.floor,&self.archive,&self.postcheck,&self.source_postcheck] {if let Err(error)=value {return Err(format!("publication original retained, use refused: {error}").into());}}
        self.returned.as_ref().map_err(|error|format!("original publication refused: {error}").into())
    }
    pub(crate) fn report(&self) -> serde_json::Value {
        serde_json::json!({"schema":"hepta.research-readout-publication-result.v1","manifest_sha256":self.manifest.manifest_digest.to_string(),
            "artifact_id":self.manifest.manifest.artifact_id.as_str(),"payload_sha256":self.manifest.manifest.bytes_digest.to_string(),
            "dispatched":self.dispatched,"original_receipt":self.returned.as_ref().ok().map(receipt),"publication_error":self.returned.as_ref().err().map(ToString::to_string),
            "floor_error":self.floor.as_ref().err().map(ToString::to_string),"archive_error":self.archive.as_ref().err().map(ToString::to_string),
            "artifact_postcheck_error":self.postcheck.as_ref().err().map(ToString::to_string),"source_postcheck_error":self.source_postcheck.as_ref().err().map(ToString::to_string),
            "source_scope":if self.manifest.manifest.provenance_mode==ProvenanceModeV1::DatasetIndependent {"authored constants only; no Dataset permission asserted"} else {"actual original native Dataset and live Replay"},
            "authority":"registry only; no selection or activation","adoption":"NO_ADOPTION"})
    }
}
fn receipt(value:&ArtifactPublicationReceiptV1) -> serde_json::Value {
    serde_json::json!({"operation_id":value.operation_id.as_str(),"admission_digest":value.admission_digest.to_string(),"registry_head_digest":value.registry_head_digest.to_string(),
        "witness_digest":value.witness_digest.to_string(),"state_digest":value.state_digest.to_string(),"acknowledged_at":value.acknowledged_at,"authority":"DENY_ALL"})
}

impl ResearchReadoutArtifactOwnerV1<'_> {
    pub(crate) fn publish_authored_root(&mut self,material:&FreshReadoutArtifactMaterialV1) -> Result<ResearchReadoutPublicationV1> {
        let now=self.current()?;
        if self.expected.current.is_some() || !self.owner.registry().records().is_empty() || material.root().digest().to_string()!=self.identity.readout_root {
            return Err("only the original absent authored-root publication may initialize this store".into());
        }
        let manifest=material.root_manifest(self.identity.id("authored-readout-root")?,self.identity.id("fresh-readout-learner")?,now,self.identity.expires_at)?;
        self.publish_exact("ROOT",manifest,material.root().payload(),Source::Authored)
    }
    pub(crate) fn publish_fresh_readout(&mut self,material:&FreshReadoutArtifactMaterialV1,live:&FreshGoalErrorLiveV1<'_, '_>) -> Result<ResearchReadoutPublicationV1> {
        live.check_current()?;let now=self.current()?;
        if self.owner.registry().records().len()!=1 || material.dataset_digest()?!=live.dataset().native_receipt().snapshot.dataset_digest
            || material.root().digest().to_string()!=self.identity.readout_root {return Err("first actual native readout descendant and same live Dataset required".into());}
        let parent=manifest::decode(&files::read(&self.data,"ROOT-MANIFEST.json",128*1024)?,now)?;
        self.require_manifest_current(&parent)?;
        let now=self.current()?;
        let derived=material.derived_manifest(&parent,self.identity.id("fresh-readout-generation-2")?,self.identity.id("fresh-readout-learner")?,now,self.identity.expires_at)?;
        live.check_current()?;
        self.publish_exact("TRAINED",derived,material.payload(),Source::Derived(live))
    }

    pub(super) fn require_manifest_current(&self,full:&ValidatedArtifactManifestV2) -> Result<()> {
        let view=self.owner.current_registry_view(self.current()?)?;
        let now=self.current()?;self.owner.revalidate_current_registry_view(&view,now)?;
        if view.registry().manifest(&full.manifest.artifact_id)!=Some(&manifest::projection(full)) || !view.registry().is_eligible(&full.manifest.artifact_id)
            || self.owner.withdrawal_registry().admit_manifest(full.manifest.clone(),now)?!=*full {return Err("full readout lineage is no longer current".into());}
        Ok(())
    }

    // No generic external request or signing API: callers above supply only
    // actual material. The test below uses an explicit authored constant root.
    fn publish_exact(&mut self,label:&str,full:LearningArtifactManifestV2,payload:&[u8],source:Source<'_, '_, '_>) -> Result<ResearchReadoutPublicationV1> {
        source.require_profile(&full)?;source.current()?;
        let now=self.current()?;
        if self.expected.pending.is_some() || !matches!(label,"ROOT"|"TRAINED") || full.producer_id!=self.identity.id("fresh-readout-learner")?
            || full.objective_class_digest.to_string()!=self.namespace.identity.objective_sha256
            || full.bytes_digest!=Digest32::of_bytes(payload) || full.encoded_size_bytes!=payload.len() as u64 {
            return Err("exact bounded material and independent original issuer required".into());
        }
        let operation=self.identity.id(&format!("publish-{label}"))?;
        let predecessor=self.owner.registry().snapshot().head_digest;
        let admission=admit_manifest_at_withdrawal_head_v3(self.owner.withdrawal_registry(),self.owner.withdrawal_registry().head_digest(),full,now)?;
        let manifest=admission.validated_manifest.clone();
        let preview=ArtifactPublicationTransactionV1::begin(operation.clone(),admission.clone(),self.owner.withdrawal_registry(),self.owner.registry(),predecessor,now)?;
        let mut staged=self.owner.registry().clone();
        staged.append(ArtifactEvent::Register {event_id:StableId::new(format!("artifact-publication:{}",preview.intent().intent_digest))?,manifest:manifest::projection(&manifest)})?;
        let key=self.signing_key("head",self.identity.head_key)?;
        let mut signed=SignedCurrentArtifactHeadV1 {withdrawal_scope_digest:admission.withdrawal_scope_digest,binding:self.identity.storage_binding.parse()?,witness:RegistryHeadWitnessV1 {
            registry_id:self.identity.id("fresh-readout-artifacts")?,generation:Generation::new(staged.records().len() as u64)?,head_digest:staged.snapshot().head_digest,
            predecessor_head_digest:predecessor,authority_epoch:1,signer_id:self.identity.id("artifact-head")?,signing_key_digest:Digest32::of_bytes(&self.identity.head_key),
            issued_at:self.current()?,expires_at:self.identity.expires_at,
        },signature:[0;64]};
        signed.signature=key.sign(&signed.signing_bytes()).to_bytes();
        files::write_new(&self.data,&format!("{label}-MANIFEST.json"),&manifest::encode(&manifest.manifest)?)?;
        files::write_new(&self.data,&format!("{label}-PUBLICATION-INTENT.json"),&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout-publication-intent.v1","operation_id":operation.as_str(),"admission_sha256":admission.admission_digest.to_string(),
            "manifest_sha256":manifest.manifest_digest.to_string(),"payload_sha256":manifest.manifest.bytes_digest.to_string(),
            "predecessor_head_sha256":predecessor.to_string(),"signed_head":wire::Head::of(&signed),"effect_status":"PENDING; never retry automatically"}))?)?;
        self.current()?;
        let mut pending=self.expected.clone();pending.pending=Some(wire::Head::of(&signed));
        self.floor.compare_and_set(&format!("{}:readout-artifact-floor",self.namespace.pin.namespace),&self.expected,&pending)?;
        self.expected=pending;
        let final_admission=(|| -> Result<u64> {let now=self.current()?;source.current()?;Ok(now)})();
        let dispatched=final_admission.is_ok();
        let returned:Result<ArtifactPublicationReceiptV1>=match final_admission {
            Ok(now)=>self.owner.publish(LearningArtifactPublishRequestV1 {operation_id:operation.clone(),admission,payload:payload.to_vec(),signed_current_head:signed.clone(),
                expected_registry_predecessor_head:predecessor,now}).map_err(Into::into),
            Err(error)=>Err(error),
        };
        // Nothing below may erase the original terminal result or authorize a
        // second effect. Historical receipt durability is separate from expiry.
        let archive=(|| -> Result<()> {
            files::write_new(&self.data,&format!("{label}-PUBLICATION-RETURN.json"),&serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.research-readout-original-publication-return.v1","dispatched":dispatched,"original_receipt":returned.as_ref().ok().map(receipt),
                "error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?)?;Ok(())
        })();
        let floor=(|| -> Result<()> {
            let ack=returned.as_ref().map_err(|error:&Box<dyn std::error::Error+Send+Sync>|format!("original publication lacks ACK: {error}"))?;
            if archive.is_err() || ack.operation_id!=operation || ack.admission_digest!=preview.intent().admission.admission_digest || ack.registry_head_digest!=signed.witness.head_digest {
                return Err("original receipt or its durable archive differs; retained pending floor remains closed".into());
            }
            self.namespace.roots.current()?;self.roots.current()?;
            let mut committed=self.expected.clone();committed.current=Some(wire::Head::of(&signed));committed.pending=None;
            self.floor.compare_and_set(&format!("{}:readout-artifact-floor",self.namespace.pin.namespace),&self.expected,&committed)?;
            self.expected=committed;Ok(())
        })();
        let postcheck=self.require_manifest_current(&manifest);
        let source_postcheck=source.current();
        Ok(ResearchReadoutPublicationV1 {manifest,dispatched,returned,floor,archive,postcheck,source_postcheck})
    }

    #[cfg(test)]
    pub(super) fn publish_authored_fixture(&mut self,full:LearningArtifactManifestV2,payload:&[u8]) -> Result<ResearchReadoutPublicationV1> {
        self.publish_exact("ROOT",full,payload,Source::Authored)
    }
}
