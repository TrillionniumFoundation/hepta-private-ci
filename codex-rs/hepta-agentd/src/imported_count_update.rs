//! A real ModelUpdate lease around the actual pre-created count worker. Every
//! terminal result survives postcheck failure; this never grants adoption.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::event_memory_process::CapturedEventMemoryUpdateV1;
use codex_hepta_contracts::authority_lease::{AuthorityLease,AuthorityLeaseRegistry};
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
    pub(super) lease: AuthorityLease,
    pub(super) directory: PathBuf,
    pub(super) parameter_scope: String,
    pub(super) admitted: Vec<u8>,
}

#[path = "imported_count_dispatch.rs"]
mod dispatch;
pub(super) use dispatch::PreparedCountDispatchV1;

impl ImportedObservationOwnerV1 {
    /// A fresh actual ModelUpdate grant; source staging and spawn precede the
    /// live scope, and only its current actual bytes are sent to the child.
    pub(crate) async fn update_initial_counts(&self, dataset: &ImportedObservationDatasetV1, config: &EventMemoryProcessConfigV1,
        identity: &Value, mode: ImportedCountModeV1, order: &[String], model_admin: &AuthorityLeaseRegistry,
        attempt: ImportedCountAttemptV1) -> ImportResult<CapturedImportedCountAttemptV1> {
        let started=std::time::Instant::now();
        let transaction_id=attempt.transaction_id.clone(); let budget=attempt.replay_budget;
        let preview=self.with_current_dataset(dataset,budget,|entry|
            entry.initial_count_request(transaction_id.clone(),identity,mode,order)).await?;
        preview.provenance_postcheck?; preview.memory_postcheck?;
        let prepared=PreparedCountDispatchV1::prepare(self,preview.outcome?,dataset,config,model_admin,attempt,started)?;
        let output=self.with_current_dataset(dataset,budget,|entry| -> ImportResult<_> {
            let actual=entry.initial_count_request(transaction_id,identity,mode,order)?;
            prepared.submit(actual,|| entry.check_current())
        }).await?;
        Ok(output.outcome?.finish(output.provenance_postcheck,output.memory_postcheck))
    }
}
