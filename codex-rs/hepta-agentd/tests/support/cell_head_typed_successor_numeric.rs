//! Frozen #8131 parameters and the finite, already-exposed typed contract.
//! Eight unique extension constraints and seven unique protected inputs; no
//! independent holdout, new users, LM features, or quality attribution.
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeSet;
pub type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub const Q: i64 = 1 << 24;
pub const ATTEMPT: &str = "typed-gated-program-original-attempt";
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
#[derive(Clone, Deserialize, Serialize)]
pub struct Case {
    pub id: String,
    pub features_q24: Vec<i64>,
}
#[derive(Deserialize)]
struct Frozen {
    input_width: usize,
    action_width: usize,
    encoder_context: String,
    parent_action_weights_q24: Vec<i64>,
    parent_action_bias_q24: Vec<i64>,
    train: Vec<Case>,
    validation: Vec<Case>,
}
pub fn expected(case: &Case) -> usize {
    let x = &case.features_q24;
    if x[0] == Q {
        3
    } else if x[2] == Q {
        5
    } else if x[3] == Q {
        0
    } else if x[4] == Q {
        1
    } else if x[6] == Q {
        4
    } else if x[9] == Q {
        2
    } else {
        5
    }
}
fn batch(
    head: &CellHeadV1,
    source: Digest32,
    generation: Generation,
    case: &Case,
) -> TestResult<SharedFeatureBatchV1> {
    let mut owner =
        CellHeadDualIdentityEncoderV1::new(source, generation, head.input_width())?.into_owner()?;
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id(&case.id)?,
            generation,
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&case.features_q24),
            input_features_q24: case.features_q24.clone(),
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
    pub cases: Vec<Case>,
    pub frozen_input_digest: Digest32,
}
impl Numerical {
    pub fn new() -> TestResult<Self> {
        let path =
            std::env::var_os("HEPTA_TYPED_INPUT_FILE").ok_or("frozen original input missing")?;
        let bytes = std::fs::read(path)?;
        let frozen_input_digest = Digest32::of_bytes(&bytes);
        if frozen_input_digest.to_string()
            != "3c99f92dc644de12ad5bb3fd2597d280b73b678e1de50c34313089ee390c5600"
        {
            return Err("frozen #8131 original input hash mismatch".into());
        }
        let frozen: Frozen = serde_json::from_slice(&bytes)?;
        if (
            frozen.input_width,
            frozen.action_width,
            frozen.validation.len(),
        ) != (10, 6, 30)
        {
            return Err("frozen typed shape mismatch".into());
        }
        let source = digest(&frozen.encoder_context);
        let generation = Generation::new(1)?;
        let cell = id("cell:typed-owner-successor-7846")?;
        let encoder = CellHeadDualIdentityEncoderV1::new(source, generation, 10)?.encoder_digest();
        let mut weights = frozen.parent_action_weights_q24;
        let mut bias = frozen.parent_action_bias_q24;
        weights.extend([0; 20]);
        bias.extend([0, Q / 2]);
        let head_digest =
            canonical_cell_head_digest_v1(&cell, generation, encoder, 10, 6, &weights, &bias, Q);
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell.clone(),
            generation,
            encoder,
            head_digest,
            10,
            6,
            weights,
            bias,
            Q,
        )?);
        let binding = CellHeadDualFeatureBindingV1::for_parent(
            CellHeadDualFeatureSpecV1 {
                artifact_digest: Digest32::of_bytes(&parent.to_bytes()?),
                source_profile_digest: source,
                feature_input_width: 10,
                candidate_ids: ["A", "B", "C", "D", "E", "F"]
                    .into_iter()
                    .map(id)
                    .collect::<Result<_, _>>()?,
            },
            &parent,
        )?;
        let scope = CellScopeV1 {
            agent_id: id(consumer()?.agent_id().as_str())?,
            cell_id: cell,
            run_id: id("typed-owner-successor-run")?,
            principal_digest: digest("same-controller-typed-qualification"),
        };
        let old: BTreeSet<_> = frozen
            .train
            .iter()
            .map(|r| r.features_q24.clone())
            .collect();
        let cases = frozen.validation[..15].to_vec();
        if old.len() != 7
            || cases
                .iter()
                .map(|r| &r.features_q24)
                .collect::<BTreeSet<_>>()
                .len()
                != 15
        {
            return Err("finite typed support changed".into());
        }
        let mut training = Vec::new();
        let mut retention = Vec::new();
        for case in &cases {
            let mut targets = vec![0; 6];
            targets[expected(case)] = Q;
            let before = batch(parent.head(), source, generation, case)?;
            let row_id = digest(&case.id);
            if old.contains(&case.features_q24) {
                retention.push(CellHeadRetentionSampleV1 {
                    row_id,
                    source_digest: frozen_input_digest,
                    parent_features: before,
                    candidate_features: batch(parent.head(), source, generation.next()?, case)?,
                    targets_q24: targets,
                });
            } else {
                training.push(CellHeadFitSampleV1 {
                    row_id,
                    source_digest: frozen_input_digest,
                    features: before,
                    targets_q24: targets,
                });
            }
        }
        let mut source_scope = scope.clone();
        source_scope.cell_id = id("context:finite-typed-contract")?;
        let groups = vec![CellHeadDualSourceGroupV1 {
            supervision: CellActionHeadTrainingSpecV1 {
                source_scope,
                route_policy_digest: digest("typed-permission-stage-validity-contract-v1"),
                action_semantics_digest: digest(
                    "A=snapshot;B=validate;C=commit;D=ask;E=verify;F=stop",
                ),
                target_recipe_digest: digest("authored-finite-semantic-oracle-no-holdout"),
            },
            training_rows: training.iter().map(|r| r.row_id).collect(),
            retention_rows: retention.iter().map(|r| r.row_id).collect(),
        }];
        Ok(Self {
            parent,
            binding,
            groups,
            cases,
            frozen_input_digest,
            data: CellHeadUpdateDatasetV1 {
                scope,
                training,
                retention,
                source_frontier: digest("restored-typed-specification-content-no-permission"),
                source_receipt_digest: frozen_input_digest,
                credit_profile_digest: digest("no-reward-no-independent-usefulness"),
            },
            plan: CellHeadUpdatePlanV1 {
                ridge: CellHeadRidgePlanV1 {
                    ridge: 1.0,
                    maximum_parameter_delta_q24: 16 * Q,
                    maximum_solver_payload_bytes: 1_048_576,
                    maximum_solver_multiply_adds: 1_000_000,
                },
                maximum_retention_error_increase_q48: 0,
                maximum_retention_output_delta_q24: 16 * Q as u64,
            },
        })
    }
    pub fn learner(&self) -> Result<CellHeadDualUpdateLearnerV1<'_>, CellExecutionError> {
        CellHeadDualUpdateLearnerV1::new_gated_margin(
            &self.binding,
            &self.parent,
            &self.data,
            &self.plan,
            &self.groups,
            &CellHeadGatedMarginProgramV1 {
                gates: vec![
                    CellHeadMarginGateV1 {
                        feature_index: 0,
                        action_index: 3,
                    },
                    CellHeadMarginGateV1 {
                        feature_index: 2,
                        action_index: 5,
                    },
                ],
                required_margin_q24: Q,
            },
        )
    }
    pub fn request(
        &self,
        learner: &CellHeadDualUpdateLearnerV1<'_>,
    ) -> TestResult<CellHeadDualUpdateRequestV1> {
        Ok(learner.request(
            id(ATTEMPT)?,
            CellUpdateBudgetV1 {
                maximum_dataset_bytes: learner.dataset_bytes(),
                maximum_steps: learner.steps_bound(),
                maximum_elapsed_micros: 5_000_000,
                maximum_working_bytes: learner.internal_payload_bytes_bound(),
            },
        )?)
    }
}
