//! Cold inference sources retain the original freeze, original grants and
//! actual owner custody. This distinct type cannot authorize another fit.
use super::*;
use super::super::RegisteredSoftwareOutcomeOwnerV1;
use crate::cognitive_current_cut_host::HostCurrentReplaySourceEntryV1;
use crate::current_artifact_replay_source::{CurrentArtifactReplaySourceV1,CurrentArtifactReplayEntryV1,CurrentArtifactReplayOutcomeV1};
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::VerifiedRecordedDatasetFreezeV1;
use codex_hepta_memory::{FederationConsumerAccess,SharedExperiencePurposeV1,SharedExperienceUseV1,SharedReplayConsumerBudgetV1};
use std::sync::Arc;

pub(crate) struct RecordedFreshReadoutSourcesV1 {
    owner:Arc<RegisteredSoftwareOutcomeOwnerV1>,root:AuthoredGoalErrorRootV1,
    freeze:VerifiedRecordedDatasetFreezeV1,originals:Vec<original::Original>,proofs:Vec<authentication::OriginalProof>,
    uses:Vec<SharedExperienceUseV1>,artifact:Digest32,model:Digest32,preparation_elapsed_nanos:u128,
}
pub(crate) struct RecordedFreshReadoutLiveV1<'a,'b> {
    sources:&'a RecordedFreshReadoutSourcesV1,entry:&'a HostCurrentReplaySourceEntryV1<'b>,
}
impl RegisteredSoftwareOutcomeOwnerV1 {
    /// Descriptors select which real original records to read; their hashes or
    /// copied signatures do not supply current Memory/Dataset authorization.
    pub(crate) async fn prepare_recorded_readout_sources(self:&Arc<Self>,decoded:&DecodedFreshReadoutArtifactV1,
        consumer:&FederationConsumerAccess) -> Result<RecordedFreshReadoutSourcesV1> {
        let started=std::time::Instant::now();
        let prepared=self.prepare_original_readout_provenance_v2(decoded,consumer).await?;
        let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:format!("authored-goal-error:{}",decoded.root().digest()),artifact_consumer:self.memory.owner_agent_id().clone()};
        let original_uses:serde_json::Value=serde_json::from_slice(&prepared.original_uses)?;
        let descriptors=original_uses["sources"].as_array().ok_or("original Replay policy set absent")?;
        if descriptors.len()!=prepared.originals.len() || original_uses["schema"]!="hepta.fresh-readout.original-Replay-uses.v1"
            || original_uses["parameter_scope"]!=format!("authored-goal-error:{}",decoded.root().digest()) || original_uses["artifact_consumer"]!=consumer.agent_id().as_str() {
            return Err("original Replay scope or consumer differs".into());
        }
        let pins=descriptors.iter().map(|value|Ok((Sha256Digest::parse(value["policy_id"].as_str().ok_or("original policy absent")?)?,
            value["policy_revision"].as_u64().ok_or("original policy revision absent")?))).collect::<Result<Vec<_>>>()?;
        // This existing concrete host method reads actual policies and checks
        // their original revisions, expiry and revocation. It creates no grant.
        let uses=self.memory.read_observed_goal_error_grants(consumer,&purpose,&pins).await?;
        for (usage,expected) in uses.iter().zip(descriptors) {
            let actual=serde_json::json!({"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),"owner":usage.owner_id().as_str(),
                "consumer":usage.consumer().agent_id().as_str(),"workspace":usage.consumer().workspace_sha256().as_str(),
                "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"memory":usage.memory()});
            if &actual!=expected || !prepared.originals.iter().any(|original|usage.memory()==&original.memory) {return Err("complete original grant differs from current real policy".into());}
        }
        self.memory.current_anchor().await?;
        Ok(RecordedFreshReadoutSourcesV1 {owner:prepared.owner,root:prepared.root,freeze:prepared.freeze,originals:prepared.originals,proofs:prepared.proofs,uses,
            artifact:prepared.artifact,model:prepared.model,preparation_elapsed_nanos:started.elapsed().as_nanos()})
    }
}

impl RecordedFreshReadoutSourcesV1 {
    pub(crate) fn artifact_digest(&self) -> Digest32 {self.artifact}
    pub(crate) fn model_digest(&self) -> Digest32 {self.model}
    pub(crate) fn native_dataset_digest(&self) -> Digest32 {self.freeze.receipt().snapshot.dataset_digest}
    pub(crate) fn preparation_elapsed_nanos(&self) -> u128 {self.preparation_elapsed_nanos}
    pub(crate) async fn with_live<T>(&self,consumer:&FederationConsumerAccess,budget:SharedReplayConsumerBudgetV1,
        consume:impl FnOnce(&RecordedFreshReadoutLiveV1<'_, '_>)->T) -> Result<FreshGoalErrorUseV1<T>> {
        let started=std::time::Instant::now();
        let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:format!("authored-goal-error:{}",self.root.digest()),artifact_consumer:self.owner.memory.owner_agent_id().clone()};
        let result=self.owner.memory.with_current_replay_sources_v1(consumer,&purpose,&self.uses,budget,|entry| -> Result<_> {
            if entry.sources().len()!=self.originals.len() {return Err("exact cold source Replay coverage required".into());}
            for original in &self.originals {
                let mut matching=entry.sources().iter().filter(|source|source.usage().memory()==&original.memory);
                let source=matching.next().ok_or("actual original Memory is absent from cold live scope")?;
                if matching.next().is_some() || source.citations_digest().as_str()!=original.citations_digest {return Err("cold source current metadata differs".into());}
            }
            let live=RecordedFreshReadoutLiveV1 {sources:self,entry};live.check_current()?;
            let outcome=consume(&live);Ok((outcome,live.check_current()))
        }).await?;
        let (outcome,dataset_postcheck)=result.outcome?;
        Ok(FreshGoalErrorUseV1 {outcome,dataset_postcheck,source_postcheck:result.source_postcheck.map_err(Into::into),elapsed_nanos:started.elapsed().as_nanos()})
    }
}
impl RecordedFreshReadoutLiveV1<'_, '_> {
    pub(crate) fn check_current(&self) -> Result<()> {
        let now=self.entry.current_unix_milliseconds()?.0;
        self.sources.owner.learning.try_with_writer(|writer| -> Result<()> {
            self.sources.freeze.revalidate_current_owner(writer,now)?;
            for original in &self.sources.proofs {original.current(writer,now)?;}Ok(())
        })?
    }
    /// Final entry under the actual writer lock. The original Replay remains
    /// bounded by its unchanged policy; immutable receipt rehashing is omitted
    /// only because the opaque recorded freeze has already authenticated it.
    pub(crate) fn with_numerical_source<T>(&self,consume:impl FnOnce(&ReadoutNumericalSourceEntryV1<'_>)->T) -> Result<T> {
        self.sources.owner.learning.try_with_writer(|writer| -> Result<T> {
            let cut=self.sources.freeze.current_source_cut_v1(writer,self.sources.owner.clock.now_unix_ms()?)?;
            let current=|| -> Result<u64> {
                self.sources.owner.learning.require_current_owner_roots()?;
                let fresh=self.entry.final_current_unix_milliseconds()?.0;
                cut.recheck_current_time(fresh)?;
                for proof in &self.sources.proofs {proof.current(writer,fresh)?;}Ok(fresh)
            };
            Ok(consume(&ReadoutNumericalSourceEntryV1::new(&current)))
        })?
    }
    pub(crate) fn with_artifact<T>(&self,source:&mut CurrentArtifactReplaySourceV1,
        consume:impl FnOnce(&CurrentArtifactReplayEntryV1<'_>)->T) -> Result<CurrentArtifactReplayOutcomeV1<T>> {
        self.check_current()?;Ok(source.with_current_source(self.entry,consume)?)
    }
}
