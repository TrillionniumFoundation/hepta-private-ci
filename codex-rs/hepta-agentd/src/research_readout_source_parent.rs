//! A source-session parent bound to the actual readout Artifact owner. Full
//! registered ancestry and all Dataset withdrawals are checked at each use.
//! This does not authorize numerical use, training, selection or adoption.
use super::*;
use crate::registered_software_outcome::fresh::CompleteGoalErrorReadoutV2;
use std::collections::BTreeSet;
use std::cell::RefCell;

#[path="research_readout_source_journal.rs"]
mod journal;
pub(crate) use journal::ReadoutSourceSessionJournalV2;

/// Closed host-held owner forms. A mutable publisher may be borrowed only for
/// one synchronous operation; no Ref/RefMut is retained in a source session.
enum ParentOwner<'a,'namespace> {
    Borrowed(&'a ResearchReadoutArtifactOwnerV1<'namespace>),
    Managed(&'a RefCell<ResearchReadoutArtifactOwnerV1<'namespace>>),
}
impl ParentOwner<'_, '_> {
    fn with_owner<T>(&self,check:impl FnOnce(&ResearchReadoutArtifactOwnerV1<'_>)->Result<T>) -> Result<T> {
        match self {
            Self::Borrowed(owner)=>check(owner),
            Self::Managed(owner)=> {
                let guard=owner.try_borrow().map_err(|_|"actual readout publisher is already mutably borrowed")?;
                check(&guard)
            },
        }
    }
    fn is_owner(&self,actual:&ResearchReadoutArtifactOwnerV1<'_>) -> bool {
        match self {Self::Borrowed(owner)=>std::ptr::eq(*owner,actual),Self::Managed(owner)=>std::ptr::eq(owner.as_ptr(),actual)}
    }
}

pub(crate) struct ReadoutSourceParentV2<'a,'namespace> {
    owner:ParentOwner<'a,'namespace>,
    identity:String,model:CompleteGoalErrorReadoutV2,artifact:Digest32,artifact_original:Vec<u8>,
    nodes:Vec<ValidatedArtifactManifestV2>,
}

impl<'a,'namespace> ReadoutSourceParentV2<'a,'namespace> {
    pub(super) fn from_fresh_cold(owner:&'a ResearchReadoutArtifactOwnerV1<'namespace>,
        decoded:&crate::registered_software_outcome::fresh::DecodedFreshReadoutArtifactV1,
        root:&ValidatedArtifactManifestV2,trained:&ValidatedArtifactManifestV2,identity:&str) -> Result<Self> {
        Self::from_cold(ParentOwner::Borrowed(owner),decoded,root,trained,identity)
    }
    pub(super) fn from_managed_fresh_cold(owner:&'a RefCell<ResearchReadoutArtifactOwnerV1<'namespace>>,
        decoded:&crate::registered_software_outcome::fresh::DecodedFreshReadoutArtifactV1,
        root:&ValidatedArtifactManifestV2,trained:&ValidatedArtifactManifestV2,identity:&str) -> Result<Self> {
        Self::from_cold(ParentOwner::Managed(owner),decoded,root,trained,identity)
    }
    fn from_cold(owner:ParentOwner<'a,'namespace>,decoded:&crate::registered_software_outcome::fresh::DecodedFreshReadoutArtifactV1,
        root:&ValidatedArtifactManifestV2,trained:&ValidatedArtifactManifestV2,identity:&str) -> Result<Self> {
        decoded.validate_lineage(root,trained)?;
        let model=CompleteGoalErrorReadoutV2::from_original_bytes(decoded.original_readout_bytes(),decoded.readout_digest())?;
        let value=Self {owner,identity:identity.to_owned(),model,artifact:decoded.digest(),artifact_original:decoded.payload().to_vec(),nodes:vec![root.clone(),trained.clone()]};
        value.owner.with_owner(|owner|value.validate_chain(owner))?;value.current_description()?;Ok(value)
    }

    fn validate_chain(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>) -> Result<()> {
        if !(2..=33).contains(&self.nodes.len()) || self.nodes.len() as u32!=self.model.continuation_depth()+2
            || self.identity!=owner.expected.identity_sha256 || self.model.root().digest().to_string()!=owner.identity.readout_root {
            return Err("complete numerical ancestry and original enrolled readout owner required".into());
        }
        let root=&self.nodes[0];let leaf=self.nodes.last().ok_or("readout ancestor leaf absent")?;
        let mut ids=BTreeSet::new();let mut datasets=BTreeSet::new();
        for (index,node) in self.nodes.iter().enumerate() {
            let m=&node.manifest;
            let id=if index==0 {owner.identity.id("authored-readout-root")?}
                else {owner.identity.id(&format!("fresh-readout-generation-{}",index+1))?};
            if validate_artifact_manifest_v2(m.clone(),m.created_at)?!=*node || m.kind!=ArtifactKind::Model
                || m.artifact_id!=id || !ids.insert(id) || m.generation.get()!=index as u64+1
                || m.producer_id!=owner.identity.id("fresh-readout-learner")?
                || m.objective_class_digest.to_string()!=owner.namespace.identity.objective_sha256
                || m.normalization_digest!=root.manifest.normalization_digest || m.rollback_predecessor.is_some() {
                return Err("full exact readout ancestor identity differs".into());
            }
            if index==0 {
                if m.provenance_mode!=ProvenanceModeV1::DatasetIndependent || !m.source_dataset_digests.is_empty()
                    || !m.predecessor_ids.is_empty() || m.bytes_digest!=self.model.root().digest()
                    || m.encoded_size_bytes!=self.model.root().payload().len() as u64 {
                    return Err("readout ancestry must begin at its complete authored constant root".into());
                }
            } else {
                let parent=&self.nodes[index-1];
                if m.provenance_mode!=ProvenanceModeV1::DatasetDerived || m.predecessor_ids!=vec![parent.manifest.artifact_id.clone()]
                    || !m.lineage_digests.contains(&parent.manifest_digest)
                    || datasets.iter().any(|digest|!m.source_dataset_digests.contains(digest)) {
                    return Err("readout ancestry omitted a predecessor or an inherited Dataset".into());
                }
            }
            datasets.extend(m.source_dataset_digests.iter().copied());
        }
        let union=datasets.into_iter().collect::<Vec<_>>();
        if leaf.manifest.bytes_digest!=self.artifact || leaf.manifest.source_dataset_digests!=union
            || self.model.described_native_dataset_union()!=union.as_slice() {
            return Err("registered leaf does not bind the full numerical Dataset union".into());
        }
        Ok(())
    }

    /// Fresh real signed CURRENT and the actual owner's withdrawal frontier.
    /// The returned JSON is only a descriptive observation for a new signed
    /// session intent; it cannot reconstruct this parent or bypass a recheck.
    pub(crate) fn current_description(&self) -> Result<serde_json::Value> {
        self.owner.with_owner(|owner|self.current_description_for_owner(owner))
    }
    /// The real same-owner borrow spans one bounded synchronous consumer. The
    /// value is retained even if the final CURRENT/withdrawal check refuses.
    /// External authority is not promised irrevocable during that consumer.
    pub(crate) fn with_current_owner<T>(&self,consume:impl FnOnce(&ResearchReadoutArtifactOwnerV1<'_>)->T)
        -> Result<(T,Result<()>)> {
        self.owner.with_owner(|owner| {
            self.current_description_for_owner(owner)?;
            let returned=consume(owner);
            Ok((returned,self.current_description_for_owner(owner).map(|_|())))
        })
    }
    /// Only an already held reference to this exact real owner can avoid a
    /// nested RefCell borrow at publication. It still performs every original
    /// signed CURRENT, full ancestor, withdrawal and protected-time check.
    pub(crate) fn current_description_for_owner(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>) -> Result<serde_json::Value> {
        if !self.owner.is_owner(owner) || self.identity!=owner.expected.identity_sha256 {return Err("readout parent actual owner identity changed".into());}
        let view=owner.owner.current_registry_view(owner.current()?)?;
        let now=owner.current()?;owner.owner.revalidate_current_registry_view(&view,now)?;
        let withdrawal_head=owner.owner.withdrawal_registry().head_digest();
        for node in &self.nodes {
            if owner.owner.withdrawal_registry().admit_manifest(node.manifest.clone(),now)?!=*node
                || view.registry().manifest(&node.manifest.artifact_id)!=Some(&manifest::projection(node))
                || !view.registry().is_eligible(&node.manifest.artifact_id) {
                return Err("registered readout ancestor or Dataset withdrawal is no longer current".into());
            }
        }
        // Full manifest hashing/withdrawal checks can take time. Observe the
        // actual signed owner again, then do only bounded immutable comparisons
        // and per-ancestor time checks; never reuse the pre-hash time for entry.
        let after=owner.owner.current_registry_view(owner.current()?)?;
        let fresh=owner.current()?;owner.owner.revalidate_current_registry_view(&after,fresh)?;
        if after.receipt()!=view.receipt() || after.trust_digest()!=view.trust_digest()
            || after.witness_digest()!=view.witness_digest()
            || owner.owner.withdrawal_registry().head_digest()!=withdrawal_head
            || self.nodes.iter().any(|node|fresh<node.manifest.created_at || fresh>node.manifest.expires_at) {
            return Err("readout current frontier or ancestor time changed during full verification".into());
        }
        Ok(serde_json::json!({"schema":"hepta.readout-source-parent-current-observation.v2",
            "artifact_payload_sha256":self.artifact.to_string(),"readout_sha256":self.model.digest().to_string(),
            "artifact_owner_identity_sha256":self.identity,"namespace":owner.namespace.pin,
            "registry_head_sha256":after.receipt().head_digest.to_string(),"registry_file_sha256":after.receipt().file_digest.to_string(),
            "artifact_trust_sha256":after.trust_digest().to_string(),"current_witness_sha256":after.witness_digest().to_string(),
            "withdrawal_head_sha256":withdrawal_head.to_string(),
            "withdrawal_scope_sha256":owner.owner.withdrawal_registry().scope_digest().map(|v|v.to_string()),
            "original_independent_floor":owner.expected,"observed_unix_seconds":fresh,
            "full_manifest_sha256":self.nodes.iter().map(|node|node.manifest_digest.to_string()).collect::<Vec<_>>(),
            "native_dataset_union":self.model.described_native_dataset_union().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "scope":"new source-session preparation only; no numerical use or selection"}))
    }
    pub(crate) fn artifact_digest(&self) -> Digest32 {self.artifact}
    pub(crate) fn model_digest(&self) -> Digest32 {self.model.digest()}
    pub(crate) fn root(&self) -> &AuthoredGoalErrorRootV1 {self.model.root()}
    pub(crate) fn described_native_datasets(&self) -> &[Digest32] {self.model.described_native_dataset_union()}
    /// Complete immutable numerical provenance, never a numerical-use token.
    pub(crate) fn complete_model(&self) -> &CompleteGoalErrorReadoutV2 {&self.model}
    pub(crate) fn original_artifact_bytes(&self) -> &[u8] {&self.artifact_original}
    pub(crate) fn complete_manifests(&self) -> &[ValidatedArtifactManifestV2] {&self.nodes}
    pub(crate) fn original_authority_expiry_ms(&self) -> Result<u64> {
        self.owner.with_owner(|owner|Ok(owner.namespace.identity.expires_at_unix_ms.min(owner.identity.expires_at.checked_mul(1000).ok_or("Artifact authority expiry overflow")?)))
    }
    /// Only the immutable time component of the already checked owner/chain.
    /// This does not read CURRENT and cannot substitute for current_description.
    pub(crate) fn recheck_observed_time(&self,now_unix_ms:u64) -> Result<()> {
        self.owner.with_owner(|owner|self.recheck_observed_time_for_owner(owner,now_unix_ms))
    }
    pub(crate) fn recheck_observed_time_for_owner(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,now_unix_ms:u64) -> Result<()> {
        if !self.owner.is_owner(owner) {return Err("readout time check requires its actual owner".into());}
        let seconds=now_unix_ms/1000;
        let head=owner.expected.current.as_ref().ok_or("original current head absent")?;
        if now_unix_ms<owner.namespace.identity.issued_at_unix_ms || now_unix_ms>owner.namespace.identity.expires_at_unix_ms
            || seconds<owner.identity.issued_at || seconds>owner.identity.expires_at
            || seconds<head.issued_at || seconds>head.expires_at
            || self.nodes.iter().any(|node|seconds<node.manifest.created_at || seconds>node.manifest.expires_at) {
            return Err("original Artifact authority, CURRENT or ancestor time ended after source verification".into());
        }Ok(())
    }
    pub(crate) fn require_original_realm(&self,memory:&ResearchReadoutMemoryV1,learning:&Arc<IntuitionPolicyLearningSink>,clock:&Arc<dyn AuthorityClock>) -> Result<()> {
        self.owner.with_owner(|owner| {
        let actual_clock:Arc<dyn AuthorityClock>=owner.namespace.clock.clone();
        if memory.namespace_pin()!=&owner.namespace.pin || !Arc::ptr_eq(learning,&owner.namespace.learning)
            || !Arc::ptr_eq(clock,&actual_clock) || memory.parameter_scope()!=format!("authored-goal-error:{}",self.model.root().digest()) {
            return Err("original enrolled Memory, ledger, clock and readout family required for a new source session".into());
        }Ok(())
        })?;
        self.current_description()?;Ok(())
    }
}
