//! Actual owner calls and replay through Automation's single-activation ledger.

use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitComputationAdmissionV2;
use codex_hepta_automation::CircuitDecisionReceiptV2;
use codex_hepta_neuron::CellActionHeadRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::*;
use crate::cell_circuit_evidence::CellCircuitAttemptV1;
use crate::cell_circuit_evidence::CellCircuitObservationV1;
use crate::cell_circuit_plan::CELL_CIRCUIT_PROFILE_V1;

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", content = "evidence", deny_unknown_fields)]
enum Response {
    Observed(CellCircuitObservationV1),
    ObservationFailed(String),
    Head(CellCircuitAttemptV1),
}

impl Response {
    fn to_bytes(&self) -> Result<Vec<u8>, CellCircuitErrorV1> {
        match self {
            Self::Observed(value) => {
                value.to_bytes()?;
            }
            Self::Head(value) => {
                value.to_bytes()?;
            }
            Self::ObservationFailed(code)
                if [
                    "source_busy",
                    "source_closed",
                    "source_not_ready",
                    "source_owner_refused",
                    "source_host_refused",
                    "source_projection_refused",
                    "source_timeout",
                ]
                .contains(&code.as_str()) => {}
            Self::ObservationFailed(_) => {
                return Err(CellCircuitErrorV1::Invalid(
                    "Cell Circuit source failure code",
                ));
            }
        }
        let bytes = serde_json::to_vec(self)
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit result encoding"))?;
        if bytes.len() > codex_hepta_automation::MAX_CIRCUIT_COMPUTATION_BYTES_V2 {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit result byte limit",
            ));
        }
        Ok(bytes)
    }

    fn from_bytes(bytes: &[u8]) -> Result<Self, CellCircuitErrorV1> {
        if bytes.len() > codex_hepta_automation::MAX_CIRCUIT_COMPUTATION_BYTES_V2 {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit result byte limit",
            ));
        }
        let value: Self = serde_json::from_slice(bytes)
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit result decoding"))?;
        if value.to_bytes()? != bytes {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit result is not canonical",
            ));
        }
        Ok(value)
    }
}

impl AgentdCellCircuitBootstrapV1 {
    pub(super) async fn advance(
        &mut self,
        state: &AgentdState,
        store: &AutomationStore,
        cancellation: &CancellationToken,
        request: CellCircuitAdvanceRequestV1,
        mut mode: AdvanceMode,
    ) -> Result<CellCircuitAdvanceResultV1, CellCircuitErrorV1> {
        // Recording an original result remains permitted after admission closes.
        // It never grants a new call or advances a fenced Circuit.
        self.flush_retained(store).await?;
        if let Some(unknown) = &self.uncertain_admission {
            let original = store
                .circuit_computation_v2(&unknown.run_id, unknown.activation_id)
                .await?;
            if original
                .as_ref()
                .is_none_or(|record| record.request_digest != unknown.request_digest)
            {
                return Err(CellCircuitErrorV1::AdmissionUnknown);
            }
            if unknown.run_id == request.run_id && unknown.activation_id == request.activation_id {
                mode = AdvanceMode::Readback;
            }
            self.uncertain_admission = None;
        }
        require_ready(state, cancellation)?;
        let run = store
            .circuit_run_v2(&request.run_id)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid("Cell Circuit run missing"))?;
        let definition = store
            .circuit_definition_v2(&run.circuit_id, run.circuit_version)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid(
                "Cell Circuit definition missing",
            ))?;
        let activation = store
            .circuit_activation_v2(&request.run_id, request.activation_id)
            .await?
            .ok_or(CellCircuitErrorV1::Invalid(
                "Cell Circuit activation missing",
            ))?;
        let binding = self.port.binding().clone();
        self.plan.validate_definition(&binding, &definition)?;
        if run.definition_digest != definition.definition_digest
            || activation.state == CircuitActivationStateV2::Ready
        {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit definition/claim mismatch",
            ));
        }
        let is_observe = activation.node_id == self.plan.observe_node_id;
        if !is_observe && activation.node_id != self.plan.decide_node_id {
            return Err(CellCircuitErrorV1::Invalid("Cell Circuit unsupported node"));
        }
        let profile = Sha256Digest::for_bytes(CELL_CIRCUIT_PROFILE_V1.as_bytes());
        let mut head_request = None;
        let request_bytes = if is_observe {
            let source = request
                .observation
                .as_ref()
                .ok_or(CellCircuitErrorV1::Invalid(
                    "Cell Circuit Observe lookup missing",
                ))?;
            if source.input_digest()? != activation.input_digest {
                return Err(CellCircuitErrorV1::Invalid(
                    "Cell Circuit Observe input mismatch",
                ));
            }
            source.to_bytes()?
        } else {
            if request.observation.is_some() {
                return Err(CellCircuitErrorV1::Invalid(
                    "Cell Circuit Decide cannot replace observation",
                ));
            }
            let predecessor_id =
                activation
                    .predecessor_activation_id
                    .ok_or(CellCircuitErrorV1::Invalid(
                        "Cell Circuit predecessor missing",
                    ))?;
            let predecessor = store
                .circuit_activation_v2(&request.run_id, predecessor_id)
                .await?
                .ok_or(CellCircuitErrorV1::Invalid(
                    "Cell Circuit Observe activation missing",
                ))?;
            let record = store
                .circuit_computation_v2(&request.run_id, predecessor_id)
                .await?
                .ok_or(CellCircuitErrorV1::Invalid(
                    "Cell Circuit frozen observation missing",
                ))?;
            let bytes = record
                .response_bytes
                .as_deref()
                .ok_or(CellCircuitErrorV1::Invalid(
                    "Cell Circuit observation remains unknown",
                ))?;
            if predecessor.state != CircuitActivationStateV2::Completed
                || predecessor.node_id != self.plan.observe_node_id
                || predecessor.completion.as_ref().is_none_or(|completion| {
                    completion.output_digest != activation.input_digest
                        || completion.selected_edge_id.as_ref() != Some(&self.plan.observe_edge_id)
                })
                || record.profile_digest != profile
                || record.response_digest.as_ref() != Some(&activation.input_digest)
            {
                return Err(CellCircuitErrorV1::Invalid(
                    "Cell Circuit predecessor commitment",
                ));
            }
            let Response::Observed(observation) = Response::from_bytes(bytes)? else {
                return Err(CellCircuitErrorV1::Invalid("Cell Circuit observation kind"));
            };
            let original = CellCircuitObserveRequestV1::from_bytes(&record.request_bytes)?;
            if original.input_digest()? != predecessor.input_digest {
                return Err(CellCircuitErrorV1::Invalid(
                    "Cell Circuit original observation input",
                ));
            }
            self.require_observation(&observation, &original)?;
            let key = serde_json::to_vec(&(
                CELL_CIRCUIT_PROFILE_V1,
                &request.run_id,
                request.activation_id,
                &run.definition_digest,
            ))
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit operation encoding"))?;
            let head = CellActionHeadRequestV1 {
                request_id: StableId::new(format!("circuit:{}", Digest32::of_bytes(&key)))
                    .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit operation identity"))?,
                binding_digest: binding.binding_digest,
                source_cell_id: self.plan.source_scope.cell_id.clone(),
                source_evidence_digest: observation.digest(),
                source_profile_digest: Digest32::from_array(observation.definition_digest),
                input_digest: Digest32::from_array(observation.input_digest),
                input_q24: observation.activation_q24.clone(),
            };
            let semantic = head
                .digest_for(&binding)
                .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit head preflight"))?;
            let bytes = serde_json::to_vec(&(
                CELL_CIRCUIT_PROFILE_V1,
                head.request_id.as_str(),
                semantic.into_array(),
                binding.binding_digest.into_array(),
                observation,
            ))
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit head request encoding"))?;
            head_request = Some(head);
            bytes
        };
        if self.unretained_attempt
            && store
                .circuit_computation_v2(&request.run_id, request.activation_id)
                .await?
                .is_none()
        {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit original attempt still unretained",
            ));
        }
        require_ready(state, cancellation)?;
        let admission = match mode {
            AdvanceMode::Readback => {
                let Some(record) = store
                    .circuit_computation_v2(&request.run_id, request.activation_id)
                    .await?
                else {
                    return Ok(CellCircuitAdvanceResultV1::Pending {
                        request_digest: Sha256Digest::for_bytes(&request_bytes),
                    });
                };
                if record.input_digest != activation.input_digest
                    || record.profile_digest != profile
                    || record.request_bytes != request_bytes
                {
                    return Err(CellCircuitErrorV1::Invalid(
                        "Cell Circuit readback request binding",
                    ));
                }
                CircuitComputationAdmissionV2::Existing(record)
            }
            AdvanceMode::FreshClaim => {
                let admitted_at = now_ms()?;
                self.uncertain_admission = Some(UncertainAdmission {
                    run_id: request.run_id.clone(),
                    activation_id: request.activation_id,
                    request_digest: Sha256Digest::for_bytes(&request_bytes),
                });
                let value = store
                    .admit_circuit_computation_v2(
                        &request.run_id,
                        request.activation_id,
                        &activation.input_digest,
                        &profile,
                        &request_bytes,
                        &request.fence,
                        admitted_at,
                    )
                    .await;
                // Only an uncertain store outcome retains this hold. Validation
                // refusals are known to precede commit and do not poison the port.
                if !matches!(value, Err(TaskFlowError::Unavailable)) {
                    self.uncertain_admission = None;
                }
                value?
            }
        };
        let record = match admission {
            CircuitComputationAdmissionV2::Existing(record) => record,
            CircuitComputationAdmissionV2::New(ticket) => {
                // No await separates this readiness check and a head dispatch.
                // If it fails after admission, the durable request stays pending.
                require_ready(state, cancellation)?;
                self.unretained_attempt = true;
                let response = if let Some(head) = &head_request {
                    let attempt = self.port.execute(head);
                    Response::Head(CellCircuitAttemptV1::capture(&binding, &attempt)?)
                } else {
                    let source = request
                        .observation
                        .as_ref()
                        .ok_or(CellCircuitErrorV1::Invalid("Cell Circuit source lookup"))?;
                    match tokio::time::timeout(
                        std::time::Duration::from_secs(1),
                        self.source.query(
                            StableId::new(source.operation_id.clone()).map_err(|_| {
                                CellCircuitErrorV1::Invalid("Cell Circuit source operation")
                            })?,
                            Digest32::from_array(source.semantic_request_digest),
                        ),
                    )
                    .await
                    {
                        Ok(Ok(value)) => match CellCircuitObservationV1::capture(&value) {
                            Ok(observation)
                                if self.require_observation(&observation, source).is_ok() =>
                            {
                                Response::Observed(observation)
                            }
                            Ok(_) | Err(_) => {
                                Response::ObservationFailed("source_projection_refused".into())
                            }
                        },
                        Ok(Err(error)) => {
                            Response::ObservationFailed(observation_failure(error).into())
                        }
                        Err(_) => Response::ObservationFailed("source_timeout".into()),
                    }
                };
                self.retained = Some(RetainedResult {
                    run_id: request.run_id.clone(),
                    activation_id: request.activation_id,
                    request_digest: ticket.record().request_digest.clone(),
                    response_bytes: response.to_bytes()?,
                });
                self.flush_retained(store).await?;
                store
                    .circuit_computation_v2(&request.run_id, request.activation_id)
                    .await?
                    .ok_or(CellCircuitErrorV1::Invalid(
                        "Cell Circuit retained result disappeared",
                    ))?
            }
        };
        let Some(response_bytes) = record.response_bytes.as_deref() else {
            return Ok(CellCircuitAdvanceResultV1::Pending {
                request_digest: record.request_digest,
            });
        };
        let response_digest = record
            .response_digest
            .clone()
            .ok_or(CellCircuitErrorV1::Invalid(
                "Cell Circuit response commitment missing",
            ))?;
        let response = Response::from_bytes(response_bytes)?;
        let (selected, decision) = match response {
            Response::ObservationFailed(_) if is_observe => {
                return Ok(CellCircuitAdvanceResultV1::RecordedFailure { response_digest });
            }
            Response::Observed(observation) if is_observe => {
                let original = CellCircuitObserveRequestV1::from_bytes(&record.request_bytes)?;
                self.require_observation(&observation, &original)?;
                (self.plan.observe_edge_id.clone(), None)
            }
            Response::Head(attempt) if !is_observe => {
                let head = head_request.as_ref().ok_or(CellCircuitErrorV1::Invalid(
                    "Cell Circuit retained head request",
                ))?;
                if attempt.head_binding_digest != binding.binding_digest.into_array()
                    || attempt.head_artifact_digest != binding.spec.artifact_digest.into_array()
                    || attempt.head_cell_id != binding.head_cell_id.as_str()
                    || attempt.head_generation != binding.head_generation.get()
                    || attempt.head_digest != binding.head_digest.into_array()
                    || attempt.source_profile_digest
                        != binding.spec.source_profile_digest.into_array()
                    || attempt.source_input_width != binding.spec.source_input_width
                    || attempt.feature_generation != binding.feature_generation.get()
                    || attempt.feature_space_digest != binding.feature_space_digest.into_array()
                    || attempt.feature_width != binding.feature_width
                    || attempt.candidate_ids
                        != binding
                            .spec
                            .candidate_ids
                            .iter()
                            .map(|id| id.as_str().to_owned())
                            .collect::<Vec<_>>()
                    || attempt.request_digest
                        != Some(
                            head.digest_for(&binding)
                                .map_err(|_| {
                                    CellCircuitErrorV1::Invalid("Cell Circuit retained request")
                                })?
                                .into_array(),
                        )
                {
                    return Err(CellCircuitErrorV1::Invalid(
                        "Cell Circuit retained head binding",
                    ));
                }
                if attempt.dispatch_is_unresolved() {
                    return Ok(CellCircuitAdvanceResultV1::RecordedIndeterminate {
                        request_digest: record.request_digest,
                        response_digest,
                    });
                }
                let mut selected = self.plan.abstain_edge_id.clone();
                if let Some(success) = attempt.success.as_ref().filter(|success| !success.abstain) {
                    if success.action_logits_q24.len() != self.plan.action_edge_ids.len() {
                        return Err(CellCircuitErrorV1::Invalid(
                            "Cell Circuit retained action dimensions",
                        ));
                    }
                    let mut best = 0;
                    for index in 1..success.action_logits_q24.len() {
                        if success.action_logits_q24[index] > success.action_logits_q24[best] {
                            best = index;
                        }
                    }
                    selected = self.plan.action_edge_ids[best].clone();
                }
                let candidates = serde_json::to_vec(&attempt.candidate_ids)
                    .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit candidate encoding"))?;
                let decision = CircuitDecisionReceiptV2 {
                    candidate_set_digest: Sha256Digest::for_bytes(&candidates),
                    policy_digest: definition.route_policy_digest.clone(),
                    model_receipt_digest: response_digest.clone(),
                    selected_edge_id: selected.clone(),
                    propensity_micros: None,
                };
                (selected, Some(decision))
            }
            _ => {
                return Err(CellCircuitErrorV1::Invalid(
                    "Cell Circuit retained result role",
                ));
            }
        };
        require_ready(state, cancellation)?;
        let completion = CircuitActivationCompletionV2 {
            completion_id: format!("cell-circuit:{}", response_digest.as_str()),
            output_digest: response_digest.clone(),
            receipt_digest: response_digest,
            selected_edge_id: Some(selected),
            decision_receipt: decision,
            join_receipts: Vec::new(),
            child_run_id: None,
            effect_step_id: None,
        };
        Ok(CellCircuitAdvanceResultV1::Advanced(
            store
                .complete_circuit_activation_v2(
                    &request.run_id,
                    request.activation_id,
                    &request.fence,
                    &completion,
                    now_ms()?,
                )
                .await?,
        ))
    }

    fn require_observation(
        &self,
        value: &CellCircuitObservationV1,
        original: &CellCircuitObserveRequestV1,
    ) -> Result<(), CellCircuitErrorV1> {
        let scope = &self.plan.source_scope;
        let binding = self.port.binding();
        if value.agent_id != scope.agent_id.as_str()
            || value.cell_id != scope.cell_id.as_str()
            || value.run_id != scope.run_id.as_str()
            || value.principal_digest != scope.principal_digest.into_array()
            || value.definition_digest != binding.spec.source_profile_digest.into_array()
            || value.activation_q24.len() != binding.spec.source_input_width
            || value.operation_id != original.operation_id
            || value.semantic_request_digest != original.semantic_request_digest
            || value.checkpoint_digest != original.checkpoint_digest
        {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit observed source binding",
            ));
        }
        Ok(())
    }
}
