//! Capture exact live preparation inputs at the original warm call site.
//! Restoring encoder batches does not evaluate a head or grant processing use.
use super::*;
use serde::{Deserialize, Serialize};
use wire::{Hash, generation, hash, require, stable};
use wire_manifest::ManifestWire;

#[derive(Clone, Serialize, Deserialize)]
struct OwnersWire([String; 6], Hash, [u64; 4]);
impl OwnersWire {
    fn capture(v: &TemporalCreditOwnerBindingV1) -> Self {
        Self([v.training_owner_id.to_string(), v.attempt_id.to_string(), v.source_owner_id.to_string(),
            v.source_authorization_id.to_string(), v.update_owner_id.to_string(), v.update_authorization_id.to_string()],
            v.scope_digest.into_array(), [v.budget.maximum_dataset_bytes, v.budget.maximum_steps,
                v.budget.maximum_elapsed_micros, v.budget.maximum_working_bytes])
    }
    fn restore(&self) -> PipelineResult<TemporalCreditOwnerBindingV1> {
        Ok(TemporalCreditOwnerBindingV1 { training_owner_id: stable(&self.0[0])?, attempt_id: stable(&self.0[1])?,
            source_owner_id: stable(&self.0[2])?, source_authorization_id: stable(&self.0[3])?,
            update_owner_id: stable(&self.0[4])?, update_authorization_id: stable(&self.0[5])?, scope_digest: hash(self.1),
            budget: CellUpdateBudgetV1 { maximum_dataset_bytes: self.2[0], maximum_steps: self.2[1],
                maximum_elapsed_micros: self.2[2], maximum_working_bytes: self.2[3] } })
    }
}
#[derive(Clone, Serialize, Deserialize)]
struct BatchWire(String, u64, [Hash; 3], Vec<i64>, Vec<String>);
impl BatchWire {
    fn capture(v: &SharedFeatureBatchV1) -> Self {
        Self(v.request_id().to_string(), v.generation().get(),
            [v.encoder_digest(), v.input_digest(), v.feature_digest()].map(Digest32::into_array),
            v.feature_vector_q24().to_vec(), v.cell_ids().iter().map(ToString::to_string).collect())
    }
    fn restore(&self, encoder: &CalibratedCellActivationProfileV1) -> PipelineResult<SharedFeatureBatchV1> {
        require(self.3.len() == 14 && self.4.len() == 1, "one original 14-coordinate encoder batch")?;
        let cells = self.4.iter().map(|v| stable(v)).collect::<PipelineResult<Vec<_>>>()?;
        let request = SharedEncoderRequestV1 { request_id: stable(&self.0)?, generation: generation(self.1)?,
            encoder_digest: hash(self.2[0]), input_digest: hash(self.2[1]), input_features_q24: self.3.clone() };
        let batch = encoder.encoder_owner(generation(self.1)?)?.encode_for_cells(&request, &cells)?;
        require(batch.feature_digest() == hash(self.2[2]) && batch.feature_vector_q24() == self.3,
                "original complete feature batch identity")?;
        Ok(batch)
    }
}
#[derive(Clone, Serialize, Deserialize)]
struct SampleWire([Hash; 2], BatchWire, BatchWire, Vec<i64>);
impl SampleWire {
    fn capture(v: &ScalarCreditEvaluationSampleV1) -> Self {
        Self([v.row_id, v.source_receipt_digest].map(Digest32::into_array), BatchWire::capture(&v.baseline_features),
            BatchWire::capture(&v.candidate_features), v.targets_q24.clone())
    }
    fn restore(&self, encoder: &CalibratedCellActivationProfileV1) -> PipelineResult<ScalarCreditEvaluationSampleV1> {
        require(self.3.len() == 3, "original action/value target row")?;
        Ok(ScalarCreditEvaluationSampleV1 { row_id: hash(self.0[0]), source_receipt_digest: hash(self.0[1]),
            baseline_features: self.1.restore(encoder)?, candidate_features: self.2.restore(encoder)?, targets_q24: self.3.clone() })
    }
}
#[derive(Clone, Serialize, Deserialize)]
struct HandoffWire([String; 2], [Hash; 5]);
impl HandoffWire {
    fn capture(v: &ScalarCreditHandoffBindingV1) -> Self {
        Self([v.attempt_id.to_string(), v.declared_evaluator_id.to_string()], [v.material_canonical_digest,
            v.candidate_payload_digest, v.baseline_head_digest, v.evaluation_digest, v.metric_digest].map(Digest32::into_array))
    }
    fn restore(&self) -> PipelineResult<ScalarCreditHandoffBindingV1> {
        Ok(ScalarCreditHandoffBindingV1 { attempt_id: stable(&self.0[0])?, declared_evaluator_id: stable(&self.0[1])?,
            material_canonical_digest: hash(self.1[0]), candidate_payload_digest: hash(self.1[1]), baseline_head_digest: hash(self.1[2]),
            evaluation_digest: hash(self.1[3]), metric_digest: hash(self.1[4]) })
    }
}
#[derive(Clone, Serialize, Deserialize)]
struct SpecWire([Hash; 2], usize, Vec<String>);
impl SpecWire {
    fn capture(v: &CellActionHeadSpecV1) -> Self {
        Self([v.artifact_digest, v.source_profile_digest].map(Digest32::into_array), v.source_input_width,
            v.candidate_ids.iter().map(ToString::to_string).collect())
    }
    fn restore(&self) -> PipelineResult<CellActionHeadSpecV1> {
        require(self.1 == 14 && self.2.len() == 2, "original controlled action contract")?;
        Ok(CellActionHeadSpecV1 { artifact_digest: hash(self.0[0]), source_profile_digest: hash(self.0[1]), source_input_width: self.1,
            candidate_ids: self.2.iter().map(|v| stable(v)).collect::<PipelineResult<_>>()? })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct OriginalInputsWire {
    schema: String, owners: OwnersWire, handoff: HandoffWire, samples: Vec<SampleWire>,
    artifact_id: String, spec: SpecWire, predecessors: Vec<ManifestWire>, codes: [Hash; 3],
}
pub(super) struct RestoredInputs {
    pub owners: TemporalCreditOwnerBindingV1,
    pub handoff: ScalarCreditHandoffBindingV1,
    pub samples: Vec<ScalarCreditEvaluationSampleV1>,
    pub pins: TemporalActionPublicationPinsV1,
}
impl OriginalInputsWire {
    pub fn capture(owners: &TemporalCreditOwnerBindingV1, handoff: &ScalarCreditHandoffBindingV1,
        samples: &[ScalarCreditEvaluationSampleV1], pins: &TemporalActionPublicationPinsV1) -> PipelineResult<Self> {
        Ok(Self { schema: "hepta.temporal-cold.original-inputs.v1".into(), owners: OwnersWire::capture(owners),
            handoff: HandoffWire::capture(handoff), samples: samples.iter().map(SampleWire::capture).collect(),
            artifact_id: pins.artifact_id.to_string(), spec: SpecWire::capture(&pins.parent_action_spec),
            predecessors: pins.predecessor_closure.iter().map(ManifestWire::capture).collect::<PipelineResult<_>>()?,
            codes: [pins.training_code_digest, pins.runtime_tuple_digest, pins.device_profile_digest].map(Digest32::into_array) })
    }
    pub fn restore(&self, encoder: &CalibratedCellActivationProfileV1, material: &FrozenScalarCreditMaterialV1) -> PipelineResult<RestoredInputs> {
        require(self.schema == "hepta.temporal-cold.original-inputs.v1" && self.samples.len() == 1 && self.predecessors.len() == 1,
                "exact original controlled preparation shape")?;
        let owners = self.owners.restore()?;
        let handoff = self.handoff.restore()?;
        let samples = self.samples.iter().map(|v| v.restore(encoder)).collect::<PipelineResult<Vec<_>>>()?;
        require(owners.attempt_id == material.request().proposal_id && owners.scope_digest == material.request().scope.digest()
            && owners.budget == material.request().budget && handoff.attempt_id == owners.attempt_id
            && handoff.material_canonical_digest == Digest32::of_bytes(&material.to_bytes()?)
            && handoff.evaluation_digest == scalar_credit_evaluation_digest_v1(&samples)?, "original material/owner/sample bindings")?;
        Ok(RestoredInputs { owners, handoff, samples, pins: TemporalActionPublicationPinsV1 {
            artifact_id: stable(&self.artifact_id)?, parent_action_spec: self.spec.restore()?,
            predecessor_closure: self.predecessors.iter().map(ManifestWire::restore).collect::<PipelineResult<_>>()?,
            training_code_digest: hash(self.codes[0]), runtime_tuple_digest: hash(self.codes[1]), device_profile_digest: hash(self.codes[2]) } })
    }
}
