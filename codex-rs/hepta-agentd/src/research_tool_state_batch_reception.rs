//! Actual SourceDraft/citation -> one atomic Memory revision and Replay grant
//! per explicit batch. All returns precede checks; no worker or tool is invoked.
use super::*;
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_dataset::memory_content::PolicyToolMemoryContentV1;

pub(super) fn prepare_batches(bodies:&[crate::PolicyEligibleToolExposureV2],sizes:&[usize]) -> Result<Vec<PolicyToolMemoryContentV1>> {
    if !(1..=16).contains(&sizes.len()) || !(1..=256).contains(&bodies.len()) {
        return Err("explicit bounded body/grant layout required".into());
    }
    let mut offset=0usize;let mut batches=Vec::new();
    for size in sizes {
        if !(1..=32).contains(size) {return Err("each explicit batch requires one to thirty-two members".into());}
        let end=offset.checked_add(*size).ok_or("batch layout overflow")?;
        let members=bodies.get(offset..end).ok_or("batch layout exceeds complete public originals")?;
        batches.push(PolicyToolMemoryContentV1::batch(members)?);offset=end;
    }
    if offset!=bodies.len() {return Err("batch layout omitted complete original public bodies".into());}
    Ok(batches)
}

pub(super) async fn receive_batches(namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1,
    identity:&PolicyToolStateIdentityV1,batches:&[PolicyToolMemoryContentV1],journal:&File,progress:&mut Value,
) -> Result<(SharedExperiencePurposeV1,Vec<SharedExperienceUseV1>)> {
    if memory.namespace_pin()!=namespace.pin() || memory.parameter_scope()!=identity.parameter_scope()
        || !(1..=16).contains(&batches.len()) || batches.iter().any(|batch|!batch.is_batch()) {
        return Err("actual same-namespace Tool Memory and explicit batches required".into());
    }
    let now=i64::try_from(namespace.clock.now_unix_ms()?/1000)?;
    let expires=now.checked_add(90).ok_or("Tool Replay expiry overflow")?;
    let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:identity.parameter_scope().into(),artifact_consumer:memory.consumer.agent_id().clone()};
    let purpose_data=json!({"class":"replay","parameter_scope":identity.parameter_scope(),"artifact_consumer":memory.consumer.agent_id().as_str()});
    let mut uses=Vec::new();let mut member_count=0usize;
    record(journal,"BATCH-RECEPTION-PLAN.json",&json!({"schema":"hepta.explicit-tool-batch-reception.v1",
        "purpose":purpose_data,"member_count":batches.iter().map(|batch|batch.bodies().len()).sum::<usize>(),"grant_count":batches.len(),
        "ordered_batch_sha256":batches.iter().map(|batch|Digest32::of_bytes(batch.original_bytes()).to_string()).collect::<Vec<_>>(),
        "observed_at_unix_seconds":now,"expires_at_unix_seconds":expires,"historical_execution_custody":false,
        "meaning":"received original public bytes today; one whole-batch revision and revoke unit; no old grant conversion"}))?;
    for (index,batch) in batches.iter().enumerate() {
        let label=format!("BATCH-{index:02}");let digest=Digest32::of_bytes(batch.original_bytes());
        files::write_new(journal,&format!("{label}-CONTENT.json"),batch.original_bytes())?;
        let mut citations=Vec::new();
        for (member,body) in batch.bodies().iter().enumerate() {
            let name=format!("{label}-MEMBER-{member:02}");
            let request=SourceDraft {scope:CognitiveScope::AgentPrivate,kind:LedgerSourceKind::FileObservation,
                event_key:format!("received-tool-batch-{index}-member-{member}-{}",body.digest()),
                content:body.original_bytes().to_vec(),observed_at_unix_seconds:now};
            record(journal,&format!("{name}-APPEND-INTENT.json"),&json!({"original_request":request,
                "source_id":body.source_id(),"body_sha256":body.digest().to_string(),"retry_authorized":false}))?;
            member_count+=1;progress["source_append_attempts"]=json!(member_count);
            let returned=memory.memory.append_source(&memory.access,&request).await;
            record(journal,&format!("{name}-APPEND-RETURN.json"),&json!({"original":returned.as_ref().ok(),
                "error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
            citations.push(returned?);
        }
        let request=MemoryDraft {stable_key:format!("received-tool-batch-{index}-{digest}"),revision:MemoryRevisionDraft {
            scope:CognitiveScope::AgentPrivate,content:std::str::from_utf8(batch.original_bytes())?.into(),verification:MemoryVerification::Verified,
            lifecycle:MemoryLifecycleState::Active,valid_from_unix_seconds:now,valid_to_unix_seconds:Some(expires),citations:citations.clone()}};
        record(journal,&format!("{label}-MEMORY-INTENT.json"),&serde_json::to_value(&request)?)?;
        progress["memory_create_attempts"]=json!(index+1);
        let returned=memory.memory.create_memory(&memory.access,&request).await;
        record(journal,&format!("{label}-MEMORY-RETURN.json"),&json!({"original":returned.as_ref().ok(),
            "error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
        let original=returned?;
        if original.content.as_bytes()!=batch.original_bytes() || original.citations!=citations {
            return Err("actual Memory return differs from complete original batch and ordered SourceDraft citations".into());
        }
        let request=SharedExperienceGrantV1 {memory_id:original.id.memory_id,memory_revision:original.id.revision,
            consumer:memory.consumer.clone(),purpose:purpose.clone(),expires_at_unix_seconds:expires};
        record(journal,&format!("{label}-GRANT-INTENT.json"),&json!({"original_request":{
            "memory_id":request.memory_id.as_str(),"memory_revision":request.memory_revision,
            "consumer":{"agent_id":request.consumer.agent_id().as_str(),"workspace_sha256":request.consumer.workspace_sha256().as_str()},
            "purpose":purpose_data,"expires_at_unix_seconds":request.expires_at_unix_seconds},"expected_revision":0,"retry_authorized":false}))?;
        progress["replay_grant_attempts"]=json!(index+1);
        let returned=memory.memory.grant_shared_experience(&memory.access,&request,0).await;
        record(journal,&format!("{label}-GRANT-RETURN.json"),&json!({"original":returned.as_ref().ok().map(usage_value),
            "error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
        uses.push(returned?);progress["complete_returned_grants"]=json!(uses.len());
    }
    namespace.check_current()?;Ok((purpose,uses))
}

#[cfg(test)]
#[path="research_tool_state_batch_reception_tests.rs"]
mod tests;
