//! Fixed six authored qualification rows. No teacher/capture capability is made.
use super::TestResult;
use super::d;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde::Deserialize;

pub(super) fn id(s: &str) -> Result<StableId, CellHeadTrainingErrorV1> {
    StableId::new(s).map_err(|_| CellHeadTrainingErrorV1::InvalidInput)
}

pub const Q: i64 = 1 << 24;
pub const FROZEN: &[u8] =
    include_bytes!("../fixtures/dense_cell_head_publication/frozen-inputs.json");
pub const PARENT: &[u8] =
    include_bytes!("../fixtures/dense_cell_head_publication/parent-artifact.json");
pub const EXPECTED: &[u8] =
    include_bytes!("../fixtures/dense_cell_head_publication/candidate-artifact.json");
pub const PREDICTIONS: &[u8] =
    include_bytes!("../fixtures/dense_cell_head_publication/expected-predictions.json");
pub const CANDIDATE_SHA: &str = "10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50";
pub const FROZEN_SHA: &str = "41d83c059243958c36b51d8d3822e812d5b096bbeed713301092153df62e76ee";
pub const AGENT: &str = "00000000-0000-4000-8000-000000000789";

#[derive(Deserialize)]
pub struct Row {
    pub request_id: String,
    pub input_q24: Vec<i64>,
    pub action_id: String,
    pub split: String,
    pub historical_synthetic_final_item_sha256: String,
}
#[derive(Deserialize)]
pub struct Frozen {
    pub source_profile_digest: [u8; 32],
    pub action_semantics_digest: [u8; 32],
    pub objective_class_digest: String,
    pub route_policy_digest: String,
    pub candidate_ids: Vec<String>,
    pub rows: Vec<Row>,
}
pub struct Numerical {
    pub frozen: Frozen,
    pub parent: CellHeadArtifactV1,
    pub binding: CellActionHeadBindingV1,
    pub data: CellHeadUpdateDatasetV1,
    pub plan: CellHeadUpdatePlanV1,
    sources: CellHeadActionOnlySourceSetV1,
    retention: Vec<CellHeadSourceRetentionGroupV1>,
}
impl Numerical {
    pub fn new() -> TestResult<Self> {
        assert_eq!(Digest32::of_bytes(FROZEN), FROZEN_SHA.parse()?);
        assert_eq!(Digest32::of_bytes(EXPECTED), CANDIDATE_SHA.parse()?);
        let value = Self::from_authored(
            PARENT,
            FROZEN,
            "one-new-dense-publication-qualification",
            "frozen-authored-row",
        )?;
        assert_eq!(
            (value.data.training.len(), value.data.retention.len()),
            (5, 1)
        );
        Ok(value)
    }

    /// Authored test data only; this constructor grants no parent-use authority.
    pub fn from_authored(
        parent_bytes: &[u8],
        frozen_bytes: &[u8],
        run_id: &str,
        row_namespace: &str,
    ) -> TestResult<Self> {
        let frozen: Frozen = serde_json::from_slice(frozen_bytes)?;
        let parent = CellHeadArtifactV1::from_bytes(parent_bytes)?;
        assert_eq!(parent.to_bytes()?, parent_bytes);
        let profile = Digest32::from_array(frozen.source_profile_digest);
        let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
            parent_bytes,
            CellActionHeadSpecV1 {
                artifact_digest: Digest32::of_bytes(parent_bytes),
                source_profile_digest: profile,
                source_input_width: 14,
                candidate_ids: frozen
                    .candidate_ids
                    .iter()
                    .map(|s| StableId::new(s.clone()))
                    .collect::<Result<_, _>>()?,
            },
        )?
        .binding()
        .clone();
        let generation = parent.head().generation();
        let mut encoder =
            CellActivationIdentityEncoderV1::new(profile, generation, /*input_width*/ 14)?
                .into_owner()?;
        let mut next = CellActivationIdentityEncoderV1::new(
            profile,
            generation.next()?,
            /*input_width*/ 14,
        )?
        .into_owner()?;
        assert_eq!(encoder.encoder_digest(), parent.head().encoder_digest());
        let cell = parent.head().cell_id().clone();
        let mut training = Vec::new();
        let mut retention = Vec::new();
        for (index, row) in frozen.rows.iter().enumerate() {
            let mut input = SharedEncoderRequestV1 {
                request_id: id(&row.request_id)?,
                generation,
                encoder_digest: encoder.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
                input_features_q24: row.input_q24.clone(),
            };
            let features = encoder.encode_for_cells(&input, std::slice::from_ref(&cell))?;
            let row_id = d(&format!("{row_namespace}-{index}"));
            let source_digest = row.historical_synthetic_final_item_sha256.parse()?;
            let slot = frozen
                .candidate_ids
                .iter()
                .position(|a| a == &row.action_id)
                .ok_or("fixed label not in original ordered candidates")?;
            let mut targets_q24 = vec![0, 0];
            targets_q24[slot] = Q;
            match row.split.as_str() {
                "training" => training.push(CellHeadFitSampleV1 {
                    row_id,
                    source_digest,
                    features,
                    targets_q24,
                }),
                "retention" => {
                    input.generation = generation.next()?;
                    retention.push(CellHeadRetentionSampleV1 {
                        row_id,
                        source_digest,
                        parent_features: features,
                        candidate_features: next
                            .encode_for_cells(&input, std::slice::from_ref(&cell))?,
                        targets_q24,
                    });
                }
                _ => return Err("fixed split changed".into()),
            }
        }
        let scope = CellScopeV1 {
            agent_id: id(AGENT)?,
            cell_id: cell,
            run_id: id(run_id)?,
            principal_digest: d("explicit-synthetic-owner-not-independent-user"),
        };
        let data = CellHeadUpdateDatasetV1 {
            scope,
            source_frontier: Digest32::of_bytes(frozen_bytes),
            source_receipt_digest: d("fixed-authored-source-receipt-not-native-capture"),
            credit_profile_digest: d("synthetic-qualification-no-utility-credit"),
            training,
            retention,
        };
        let mut source_scope = data.scope.clone();
        source_scope.cell_id = id("fixed-authored-input-source")?;
        let source = CellHeadActionOnlyStatisticsV1::from_samples(
            &binding,
            &CellActionHeadTrainingSpecV1 {
                source_scope,
                route_policy_digest: frozen.route_policy_digest.parse()?,
                action_semantics_digest: Digest32::from_array(frozen.action_semantics_digest),
                target_recipe_digest: d("fixed-observed-mock-labels-as-authored-one-hot-v1"),
            },
            &data.scope,
            &parent,
            &data.training,
        )?;
        let retention = vec![CellHeadSourceRetentionGroupV1::from_rows(
            &source,
            &data.retention,
        )?];
        let sources = CellHeadActionOnlySourceSetV1::from_contributions(&[source])?;
        let plan = CellHeadUpdatePlanV1 {
            ridge: CellHeadRidgePlanV1 {
                ridge: 0.01,
                maximum_parameter_delta_q24: 8 * Q,
                maximum_solver_payload_bytes: 1_048_576,
                maximum_solver_multiply_adds: 1_000_000,
            },
            maximum_retention_error_increase_q48: 0,
            maximum_retention_output_delta_q24: Q as u64,
        };
        Ok(Self {
            frozen,
            parent,
            binding,
            data,
            plan,
            sources,
            retention,
        })
    }
    pub fn learner(&self) -> TestResult<CellHeadUpdateLearnerV1<'_>> {
        Ok(
            CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
                &self.binding,
                &self.parent,
                &self.data,
                &self.plan,
                &self.sources,
                &self.retention,
            )?,
        )
    }
    pub fn request(
        &self,
        learner: &CellHeadUpdateLearnerV1<'_>,
    ) -> TestResult<CellUpdateRequestV1> {
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in learner.trainable_parameters() {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: id("one-new-dense-fit")?,
            scope: self.data.scope.clone(),
            base_bundle_digest: learner.proposal_base_digest(),
            source_frontier: self.data.source_frontier,
            dataset_digest: learner.dataset_digest(),
            dataset_bytes: learner.dataset_bytes(),
            credit_profile_digest: self.data.credit_profile_digest,
            trainable_mask_digest: Digest32::of_bytes(&mask),
            trainable_parameters: learner.trainable_parameters().to_vec(),
            from_generation: self.parent.head().generation(),
            candidate_generation: self.parent.head().generation().next()?,
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: learner.dataset_bytes(),
                maximum_steps: learner.steps_bound(),
                maximum_elapsed_micros: 5_000_000,
                maximum_working_bytes: learner.working_bytes_bound(),
            },
        })
    }
    pub fn shadow_input(
        &self,
        binding: &CellActionHeadBindingV1,
        index: usize,
    ) -> Result<CellActionHeadRequestV1, CellHeadTrainingErrorV1> {
        let row = &self.frozen.rows[index];
        Ok(CellActionHeadRequestV1 {
            request_id: id(&format!("published-shadow-{index}"))?,
            binding_digest: binding.binding_digest,
            source_cell_id: id("fixed-authored-input-source")?,
            source_evidence_digest: Digest32::of_bytes(FROZEN),
            source_profile_digest: Digest32::from_array(self.frozen.source_profile_digest),
            input_digest: canonical_shared_encoder_input_digest_v1(&row.input_q24),
            input_q24: row.input_q24.clone(),
        })
    }
}
