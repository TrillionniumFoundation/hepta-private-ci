//! Test-only exact payloads for two independently selected artifact kinds.
//! Qualification labels are explicit functional inputs, not measured utility.
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::TestResult;
use crate::MemoryContextValueCalibrationPinV1;
use crate::MemoryContextValueCalibrationV1;
use crate::cognitive_rank_evaluation_semantics_v1;
use crate::encode_memory_context_value_calibration_v1;
use crate::memory_context_value_semantics_v1;

pub(super) fn model_pin(model: &TabularOperatorArtifactV1) -> TestResult<TabularPayloadPinV1> {
    Ok(TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&encode_tabular_payload_v1(model)?),
        artifact_digest: model.artifact_digest,
        objective_digest: model.objective_digest,
        dataset_digest: model.dataset_digest,
        sensor_core_digest: model.sensor_core_digest,
        training_profile_digest: model.training_profile_digest,
        generation: model.generation,
    })
}

pub(super) fn calibration_pin(
    calibration: &MemoryContextValueCalibrationV1,
) -> TestResult<MemoryContextValueCalibrationPinV1> {
    Ok(MemoryContextValueCalibrationPinV1 {
        payload_digest: Digest32::of_bytes(&encode_memory_context_value_calibration_v1(
            calibration,
        )?),
        task_digest: calibration.task_digest,
        objective_protocol_digest: calibration.objective_protocol_digest,
        model_artifact_id: calibration.model_artifact_id.clone(),
        model_pin: calibration.model_pin.clone(),
        calibration_dataset_digest: calibration.calibration_dataset_digest,
        value_profile_digest: calibration.value_profile_digest,
        generation: calibration.generation,
    })
}

#[derive(Clone)]
pub(super) struct EvaluationArtifact {
    pub artifact_id: StableId,
    pub generation: Generation,
    pub objective_digest: Digest32,
    pub dataset_digest: Digest32,
    pub bytes: Vec<u8>,
    pub raw_bytes: Vec<u8>,
    pub raw_pin: TabularPayloadPinV1,
    pub calibration: Option<MemoryContextValueCalibrationPinV1>,
}

impl EvaluationArtifact {
    pub(super) fn raw(model: &TabularOperatorArtifactV1) -> TestResult<Self> {
        let bytes = encode_tabular_payload_v1(model)?;
        Ok(Self {
            artifact_id: model.artifact_id.clone(),
            generation: model.generation,
            objective_digest: model.objective_digest,
            dataset_digest: model.dataset_digest,
            raw_bytes: bytes.clone(),
            bytes,
            raw_pin: model_pin(model)?,
            calibration: None,
        })
    }

    pub(super) fn calibrated(
        calibration: &MemoryContextValueCalibrationV1,
        model: &TabularOperatorArtifactV1,
    ) -> TestResult<Self> {
        if calibration.model_artifact_id != model.artifact_id
            || calibration.model_pin != model_pin(model)?
        {
            return Err("qualification calibration names another complete raw model".into());
        }
        Ok(Self {
            artifact_id: calibration.artifact_id.clone(),
            generation: calibration.generation,
            objective_digest: model.objective_digest,
            dataset_digest: calibration.calibration_dataset_digest,
            bytes: encode_memory_context_value_calibration_v1(calibration)?,
            raw_bytes: encode_tabular_payload_v1(model)?,
            raw_pin: calibration.model_pin.clone(),
            calibration: Some(calibration_pin(calibration)?),
        })
    }

    pub(super) fn semantics(&self) -> Digest32 {
        if self.calibration.is_some() {
            memory_context_value_semantics_v1()
        } else {
            cognitive_rank_evaluation_semantics_v1()
        }
    }
}
