//! No worker is started here. Every subsequent freeze/update must open another
//! complete current scope; this successful source extension is a past receipt.
use super::*;

impl PreparedToolStateContinueSourcesV1 {
    async fn check_scope(&self,memory:&ResearchToolStateMemoryV1,purpose:&SharedExperiencePurposeV1,uses:&[SharedExperienceUseV1],
        artifact:&mut CurrentArtifactReplaySourceV1,history:&ResearchToolStateHistoryV1,owner:PolicyToolArtifactOwnerV1<'_,'_>,
        journal:&File,expanded:bool) -> Result<()> {
        let started=std::time::Instant::now();
        let windows=self.window_refs(expanded);
        let checked=memory.memory.with_current_replay_sources_v1(&memory.consumer,purpose,uses,budget(),|live| {
            with_tool_state_source_v1(live,artifact,history.lineage(),owner,self.inputs.identity.parameter_scope(),&windows,
                |entry|self.require_current(entry,expanded))
        }).await;
        let mut report=match &checked {
            Ok(memory)=>match &memory.outcome {
                Ok(source)=>json!({"callback_error":source.outcome.as_ref().err().map(ToString::to_string),"cost":source.cost,
                    "memory_postcheck":memory.source_postcheck.as_ref().err().map(ToString::to_string),
                    "artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),
                    "dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string)}),
                Err(error)=>json!({"source_admission_error":error.to_string(),"memory_postcheck":memory.source_postcheck.as_ref().err().map(ToString::to_string)}),
            },
            Err(error)=>json!({"owner_admission_error":error.to_string()}),
        };
        report["scope_elapsed_nanos"]=json!(started.elapsed().as_nanos());
        record(journal,if expanded {"CONTINUE-UNION-RETURN.json"} else {"CONTINUE-PARENT-RETURN.json"},&report)?;
        let checked=checked?;let source=checked.outcome?;
        source.outcome?;checked.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;Ok(())
    }
    pub(crate) async fn append_new_sources(&self,namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1,
        original:&ToolStateOriginalSourceReadV1,artifact:&mut CurrentArtifactReplaySourceV1,history:&ResearchToolStateHistoryV1,
        owner:PolicyToolArtifactOwnerV1<'_,'_>,journal:&File,progress:&mut Value) -> Result<(SharedExperiencePurposeV1,Vec<SharedExperienceUseV1>)> {
        let started=std::time::Instant::now();
        let (purpose,old_uses)=original.checked()?;
        // The historical cold-read success itself grants no continuing use.
        self.check_scope(memory,purpose,old_uses,artifact,history,owner,journal,false).await?;
        // All original source locks are released before actual append writes.
        // A later old-grant refusal preserves the new writes but refuses use.
        let returned=batch_reception::receive_batches(namespace,memory,&self.inputs.identity,&self.batches,journal,progress).await;
        record(journal,"CONTINUE-APPEND-RETURN.json",&json!({"original":returned.as_ref().ok().map(|(_,uses)|
            uses.iter().map(usage_value).collect::<Vec<_>>()),"error":returned.as_ref().err().map(ToString::to_string),
            "old_grant_count":old_uses.len(),"new_batch_count":self.batches.len(),"progress":progress,
            "elapsed_through_append_return_nanos":started.elapsed().as_nanos(),"retry_authorized":false}))?;
        let (new_purpose,new_uses)=returned?;
        if new_purpose!=*purpose {return Err("new actual Replay purpose differs from the original enrolled state family".into());}
        let mut uses=old_uses.to_vec();uses.extend(new_uses);
        self.check_scope(memory,purpose,&uses,artifact,history,owner,journal,true).await?;
        record(journal,"CONTINUE-SOURCES-RETURN.json",&json!({"schema":"hepta.actual-batch-born-tool-source-extension.v1",
            "complete_original_uses":uses.iter().map(usage_value).collect::<Vec<_>>(),"inherited_grants":old_uses.len(),
            "new_grants":self.batches.len(),"complete_public_body_count":self.inputs.bodies.len(),
            "complete_window_count":self.inputs.windows.len(),"elapsed_nanos":started.elapsed().as_nanos(),
            "current_authority_retained":false,"new_worker":0,"new_tool_execution":0,"adoption":"NO_ADOPTION"}))?;
        Ok((purpose.clone(),uses))
    }
}
