//! Actual locked Memory Replay plus current native Dataset and enrolled source
//! proofs. Immutable source parsing is cached; no current permission is cached.
use super::*;
use crate::cognitive_current_cut_host::HostCurrentReplaySourceEntryV1;
use codex_hepta_memory::{FederationConsumerAccess,SharedExperiencePurposeV1,SharedExperienceUseV1,SharedReplayConsumerBudgetV1};

/// Held only inside the actual Memory owner's synchronous Replay callback.
/// No external constructor, Clone or deserialization can manufacture this.
pub(crate) struct FreshGoalErrorLiveV1<'a,'b> {
    dataset:&'a FreshGoalErrorDatasetV1,
    entry:&'a HostCurrentReplaySourceEntryV1<'b>,
}
pub(crate) struct FreshGoalErrorUseV1<T> {
    pub(crate) outcome:T,
    pub(crate) dataset_postcheck:Result<()>,
    pub(crate) source_postcheck:Result<()>,
    pub(crate) elapsed_nanos:u128,
}

impl FreshGoalErrorDatasetV1 {
    pub(crate) fn replay_purpose(&self) -> SharedExperiencePurposeV1 {
        SharedExperiencePurposeV1::Replay {parameter_scope:format!("authored-goal-error:{}",self.root.digest()),
            artifact_consumer:self.owner.memory.owner_agent_id().clone()}
    }
    /// No ModelUpdate is conferred. The callback must separately obtain its
    /// exact training transaction's ModelUpdate authority before mutation.
    pub(crate) async fn with_live<T>(&self,consumer:&FederationConsumerAccess,expected:&[SharedExperienceUseV1],
        budget:SharedReplayConsumerBudgetV1,consume:impl FnOnce(&FreshGoalErrorLiveV1<'_, '_>)->T) -> Result<FreshGoalErrorUseV1<T>> {
        let started=std::time::Instant::now();
        if consumer.agent_id()!=self.owner.memory.owner_agent_id() { return Err("actual readout Memory consumer required".into()); }
        let purpose=self.replay_purpose();
        let result=self.owner.memory.with_current_replay_sources_v1(consumer,&purpose,expected,budget,|entry| {
            if entry.sources().len()!=self.originals.len() { return Err("exact actual source Replay coverage required".into()); }
            for original in &self.originals {
                let mut matched=entry.sources().iter().filter(|source|source.usage().memory()==&original.memory);
                let source=matched.next().ok_or("original Memory revision absent from live Replay")?;
                if matched.next().is_some() || source.citations_digest().as_str()!=original.citations_digest {
                    return Err("complete original citation metadata differs from real locked Memory".into());
                }
            }
            let live=FreshGoalErrorLiveV1 {dataset:self,entry};
            live.check_current()?;
            let outcome=consume(&live);
            Ok::<_,Box<dyn std::error::Error+Send+Sync>>((outcome,live.check_current()))
        }).await?;
        let (outcome,dataset_postcheck)=result.outcome?;
        Ok(FreshGoalErrorUseV1 {outcome,dataset_postcheck,source_postcheck:result.source_postcheck.map_err(Into::into),elapsed_nanos:started.elapsed().as_nanos()})
    }
}

impl FreshGoalErrorLiveV1<'_, '_> {
    pub(crate) fn dataset(&self) -> &FreshGoalErrorDatasetV1 { self.dataset }
    pub(crate) fn check_current(&self) -> Result<()> {
        let now=self.entry.current_unix_milliseconds()?.0;
        self.dataset.owner.learning.try_with_writer(|writer| -> Result<()> {
            writer.read_dataset_records(&self.dataset.frozen,now)?;
            // The fresh Evaluator signature is a bounded preparation window;
            // this first-generation profile does not relax that TTL.
            self.dataset.evaluator.revalidate_current(&writer.verifier(),now)?;
            for proof in &self.dataset.proofs { proof.current(writer,now)?; }
            Ok(())
        })?
    }
}
