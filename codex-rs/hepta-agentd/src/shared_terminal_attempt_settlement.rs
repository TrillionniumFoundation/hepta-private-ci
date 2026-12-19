//! Owner-wired durable facts around the unchanged terminal-table V2 fit.
use std::fmt::{Debug, Write as _};
use std::fs::File;
use std::sync::Arc;
use codex_hepta_types::{Digest32, StableId};
use serde_json::{Value, json};
use tokio_util::sync::CancellationToken;
use super::{ResidentValue, SharedTerminalRuntimeBootstrapV1, SharedTerminalRuntimeOwnerV1};
use crate::{AgentdIdentity, AgentdState, TerminalTableUpdateAttemptV2, TerminalTableUpdateRequestV2};
use crate::{ProcessMemoryObservationErrorV2, ProcessMemorySampleV2, SharedTerminalProcessWorkV2};
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::shared_terminal_clock::SharedTerminalClockV1;

#[path = "shared_terminal_attempt_store.rs"]
mod store;
pub use store::{TerminalAttemptOpenV1, TerminalAttemptReadbackV1, TerminalAttemptStoreErrorV1, TerminalAttemptCheckpointV3, TerminalAttemptHistoryV3};
#[path = "shared_terminal_attempt_management.rs"]
mod management;
use store::TerminalAttemptStoreV1;
#[path = "shared_terminal_legacy_settlement.rs"]
mod legacy;
pub use legacy::TerminalLegacyTrainingOutcomeV2;
pub(crate) use legacy::TrainingDispatchV2;
pub(super) struct TerminalAttemptOwnerV1 { store: TerminalAttemptStoreV1, active: Option<String>, legacy_active: bool, management_active: bool }

impl SharedTerminalRuntimeBootstrapV1 {
    /// Host composition only: original independent files, never a wire path or caller cost.
    /// RecoverReadOnly permits fact lookup and never starts another fit in that store.
    pub fn with_terminal_attempt_settlement_v1(
        mut self, identity: &AgentdIdentity, journal: File, witness: File, mode: TerminalAttemptOpenV1,
    ) -> Result<Self, Error> {
        self.owner.require_identity(identity)?;
        if self.owner.terminal_attempts.is_some() { return Err(Error::Binding("attempt store already attached")); }
        let scope = Digest32::of_bytes(format!("hepta.terminal-attempt-owner.v1:{}:{}",
            identity.agent_id, codex_hepta_memory::workspace_binding_digest(&identity.workspace).as_str()).as_bytes());
        self.owner.terminal_attempts = Some(TerminalAttemptOwnerV1 {
            store: TerminalAttemptStoreV1::open(journal, witness, scope, mode)?, active: None, legacy_active: false, management_active: false,
        });
        Ok(self)
    }
}
fn debug_bounded(value: &impl Debug) -> Result<String, TerminalAttemptStoreErrorV1> {
    struct Buffer(String);
    impl std::fmt::Write for Buffer {
        fn write_str(&mut self, text: &str) -> std::fmt::Result {
            if self.0.len() + text.len() > 65_536 { return Err(std::fmt::Error); }
            self.0.push_str(text); Ok(())
        }
    }
    let mut out = Buffer(String::new());
    write!(&mut out, "{value:?}").map_err(|_| TerminalAttemptStoreErrorV1::Invalid("diagnostic byte cap"))?;
    Ok(out.0)
}
fn hex(raw: &[u8]) -> String {
    let digits = b"0123456789abcdef";
    let mut s = String::with_capacity(raw.len() * 2);
    for b in raw { s.push(digits[(b >> 4) as usize] as char); s.push(digits[(b & 15) as usize] as char); }
    s
}
fn sample(value: &Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2>) -> Value {
    match value {
        Ok(v) => json!({"observed":true, "pid":v.pid(), "reported_peak_bytes":v.reported_peak_bytes(),
            "reported_resident_bytes":v.reported_resident_bytes(), "raw_status_hex":hex(v.raw_status()),
            "status_digest":v.status_digest().to_string()}),
        Err(error) => json!({"observed":false, "error":format!("{error:?}")}),
    }
}
fn process(value: &SharedTerminalProcessWorkV2) -> Value {
    json!({"basis":value.basis(), "maximum_reported_process_peak_bytes":value.budget().maximum_reported_process_peak_bytes(),
        "before":sample(value.before()), "after":sample(value.after()),
        "memory_admission":format!("{:?}",value.memory_admission()),
        "observed_elapsed_nanoseconds":value.observed_elapsed().as_nanos().to_string(),
        "fit_exclusive_working_bytes":Value::Null, "physical_upper_bound":false})
}
fn observation(attempt: &TerminalTableUpdateAttemptV2, changed: bool) -> Result<Value, TerminalAttemptStoreErrorV1> {
    let fit = attempt.fit_work().map(|w| json!({
        "artifact_id":w.artifact_id().as_str(), "dataset_digest":w.dataset_digest().to_string(),
        "generation":w.generation().get(), "required_units":w.required_units(),
        "completed_sample_units":w.completed_sample_units(), "completed_cell_units":w.completed_cell_units(),
        "elapsed_nanoseconds":w.elapsed().as_nanos().to_string(), "peak_working_bytes":Value::Null,
    }));
    let error = attempt.outcome().err().map(debug_bounded).transpose()?;
    let candidate = attempt.outcome().ok().map(|c| json!({
        "artifact_id":c.artifact().artifact_id.as_str(), "artifact_digest":c.artifact().artifact_digest.to_string(),
        "binding_digest":c.binding().digest().to_string(), "source_use_digest":c.source_use_digest().to_string(),
    }));
    Ok(json!({"schema":"hepta.terminal-table-attempt.final.v1", "candidate_prepared":candidate,
        "original_error_debug":error, "owner_admission_changed":changed,
        "observed_fit_entry":fit.is_some(), "fit_work":fit,
        "fit_process_work":attempt.fit_process_work().map(process),
        "update_process_work":process(attempt.update_process_work()),
        "completed_at_millis":SharedTerminalClockV1::NativeMilliseconds.now().ok(),
        "complete_cost_accounting":false, "settlement_io_cost":Value::Null,
        "cost_authorization":false, "candidate_recovered_from_receipt":false}))
}
impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn read_terminal_attempt_v1(&self, id: &StableId) -> Result<Reply, Error> {
        let owner = self.terminal_attempts.as_ref().ok_or(Error::Binding("attempt store not configured"))?;
        Ok(Reply::TerminalAttemptReadbackV1(Box::new(owner.store.read(id.as_str()))))
    }
    pub(super) async fn train_terminal_table_settled_v1(
        &mut self, id: StableId, request: TerminalTableUpdateRequestV2,
        state: &AgentdState, cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let owner = self.terminal_attempts.as_ref().ok_or(Error::Binding("attempt store not configured"))?;
        let prior = owner.store.read(id.as_str());
        if prior.state() != "not_started" { return Ok(Reply::TerminalAttemptReadbackV1(Box::new(prior))); }
        let base = self.models.iter().find(|resident| resident.slot.upgrade()
            .is_some_and(|slot| Arc::ptr_eq(&slot, &request.base.slot))).and_then(|resident| {
                match &resident.model {
                    ResidentValue::Terminal(model) if Arc::ptr_eq(&request.base.owner, &self.identity) =>
                        Some(model.terminal_attempt_base_v1()),
                    _ => None,
                }
            });
        let description = debug_bounded(&(&request.profile, &request.dataset_plan,
            &request.dataset_evidence, &request.source_bindings, &request.control))?;
        let description_digest = Digest32::of_bytes(description.as_bytes());
        let start = json!({"schema":"hepta.terminal-table-attempt.start.v1",
            "agent_id":self.agent_id.to_string(), "spawn_generation":self.spawn_generation,
            "started_at_millis":SharedTerminalClockV1::NativeMilliseconds.now()?,
            "requested_description_debug_v1":description,
            "description_digest":description_digest.to_string(),
            "cached_base_before_current_validation":base.map(|(a,s,d)|json!({
                "artifact_digest":a.to_string(),"source_use_digest":s.to_string(),"dataset_digest":d.to_string()})),
            "max_operations":request.control.max_operations(),
            "maximum_reported_process_peak_bytes":request.process_budget.maximum_reported_process_peak_bytes(),
            "control_restorable":false, "permission_granted_by_start":false});
        let owner = self.terminal_attempts.as_mut().ok_or(Error::Binding("attempt store disappeared"))?;
        owner.store.begin(id.as_str(), start)?;
        owner.active = Some(id.as_str().to_owned());
        // Original owner/base/freeze/source/control; no LedgerWriter mutex crosses await.
        // Journal/witness files remain exclusively held by this actor throughout its lifetime.
        Ok(self.train_terminal_table_update_v2(request, state, cancellation).await)
    }

    /// Called only after run()'s final admission check and before oneshot send.
    pub(super) fn settle_terminal_result_v1(&mut self, result: Result<Reply, Error>) -> Result<Reply, Error> {
        if self.terminal_attempts.as_ref().is_some_and(|owner| owner.legacy_active) {
            return self.settle_legacy_training_result_v2(result);
        }
        let Some(owner) = self.terminal_attempts.as_mut() else { return result; };
        let Some(id) = owner.active.take() else { return result; };
        let (mut attempt, changed) = match result {
            Ok(Reply::TerminalTableUpdateV2(a)) => (a, false),
            Err(Error::TerminalTableAdmissionChangedV2(a)) => (a, true),
            Err(original) => return Err(Error::TerminalAttemptUnexpectedV1(Box::new(original))),
            Ok(reply) => return Err(Error::TerminalAttemptUnexpectedV1(Box::new(Self::admission_changed_reply(reply)))),
        };
        let stored = observation(&attempt, changed).and_then(|value| owner.store.finish(&id, value));
        let receipt = Box::new(owner.store.read(&id));
        if let Err(source) = stored {
            attempt.reject_for_settlement();
            return Err(Error::TerminalAttemptSettlementUncertainV1 { attempt, receipt, source: Box::new(source) });
        }
        if changed {
            Err(Error::TerminalTableSettledAdmissionChangedV1 { attempt, receipt })
        } else {
            Ok(Reply::TerminalTableSettledV1 { attempt, receipt })
        }
    }
}
