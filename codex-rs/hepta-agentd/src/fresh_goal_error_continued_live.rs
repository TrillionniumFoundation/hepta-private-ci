//! One actual Memory/SQLite Replay scope for all inherited and new sources.
//! Actual owner/cut borrows span bounded numerical work; old and new Dataset
//! use windows, roles, roots and Registry permissions remain distinct gates.
use super::*;
use crate::cognitive_current_cut_host::HostCurrentReplaySourceEntryV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;

pub(crate) struct ContinuedReadoutLiveV2<'a,'entry,'sources,'parent,'namespace> {
    pub(super) sources:&'a IssuedContinuedReadoutSourcesV2<'sources,'parent,'namespace>,
    entry:&'a HostCurrentReplaySourceEntryV1<'entry>,
}
pub(crate) struct ContinuedNumericalSourceUseV2<T> {
    pub(crate) outcome:T,pub(crate) parent_postcheck:Result<()>,
}
impl IssuedContinuedReadoutSourcesV2<'_, '_, '_> {
    pub(crate) async fn with_live<T>(&self,budget:SharedReplayConsumerBudgetV1,
        consume:impl FnOnce(&ContinuedReadoutLiveV2<'_, '_, '_, '_, '_>)->T) -> Result<FreshGoalErrorUseV1<T>> {
        let started=std::time::Instant::now();let prepared=&self.recorded.prepared;
        prepared.check_current()?;
        let consumer=&prepared.parent.session.prepared.consumer;
        let result=prepared.dataset.owner.memory.with_current_replay_sources_v1(consumer,&prepared.dataset.replay_purpose(),&self.uses,budget,|entry| -> Result<_> {
            if entry.sources().len()!=prepared.dataset.originals.len() {return Err("exact full cumulative Replay coverage required".into());}
            for original in &prepared.dataset.originals {
                let mut matching=entry.sources().iter().filter(|source|source.usage().memory()==&original.memory);
                let source=matching.next().ok_or("actual cumulative source omitted from live Replay")?;
                if matching.next().is_some() || source.citations_digest().as_str()!=original.citations_digest
                    || !self.uses.iter().any(|usage|usage==source.usage()) {
                    return Err("cumulative source use, revision or complete citations changed".into());
                }
            }
            let live=ContinuedReadoutLiveV2 {sources:self,entry};live.check_current()?;
            let returned=consume(&live);
            Ok((returned,live.check_current()))
        }).await?;
        let (outcome,dataset_postcheck)=result.outcome?;
        Ok(FreshGoalErrorUseV1 {outcome,dataset_postcheck,source_postcheck:result.source_postcheck.map_err(Into::into),
            elapsed_nanos:started.elapsed().as_nanos()})
    }
}
impl ContinuedReadoutLiveV2<'_, '_, '_, '_, '_> {
    pub(super) fn entry(&self) -> &HostCurrentReplaySourceEntryV1<'_> {self.entry}
    pub(crate) fn check_current(&self) -> Result<()> {
        self.entry.check_current()?;self.sources.recorded.prepared.check_current()?;self.entry.check_current()?;Ok(())
    }
    /// Same live Memory and actual immutable Artifact owner, then the actual
    /// learning-writer lock until the numerical callback returns. Source calls
    /// inside that callback do only fresh protected current/time/role checks.
    /// They do not reenter either owner lock or rehash the original receipts.
    pub(crate) fn with_numerical_source<T>(&self,consume:impl FnOnce(&ReadoutNumericalSourceEntryV1<'_>,&CompleteGoalErrorReadoutV2)->T)
        -> Result<ContinuedNumericalSourceUseV2<Result<T>>> {
        self.check_current()?;
        let prepared=&self.sources.recorded.prepared;let dataset=prepared.dataset;
        let session=&prepared.parent.session;
        let (receipt,evidence,_)=freeze_wire::decode(&dataset.original_freeze)?;
        if receipt!=dataset.frozen {return Err("new Dataset original signed freeze differs".into());}
        let (outcome,parent_postcheck)=session.prepared.parent.with_current_owner(|_owner| {
            dataset.owner.learning.try_with_writer(|writer| -> Result<T> {
                let now=dataset.owner.clock.now_unix_ms()?;
                // Historical parsing here only supplies an immutable current
                // source cut. The NEW ordinary Evaluator token is still required
                // at every actual numerical entry below; its TTL is not relaxed.
                let newer=writer.verify_recorded_dataset_freeze_v1(&dataset.frozen,&evidence,now)?;
                let new_cut=newer.current_source_cut_v1(writer,now)?;
                let old_cut=session.prepared.provenance.freeze.current_source_cut_v1(writer,now)?;
                let current=|| -> Result<u64> {
                    dataset.owner.learning.require_current_owner_roots()?;
                    let fresh=self.entry.final_current_unix_milliseconds()?.0;
                    old_cut.recheck_current_time(fresh)?;new_cut.recheck_current_time(fresh)?;
                    dataset.evaluator.revalidate_current(&writer.verifier(),fresh)?;
                    for proof in &dataset.proofs {proof.current(writer,fresh)?;}
                    session.recheck_issued_time(writer,fresh)?;prepared.recheck_window(fresh)?;
                    Ok(fresh)
                };
                Ok(consume(&ReadoutNumericalSourceEntryV1::new(&current),session.prepared.parent.complete_model()))
            })?
        })?;
        Ok(ContinuedNumericalSourceUseV2 {outcome,parent_postcheck})
    }
}
