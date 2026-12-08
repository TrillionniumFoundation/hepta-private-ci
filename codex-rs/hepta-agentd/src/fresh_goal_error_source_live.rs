//! The new session has its own current signature and actual Replay revisions.
//! Historical native facts stay separate; this scope grants no ModelUpdate,
//! ModelUse, selection or adoption by itself.
use super::*;
use super::source_issue::IssuedReadoutSourceSessionV2;
use crate::cognitive_current_cut_host::HostCurrentReplaySourceEntryV1;
use crate::current_artifact_replay_source::{CurrentArtifactReplaySourceV1,CurrentArtifactReplayEntryV1,CurrentArtifactReplayOutcomeV1};
use codex_hepta_memory::{SharedExperiencePurposeV1,SharedReplayConsumerBudgetV1};

#[path="fresh_goal_error_research_decision.rs"]
mod research_decision;
pub(crate) use research_decision::{ReadoutDecisionSourceEntryV1,OriginalReadoutDecisionAppendV1};
#[cfg(target_os="linux")]
#[path="fresh_goal_error_program_dispatch.rs"]
mod program_dispatch;
#[cfg(target_os="linux")]
pub(crate) use program_dispatch::{ReadoutProgramSourceEntryV1,ReadoutProgramPairReturnV1};

pub(crate) struct ReadoutSourceSessionLiveV2<'a,'b,'parent,'namespace> {
    sources:&'a IssuedReadoutSourceSessionV2<'parent,'namespace>,entry:&'a HostCurrentReplaySourceEntryV1<'b>,
}
pub(crate) struct ReadoutSourceSessionUseV2<T> {
    pub(crate) outcome:T,
    pub(crate) provenance_postcheck:Result<()>,
    pub(crate) memory_postcheck:Result<()>,
    pub(crate) elapsed_nanos:u128,
}

impl IssuedReadoutSourceSessionV2<'_, '_> {
    pub(crate) async fn with_live<T>(&self,budget:SharedReplayConsumerBudgetV1,
        consume:impl FnOnce(&ReadoutSourceSessionLiveV2<'_, '_, '_, '_>)->T) -> Result<ReadoutSourceSessionUseV2<T>> {
        let started=std::time::Instant::now();self.session.check_current()?;
        let prepared=&self.session.prepared;
        let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:format!("authored-goal-error:{}",prepared.provenance.root.digest()),
            artifact_consumer:prepared.consumer.agent_id().clone()};
        let returned=self.session.memory().with_current_replay_sources_v1(&prepared.consumer,&purpose,&self.uses,budget,|entry| -> Result<_> {
            if entry.sources().len()!=prepared.provenance.originals.len() {return Err("exact new session source coverage required".into());}
            for original in &prepared.provenance.originals {
                let mut matching=entry.sources().iter().filter(|source|source.usage().memory()==&original.memory);
                let source=matching.next().ok_or("original Memory is absent from actual new Replay scope")?;
                if matching.next().is_some() || source.citations_digest().as_str()!=original.citations_digest
                    || !self.uses.iter().any(|usage|source.usage()==usage) {
                    return Err("new current authorization or exact original source metadata differs".into());
                }
            }
            let live=ReadoutSourceSessionLiveV2 {sources:self,entry};live.check_current()?;
            let outcome=consume(&live);Ok((outcome,live.check_current()))
        }).await?;
        let (outcome,provenance_postcheck)=returned.outcome?;
        Ok(ReadoutSourceSessionUseV2 {outcome,provenance_postcheck,memory_postcheck:returned.source_postcheck.map_err(Into::into),
            elapsed_nanos:started.elapsed().as_nanos()})
    }
}
impl ReadoutSourceSessionLiveV2<'_, '_, '_, '_> {
    pub(crate) fn check_current(&self) -> Result<()> {
        self.entry.check_current()?;
        self.sources.session.check_current()?;
        // Expensive native/Artifact provenance cannot leave a stale Memory
        // permission at actual consumer entry or after its returned value.
        self.entry.check_current()?;Ok(())
    }
    pub(crate) fn original_model_digest(&self) -> Digest32 {self.sources.session.prepared.provenance.model}
    pub(crate) fn original_artifact_digest(&self) -> Digest32 {self.sources.session.prepared.provenance.artifact}
    pub(crate) fn original_native_dataset_digest(&self) -> Digest32 {self.sources.session.prepared.provenance.freeze.receipt().snapshot.dataset_digest}
    pub(crate) fn current_session_evidence(&self) -> &codex_hepta_learning_ledger::SignedLearningEvidenceV1 {&self.sources.session.original}
    /// Called after all Artifact I/O, once for each bounded numerical entry.
    /// The actual Memory/SQLite scope is already held. Keep the actual learning
    /// writer locked through the callback, without reentering either owner or
    /// repeating Artifact/full receipt hashes. A returned value is never hidden
    /// by a postcheck here; the enclosing live scope retains all postchecks.
    pub(crate) fn with_numerical_source<T>(&self,consume:impl FnOnce(&ReadoutNumericalSourceEntryV1<'_>)->T) -> Result<T> {
        let session=&self.sources.session;let provenance=&session.prepared.provenance;
        provenance.owner.learning.try_with_writer(|writer| -> Result<T> {
            let cut=provenance.freeze.current_source_cut_v1(writer,provenance.owner.clock.now_unix_ms()?)?;
            let current=|| -> Result<u64> {
                provenance.owner.learning.require_current_owner_roots()?;
                let fresh=self.entry.final_current_unix_milliseconds()?.0;
                cut.recheck_current_time(fresh)?;session.recheck_issued_time(writer,fresh)?;Ok(fresh)
            };
            Ok(consume(&ReadoutNumericalSourceEntryV1::new(&current)))
        })?
    }
    pub(crate) fn with_artifact<T>(&self,source:&mut CurrentArtifactReplaySourceV1,
        consume:impl FnOnce(&CurrentArtifactReplayEntryV1<'_>)->T) -> Result<CurrentArtifactReplayOutcomeV1<T>> {
        self.check_current()?;Ok(source.with_current_source(self.entry,consume)?)
    }
}
