//! Actual one-owner SQL exclusion for retained history. This data layer does
//! not authorize U: the host must prove independent A custody and current roles.
use super::*;
use std::time::{Duration,Instant};

pub struct RetainedReplayConsumerEntryV1 {record:RetainedReplayRecordV1,deadline:Instant}
impl RetainedReplayConsumerEntryV1 {
    /// Owner audit material includes private history. Never forward this whole
    /// record to a policy/learner; select only explicitly eligible source bodies.
    pub fn record(&self) -> &RetainedReplayRecordV1 {&self.record}
    pub fn check_current(&self) -> Result<(),CognitiveStoreError> {self.recheck_time_at(now()?)}
    /// Only pure immutable windows/deadline; caller must obtain its time from
    /// the actual protected owner, not an input bool or a serialized witness.
    pub fn recheck_time_at(&self,unix_seconds:i64) -> Result<(),CognitiveStoreError> {
        if Instant::now()>=self.deadline || !valid_memory(self.record.availability(),unix_seconds) {
            return Err(CognitiveStoreError::AccessDenied("retained source A/deadline ended".into()));
        }Ok(())
    }
}
pub struct RetainedReplayConsumerOutcomeV1<T> {
    pub outcome:T,pub source_postcheck:Result<(),CognitiveStoreError>,pub transaction_release:Result<(),CognitiveStoreError>,
}
impl CognitiveStore {
    /// Keep actual SQL writers excluded through one synchronous callback. All
    /// old policy history, Memory heads and full citations must still equal H;
    /// only the old time window is historical. No replay token is resurrected.
    /// No reentry, await, child, or borrowed scope escape; cancellation/panic is
    /// not an ACK and the owning attempt remains UNKNOWN until reconciled.
    pub async fn with_retained_replay_history_v1<T>(&self,owner:&CognitiveAccess,pin:&RetainedReplayPinV1,
        budget:SharedReplayConsumerBudgetV1,consume:impl FnOnce(&RetainedReplayConsumerEntryV1)->T)
        -> Result<RetainedReplayConsumerOutcomeV1<T>,CognitiveStoreError> {
        self.authorize(owner,&CognitiveScope::AgentPrivate)?;
        if !(1..=16*1024*1024).contains(&budget.maximum_content_bytes) || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros) {
            return Err(CognitiveStoreError::Invalid("retained read bounds".into()));
        }
        let deadline=Instant::now()+Duration::from_micros(budget.maximum_elapsed_micros);let mut held=None;
        let prepared=tokio::time::timeout_at(deadline.into(),async {
            held=Some(self.pool.begin_with("BEGIN IMMEDIATE").await.map_err(unavailable)?);
            let tx=held.as_mut().ok_or_else(||CognitiveStoreError::Unavailable("retained transaction absent".into()))?;
            let record=self.retained_replay_history_tx(tx,owner,pin).await?;
            // H already includes complete original citations. Charge its full
            // bytes plus A and the additional projected source Memory bodies.
            let bytes=record.history.content.len() as u64+record.availability.content.len() as u64
                +record.sources.iter().map(|s|s.memory().content.len() as u64).sum::<u64>();
            if bytes>budget.maximum_content_bytes {return Err(CognitiveStoreError::Invalid("retained complete-content budget".into()));}
            let entry=RetainedReplayConsumerEntryV1 {record,deadline};entry.check_current()?;Ok(entry)
        }).await.unwrap_or_else(|_|Err(CognitiveStoreError::Unavailable("retained read acquisition deadline".into())));
        let entry=match prepared {
            Ok(entry)=>entry,
            Err(error)=> {
                if let Some(tx)=held {if let Err(release)=tx.rollback().await {
                    return Err(CognitiveStoreError::Unavailable(format!("original pre-entry: {error}; transaction release: {release}")));
                }}return Err(error);
            }
        };
        let outcome=consume(&entry);
        let source_postcheck=entry.check_current();
        let transaction_release=match held {Some(tx)=>tx.rollback().await.map_err(unavailable),
            None=>Err(CognitiveStoreError::Unavailable("original held transaction absent".into()))};
        Ok(RetainedReplayConsumerOutcomeV1 {outcome,source_postcheck,transaction_release})
    }
}
