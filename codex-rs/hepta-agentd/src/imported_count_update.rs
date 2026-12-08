//! A real ModelUpdate lease around the actual pre-created count worker. Every
//! terminal result survives postcheck failure; this never grants adoption.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::event_memory_process::{CapturedEventMemoryUpdateV1,PreparedEventMemoryWorkerV1};
use codex_hepta_contracts::authority_lease::{AuthorityLease,AuthorityLeaseBinding,AuthorityLeaseRegistry,AuthorityLeaseVerifier,dispatch_authority_lease_with_witness};
use serde_json::Value;

pub(crate) struct ImportedCountAttemptV1 {
    pub(crate) transaction_id: StableId,
    pub(crate) model_lease_id: String,
    pub(crate) directory: PathBuf,
    pub(crate) lease_lifetime_ms: u64,
    pub(crate) replay_budget: SharedReplayConsumerBudgetV1,
}
pub(crate) struct CapturedImportedCountAttemptV1 {
    pub(crate) process: ImportResult<CapturedEventMemoryUpdateV1>,
    pub(crate) model_postcheck: ImportResult<()>,
    pub(crate) provenance_postcheck: ImportResult<()>,
    pub(crate) memory_postcheck: ImportResult<()>,
    pub(crate) dataset_digest: Digest32,
    pub(crate) request_digest: Digest32,
    pub(crate) actual_elapsed_nanos: u128,
    pub(super) verifier: AuthorityLeaseVerifier,
    pub(super) lease: AuthorityLease,
    pub(super) binding: AuthorityLeaseBinding,
    pub(super) directory: PathBuf,
    pub(super) parameter_scope: String,
    pub(super) admitted: Vec<u8>,
}

impl ImportedObservationOwnerV1 {
    /// The caller is the host administrator. Serialized lease fields and a
    /// source hash cannot replace this actual registry capability.
    pub(crate) async fn update_initial_counts(&self, dataset: &ImportedObservationDatasetV1, config: &EventMemoryProcessConfigV1,
        identity: &Value, mode: ImportedCountModeV1, order: &[String], model_admin: &AuthorityLeaseRegistry,
        attempt: ImportedCountAttemptV1) -> ImportResult<CapturedImportedCountAttemptV1> {
        let started=std::time::Instant::now();
        if !attempt.directory.is_absolute() || !(30_000..=60_000).contains(&attempt.lease_lifetime_ms)
            || u128::from(attempt.replay_budget.maximum_elapsed_micros)<=config.maximum_elapsed.as_micros()
            || model_admin.read_lease(&attempt.model_lease_id)?.is_some() { return Err("unused bounded native count update attempt required".into()); }
        let preview=self.with_current_dataset(dataset,attempt.replay_budget,|entry|
            entry.initial_count_request(attempt.transaction_id.clone(),identity,mode,order)).await?;
        preview.provenance_postcheck?; preview.memory_postcheck?;
        let request=preview.outcome?;
        std::fs::DirBuilder::new().mode(0o700).create(&attempt.directory)?;
        File::open(attempt.directory.parent().ok_or("count attempt parent missing")?)?.sync_all()?;
        let intent=serde_json::to_vec(&serde_json::json!({"schema":"hepta.imported-count-update-intent.v1","transaction_id":attempt.transaction_id.as_str(),
            "dataset_sha256":dataset.digest().to_string(),"request_sha256":request.digest().to_string(),"request_bytes":request.bytes().len(),
            "parameter_scope":request.parameter_scope(),"model_owner":model_admin.owner_id(),"model_lease_id":attempt.model_lease_id,
            "native_execution_custody_of_external_sources":false,"native_dataset_v3":false,"independent_science_n":0,"adoption_status":"NO_ADOPTION"}))?;
        for (name,bytes) in [("INTENT.json",intent.as_slice()),("REQUEST-PREVIEW.json",request.bytes())] {
            crate::cell_semantic_process::write_new(&attempt.directory.join(name),bytes)?;
        }
        crate::cell_semantic_process::write_new(&attempt.directory.join("DATASET.json"),&dataset.original_descriptor()?)?;
        File::open(&attempt.directory)?.sync_all()?;
        let binding=AuthorityLeaseBinding {
            principal_id:self.memory.owner_agent_id().to_string(),operation_class:"cell.imported-event-count.update.v1".into(),
            destination_id:"hepta.agentd.imported-count-research-candidate.v1".into(),
            scope_sha256:Digest32::of_bytes(&serde_json::to_vec(&serde_json::json!([
                "hepta.imported-count-model-update-scope.v1",request.parameter_scope(),dataset.digest().to_string()]))?).into_array(),
            payload_sha256:request.digest().into_array(),
        };
        let issued=self.memory.authority.current_unix_milliseconds()?;
        let lease=AuthorityLease { schema_version:1,lease_id:attempt.model_lease_id.clone(),authority_epoch:model_admin.frontier()?.authority_epoch,revision:1,
            binding:binding.clone(),issued_at_unix_ms:issued,expires_at_unix_ms:issued.checked_add(attempt.lease_lifetime_ms).ok_or("count ModelUpdate expiry overflow")? };
        model_admin.put_lease(lease.clone(),0)?;
        crate::cell_semantic_process::write_new(&attempt.directory.join("MODEL-LEASE.json"),&serde_json::to_vec(&lease)?)?;
        File::open(&attempt.directory)?.sync_all()?;
        // Empty stdin blocks the trusted implementation before importing the
        // actual counter. No live entry or authority token reaches the process.
        let worker=PreparedEventMemoryWorkerV1::prepare(config,&attempt.directory.join("worker"))?;
        let verifier=model_admin.verifier();
        let output=self.with_current_dataset(dataset,attempt.replay_budget,|entry| -> ImportResult<_> {
            let actual=entry.initial_count_request(attempt.transaction_id.clone(),identity,mode,order)?;
            if actual.bytes()!=request.bytes() || actual.dataset_digest()!=request.dataset_digest() { return Err("actual live request changed from its exact ModelUpdate grant".into()); }
            let check=|| -> ImportResult<()> {
                entry.check_current()?;
                verifier.verify_use(&attempt.model_lease_id,1,&binding)?;
                Ok(())
            };
            check()?;
            let token=verifier.verify_use(&attempt.model_lease_id,1,&binding)?;
            let (admitted,_)=dispatch_authority_lease_with_witness(&verifier,token,&binding,|witness| -> ImportResult<Vec<u8>> {
                let admitted=serde_json::to_vec(&serde_json::json!({
                    "schema":"hepta.imported-count-update-admitted.v1","request_sha256":request.digest().to_string(),"dataset_sha256":dataset.digest().to_string(),
                    "model_lease_sha256":Digest32::of_bytes(&serde_json::to_vec(&lease)?).to_string(),"verified_dispatch_witness":witness,
                    "unknown_until_original_terminal":true,"adoption_status":"NO_ADOPTION"}))?;
                crate::cell_semantic_process::write_new(&attempt.directory.join("ADMITTED.json"),&admitted)?;
                File::open(&attempt.directory)?.sync_all()?; Ok(admitted)
            })?;
            let admitted=admitted?;
            // The revocation mutex is released before pipe I/O and waiting.
            let process=worker.submit(actual.bytes(),&check);
            let model_postcheck: ImportResult<()>=verifier.verify_use(&attempt.model_lease_id,1,&binding).map(|_| ()).map_err(Into::into);
            Ok((process,model_postcheck,admitted))
        }).await?;
        let (process,model_postcheck,admitted)=output.outcome?;
        Ok(CapturedImportedCountAttemptV1 { process,model_postcheck,provenance_postcheck:output.provenance_postcheck,memory_postcheck:output.memory_postcheck,
            dataset_digest:dataset.digest(),request_digest:request.digest(),actual_elapsed_nanos:started.elapsed().as_nanos(),
            verifier,lease,binding,directory:attempt.directory,parameter_scope:request.parameter_scope().into(),admitted })
    }
}
