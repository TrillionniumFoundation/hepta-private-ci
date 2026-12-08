//! Ordinary explicit short read: exact retained owner, new request/permission,
//! durable pre-exposure intent and complete original returns. No model/effect.
use super::*;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;

impl ResearchRetainedToolHistoryV1 {
    pub(crate) async fn read_original_bodies_v1(&self,namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1,
        request_key:&str,lifetime_ms:u64,budget:SharedReplayConsumerBudgetV1) -> Result<serde_json::Value> {
        let started=std::time::Instant::now();let a=self.available_entry(namespace,memory).await?;
        let plan=memory.memory.prepare_retained_source_use_v1(&memory.access,&a,request_key.into(),lifetime_ms,budget).await?;
        let binding=memory.memory.retained_source_use_binding_v1(&a,&plan)?;
        let lease=AuthorityLease {schema_version:1,lease_id:format!("retained-use:{}",digest(&serde_json::to_vec(&plan)?).as_str()),
            authority_epoch:a.retention_lease().authority_epoch,revision:1,binding,issued_at_unix_ms:namespace.clock.now_unix_ms()?,
            expires_at_unix_ms:plan.expires_at_unix_ms};
        let directory=files::create_directory(&self.data,&format!("use-{request_key}"))?;
        archive(&directory,"REQUEST.json",&serde_json::json!({"schema":"hepta.research.retained-tool-use-request.v1",
            "plan":plan,"proposed_use_lease":lease,"original_retention_lease":a.retention_lease(),"original_namespace":namespace.pin(),
            "consumer":"bounded-original-memory-body-read; no policy/learner/ACT"}))?;
        namespace.check_current()?;a.check_without_host()?;
        let original_lease=memory.admin.put_lease(lease.clone(),/*expected_revision*/0).map_err(|e|e.to_string());
        let lease_report=serde_json::json!({"original_return":original_lease.as_ref().ok(),"original_error":original_lease.as_ref().err()});
        let lease_archive=archive(&directory,"LEASE-RETURN.json",&lease_report);
        let ready=(|| -> Result<()> {
            lease_archive.as_ref().map_err(|e|e.to_string())?;
            if original_lease.as_ref().map_err(|e|e.to_string())?.lease!=lease {return Err("actual U differs from complete frozen request".into());}
            namespace.check_current()?;Ok(())
        })();
        // No fallible propagation after the actual administrator return.
        let actual=match ready {
            Ok(())=>memory.memory.with_retained_source_use_v1(&memory.access,&a,&plan,&lease.lease_id,lease.revision,|entry| {
                let originals:Vec<_>=entry.sources().iter().map(|source|serde_json::json!({
                    "original_policy_id":source.identity().0,"original_policy_revision":source.identity().1,
                    "full_original_identity_sha256":source.identity().2,"memory_id":source.memory().id,
                    "body_utf8":source.memory().content,"body_sha256":source.memory().content_sha256,
                    "citation_metadata_sha256":source.citations_digest()})).collect();
                serde_json::json!({"schema":"hepta.retained-original-memory-bodies.v1","originals":originals,
                    "policy_body_admission_performed":false,"native_goal_error_labels":0})
            }).await.map_err(|e|e.to_string()),
            Err(error)=>Err(format!("U consumer not submitted: {error}")),
        };
        let report=match &actual {Ok(value)=>value.report(),Err(error)=>serde_json::json!({"pre_consumer_error":error})};
        let read_archive=archive(&directory,"USE-RETURN.json",&report);
        let namespace_postcheck=namespace.check_current();
        let completed=actual.as_ref().is_ok_and(|value|value.checked().is_ok()) && read_archive.is_ok() && namespace_postcheck.is_ok();
        Ok(serde_json::json!({"schema":"hepta.research.retained-tool-use-return.v1","original_lease_return":lease_report,
            "lease_archive_error":lease_archive.err().map(|e|e.to_string()),"use_return":report,
            "use_archive_error":read_archive.err().map(|e|e.to_string()),"namespace_postcheck_error":namespace_postcheck.err().map(|e|e.to_string()),
            "completed_read":completed,"elapsed_nanos":started.elapsed().as_nanos(),"future_use_granted":false,
            "model_update":false,"act_authority":false,"independent_science_n":0}))
    }
}
