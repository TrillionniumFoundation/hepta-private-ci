//! Explicit bounded per-Memory calibration data. The selected table is not fitted
//! here, and a raw Bellman target is never clamped, rescaled or treated as utility.

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

const MAX_BYTES: usize = 2 * 1024 * 1024;
const MAX_ROWS: usize = 4096;

/// Independent host selection. These digests must not be derived from the file
/// being admitted. task_digest is the signed run's original intent digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryContextValueCalibrationPinV1 {
    pub payload_digest: Digest32,
    pub task_digest: Digest32,
    pub objective_protocol_digest: Digest32,
    pub model_artifact_id: StableId,
    pub model_pin: TabularPayloadPinV1,
    pub calibration_dataset_digest: Digest32,
    pub value_profile_digest: Digest32,
    pub generation: Generation,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryContextValueCalibrationRowV1 {
    pub sensor_id: StableId,
    pub action_id: StableId,
    pub raw_value: FixedQ32,
    pub cell_evidence_digest: Digest32,
    pub expected_value: FixedQ32,
    pub calibration_evidence_digest: Digest32,
}

/// Each row is an explicitly supported prediction cell. Calibration sample and
/// estimand validity belong to the independent evaluator/selector, not this
/// decoder. No row can inherit another model, task, dataset or raw prediction.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryContextValueCalibrationV1 {
    pub artifact_id: StableId,
    pub task_digest: Digest32,
    pub objective_protocol_digest: Digest32,
    pub model_artifact_id: StableId,
    pub model_pin: TabularPayloadPinV1,
    pub calibration_dataset_digest: Digest32,
    pub value_profile_digest: Digest32,
    pub generation: Generation,
    pub rows: Vec<MemoryContextValueCalibrationRowV1>,
}

#[must_use]
pub fn memory_context_value_semantics_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.memory-context-value.v1\0signed-intent-and-objective\0exact-model-and-dataset-pin\0exact-sensor-action-raw-target-cell-evidence\0selected-per-memory-bounded-benefit\0complete-supported-group\0no-clamp-no-interpolation-no-extrapolation")
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct ModelWire {
    payload_digest: String,
    artifact_digest: String,
    objective_digest: String,
    dataset_digest: String,
    sensor_core_digest: String,
    training_profile_digest: String,
    generation: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct RowWire {
    sensor_id: String,
    action_id: String,
    raw_value: i64,
    cell_evidence_digest: String,
    expected_value: i64,
    calibration_evidence_digest: String,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Wire {
    version: u16,
    artifact_id: String,
    task_digest: String,
    objective_protocol_digest: String,
    model_artifact_id: String,
    model: ModelWire,
    calibration_dataset_digest: String,
    value_profile_digest: String,
    generation: u64,
    rows: Vec<RowWire>,
}

fn digest(value: &str) -> Result<Digest32, String> {
    let parsed: Digest32 = value
        .parse::<Digest32>()
        .map_err(|error| format!("calibration digest: {error}"))?;
    if parsed.is_zero() || parsed.to_string() != value {
        return Err("calibration requires an exact nonzero canonical digest".to_string());
    }
    Ok(parsed)
}

impl MemoryContextValueCalibrationV1 {
    /// Execute these exact bounded candidate bytes for independent evaluation.
    /// This pure result is advisory: it does not select an artifact, consult or
    /// advance CURRENT, construct a live value observation, or issue admission.
    /// Production consumption still requires load_evaluated_for_config and all
    /// original Memory, model, selector and registry currentness checks.
    pub fn evaluate_candidate_bytes(
        payload: &[u8],
        pin: &MemoryContextValueCalibrationPinV1,
        predictions: &[TabularOperatorPredictionV1],
    ) -> Result<Vec<FixedQ32>, String> {
        let candidate = Self::decode(payload, pin)?;
        candidate.values(predictions)
    }

    fn validate(&self) -> Result<(), String> {
        if self.rows.is_empty()
            || self.rows.len() > MAX_ROWS
            || [
                self.task_digest,
                self.objective_protocol_digest,
                self.model_pin.payload_digest,
                self.model_pin.artifact_digest,
                self.model_pin.objective_digest,
                self.model_pin.dataset_digest,
                self.model_pin.sensor_core_digest,
                self.model_pin.training_profile_digest,
                self.calibration_dataset_digest,
                self.value_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err("calibration population or exact source identity is invalid".to_string());
        }
        for (index, row) in self.rows.iter().enumerate() {
            if row.cell_evidence_digest.is_zero()
                || row.calibration_evidence_digest.is_zero()
                || row.expected_value < FixedQ32::ZERO
                || row.expected_value > FixedQ32::ONE
                || (index > 0
                    && (
                        &self.rows[index - 1].sensor_id,
                        &self.rows[index - 1].action_id,
                    ) >= (&row.sensor_id, &row.action_id))
            {
                return Err(
                    "calibration rows must be unique, ordered, evidenced and bounded".to_string(),
                );
            }
        }
        Ok(())
    }

    pub(super) fn decode(
        bytes: &[u8],
        pin: &MemoryContextValueCalibrationPinV1,
    ) -> Result<Self, String> {
        if bytes.len() > MAX_BYTES
            || pin.payload_digest.is_zero()
            || Digest32::of_bytes(bytes) != pin.payload_digest
        {
            return Err("calibration payload differs from its independent pin".to_string());
        }
        let wire: Wire = serde_json::from_slice(bytes).map_err(|error| error.to_string())?;
        if wire.version != 1 || wire.rows.len() > MAX_ROWS {
            return Err("unsupported calibration format or population".to_string());
        }
        let value = Self {
            artifact_id: StableId::new(wire.artifact_id).map_err(|error| error.to_string())?,
            task_digest: digest(&wire.task_digest)?,
            objective_protocol_digest: digest(&wire.objective_protocol_digest)?,
            model_artifact_id: StableId::new(wire.model_artifact_id)
                .map_err(|error| error.to_string())?,
            model_pin: TabularPayloadPinV1 {
                payload_digest: digest(&wire.model.payload_digest)?,
                artifact_digest: digest(&wire.model.artifact_digest)?,
                objective_digest: digest(&wire.model.objective_digest)?,
                dataset_digest: digest(&wire.model.dataset_digest)?,
                sensor_core_digest: digest(&wire.model.sensor_core_digest)?,
                training_profile_digest: digest(&wire.model.training_profile_digest)?,
                generation: Generation::new(wire.model.generation)
                    .map_err(|error| error.to_string())?,
            },
            calibration_dataset_digest: digest(&wire.calibration_dataset_digest)?,
            value_profile_digest: digest(&wire.value_profile_digest)?,
            generation: Generation::new(wire.generation).map_err(|error| error.to_string())?,
            rows: wire
                .rows
                .into_iter()
                .map(|row| {
                    Ok(MemoryContextValueCalibrationRowV1 {
                        sensor_id: StableId::new(row.sensor_id)
                            .map_err(|error| error.to_string())?,
                        action_id: StableId::new(row.action_id)
                            .map_err(|error| error.to_string())?,
                        raw_value: FixedQ32::from_raw(row.raw_value),
                        cell_evidence_digest: digest(&row.cell_evidence_digest)?,
                        expected_value: FixedQ32::from_raw(row.expected_value),
                        calibration_evidence_digest: digest(&row.calibration_evidence_digest)?,
                    })
                })
                .collect::<Result<Vec<_>, String>>()?,
        };
        value.validate()?;
        if value.task_digest != pin.task_digest
            || value.objective_protocol_digest != pin.objective_protocol_digest
            || value.model_artifact_id != pin.model_artifact_id
            || value.model_pin != pin.model_pin
            || value.calibration_dataset_digest != pin.calibration_dataset_digest
            || value.value_profile_digest != pin.value_profile_digest
            || value.generation != pin.generation
        {
            return Err("calibration task, model, dataset or value profile changed".to_string());
        }
        Ok(value)
    }

    pub(super) fn values(
        &self,
        predictions: &[TabularOperatorPredictionV1],
    ) -> Result<Vec<FixedQ32>, String> {
        if predictions.is_empty() || predictions.len() > 1024 {
            return Err("calibration requires a complete bounded prediction group".to_string());
        }
        predictions
            .iter()
            .map(|prediction| {
                let index = self
                    .rows
                    .binary_search_by(|row| {
                        (&row.sensor_id, &row.action_id)
                            .cmp(&(&prediction.sensor_id, &prediction.action_id))
                    })
                    .map_err(|_| {
                        "the complete prediction group has an unsupported calibration cell"
                            .to_string()
                    })?;
                let row = &self.rows[index];
                if prediction.artifact_id != self.model_artifact_id
                    || prediction.value != row.raw_value
                    || prediction.cell_evidence_digest != row.cell_evidence_digest
                    || !prediction.learned
                    || !prediction.synthetic
                    || prediction.authority != AuthorityPosture::DENY_ALL
                {
                    return Err(
                        "calibration cannot replace the original prediction identity or tags"
                            .to_string(),
                    );
                }
                Ok(row.expected_value)
            })
            .collect()
    }
}

/// Produce candidate bytes only. Storage, independent evaluation, selection and
/// CURRENT ownership remain the existing artifact authorities' responsibilities.
pub fn encode_memory_context_value_calibration_v1(
    value: &MemoryContextValueCalibrationV1,
) -> Result<Vec<u8>, String> {
    value.validate()?;
    let pin = &value.model_pin;
    let bytes = serde_json::to_vec(&Wire {
        version: 1,
        artifact_id: value.artifact_id.to_string(),
        task_digest: value.task_digest.to_string(),
        objective_protocol_digest: value.objective_protocol_digest.to_string(),
        model_artifact_id: value.model_artifact_id.to_string(),
        model: ModelWire {
            payload_digest: pin.payload_digest.to_string(),
            artifact_digest: pin.artifact_digest.to_string(),
            objective_digest: pin.objective_digest.to_string(),
            dataset_digest: pin.dataset_digest.to_string(),
            sensor_core_digest: pin.sensor_core_digest.to_string(),
            training_profile_digest: pin.training_profile_digest.to_string(),
            generation: pin.generation.get(),
        },
        calibration_dataset_digest: value.calibration_dataset_digest.to_string(),
        value_profile_digest: value.value_profile_digest.to_string(),
        generation: value.generation.get(),
        rows: value
            .rows
            .iter()
            .map(|row| RowWire {
                sensor_id: row.sensor_id.to_string(),
                action_id: row.action_id.to_string(),
                raw_value: row.raw_value.raw(),
                cell_evidence_digest: row.cell_evidence_digest.to_string(),
                expected_value: row.expected_value.raw(),
                calibration_evidence_digest: row.calibration_evidence_digest.to_string(),
            })
            .collect(),
    })
    .map_err(|error| error.to_string())?;
    if bytes.len() > MAX_BYTES {
        return Err("calibration exceeds the bounded payload size".to_string());
    }
    Ok(bytes)
}
