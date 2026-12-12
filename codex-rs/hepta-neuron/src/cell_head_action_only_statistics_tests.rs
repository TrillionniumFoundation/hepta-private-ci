use super::*;
use crate::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[path = "cell_head_action_only_certificate_tests.rs"]
mod certificate;

#[path = "cell_head_action_only_subtraction_tests.rs"]
mod subtraction;

#[path = "cell_head_action_only_source_set_tests.rs"]
mod source_set;

struct Projection;
impl SharedEncoderDriver for Projection {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if r.input_features_q24.len() != 5 {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let values = vec![r.input_features_q24[0] - Q, r.input_features_q24[1] - Q];
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

fn binding(parent: &CellHeadArtifactV1, ids: Vec<StableId>) -> TestResult<CellActionHeadBindingV1> {
    let bytes = parent.to_bytes()?;
    Ok(FrozenCellActionHeadV1::from_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: Digest32::of_bytes(b"actual-five-input-source"),
            source_input_width: 5,
            candidate_ids: ids,
        },
        SharedEncoderOwnerV1::new(
            parent.head().encoder_digest(),
            parent.head().generation(),
            Projection,
        )?,
    )?
    .binding()
    .clone())
}

struct Fixture {
    parent: CellHeadArtifactV1,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    scope: CellScopeV1,
}

impl Fixture {
    fn new() -> TestResult<Self> {
        let cell = StableId::new("cell:independent-stats-decide")?;
        let generation = Generation::new(/*value*/ 1)?;
        let space = Digest32::of_bytes(b"five-input-to-two-feature-projection");
        let weights = vec![0, 0, 0, 0, Q / 3, 0, 3, 5];
        let bias = vec![0, 0, Q / 7, Q / 2];
        let digest = canonical_cell_head_digest_v1(
            &cell, generation, space, /*input_width*/ 2, /*action_width*/ 2, &weights,
            &bias, /*abstain_threshold_q24*/ Q,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell.clone(),
            generation,
            space,
            digest,
            /*input_width*/ 2,
            /*action_width*/ 2,
            weights,
            bias,
            /*abstain_threshold_q24*/ Q,
        )?);
        let binding = binding(
            &parent,
            vec![StableId::new("left")?, StableId::new("right")?],
        )?;
        let scope = CellScopeV1 {
            agent_id: StableId::new("agent")?,
            cell_id: cell,
            run_id: StableId::new("run")?,
            principal_digest: Digest32::of_bytes(b"principal"),
        };
        let mut source_scope = scope.clone();
        source_scope.cell_id = StableId::new("cell:distinct-observe")?;
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope,
            route_policy_digest: Digest32::of_bytes(b"routes"),
            action_semantics_digest: Digest32::of_bytes(b"ordered-actions"),
            target_recipe_digest: Digest32::of_bytes(b"one-hot-teacher-assertion"),
        };
        Ok(Self {
            parent,
            binding,
            supervision,
            scope,
        })
    }
    fn stats(
        &self,
        rows: &[CellHeadFitSampleV1],
    ) -> Result<CellHeadActionOnlyStatisticsV1, CellHeadRidgeError> {
        CellHeadActionOnlyStatisticsV1::from_samples(
            &self.binding,
            &self.supervision,
            &self.scope,
            &self.parent,
            rows,
        )
    }
}

fn sample(
    head: &CellHeadV1,
    id: usize,
    xy: [i64; 2],
    targets_q24: Vec<i64>,
) -> TestResult<CellHeadFitSampleV1> {
    let input = vec![xy[0] + Q, xy[1] + Q, 0, 0, 0];
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), Projection)?;
    let features = owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("stats-sample:{id}"))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        std::slice::from_ref(head.cell_id()),
    )?;
    Ok(CellHeadFitSampleV1 {
        row_id: Digest32::of_bytes(&id.to_be_bytes()),
        source_digest: Digest32::of_bytes(b"controlled-action-source"),
        features,
        targets_q24,
    })
}

fn rows(head: &CellHeadV1) -> TestResult<Vec<CellHeadFitSampleV1>> {
    [[-Q, -Q], [-Q, Q], [Q, -Q], [Q, Q]]
        .into_iter()
        .enumerate()
        .map(|(id, xy)| {
            sample(
                head,
                id,
                xy,
                if xy[1] < 0 { vec![Q, 0] } else { vec![0, Q] },
            )
        })
        .collect()
}

fn plan() -> CellHeadRidgePlanV1 {
    CellHeadRidgePlanV1 {
        ridge: 4.0,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    }
}

#[test]
fn disjoint_action_moments_match_per_row_fit_and_real_cold_readout() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let whole = f.stats(&training)?;
    let mut merged = f.stats(&training[..2])?;
    merged.merge(&f.stats(&training[2..])?)?;
    let mut reverse = f.stats(&training[3..])?;
    for row in training[..3].iter().rev() {
        reverse.merge(&f.stats(std::slice::from_ref(row))?)?;
    }
    assert_eq!(
        (&merged, &reverse, merged.digest()),
        (&whole, &whole, whole.digest())
    );
    assert_eq!((whole.gram_q48.len(), whole.rhs_q48.len()), (9, 6));
    let fit = merged.fit(f.parent.head(), &plan())?;
    let per_row = fit_cell_head_action_only_ridge(f.parent.head(), &plan(), &training)?;
    let bytes = fit.artifact().to_bytes()?;
    assert_eq!(bytes, per_row.artifact().to_bytes()?);
    assert_ne!(fit.receipt().profile, per_row.receipt().objective_profile);
    assert_ne!(
        fit.receipt().fit.plan_digest,
        per_row.receipt().fit.plan_digest
    );
    assert_eq!(
        (
            fit.receipt().context_digest,
            fit.receipt().fit.training_digest,
            fit.receipt().fit.solver_multiply_adds,
            fit.receipt().fit.authority
        ),
        (
            whole.context_digest(),
            whole.digest(),
            85,
            AuthorityPosture::DENY_ALL
        )
    );
    let cold = CellHeadArtifactV1::from_bytes(&bytes)?;
    assert_eq!(
        (
            &cold.head().weights_q24()[4..],
            &cold.head().bias_q24()[2..],
            cold.head().abstain_threshold_q24()
        ),
        (
            &f.parent.head().weights_q24()[4..],
            &f.parent.head().bias_q24()[2..],
            f.parent.head().abstain_threshold_q24()
        )
    );
    let holdout = vec![
        sample(cold.head(), /*id*/ 10, [0, -Q / 2], vec![Q, 0])?,
        sample(cold.head(), /*id*/ 11, [0, Q / 2], vec![0, Q])?,
    ];
    let scored = fit.evaluate_holdout(cold.head(), &holdout)?;
    assert_eq!(
        (scored.rows, scored.target_values, scored.squared_error_q48),
        (2, 4, 13 * (Q as u128).pow(2) / 16)
    );
    for (row, xy) in holdout.iter().zip([[0, -Q / 2], [0, Q / 2]]) {
        let before = f
            .parent
            .head()
            .evaluate(&sample(f.parent.head(), /*id*/ 12, xy, vec![Q, 0])?.features)?;
        let after = cold.head().evaluate(&row.features)?;
        assert_eq!(
            (after.value_q24, after.uncertainty_q24, after.abstain),
            (before.value_q24, before.uncertainty_q24, before.abstain)
        );
    }
    assert!(matches!(
        whole.fit(cold.head(), &plan()),
        Err(CellHeadRidgeError::Binding)
    ));
    Ok(())
}

#[test]
fn same_parent_with_reordered_actions_or_changed_recipe_cannot_merge() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let mut left = f.stats(&training[..2])?;
    let before = left.clone();
    let mut ids = f.binding.spec.candidate_ids.clone();
    ids.reverse();
    let reordered = binding(&f.parent, ids)?; // Fully revalidated actual artifact, not a forged digest.
    let right = CellHeadActionOnlyStatisticsV1::from_samples(
        &reordered,
        &f.supervision,
        &f.scope,
        &f.parent,
        &training[2..],
    )?;
    assert_eq!(right.parent, left.parent);
    assert_ne!(right.context_digest(), left.context_digest());
    assert_eq!(left.merge(&right), Err(CellHeadRidgeError::Binding));
    assert_eq!(left, before);
    let mut recipe = f.supervision.clone();
    recipe.target_recipe_digest = Digest32::of_bytes(b"another-recipe");
    let right = CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &recipe,
        &f.scope,
        &f.parent,
        &training[2..],
    )?;
    assert_eq!(left.merge(&right), Err(CellHeadRidgeError::Binding));
    assert_eq!(left, before);
    let mut wrong = f.binding.clone();
    wrong.spec.source_profile_digest = Digest32::of_bytes(b"changed-without-rebinding");
    assert_eq!(
        CellHeadActionOnlyStatisticsV1::from_samples(
            &wrong,
            &f.supervision,
            &f.scope,
            &f.parent,
            &training
        ),
        Err(CellHeadRidgeError::Binding)
    );
    Ok(())
}

#[test]
fn invalid_labels_duplicate_events_and_overflow_preserve_original_statistics() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    for targets in [vec![0, 0], vec![Q, Q], vec![Q / 2, Q / 2], vec![Q, 0, 0]] {
        let mut bad = training.clone();
        bad[3].targets_q24 = targets;
        assert_eq!(f.stats(&bad), Err(CellHeadRidgeError::Samples));
    }
    let mut left = f.stats(&training[..2])?;
    let before = left.clone();
    assert_eq!(left.merge(&before), Err(CellHeadRidgeError::Samples));
    assert_eq!(left, before);
    let mut right = f.stats(&training[2..])?;
    right.gram_q48[0] = i128::MAX;
    assert_eq!(left.merge(&right), Err(CellHeadRidgeError::Numerical));
    assert_eq!(left, before);
    let full = (0..256)
        .map(|i| {
            let mut row = training[0].clone();
            row.row_id = Digest32::of_bytes(&(i + 1000_u64).to_be_bytes());
            row
        })
        .collect::<Vec<_>>();
    let mut saturated = f.stats(&full)?;
    let before = saturated.clone();
    assert_eq!(saturated.merge(&left), Err(CellHeadRidgeError::Samples));
    assert_eq!(saturated, before);
    Ok(())
}
