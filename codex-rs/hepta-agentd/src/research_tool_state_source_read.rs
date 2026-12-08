//! Reopen exact historical policy pins through the actual ordinary Memory.
//! No grant is deserialized, renewed or reissued. The resulting old-use values
//! must still enter a new actual live scope at every later numerical boundary.
use super::*;
use crate::policy_tool_state_dataset::original_source_row;
use crate::policy_tool_state_dataset::memory_content::{PolicyToolMemoryContentV1,check_original_citations};
use codex_hepta_memory::{SharedExperiencePurposeV1,SharedExperienceUseV1,SharedReplayConsumerBudgetV1};
use serde_json::{Value,json};
use std::collections::BTreeSet;

pub(crate) struct ToolStateOriginalSourceReadV1 {
    expected:Vec<Value>,batched:bool,purpose:SharedExperiencePurposeV1,uses:Vec<SharedExperienceUseV1>,
    owner_read_attempted:bool,complete_owner_returns:Option<usize>,scope_attempted:bool,
    observed_rows:Option<Vec<Value>>,source_postcheck:Option<Result<()>>,result:Result<()>,elapsed_nanos:u128,
}
impl ToolStateOriginalSourceReadV1 {
    /// Original successful read only; this is not a reusable current token.
    pub(crate) fn checked(&self) -> Result<(&SharedExperiencePurposeV1,&[SharedExperienceUseV1])> {
        self.result.as_ref().map_err(|error|format!("original Tool source lookup refused: {error}"))?;
        Ok((&self.purpose,&self.uses))
    }
    pub(crate) fn report(&self) -> Value {
        json!({"schema":"hepta.original-tool-source-owner-read.v1","expected_complete_original_rows":self.expected,"batched":self.batched,
            "owner_read_batch_attempted":self.owner_read_attempted,"complete_owner_policy_returns":self.complete_owner_returns,
            "actual_source_scope_attempted":self.scope_attempted,"actual_original_source_rows":self.observed_rows,
            "original_policy_returns":self.uses.iter().map(|usage|json!({"policy_id":usage.policy_id().as_str(),
                "policy_revision":usage.policy_revision(),"owner":usage.owner_id().as_str(),"consumer":usage.consumer().agent_id().as_str(),
                "consumer_workspace":usage.consumer().workspace_sha256().as_str(),"memory":usage.memory(),
                "expires_at_unix_seconds":usage.expires_at_unix_seconds()})).collect::<Vec<_>>(),
            "source_postcheck_completed":self.source_postcheck.is_some(),
            "source_postcheck_error":self.source_postcheck.as_ref().and_then(|value|value.as_ref().err().map(ToString::to_string)),
            "error":self.result.as_ref().err().map(ToString::to_string),"actual_elapsed_nanos":self.elapsed_nanos,
            "cost_scope":"historical row validation, actual owner batch read and full live metadata comparison; excludes earlier complete Artifact decode",
            "new_grants":0,"new_memory":0,"new_worker":0,"independent_science_n":0,
            "meaning":"completed read; any later use requires fresh actual source and Artifact admission","adoption":"NO_ADOPTION"})
    }
}
impl ResearchToolStateMemoryV1 {
    pub(crate) async fn read_original_tool_state_sources(&self,history:&ResearchToolStateHistoryV1,budget:SharedReplayConsumerBudgetV1)
        -> Result<ToolStateOriginalSourceReadV1> {
        if history.lineage().parameter_scope()!=self.parameter_scope() {return Err("original Tool source scope differs from its enrolled Memory".into());}
        let (rows,batched)=history.lineage().original_grant_rows()?;
        Ok(read_original_rows(self,rows,batched,budget).await)
    }
}
async fn read_original_rows(memory:&ResearchToolStateMemoryV1,rows:Vec<Value>,batched:bool,budget:SharedReplayConsumerBudgetV1)
    -> ToolStateOriginalSourceReadV1 {
    let started=std::time::Instant::now();
    let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:memory.parameter_scope().into(),artifact_consumer:memory.consumer.agent_id().clone()};
    let mut capture=ToolStateOriginalSourceReadV1 {expected:rows,batched,purpose,uses:Vec::new(),owner_read_attempted:false,
        complete_owner_returns:None,scope_attempted:false,observed_rows:None,source_postcheck:None,result:Err("lookup not completed".into()),elapsed_nanos:0};
    let result:Result<()>=async {
        if !(1..=16).contains(&capture.expected.len()) {return Err("one to sixteen complete original Tool grants required".into());}
        let mut keys=BTreeSet::new();let mut pins=Vec::new();
        for row in &capture.expected {
            let policy=Sha256Digest::parse(row["policy_id"].as_str().ok_or("original Tool policy pin absent")?)?;
            let revision=row["policy_revision"].as_u64().filter(|revision|*revision>0).ok_or("original Tool revision pin absent")?;
            if !keys.insert(policy.as_str().to_owned()) || row["owner"]!=memory.memory.owner_agent_id().as_str()
                || row["consumer"]!=memory.consumer.agent_id().as_str()
                || row["artifact_consumer"]!=memory.consumer.agent_id().as_str()
                || row["consumer_workspace"]!=memory.consumer.workspace_sha256().as_str() {
                return Err("exact unique original policies in this actual enrolled owner and consumer required".into());
            }
            pins.push((policy,revision));
        }
        capture.owner_read_attempted=true;
        capture.uses=memory.memory.read_observed_goal_error_grants(&memory.consumer,&capture.purpose,&pins).await?;
        capture.complete_owner_returns=Some(capture.uses.len());capture.scope_attempted=true;
        let read=memory.memory.with_current_replay_sources_v1(&memory.consumer,&capture.purpose,&capture.uses,budget,|entry| -> Result<_> {
            entry.check_current()?;
            let actual=entry.sources().iter().map(|source|original_source_row(source,batched)).collect::<Result<Vec<_>>>()?;
            let checked=(|| -> Result<()> {
                let expected=capture.expected.iter().map(serde_json::to_vec).collect::<std::result::Result<BTreeSet<_>,_>>()?;
                let observed=actual.iter().map(serde_json::to_vec).collect::<std::result::Result<BTreeSet<_>,_>>()?;
                if expected.len()!=capture.expected.len() || actual.len()!=capture.expected.len() || observed!=expected {
                    return Err("actual complete Tool source, Memory, policy or citation row differs from original ancestry".into());
                }
                for row in &actual {
                    let raw=row["memory"]["content"].as_str().ok_or("actual original Memory body absent")?.as_bytes();
                    let content=PolicyToolMemoryContentV1::decode(raw,Digest32::of_bytes(raw),batched)?;
                    if batched {check_original_citations(row,&content)?;}
                }
                entry.check_current()?;Ok(())
            })();Ok((actual,checked))
        }).await?;
        capture.source_postcheck=Some(read.source_postcheck.map_err(Into::into));
        let (actual,checked)=read.outcome?;capture.observed_rows=Some(actual);checked?;
        if let Some(Err(error))=&capture.source_postcheck {return Err(format!("actual source lookup postcheck refused: {error}").into());}
        Ok(())
    }.await;
    capture.result=result;capture.elapsed_nanos=started.elapsed().as_nanos();capture
}

#[cfg(test)]
#[path="research_tool_state_source_read_tests.rs"]
mod tests;
