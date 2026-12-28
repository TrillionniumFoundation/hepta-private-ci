//! The ordinary canonical producer's explicitly configured effect boundary.
//! No control request or model output can attach this host or select its
//! implementation, workload, FinalUse issuer, ledger, or source owner.

use std::sync::Arc;

use codex_hepta_contracts::claim_final_use;
use codex_hepta_contracts::dispatch_final_use_with_witness;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentdError;
use crate::PreparedRegisteredSoftwareActionV1;
use crate::RunPhase;
use crate::SoftwarePredictionObservationV1;
use crate::intuition_policy_service::CanonicalIntuitionAdmissionV2;

use super::AgentdState;
use super::poisoned_state;
use super::run_error;

impl AgentdState {
    pub(super) fn finish_registered_software_owner_work(
        &self,
        record: &RunStartRecordV1,
        prediction: Option<&SoftwarePredictionObservationV1>,
        admission: CanonicalIntuitionAdmissionV2,
        context: &crate::AgentdIntelligenceInvocationContextV1,
        runtime: &tokio::runtime::Handle,
    ) -> Result<CanonicalIntuitionAdmissionV2, AgentdError> {
        if admission.disposition() == "canonical_ready" && self.registered_software.get().is_some()
        {
            self.execute_registered_software_on_owner_worker(
                record, prediction, &admission, context, runtime,
            )
            .map_err(|source| match admission.policy_receipt().cloned() {
                Some(receipt) => crate::AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy {
                    receipt: Box::new(receipt),
                    source: Box::new(source),
                }
                .into(),
                None => source,
            })?;
        }
        Ok(admission)
    }

    fn execute_registered_software_on_owner_worker(
        &self,
        record: &RunStartRecordV1,
        prediction: Option<&SoftwarePredictionObservationV1>,
        admission: &CanonicalIntuitionAdmissionV2,
        context: &crate::AgentdIntelligenceInvocationContextV1,
        runtime: &tokio::runtime::Handle,
    ) -> Result<(), AgentdError> {
        let invalid = |reason: &str| AgentdError::Invalid(format!("registered program: {reason}"));
        let error = |reason: Box<dyn std::error::Error + Send + Sync>| invalid(&reason.to_string());
        let host = self
            .registered_software
            .get()
            .ok_or_else(|| invalid("host missing"))?;
        context.require_record(record)?;
        context.require_writer()?;
        self.require_current_run_start(record)?;
        host.process
            .qualification()
            .require_selected_policy_calibration()
            .map_err(error)?;
        self.intuition_policy
            .get()
            .ok_or_else(|| invalid("policy host missing"))?
            .require_learning_sink(&host.learning)
            .map_err(|e| invalid(&e.to_string()))?;
        let observation = self
            .cell_learning_observation_owner
            .get()
            .ok_or_else(|| invalid("original producer missing"))?
            .get(&record.snapshot.run_id)?
            .ok_or_else(|| invalid("original observation unavailable or capacity refused"))?;
        if admission.policy_receipt() != Some(observation.policy()) {
            return Err(invalid(
                "canonical admitted receipt differs from original producer",
            ));
        }
        let crate::AgentdIntelligenceAdmittedOutcomeV1::Ready { run_receipt, .. } =
            admission.outcome()
        else {
            return Err(invalid("actual ready admission receipt missing"));
        };
        let mut expected_run = run_receipt.clone();
        expected_run.idempotent = false;
        let prediction = prediction.ok_or_else(|| invalid("actual live prediction missing"))?;
        let action = Arc::new(
            PreparedRegisteredSoftwareActionV1::from_original_decision(
                &self.identity,
                host.process.qualification(),
                observation,
                prediction,
                Arc::clone(&host.learning),
            )
            .map_err(error)?,
        );
        // This entire function runs on the canonical retained owner worker.
        // Its existing permit and watchdog are reserved before staging, remain
        // held across FinalUse and settlement, and outlive caller cancellation.
        let staged = host.process.stage(Arc::clone(&action)).map_err(error)?;
        context.require_live()?;
        let grant = host.grants.signed_grant(action.final_use_binding())?;
        staged.record_grant(&grant).map_err(error)?;
        let token = claim_final_use(&host.final_use, &grant, action.final_use_binding())
            .map_err(|e| invalid(&e.to_string()))?;
        let dispatched = dispatch_final_use_with_witness(
            &host.final_use,
            token,
            action.final_use_binding(),
            |witness| {
                // These are the original current owners. No synthetic client
                // status receipt or caller-supplied always-true guard is accepted.
                context.require_record(record)?;
                context.require_writer()?;
                let now = self.require_current_run_start(record)?;
                let runtime = self
                    .runtime
                    .try_lock()
                    .map_err(|_| invalid("lifecycle owner busy or poisoned"))?;
                let mut runs = self
                    .runs
                    .try_lock()
                    .map_err(|_| invalid("run owner busy or poisoned"))?;
                if runtime.current_generation != record.snapshot.generation
                    || runtime.lifecycle != AgentLifecycle::Running
                    || runtime.fenced
                    || !runtime.admission_open
                    || !runtime.app_server_ready
                    || !runtime.critical_stores_ready
                    || !runtime.revocation_ready
                    || !runtime.required_ports_ready
                {
                    return Err(invalid("current daemon generation or admission changed"));
                }
                let current = runs
                    .run(record.snapshot.run_id.as_str())
                    .ok_or_else(|| invalid("admitted run disappeared"))?;
                if current != expected_run
                    || current.phase != RunPhase::ContextAttached
                    || current.terminal_observed
                    || current.cancel_reason.is_some()
                    || current.deadline_ms <= now
                    || current.generation != record.snapshot.generation
                    || current.fence_digest != record.snapshot.fence_digest.to_string()
                    || current.authority_epoch != record.snapshot.authority_epoch
                    || current.context_digest.is_none()
                    || current.compilation_receipt_digest.is_none()
                {
                    return Err(invalid(
                        "run cancelled, expired, changed, or already dispatched",
                    ));
                }
                host.learning
                    .try_with_writer(|writer| {
                        action.require_current_decision(writer).map_err(error)?;
                        // Mark before spawn: a crash or spawn error is reconciled as
                        // uncertain dispatch, never a reason to execute the program twice.
                        runs.mark_dispatched(
                            now,
                            record.snapshot.run_id.as_str(),
                            current.revision,
                        )
                        .map_err(run_error)?;
                        staged.spawn(witness).map_err(error)
                    })
                    .map_err(|e| invalid(&e.to_string()))?
            },
        )
        .map_err(|e| invalid(&e.to_string()))?;
        let pending = dispatched.0?;
        let observed = pending.wait();
        let phase = match observed.as_ref().ok().and_then(super::super::registered_software_result::RegisteredSoftwareActionObservationV1::goal_error) {
            Some(false) => RunPhase::Succeeded,
            Some(true) => RunPhase::Failed,
            None => RunPhase::Indeterminate,
        };
        {
            let mut runs = self.runs.lock().map_err(poisoned_state)?;
            let current = runs
                .run(record.snapshot.run_id.as_str())
                .ok_or_else(|| invalid("dispatched run disappeared"))?;
            runs.observe_terminal(
                record.snapshot.run_id.as_str(),
                current.revision,
                phase,
                /*terminal_observed*/ phase != RunPhase::Indeterminate,
            )
            .map_err(run_error)?;
        }
        let observation = observed.map_err(error)?;
        // Drive the current async Memory owner from the already retained
        // blocking worker. Original runtime and writer custody remain live
        // until this factual recording finishes, even after caller cancellation.
        let captured = runtime
            .block_on(
                host.outcomes
                    .record_actual(&action, &observation, self, record),
            )
            .map_err(error)?;
        tracing::info!(run_id = %record.snapshot.run_id, source_digest = %observation.source_digest(),
            outcome_operation = ?observation.operation_id(), goal_error = ?observation.goal_error(),
            outcome_append = ?captured.append,
            elapsed_nanos = observation.elapsed_nanos(), "registered program actually observed");
        Ok(())
    }
}
