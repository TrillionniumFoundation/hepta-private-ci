//! Explicit caller identities around the five existing owner training operations.
use codex_hepta_bellman_operator::TerminalCellFitWorkV1;
use codex_hepta_types::Digest32;
use serde_json::{Value, json};
use super::{debug_bounded, observation, process, TerminalAttemptStoreErrorV1};
use super::super::SharedTerminalRuntimeOwnerV1;
use crate::{SharedTerminalCandidateV1, SharedTerminalCellError, SharedTerminalTrainingAttemptV1};
use crate::{SharedTerminalProcessTrainingAttemptV2, TerminalTableUpdateAttemptV2};
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Live original outcomes only. Historical readback never recreates this value.
#[derive(Debug)]
pub enum TerminalLegacyTrainingOutcomeV2 {
    Candidate(Box<SharedTerminalCandidateV1>),
    Observed(Box<SharedTerminalTrainingAttemptV1>),
    ProcessObserved(Box<SharedTerminalProcessTrainingAttemptV2>),
    TableUpdate(Box<TerminalTableUpdateAttemptV2>),
    Error(Box<Error>),
}
impl TerminalLegacyTrainingOutcomeV2 {
    pub fn into_result(self) -> Result<Reply, Error> {
        match self {
            Self::Candidate(a) => Ok(Reply::Candidate(a)),
            Self::Observed(a) => Ok(Reply::TrainingAttempt(a)),
            Self::ProcessObserved(a) => Ok(Reply::ProcessTrainingAttemptV2(a)),
            Self::TableUpdate(a) => Ok(Reply::TerminalTableUpdateV2(a)),
            Self::Error(e) => Err(*e),
        }
    }
    fn from_result(result: Result<Reply, Error>) -> Result<Self, Error> {
        Ok(match result {
            Ok(Reply::Candidate(a)) => Self::Candidate(a),
            Ok(Reply::TrainingAttempt(a)) => Self::Observed(a),
            Ok(Reply::ProcessTrainingAttemptV2(a)) => Self::ProcessObserved(a),
            Ok(Reply::TerminalTableUpdateV2(a)) => Self::TableUpdate(a),
            Err(e) => Self::Error(Box::new(e)),
            Ok(reply) => return Err(Error::TerminalAttemptUnexpectedV1(Box::new(
                SharedTerminalRuntimeOwnerV1::admission_changed_reply(reply)))),
        })
    }
    fn withhold_success(&mut self) {
        match self {
            Self::Candidate(_) => *self = Self::Error(Box::new(Error::Binding(
                "durable training settlement unavailable"))),
            Self::Observed(a) => a.reject_candidate(SharedTerminalCellError::Binding(
                "durable training settlement unavailable")),
            Self::ProcessObserved(a) => a.reject_for_settlement(),
            Self::TableUpdate(a) => a.reject_for_settlement(),
            Self::Error(_) => {} // Preserve the exact original Err, including partial work.
        }
    }
}
pub(crate) enum TrainingDispatchV2 { Execute(Request), Readback(Reply) }

fn fit(work: Option<&TerminalCellFitWorkV1>) -> Value {
    work.map_or(Value::Null, |w| json!({
        "artifact_id":w.artifact_id().as_str(), "dataset_digest":w.dataset_digest().to_string(),
        "generation":w.generation().get(), "required_units":w.required_units(),
        "completed_sample_units":w.completed_sample_units(), "completed_cell_units":w.completed_cell_units(),
        "elapsed_nanoseconds":w.elapsed().as_nanos().to_string(), "peak_working_bytes":Value::Null,
    }))
}
fn candidate(value: Option<&SharedTerminalCandidateV1>) -> Value {
    value.map_or(Value::Null, |c| json!({
        "artifact_id":c.artifact().artifact_id.as_str(), "artifact_digest":c.artifact().artifact_digest.to_string(),
        "source_use_digest":c.source_use_digest().to_string(),
    }))
}
fn observed(a: &SharedTerminalTrainingAttemptV1) -> Result<Value, TerminalAttemptStoreErrorV1> {
    Ok(json!({"candidate_prepared":candidate(a.outcome().ok()),
        "original_error_debug":a.outcome().err().map(debug_bounded).transpose()?,
        "observed_fit_entry":a.fit_work().is_some(), "fit_work":fit(a.fit_work()),
        "process_work":Value::Null}))
}
fn process_observed(a: &SharedTerminalProcessTrainingAttemptV2) -> Result<Value, TerminalAttemptStoreErrorV1> {
    Ok(json!({"candidate_prepared":candidate(a.outcome().ok()),
        "original_error_debug":a.outcome().err().map(debug_bounded).transpose()?,
        "observed_fit_entry":a.fit_work().is_some(), "fit_work":fit(a.fit_work()),
        "process_work":process(a.process_work())}))
}
fn details(value: &TerminalLegacyTrainingOutcomeV2) -> Result<Value, TerminalAttemptStoreErrorV1> {
    Ok(match value {
        TerminalLegacyTrainingOutcomeV2::Candidate(c) => json!({
            "candidate_prepared":candidate(Some(c)), "original_error_debug":Value::Null,
            "observed_fit_entry":Value::Null, "fit_work":Value::Null, "process_work":Value::Null,
            "reason":"legacy unobserved fit; successful candidate does not supply a work meter"}),
        TerminalLegacyTrainingOutcomeV2::Observed(a) => observed(a)?,
        TerminalLegacyTrainingOutcomeV2::ProcessObserved(a) => process_observed(a)?,
        TerminalLegacyTrainingOutcomeV2::TableUpdate(a) => observation(a, false)?,
        TerminalLegacyTrainingOutcomeV2::Error(error) => {
            let mut value = match error.as_ref() {
                Error::ObservedTrainingAdmissionChanged(a) => observed(a)?,
                Error::ProcessTrainingAdmissionChangedV2(a) => process_observed(a)?,
                Error::TerminalTableAdmissionChangedV2(a) => observation(a, true)?,
                _ => json!({"candidate_prepared":Value::Null, "observed_fit_entry":Value::Null,
                    "fit_work":Value::Null, "process_work":Value::Null,
                    "reason":"original error contains no separately observed fit work"}),
            };
            value["outer_original_error_debug"] = Value::String(debug_bounded(error)?);
            value
        }
    })
}
fn description(request: &Request) -> Result<String, TerminalAttemptStoreErrorV1> {
    match request {
        Request::Train { policy_id, dataset, profile } =>
            debug_bounded(&(policy_id, dataset, profile)),
        Request::TrainBound { policy_id, dataset, profile, source_bindings } =>
            debug_bounded(&(policy_id, dataset, profile, source_bindings)),
        Request::TrainBoundObserved { policy_id, dataset, profile, source_bindings, control } =>
            debug_bounded(&(policy_id, dataset, profile, source_bindings, control)),
        Request::TrainBoundProcessObservedV2(r) =>
            debug_bounded(&(&r.policy_id, &r.dataset, &r.profile, &r.source_bindings, &r.control, &r.process_budget)),
        Request::TrainTerminalTableV2(r) =>
            debug_bounded(&(&r.profile, &r.dataset_plan, &r.dataset_evidence, &r.source_bindings, &r.control, &r.process_budget)),
        _ => Err(TerminalAttemptStoreErrorV1::Invalid("only five existing training operations")),
    }
}
impl SharedTerminalRuntimeOwnerV1 {
    /// Runs once before dispatch, never recursively. Nested envelopes are rejected.
    pub(crate) fn prepare_training_dispatch_v2(&mut self, request: Request) -> Result<TrainingDispatchV2, Error> {
        let (id, inner) = match request {
            Request::TrainWithAttemptV2 { attempt_id, request } => (attempt_id, *request),
            other => {
                if other.legacy_training_kind_v2().is_some() && self.terminal_attempts.is_some() {
                    return Err(Error::Binding("explicit training attempt ID required"));
                }
                return Ok(TrainingDispatchV2::Execute(other));
            }
        };
        let kind = inner.legacy_training_kind_v2().ok_or(Error::Binding("only five existing training operations"))?;
        let owner = self.terminal_attempts.as_ref().ok_or(Error::Binding("attempt store not configured"))?;
        let prior = owner.store.read(id.as_str());
        if prior.state() != "not_started" {
            return Ok(TrainingDispatchV2::Readback(Reply::TerminalAttemptReadbackV1(Box::new(prior))));
        }
        let original = description(&inner)?;
        let description_digest = Digest32::of_bytes(original.as_bytes());
        let start = json!({"schema":"hepta.terminal-training-attempt.start.v2", "operation":kind,
            "agent_id":self.agent_id.to_string(), "spawn_generation":self.spawn_generation,
            "started_at_millis":SharedTerminalClockV1::NativeMilliseconds.now()?,
            "requested_description_debug_v1":original, "description_digest":description_digest.to_string(),
            "control_restorable":false, "request_equivalence_proved":false, "permission_granted_by_start":false});
        let owner = self.terminal_attempts.as_mut().ok_or(Error::Binding("attempt store disappeared"))?;
        owner.store.begin(id.as_str(), start)?;
        owner.active = Some(id.as_str().to_owned()); owner.legacy_active = true;
        Ok(TrainingDispatchV2::Execute(inner))
    }
    /// After the common final-admission check. No successful candidate escapes a failed settlement.
    pub(crate) fn settle_legacy_training_result_v2(&mut self, result: Result<Reply, Error>) -> Result<Reply, Error> {
        let owner = self.terminal_attempts.as_mut().ok_or(Error::Binding("attempt store disappeared"))?;
        owner.legacy_active = false;
        let id = owner.active.take().ok_or(Error::Binding("missing active training ID"))?;
        let mut outcome = TerminalLegacyTrainingOutcomeV2::from_result(result)?;
        let stored = details(&outcome).and_then(|value| owner.store.finish(&id, json!({
            "schema":"hepta.terminal-training-attempt.final.v2", "observation":value,
            "complete_cost_accounting":false, "settlement_io_cost":Value::Null,
            "completed_at_millis":SharedTerminalClockV1::NativeMilliseconds.now().ok(),
            "cost_authorization":false, "candidate_recovered_from_receipt":false,
        })));
        let receipt = Box::new(owner.store.read(&id));
        if let Err(source) = stored {
            outcome.withhold_success();
            return Err(Error::LegacyTrainingSettlementUncertainV2 {
                outcome:Box::new(outcome), receipt, source:Box::new(source),
            });
        }
        Ok(Reply::LegacyTrainingSettledV2 { outcome:Box::new(outcome), receipt })
    }
}
