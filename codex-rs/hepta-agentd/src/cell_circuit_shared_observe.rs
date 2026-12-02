//! Observe retains the existing one-activation admission and source byte domain.

use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitComputationAdmissionV2;

use super::*;
use crate::cell_circuit_observation::Response;
use crate::cell_circuit_observation::query_observation;
use crate::cell_circuit_observation::validate_observation;
use crate::cell_circuit_plan::CELL_CIRCUIT_PROFILE_V1;

impl AgentdSharedCellCircuitBootstrapV1 {
    pub(super) async fn observe(
        &mut self,
        state: &AgentdState,
        store: &AutomationStore,
        cancellation: &CancellationToken,
        member: usize,
        request: CellCircuitAdvanceRequestV1,
        mut mode: Mode,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        self.flush_retained(store).await?;
        if self.reconcile_uncertain(store).await? {
            mode = Mode::Readback;
        }
        require_ready(state, cancellation)?;
        let head = self
            .port
            .binding()
            .heads
            .get(member)
            .ok_or(CellCircuitErrorV1::Invalid("shared Observe member"))?
            .clone();
        let plan = self
            .plans
            .get(member)
            .ok_or(CellCircuitErrorV1::Invalid("shared Observe plan"))?
            .clone();
        let lookup = request
            .observation
            .as_ref()
            .ok_or(CellCircuitErrorV1::Invalid("shared Observe lookup missing"))?;
        let bytes = lookup.to_bytes()?;
        let run = store
            .circuit_run_v2(&request.run_id)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid("shared Observe run missing"))?;
        let definition = store
            .circuit_definition_v2(&run.circuit_id, run.circuit_version)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid(
                "shared Observe definition missing",
            ))?;
        plan.validate_definition(&head, &definition)?;
        let activation = store
            .circuit_activation_v2(&request.run_id, request.activation_id)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid(
                "shared Observe activation missing",
            ))?;
        if run.definition_digest != definition.definition_digest
            || activation.node_id != plan.observe_node_id
            || activation.state == CircuitActivationStateV2::Ready
            || lookup.input_digest()? != activation.input_digest
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Observe claim/input binding",
            ));
        }
        let profile = Sha256Digest::for_bytes(CELL_CIRCUIT_PROFILE_V1.as_bytes());
        let admission = match mode {
            Mode::Fresh => {
                self.uncertain = Some(Uncertain::Observe {
                    run_id: request.run_id.clone(),
                    activation_id: request.activation_id,
                    request_digest: Sha256Digest::for_bytes(&bytes),
                });
                let value = store
                    .admit_circuit_computation_v2(
                        &request.run_id,
                        request.activation_id,
                        &activation.input_digest,
                        &profile,
                        &bytes,
                        &request.fence,
                        now_ms()?,
                    )
                    .await;
                if !matches!(value, Err(TaskFlowError::Unavailable)) {
                    self.uncertain = None;
                }
                value?
            }
            Mode::Readback => {
                let Some(record) = store
                    .circuit_computation_v2(&request.run_id, request.activation_id)
                    .await?
                else {
                    return Ok(CellCircuitAdvanceResultV1::Pending {
                        request_digest: Sha256Digest::for_bytes(&bytes),
                    });
                };
                CircuitComputationAdmissionV2::Existing(record)
            }
        };
        let record = match admission {
            CircuitComputationAdmissionV2::Existing(record) => record,
            CircuitComputationAdmissionV2::New(ticket) => {
                require_ready(state, cancellation)?;
                self.retained = Some(Retained::Observe {
                    run_id: request.run_id.clone(),
                    activation_id: request.activation_id,
                    request_digest: ticket.record().request_digest.clone(),
                    bytes: None,
                });
                let mut response = query_observation(&self.source, lookup, &head, &plan).await?;
                if let Response::Observed(observation) = &response
                    && observation.source_frontier
                        != self.port.binding().source.source_frontier.into_array()
                {
                    response = Response::ObservationFailed("source_projection_refused".into());
                }
                let encoded = response.to_bytes()?;
                if let Some(Retained::Observe { bytes, .. }) = &mut self.retained {
                    *bytes = Some(encoded);
                }
                self.flush_retained(store).await?;
                store
                    .circuit_computation_v2(&request.run_id, request.activation_id)
                    .await?
                    .ok_or(CellCircuitErrorV1::Invalid(
                        "shared Observe retained result missing",
                    ))?
            }
        };
        if record.profile_digest != profile
            || record.request_bytes != bytes
            || record.input_digest != activation.input_digest
        {
            return Err(CellCircuitErrorV1::Invalid(
                "shared Observe readback binding",
            ));
        }
        let Some(bytes) = &record.response_bytes else {
            return Ok(CellCircuitAdvanceResultV1::Pending {
                request_digest: record.request_digest,
            });
        };
        let digest = record.response_digest.ok_or(CellCircuitErrorV1::Invalid(
            "shared Observe response digest",
        ))?;
        match Response::from_bytes(bytes)? {
            Response::Observed(observation) => {
                validate_observation(&head, &plan, &observation, lookup)?;
                if observation.source_frontier
                    != self.port.binding().source.source_frontier.into_array()
                {
                    return Err(CellCircuitErrorV1::Invalid("shared Observe frontier"));
                }
            }
            Response::ObservationFailed(_) => {
                return Ok(CellCircuitAdvanceResultV1::RecordedFailure {
                    response_digest: digest,
                });
            }
            Response::Head(_) => {
                return Err(CellCircuitErrorV1::Invalid("shared Observe result role"));
            }
        }
        require_ready(state, cancellation)?;
        Ok(CellCircuitAdvanceResultV1::Advanced(
            store
                .complete_circuit_activation_v2(
                    &request.run_id,
                    request.activation_id,
                    &request.fence,
                    &CircuitActivationCompletionV2 {
                        completion_id: format!("cell-circuit:{}", digest.as_str()),
                        output_digest: digest.clone(),
                        receipt_digest: digest,
                        selected_edge_id: Some(plan.observe_edge_id),
                        decision_receipt: None,
                        join_receipts: Vec::new(),
                        child_run_id: None,
                        effect_step_id: None,
                    },
                    now_ms()?,
                )
                .await?,
        ))
    }
}
