//! Shared private source readback: real owner records, never caller-made observations.

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitActivationV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellActionHeadBindingV1;
use serde::Deserialize;
use serde::Serialize;

use crate::cell_circuit_evidence::CellCircuitAttemptV1;
use crate::cell_circuit_evidence::CellCircuitObservationV1;
use crate::cell_circuit_plan::CELL_CIRCUIT_PROFILE_V1;
use crate::cell_circuit_plan::CellCircuitObserveRequestV1;
use crate::cell_circuit_plan::CellCircuitRoutePlanV1;
use crate::cell_circuit_runtime::CellCircuitErrorV1;

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", content = "evidence", deny_unknown_fields)]
pub(crate) enum Response {
    Observed(CellCircuitObservationV1),
    ObservationFailed(String),
    Head(CellCircuitAttemptV1),
}

impl Response {
    pub(crate) fn to_bytes(&self) -> Result<Vec<u8>, CellCircuitErrorV1> {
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

    pub(crate) fn from_bytes(bytes: &[u8]) -> Result<Self, CellCircuitErrorV1> {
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

pub(crate) async fn load_frozen_observation(
    store: &AutomationStore,
    run_id: &str,
    activation: &CircuitActivationV2,
    binding: &CellActionHeadBindingV1,
    plan: &CellCircuitRoutePlanV1,
) -> Result<CellCircuitObservationV1, CellCircuitErrorV1> {
    let predecessor_id =
        activation
            .predecessor_activation_id
            .ok_or(CellCircuitErrorV1::Invalid(
                "Cell Circuit predecessor missing",
            ))?;
    let predecessor = store
        .circuit_activation_v2(run_id, predecessor_id)
        .await?
        .ok_or(CellCircuitErrorV1::Invalid(
            "Cell Circuit Observe activation missing",
        ))?;
    let record = store
        .circuit_computation_v2(run_id, predecessor_id)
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
        || predecessor.node_id != plan.observe_node_id
        || predecessor.completion.as_ref().is_none_or(|completion| {
            completion.output_digest != activation.input_digest
                || completion.selected_edge_id.as_ref() != Some(&plan.observe_edge_id)
        })
        || record.profile_digest != Sha256Digest::for_bytes(CELL_CIRCUIT_PROFILE_V1.as_bytes())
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
    validate_observation(binding, plan, &observation, &original)?;
    Ok(observation)
}

pub(crate) fn validate_observation(
    binding: &codex_hepta_neuron::CellActionHeadBindingV1,
    plan: &crate::CellCircuitRoutePlanV1,
    value: &CellCircuitObservationV1,
    original: &CellCircuitObserveRequestV1,
) -> Result<(), CellCircuitErrorV1> {
    let scope = &plan.source_scope;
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

pub(crate) async fn query_observation(
    source: &crate::AgentdCellEvidenceHandleV1,
    lookup: &CellCircuitObserveRequestV1,
    binding: &CellActionHeadBindingV1,
    plan: &CellCircuitRoutePlanV1,
) -> Result<Response, CellCircuitErrorV1> {
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;
    Ok(
        match tokio::time::timeout(
            std::time::Duration::from_secs(1),
            source.query(
                StableId::new(lookup.operation_id.clone())
                    .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit source operation"))?,
                Digest32::from_array(lookup.semantic_request_digest),
            ),
        )
        .await
        {
            Ok(Ok(value)) => match CellCircuitObservationV1::capture(&value) {
                Ok(observation)
                    if validate_observation(binding, plan, &observation, lookup).is_ok() =>
                {
                    Response::Observed(observation)
                }
                Ok(_) | Err(_) => Response::ObservationFailed("source_projection_refused".into()),
            },
            Ok(Err(error)) => Response::ObservationFailed(observation_failure(error).into()),
            Err(_) => Response::ObservationFailed("source_timeout".into()),
        },
    )
}

fn observation_failure(error: crate::AgentdCellEvidenceErrorV1) -> &'static str {
    use crate::AgentdCellEvidenceErrorV1;
    match error {
        AgentdCellEvidenceErrorV1::Busy => "source_busy",
        AgentdCellEvidenceErrorV1::Closed => "source_closed",
        AgentdCellEvidenceErrorV1::NotReady => "source_not_ready",
        AgentdCellEvidenceErrorV1::Owner(_) => "source_owner_refused",
        AgentdCellEvidenceErrorV1::Host(_) => "source_host_refused",
    }
}
