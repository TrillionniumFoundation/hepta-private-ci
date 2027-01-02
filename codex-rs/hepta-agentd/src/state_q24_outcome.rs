//! An accepted control future owns the real producer until its work returns.
//! A failed postcheck is uncertainty, even if the original append completed.

use codex_hepta_agent_protocol::Q24OriginalInitialTaskCompletionV1;
use codex_hepta_agent_protocol::Q24OriginalInitialTaskProgressV1;
use codex_hepta_agent_protocol::Q24OriginalTaskObservationV1;
use codex_hepta_agent_protocol::Q24OriginalTerminalOutcomeReceiptV1;
use codex_hepta_agent_protocol::Q24OriginalTerminalOutcomeRequestV1;
use codex_hepta_fleet::AgentLifecycle;

use super::*;

impl AgentdState {
    pub(crate) async fn read_original_q24_initial_task_progress(
        &self,
        request: &crate::AuthBusObjectiveIngress,
    ) -> Result<Q24OriginalInitialTaskProgressV1, AgentdError> {
        let original_a_trace =
            crate::control::OriginalAProgressTraceV20::begin("progress_handler", None, None);
        original_a_trace.phase("current_before");
        self.require_original_q24_outcome_current()?;
        original_a_trace.phase("current_return");
        let producer: &Arc<crate::OriginalCellQ24TaskLedgerProducerV1> =
            self.original_q24_outcome_control.get().ok_or_else(|| {
                AgentdError::Protocol("original Initial task producer unavailable".into())
            })?;
        let host: &Arc<crate::objective_runtime::ObjectiveRuntimeHost> =
            self.objective_runtime.get().ok_or_else(|| {
                AgentdError::Protocol("original Initial RunStart owner unavailable".into())
            })?;
        original_a_trace.phase("request_history_before");
        let (admission, record) =
            crate::objective_runtime::ObjectiveRuntimeHost::read_original_initial_request(
                host,
                &self.identity,
                request,
            )?;
        original_a_trace.phase("request_history_return");
        original_a_trace.phase("run_start_before");
        self.require_current_run_start(&record)
            .inspect_err(|error| {
                crate::neuron_generation_update_live::original_a_progress_error(
                    "progress.run_start_before",
                    error,
                )
            })?;
        original_a_trace.phase("run_start_return");
        original_a_trace.phase("producer_before");
        crate::OriginalCellQ24TaskLedgerProducerV1::require_original_initial_request(
            producer,
            &self.identity,
            &record,
        )
        .inspect_err(|error| {
            crate::neuron_generation_update_live::original_a_progress_error(
                "progress.producer_before",
                error,
            )
        })?;
        original_a_trace.phase("producer_return");
        let observed = if self.circuit_task_pending_count() != 0 {
            // Only actual owned admission/worker guards produce InFlight.
            // Source, journal, signature and completion errors never do.
            original_a_trace.phase("in_flight");
            Ok(Q24OriginalInitialTaskProgressV1::InFlight {})
        } else {
            async {
                original_a_trace.phase("completed_observation_before");
                let before =
                    crate::OriginalCellQ24TaskLedgerProducerV1::read_original_initial_task_observation(
                        producer, &self.identity, &record,
                    )
                    .inspect_err(|error| crate::neuron_generation_update_live::original_a_progress_error("progress.observation_before", error))?;
                original_a_trace.phase("completed_observation_return");
                let store = self.circuit_task_store()?;
                original_a_trace.phase("trace_before");
                let trace = store
                    .bounded_circuit_committed_trace(record.snapshot.run_id.as_str())
                    .await
                    .map_err(|error| AgentdError::Protocol(format!("original Initial trace: {error}")))?
                    .ok_or_else(|| AgentdError::Protocol("original Initial trace missing".into()))?;
                original_a_trace.phase("trace_return");
                if trace.run().outcome() != Some(codex_hepta_automation::CircuitExitV2::Succeeded)
                    || trace.run().unresolved() != 0
                    || trace.run().run_id() != record.snapshot.run_id.as_str()
                    || trace.history_digest() != before.1.history_digest()
                {
                    return Err(AgentdError::Protocol(
                        "original Initial successful trace/Source differs".into(),
                    ));
                }
                original_a_trace.phase("completed_observation_after_before");
                let after =
                    crate::OriginalCellQ24TaskLedgerProducerV1::read_original_initial_task_observation(
                        producer, &self.identity, &record,
                    )
                    .inspect_err(|error| crate::neuron_generation_update_live::original_a_progress_error("progress.observation_after", error))?;
                original_a_trace.phase("completed_observation_after_return");
                original_a_trace.phase("trace_after_before");
                let after_trace = store
                    .bounded_circuit_committed_trace(record.snapshot.run_id.as_str())
                    .await
                    .map_err(|error| AgentdError::Protocol(format!("original Initial trace: {error}")))?;
                original_a_trace.phase("trace_after_return");
                if before != after
                    || after_trace.as_ref() != Some(&trace)
                    || self.circuit_task_pending_count() != 0
                {
                    return Err(AgentdError::Protocol(
                        "original Initial completion changed during observation".into(),
                    ));
                }
                original_a_trace.phase("completed_ready");
                Ok(Q24OriginalInitialTaskProgressV1::Completed {
                    data: Box::new(Q24OriginalInitialTaskCompletionV1 {
                        admission: admission.clone(),
                        observation: before.0,
                        circuit_revision: trace.run().revision(),
                        circuit_history_digest: trace.history_digest().as_str().to_owned(),
                    }),
                })
            }
            .await
        };
        // Current owner/trust and exact request checks run even after a failed
        // observation. A zero pending count never supplies completion evidence.
        original_a_trace.phase("request_history_after_before");
        let after = crate::objective_runtime::ObjectiveRuntimeHost::read_original_initial_request(
            host,
            &self.identity,
            request,
        )?;
        original_a_trace.phase("request_history_after_return");
        original_a_trace.phase("run_start_after_before");
        self.require_current_run_start(&record)
            .inspect_err(|error| {
                crate::neuron_generation_update_live::original_a_progress_error(
                    "progress.run_start_after",
                    error,
                )
            })?;
        original_a_trace.phase("run_start_after_return");
        original_a_trace.phase("producer_after_before");
        crate::OriginalCellQ24TaskLedgerProducerV1::require_original_initial_request(
            producer,
            &self.identity,
            &record,
        )
        .inspect_err(|error| {
            crate::neuron_generation_update_live::original_a_progress_error(
                "progress.producer_after",
                error,
            )
        })?;
        original_a_trace.phase("producer_after_return");
        original_a_trace.phase("current_after_before");
        self.require_original_q24_outcome_current()?;
        original_a_trace.phase("current_after_return");
        if after != (admission, record) {
            return Err(AgentdError::Protocol(
                "original Initial RunStart changed".into(),
            ));
        }
        original_a_trace.phase(if observed.is_ok() {
            "return_ok"
        } else {
            "return_error"
        });
        observed
    }

    pub(crate) fn read_original_q24_control_task(
        &self,
    ) -> Result<Q24OriginalTaskObservationV1, AgentdError> {
        self.require_original_q24_outcome_current()?;
        let producer: &Arc<crate::OriginalCellQ24TaskLedgerProducerV1> =
            self.original_q24_outcome_control.get().ok_or_else(|| {
                AgentdError::Protocol("original Q24 task observation unavailable".into())
            })?;
        producer.require_original_control_identity(&self.identity)?;
        let observed = producer.read_original_task_observation().map_err(|error| {
            AgentdError::Protocol(format!("original Q24 task observation: {error}"))
        });
        self.require_original_q24_outcome_current()?;
        observed
    }

    pub(crate) fn attach_original_q24_outcome_control(
        &self,
        producer: Arc<crate::OriginalCellQ24TaskLedgerProducerV1>,
    ) -> Result<(), AgentdError> {
        producer.require_original_control_identity(&self.identity)?;
        if self.circuit_task.get().is_none() || self.circuit_task_invocation.get().is_none() {
            return Err(AgentdError::Invalid(
                "original Q24 task owner is absent".into(),
            ));
        }
        self.original_q24_outcome_control
            .set(producer)
            .map_err(|_| AgentdError::Invalid("original Q24 Outcome owner already attached".into()))
    }

    pub(crate) fn submit_original_q24_control_outcome(
        &self,
        request: &Q24OriginalTerminalOutcomeRequestV1,
    ) -> Result<Q24OriginalTerminalOutcomeReceiptV1, AgentdError> {
        self.require_original_q24_outcome_current()?;
        let producer: &Arc<crate::OriginalCellQ24TaskLedgerProducerV1> =
            self.original_q24_outcome_control.get().ok_or_else(|| {
                AgentdError::Protocol("original Q24 Outcome owner unavailable".into())
            })?;
        producer.require_original_control_identity(&self.identity)?;
        // No detached blocking task can outlive this accepted connection.
        // The original producer retains its signature, deadline and witness.
        let receipt = producer.submit_original_control_outcome(request)?;
        self.require_original_q24_outcome_current()?;
        Ok(receipt)
    }

    fn require_original_q24_outcome_current(&self) -> Result<(), AgentdError> {
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        // Running is the lifecycle transition after this process was spawned.
        // The startup identity stays fixed while the Fleet generation advances.
        let running_generation = self.identity.spawn_generation.checked_add(1);
        if Some(runtime.current_generation) != running_generation
            || runtime.lifecycle != AgentLifecycle::Running
            || !runtime.app_server_ready
            || !runtime.critical_stores_ready
            || !runtime.revocation_ready
            || !runtime.required_ports_ready
            || !runtime.admission_open
            || runtime.drain_requested
            || runtime.fenced
        {
            return Err(AgentdError::GenerationFenced(
                "original Q24 Outcome admission is no longer current".into(),
            ));
        }
        Ok(())
    }
}
