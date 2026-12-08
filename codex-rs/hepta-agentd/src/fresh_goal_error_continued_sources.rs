//! Exact cumulative native rows plus the parent's actual current source
//! session. This preparation distinguishes inherited policies from new rows;
//! it cannot grant Replay, ModelUse, ModelUpdate or publication by itself.
use super::*;
use crate::cognitive_current_cut_host::HostCurrentCutMemoryV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_memory::{CognitiveAccess,SharedExperienceGrantV1,SharedExperienceUseV1};
use crate::research_learning_namespace::ResearchReadoutMemoryV1;
use std::collections::BTreeMap;
use std::sync::Arc;

pub(crate) struct PreparedContinuedReadoutSourcesV2<'a,'parent,'namespace> {
    pub(super) dataset:&'a FreshGoalErrorDatasetV1,
    pub(super) parent:&'a IssuedReadoutSourceSessionV2<'parent,'namespace>,
    pub(super) inherited:Vec<SharedExperienceUseV1>,
    pub(super) model_registry:&'a AuthorityLeaseRegistry,
    pub(super) transaction:String,
    new_requests:Vec<SharedExperienceGrantV1>,
    pub(super) originals:BTreeMap<String,Vec<u8>>,
    payload:Vec<u8>,expires:i64,prepared_at:u64,
}
impl<'a,'parent,'namespace> PreparedContinuedReadoutSourcesV2<'a,'parent,'namespace> {
    pub(crate) async fn prepare(dataset:&'a FreshGoalErrorDatasetV1,parent:&'a IssuedReadoutSourceSessionV2<'parent,'namespace>,memory:&'a ResearchReadoutMemoryV1,
        transaction:&str) -> Result<Self> {
        let old=&parent.session.prepared;
        if !crate::cell_semantic_wire::identifier(transaction) || !Arc::ptr_eq(&dataset.owner,&old.provenance.owner)
            || !Arc::ptr_eq(&dataset.owner.memory,&memory.memory) || old.consumer!=memory.consumer
            || dataset.root!=old.provenance.root || dataset.frozen.snapshot.dataset_digest==old.provenance.freeze.receipt().snapshot.dataset_digest
            || dataset.originals.len()<=old.provenance.originals.len() || dataset.originals.len()>16 {
            return Err("same actual owner and root with a strictly enlarged original native Dataset required".into());
        }
        old.parent.require_original_realm(memory,&dataset.owner.learning,&dataset.owner.clock)?;
        parent.session.check_current()?;
        dataset.owner.memory.current_anchor().await?;
        let originals=parent.capture_originals()?;
        let (_,evaluator,_)=freeze_wire::decode(&dataset.original_freeze)?;
        let now=dataset.owner.clock.now_unix_ms()?;
        let expires=old.expires.min(i64::try_from(evaluator.expires_at/1000)?);
        if expires<=i64::try_from(now/1000)? {return Err("actual source session and new Dataset leave no current training window".into());}
        let mut inherited=Vec::new();let mut new_requests=Vec::new();
        for original in &dataset.originals {
            if let Some(prior)=old.provenance.originals.iter().find(|prior|prior.memory.id.memory_id==original.memory.id.memory_id) {
                if prior.memory!=original.memory || prior.citations_digest!=original.citations_digest || prior.complete_source!=original.complete_source {
                    return Err("cumulative native Dataset changed an inherited complete source".into());
                }
                let usage=parent.uses.iter().find(|usage|usage.memory()==&original.memory).ok_or("inherited source lacks the actual current session policy")?;
                inherited.push(usage.clone());
            } else {
                new_requests.push(SharedExperienceGrantV1 {memory_id:original.memory.id.memory_id.clone(),memory_revision:original.memory.id.revision,
                    consumer:old.consumer.clone(),purpose:dataset.replay_purpose(),expires_at_unix_seconds:expires});
            }
        }
        if inherited.len()!=old.provenance.originals.len() || inherited.len()!=parent.uses.len() || new_requests.is_empty()
            || inherited.iter().any(|usage|usage.purpose()!=&dataset.replay_purpose() || usage.consumer()!=&old.consumer) {
            return Err("all actual inherited policies and at least one new original source are required".into());
        }
        let parent_current=old.parent.current_description()?;
        let memory_current=dataset.owner.memory.current_anchor().await?;
        let source_manifest=originals.iter().map(|(name,bytes)|serde_json::json!({"name":name,"bytes":bytes.len(),"sha256":Digest32::of_bytes(bytes).to_string()})).collect::<Vec<_>>();
        let payload=serde_json::to_vec(&serde_json::json!({"schema":"hepta.continued-readout.cumulative-source-intent.v2","transaction_id":transaction,
            "original_parent_current":parent_current,"observed_memory_anchor":memory_current,"source_session_originals":source_manifest,
            "authored_root_sha256":dataset.root.digest().to_string(),"parent_artifact_sha256":parent.artifact_digest().to_string(),
            "parent_readout_sha256":parent.model_digest().to_string(),"prior_native_dataset_sha256":parent.native_dataset_digest().to_string(),
            "new_native_dataset_sha256":dataset.frozen.snapshot.dataset_digest.to_string(),"complete_dataset_sha256":dataset.digest.to_string(),
            "complete_source_bytes_sha256":Digest32::of_bytes(dataset.complete_sources()).to_string(),"rows_sha256":Digest32::of_bytes(&serde_json::to_vec(&dataset.rows)?).to_string(),
            "inherited_policies":inherited.iter().map(|usage|serde_json::json!({"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),
                "owner":usage.owner_id().as_str(),"consumer":usage.consumer().agent_id().as_str(),"workspace":usage.consumer().workspace_sha256().as_str(),
                "purpose":"Replay","parameter_scope":format!("authored-goal-error:{}",dataset.root.digest()),"artifact_consumer":old.consumer.agent_id().as_str(),
                "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"memory":usage.memory()})).collect::<Vec<_>>(),
            "new_source_policy_requests":new_requests.iter().map(|request|serde_json::json!({"memory_id":request.memory_id.as_str(),"memory_revision":request.memory_revision,
                "consumer":request.consumer.agent_id().as_str(),"workspace":request.consumer.workspace_sha256().as_str(),"purpose":"Replay",
                "parameter_scope":format!("authored-goal-error:{}",dataset.root.digest()),"artifact_consumer":old.consumer.agent_id().as_str(),
                "expires_at_unix_seconds":request.expires_at_unix_seconds})).collect::<Vec<_>>(),"new_source_expected_revision":0,"new_source_insert_count":null,
            "new_source_semantics":"existing owner first-grant API can return its exact identical revision one; this intent does not claim an insertion",
            "prepared_at_original_unix_ms":now,"expires_at_unix_seconds":expires,"adoption":"NO_ADOPTION"}))?;
        if payload.len()>1024*1024 {return Err("bounded complete cumulative source intent required".into());}
        let value=Self {dataset,parent,inherited,model_registry:memory.admin.as_ref(),transaction:transaction.into(),new_requests,originals,payload,expires,prepared_at:now};
        value.check_current()?;Ok(value)
    }
    pub(crate) fn payload(&self) -> &[u8] {&self.payload}
    pub(crate) fn new_source_count(&self) -> usize {self.new_requests.len()}
    pub(super) fn recheck_window(&self,now:u64) -> Result<()> {
        if now<self.prepared_at || now/1000>=u64::try_from(self.expires)? {return Err("cumulative source preparation window ended".into());}Ok(())
    }
    pub(crate) fn check_current(&self) -> Result<()> {
        // No Memory API here: the typed first-grant host may call this after
        // acquiring its own Pending cut. Actual Memory is checked by that host.
        self.parent.session.check_current()?;
        self.dataset.owner.learning.try_with_writer(|writer| -> Result<()> {
            writer.read_dataset_records(&self.dataset.frozen,self.dataset.owner.clock.now_unix_ms()?)?;
            let fresh=self.dataset.owner.clock.now_unix_ms()?;
            self.dataset.evaluator.revalidate_current(&writer.verifier(),fresh)?;
            for proof in &self.dataset.proofs {proof.current(writer,fresh)?;}
            self.parent.session.recheck_issued_time(writer,fresh)?;
            self.recheck_window(fresh)
        })?
    }
    pub(super) fn first_grant_material(&self,owner:&HostCurrentCutMemoryV1,index:usize)
        -> Result<(&CognitiveAccess,&SharedExperienceGrantV1,Sha256Digest)> {
        if !std::ptr::eq(owner,self.dataset.owner.memory.as_ref()) {return Err("cumulative source grant requires the actual original Memory owner".into());}
        let request=self.new_requests.get(index).ok_or("new cumulative source index absent")?;
        let operation=Sha256Digest::for_bytes(&serde_json::to_vec(&("hepta.continued-readout.first-source-grant.v2",index,Digest32::of_bytes(&self.payload).to_string()))?);
        Ok((&self.dataset.owner.access,request,operation))
    }
}
