//! Authored signed features passed through original SharedEncoder owners.
//! This fixture contains no Qwen-generated feature or teacher-quality claim.
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
pub type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub const Q: i64 = 1 << 24;
pub const ATTEMPT: &str = "actual-native-dual-attempt";
pub fn id(value: &str) -> TestResult<StableId> {
    Ok(StableId::new(value)?)
}
pub fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub fn consumer() -> TestResult<FederationConsumerAccess> {
    Ok(FederationConsumerAccess::new(
        AgentId::parse("00000000-0000-4000-8000-000000000623")?,
        Sha256Digest::for_bytes(b"actual-native-dual-workspace"),
    ))
}
fn batch(
    head: &CellHeadV1,
    generation: Generation,
    name: &str,
    values: Vec<i64>,
) -> TestResult<SharedFeatureBatchV1> {
    let mut owner = CellHeadDualIdentityEncoderV1::new(
        digest("authored-native-feature-source-profile"),
        generation,
        head.input_width(),
    )?
    .into_owner()?;
    if owner.encoder_digest() != head.encoder_digest() {
        return Err("actual signed ABI mismatch".into());
    }
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id(name)?,
            generation,
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}
pub struct Numerical {
    pub parent: CellHeadArtifactV1,
    pub binding: CellHeadDualFeatureBindingV1,
    pub data: CellHeadUpdateDatasetV1,
    pub plan: CellHeadUpdatePlanV1,
    pub groups: Vec<CellHeadDualSourceGroupV1>,
}
impl Numerical {
    pub fn new(width: usize) -> TestResult<Self> {
        let actions = 6;
        let generation = Generation::new(1)?;
        let cell = id("actual-native-dual-cell")?;
        let encoder = CellHeadDualIdentityEncoderV1::new(
            digest("authored-native-feature-source-profile"),
            generation,
            width,
        )?
        .encoder_digest();
        let weights = vec![0; width * (actions + 2)];
        let mut bias = vec![0; actions + 2];
        bias[actions] = Q / 8;
        bias[actions + 1] = Q / 2;
        let head_digest = canonical_cell_head_digest_v1(
            &cell, generation, encoder, width, actions, &weights, &bias, Q,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell,
            generation,
            encoder,
            head_digest,
            width,
            actions,
            weights,
            bias,
            Q,
        )?);
        Self::from_parent(parent)
    }
    // Only authored qualification data. A generation-2 artifact here does not
    // obtain ParentUse; it is used solely for the explicit non-seed refusal.
    pub fn from_parent(parent: CellHeadArtifactV1) -> TestResult<Self> {
        let width = parent.head().input_width();
        let actions = parent.head().action_width();
        let generation = parent.head().generation();
        let cell = parent.head().cell_id().clone();
        let binding = CellHeadDualFeatureBindingV1::for_parent(
            CellHeadDualFeatureSpecV1 {
                artifact_digest: Digest32::of_bytes(&parent.to_bytes()?),
                source_profile_digest: digest("authored-native-feature-source-profile"),
                feature_input_width: width,
                candidate_ids: (0..actions)
                    .map(|i| id(&format!("authored-action:{i}")))
                    .collect::<Result<_, _>>()?,
            },
            &parent,
        )?;
        let scope = CellScopeV1 {
            agent_id: id(consumer()?.agent_id().as_str())?,
            cell_id: cell,
            run_id: id("actual-native-dual-run")?,
            principal_digest: digest("authored-native-dual-operator"),
        };
        let mut groups = Vec::new();
        let mut training = Vec::new();
        let mut retention = Vec::new();
        for index in 0..2 {
            let mut source_scope = scope.clone();
            source_scope.cell_id = id(&format!("authored-context:{index}"))?;
            let train_id = digest(&format!("authored-train:{index}"));
            let holdout_id = digest(&format!("authored-holdout:{index}"));
            let source = digest(&format!("authored-source:{index}"));
            let sign = if index == 0 { -1 } else { 1 };
            let mut targets = vec![0; actions];
            targets[index] = Q;
            let mut values = vec![sign * Q / 8; width];
            values[0] += index as i64 * Q / 8192;
            training.push(CellHeadFitSampleV1 {
                row_id: train_id,
                source_digest: source,
                features: batch(
                    parent.head(),
                    generation,
                    &format!("actual-train-owner:{index}"),
                    values,
                )?,
                targets_q24: targets.clone(),
            });
            let mut values = vec![sign * Q / 16; width];
            values[0] += (index as i64 + 1) * Q / 16384;
            retention.push(CellHeadRetentionSampleV1 {
                row_id: holdout_id,
                source_digest: source,
                parent_features: batch(
                    parent.head(),
                    generation,
                    &format!("actual-retention-parent:{index}"),
                    values.clone(),
                )?,
                candidate_features: batch(
                    parent.head(),
                    generation.next()?,
                    &format!("actual-retention-next:{index}"),
                    values,
                )?,
                targets_q24: targets,
            });
            groups.push(CellHeadDualSourceGroupV1 {
                supervision: CellActionHeadTrainingSpecV1 {
                    source_scope,
                    route_policy_digest: digest("authored-native-route"),
                    action_semantics_digest: digest("authored-native-actions"),
                    target_recipe_digest: digest("authored-native-onehot"),
                },
                training_rows: vec![train_id],
                retention_rows: vec![holdout_id],
            });
        }
        Ok(Self {
            parent,
            binding,
            groups,
            data: CellHeadUpdateDatasetV1 {
                scope,
                training,
                retention,
                source_frontier: digest("authored-feature-content-frontier-no-permission"),
                source_receipt_digest: digest("authored-feature-construction"),
                credit_profile_digest: digest("no-reward-or-adoption"),
            },
            plan: CellHeadUpdatePlanV1 {
                ridge: CellHeadRidgePlanV1 {
                    ridge: 2.0,
                    maximum_parameter_delta_q24: 16 * Q,
                    maximum_solver_payload_bytes: 8 * 1_048_576,
                    maximum_solver_multiply_adds: 1_000_000_000,
                },
                maximum_retention_error_increase_q48: 0,
                maximum_retention_output_delta_q24: 16 * Q as u64,
            },
        })
    }
    pub fn learner(&self) -> Result<CellHeadDualUpdateLearnerV1<'_>, CellExecutionError> {
        CellHeadDualUpdateLearnerV1::new(
            &self.binding,
            &self.parent,
            &self.data,
            &self.plan,
            &self.groups,
        )
    }
    pub fn request(
        &self,
        l: &CellHeadDualUpdateLearnerV1<'_>,
    ) -> TestResult<CellHeadDualUpdateRequestV1> {
        Ok(l.request(
            id(ATTEMPT)?,
            CellUpdateBudgetV1 {
                maximum_dataset_bytes: l.dataset_bytes(),
                maximum_steps: l.steps_bound(),
                maximum_elapsed_micros: 5_000_000,
                maximum_working_bytes: l.internal_payload_bytes_bound(),
            },
        )?)
    }
}
