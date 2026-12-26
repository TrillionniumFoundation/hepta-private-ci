use super::*;
use crate::CellExecutionError as E;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub(super) const Q: i64 = 1 << 24;
pub(super) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub(super) enum Prior {
    Zero,
    Correct,
}

struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}
pub(super) fn batch(
    head: &CellHeadV1,
    generation: Generation,
    name: &str,
    values: Vec<i64>,
) -> TestResult<SharedFeatureBatchV1> {
    let mut owner = SharedEncoderOwnerV1::new(head.encoder_digest(), generation, Identity)?;
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(name)?,
            generation,
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}
pub(super) struct Fixture {
    pub parent: CellHeadArtifactV1,
    pub binding: CellHeadDualFeatureBindingV1,
    pub data: CellHeadUpdateDatasetV1,
    pub plan: CellHeadUpdatePlanV1,
    pub groups: Vec<CellHeadDualSourceGroupV1>,
}
impl Fixture {
    pub fn learner(&self) -> Result<CellHeadDualUpdateLearnerV1<'_>, E> {
        CellHeadDualUpdateLearnerV1::new(
            &self.binding,
            &self.parent,
            &self.data,
            &self.plan,
            &self.groups,
        )
    }
}
pub(super) fn fixture(
    width: usize,
    actions: usize,
    rows: usize,
    prior: Prior,
) -> TestResult<Fixture> {
    let cell = StableId::new("cell:dual-strict-test")?;
    let generation = Generation::new(1)?;
    let encoder = Digest32::of_bytes(b"dual-strict-actual-identity-owner");
    let weights = vec![0; width * (actions + 2)];
    let mut bias = vec![0; actions + 2];
    bias[actions] = Q / 8;
    bias[actions + 1] = Q / 2;
    if matches!(prior, Prior::Correct) {
        bias[0] = Q;
    }
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias, Q,
    );
    let head = CellHeadV1::new(
        cell.clone(),
        generation,
        encoder,
        digest,
        width,
        actions,
        weights,
        bias,
        Q,
    )?;
    let parent = CellHeadArtifactV1::from_head(head);
    let binding = CellHeadDualFeatureBindingV1::for_parent(
        CellHeadDualFeatureSpecV1 {
            artifact_digest: Digest32::of_bytes(&parent.to_bytes()?),
            source_profile_digest: Digest32::of_bytes(b"dual-strict-test-source-profile"),
            feature_input_width: width,
            candidate_ids: (0..actions)
                .map(|i| StableId::new(format!("action:{i}")))
                .collect::<Result<_, _>>()?,
        },
        &parent,
    )?;
    let scope = CellScopeV1 {
        agent_id: StableId::new("agent:dual-strict")?,
        cell_id: cell,
        run_id: StableId::new("run:dual-strict")?,
        principal_digest: Digest32::of_bytes(b"dual-strict-principal"),
    };
    let mut groups = Vec::new();
    for i in 0..2 {
        let mut source_scope = scope.clone();
        source_scope.cell_id = StableId::new(format!("source-cell:{i}"))?;
        groups.push(CellHeadDualSourceGroupV1 {
            supervision: CellActionHeadTrainingSpecV1 {
                source_scope,
                route_policy_digest: Digest32::of_bytes(b"route-policy"),
                action_semantics_digest: Digest32::of_bytes(b"same-action-semantics"),
                target_recipe_digest: Digest32::of_bytes(b"same-target-recipe"),
            },
            training_rows: Vec::new(),
            retention_rows: Vec::new(),
        });
    }
    let mut training = Vec::new();
    let mut retention = Vec::new();
    for i in 0..rows {
        let action = if matches!(prior, Prior::Correct) {
            0
        } else {
            i % 2
        };
        let sign = if i % 2 == 0 { -1 } else { 1 };
        let mut values = vec![sign * Q / 8; width];
        values[0] += i as i64 * Q / 8192;
        let mut targets = vec![0; actions];
        targets[action] = Q;
        let row = Digest32::of_bytes(format!("train:{i}").as_bytes());
        let source = Digest32::of_bytes(format!("source:{}", i % 2).as_bytes());
        training.push(CellHeadFitSampleV1 {
            row_id: row,
            source_digest: source,
            features: batch(
                parent.head(),
                generation,
                &format!("train-owner:{i}"),
                values,
            )?,
            targets_q24: targets.clone(),
        });
        groups[i % 2].training_rows.push(row);
        let mut values = vec![sign * Q / 16; width];
        values[0] += (i as i64 + 1) * Q / 16384;
        let row = Digest32::of_bytes(format!("retain:{i}").as_bytes());
        retention.push(CellHeadRetentionSampleV1 {
            row_id: row,
            source_digest: source,
            parent_features: batch(
                parent.head(),
                generation,
                &format!("retain-before:{i}"),
                values.clone(),
            )?,
            candidate_features: batch(
                parent.head(),
                generation.next()?,
                &format!("retain-after:{i}"),
                values,
            )?,
            targets_q24: targets,
        });
        groups[i % 2].retention_rows.push(row);
    }
    Ok(Fixture {
        parent,
        binding,
        groups,
        data: CellHeadUpdateDatasetV1 {
            scope,
            source_frontier: Digest32::of_bytes(b"declared-source-frontier"),
            source_receipt_digest: Digest32::of_bytes(b"declared-source-receipt"),
            credit_profile_digest: Digest32::of_bytes(b"no-credit-authority"),
            training,
            retention,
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
pub(super) fn request(
    l: &CellHeadDualUpdateLearnerV1<'_>,
) -> TestResult<CellHeadDualUpdateRequestV1> {
    Ok(l.request(
        StableId::new("attempt:dual-strict-test")?,
        CellUpdateBudgetV1 {
            maximum_dataset_bytes: l.dataset_bytes(),
            maximum_steps: l.steps_bound(),
            maximum_elapsed_micros: 5_000_000,
            maximum_working_bytes: l.internal_payload_bytes_bound(),
        },
    )?)
}
pub(super) fn loss(values: &[i64], targets: &[i64]) -> u128 {
    values
        .iter()
        .zip(targets)
        .map(|(a, b)| u128::from(a.abs_diff(*b)).pow(2))
        .sum()
}
