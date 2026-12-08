//! The actual owner writes a new Replay revision under its Pending/Current
//! protocol. A completed SQL return survives later cut/authority failures.
use super::*;
use crate::SemanticPredictionResultV1 as SessionResult;
use crate::registered_software_outcome::fresh::{SignedReadoutSourceSessionV2,RecordedContinuedReadoutSourcesV2};

pub(crate) enum ReadoutSourceGrantDispatchV2 {NotDispatched,Submitted}
pub(crate) struct ReadoutSourceGrantAttemptV2 {
    pub(crate) operation:Sha256Digest,
    pub(crate) dispatch:ReadoutSourceGrantDispatchV2,
    pub(crate) returned:SessionResult<SharedExperienceUseV1>,
    pub(crate) cut_completion:SessionResult<()>,
    pub(crate) authority_postcheck:SessionResult<()>,
    pub(crate) elapsed_nanos:u128,
}
impl HostCurrentCutMemoryV1 {
    pub(crate) async fn grant_continued_readout_first_source_v2(&self,sources:&RecordedContinuedReadoutSourcesV2<'_, '_, '_>,index:usize)
        -> SessionResult<ReadoutSourceGrantAttemptV2> {
        let started=std::time::Instant::now();
        let (access,request,operation)=sources.first_grant_material(self,index)?;
        self.check_access(access)?;self.check_purpose(&request.consumer,&request.purpose)?;sources.check_current()?;
        let guard=self.begin_mutation(operation.clone()).await?;
        let admitted=(|| -> SessionResult<()> {
            sources.check_current()?;
            if self.frontier.load(&self.authority.scope().cut_owner_id)?!=guard.value {return Err("new source Pending cut changed before dispatch".into());}
            self.authority.check_current()?;Ok(())
        })();
        if let Err(error)=admitted {
            drop(guard);
            return Ok(ReadoutSourceGrantAttemptV2 {operation,dispatch:ReadoutSourceGrantDispatchV2::NotDispatched,
                returned:Err(error),cut_completion:Err("undispatched Pending retained; no automatic retry".into()),
                authority_postcheck:Err("new source was not submitted".into()),elapsed_nanos:started.elapsed().as_nanos()});
        }
        // Existing first-grant semantics: exact identical revision one may be
        // returned idempotently. We never claim an insertion count from this.
        let returned:SessionResult<SharedExperienceUseV1>=self.store.grant_shared_experience(access,request,0).await.map_err(Into::into);
        let cut_completion:SessionResult<()>=if returned.is_ok() {self.finish_mutation(guard,Ok(())).await.map_err(Into::into)}
            else {drop(guard);Err("submitted new source failed or is uncertain; original Pending retained".into())};
        let authority_postcheck=(|| -> SessionResult<()> {sources.check_current()?;self.authority.check_current()?;Ok(())})();
        Ok(ReadoutSourceGrantAttemptV2 {operation,dispatch:ReadoutSourceGrantDispatchV2::Submitted,returned,cut_completion,
            authority_postcheck,elapsed_nanos:started.elapsed().as_nanos()})
    }

    pub(crate) async fn append_readout_source_successor_v2(&self,session:&SignedReadoutSourceSessionV2<'_, '_>,index:usize)
        -> SessionResult<ReadoutSourceGrantAttemptV2> {
        let started=std::time::Instant::now();
        let (access,previous,request,operation)=session.grant_material(self,index)?;
        self.check_access(access)?;self.check_purpose(&request.consumer,&request.purpose)?;
        session.check_current()?;
        let guard=self.begin_mutation(operation.clone()).await?;
        // The same authority is rechecked after awaiting the real owner lock.
        // No Memory reentry is allowed here; its durable cut is now Pending.
        let admitted=(|| -> SessionResult<()> {
            session.check_current()?;
            if self.frontier.load(&self.authority.scope().cut_owner_id)?!=guard.value {return Err("source successor Pending cut changed before dispatch".into());}
            self.authority.check_current()?;Ok(())
        })();
        if let Err(error)=admitted {
            drop(guard);
            return Ok(ReadoutSourceGrantAttemptV2 {operation,dispatch:ReadoutSourceGrantDispatchV2::NotDispatched,
                returned:Err(error),cut_completion:Err("original undispatched Pending retained; reconcile explicitly".into()),
                authority_postcheck:Err("pre-dispatch authority refused; no new policy submitted".into()),elapsed_nanos:started.elapsed().as_nanos()});
        }
        let returned:SessionResult<SharedExperienceUseV1>=self.store.append_shared_replay_successor_v1(access,previous,request).await.map_err(Into::into);
        let cut_completion:SessionResult<()>=if returned.is_ok() {
            // Finish with a unit value: an error while publishing Current must
            // not consume or erase the actual original successful policy.
            self.finish_mutation(guard,Ok(())).await.map_err(Into::into)
        } else {
            drop(guard);Err("submitted policy failed or is uncertain; original Pending retained without retry".into())
        };
        let authority_postcheck=(|| -> SessionResult<()> {session.check_current()?;self.authority.check_current()?;Ok(())})();
        Ok(ReadoutSourceGrantAttemptV2 {operation,dispatch:ReadoutSourceGrantDispatchV2::Submitted,returned,
            cut_completion,authority_postcheck,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
