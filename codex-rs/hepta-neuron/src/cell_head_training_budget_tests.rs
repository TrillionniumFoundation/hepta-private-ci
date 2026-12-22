use super::*;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn open_for(
    temp: &Temp,
    owners: CellHeadTrainingOwnerBindingV1,
) -> TestResult<CellHeadTrainingJournalV1<FileAnchorWitnessStore>> {
    let witness = FileAnchorWitnessStore::open(
        temp.file("bounded-witness")?,
        JournalScope {
            scope_digest: Digest32::of_bytes(&codec::owners_bytes(&owners)?),
            objective_digest: d("bounded-original-owner-fixture"),
        },
        Generation::new(1)?,
        /*max_records*/ 2,
    )?;
    Ok(CellHeadTrainingJournalV1::open(
        temp.file("training")?,
        witness,
        owners,
    )?)
}

struct SignedOffset;
impl SharedEncoderDriver for SignedOffset {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let values: Vec<_> = r
            .input_features_q24
            .iter()
            .map(|v| v - MAX_CELL_HEAD_Q24_V1)
            .collect();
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

/// Actual owner-produced batches, not fabricated persisted feature capabilities.
/// These controlled rows are only a byte-budget witness, without source grants.
fn large_numerical() -> TestResult<Numerical> {
    large_numerical_for_shape(63, 16)
}

pub(in crate::cell_head_training) fn large_numerical_for_shape(
    input_width: usize,
    action_width: usize,
) -> TestResult<Numerical> {
    let generation = Generation::new(1)?;
    let cell = id("large-budget-head");
    let space = d("bounded-signed-offset-feature-recipe");
    let weights = vec![0; (action_width + 2) * input_width];
    let mut bias = vec![0; action_width + 2];
    bias[action_width + 1] = Q / 2;
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        space,
        input_width,
        action_width,
        &weights,
        &bias,
        Q,
    );
    let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell.clone(),
        generation,
        space,
        digest,
        input_width,
        action_width,
        weights,
        bias,
        Q,
    )?);
    let bytes = parent.to_bytes()?;
    let head = FrozenCellActionHeadV1::from_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: d("controlled-large-source"),
            source_input_width: input_width,
            candidate_ids: (0..action_width)
                .map(|i| id(&format!("action-{i}")))
                .collect(),
        },
        SharedEncoderOwnerV1::new(space, generation, SignedOffset)?,
    )?;
    let binding = head.binding().clone();
    let mut before = SharedEncoderOwnerV1::new(space, generation, SignedOffset)?;
    let mut after = SharedEncoderOwnerV1::new(space, generation.next()?, SignedOffset)?;
    let mut training = Vec::new();
    let mut retention = Vec::new();
    for index in 0..512 {
        let mut values = vec![0; input_width];
        values[0] = index;
        let mut request = SharedEncoderRequestV1 {
            request_id: id(&format!("large-feature-{index}")),
            generation,
            encoder_digest: space,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        };
        let features = before.encode_for_cells(&request, std::slice::from_ref(&cell))?;
        let mut targets = vec![0; action_width];
        targets[index as usize % action_width] = Q;
        let row_id = d(&format!("large-row-{index}"));
        if index < 256 {
            training.push(CellHeadFitSampleV1 {
                row_id,
                source_digest: d("controlled-budget-observation"),
                features,
                targets_q24: targets,
            });
        } else {
            request.generation = generation.next()?;
            retention.push(CellHeadRetentionSampleV1 {
                row_id,
                source_digest: d("controlled-budget-holdout"),
                parent_features: features,
                candidate_features: after
                    .encode_for_cells(&request, std::slice::from_ref(&cell))?,
                targets_q24: targets,
            });
        }
    }
    let mut head_scope = scope("large-budget-run");
    head_scope.cell_id = cell;
    Ok(Numerical {
        parent,
        binding,
        supervision: CellActionHeadTrainingSpecV1 {
            source_scope: scope("large-budget-source"),
            route_policy_digest: d("large-budget-route"),
            action_semantics_digest: d("ordered-sixteen-actions"),
            target_recipe_digest: d("explicit-budget-only-onehot"),
        },
        data: CellHeadUpdateDatasetV1 {
            scope: head_scope,
            source_frontier: d("frontier"),
            source_receipt_digest: d("controlled-budget-data-no-live-grant"),
            credit_profile_digest: d("budget-test-no-credit"),
            training,
            anchors: Vec::new(),
            retention,
        },
        plan: CellHeadUpdatePlanV1 {
            objective: CellHeadUpdateObjectiveV1::Ridge,
            ridge: CellHeadRidgePlanV1 {
                ridge: 4.0,
                maximum_parameter_delta_q24: 8 * Q,
                maximum_solver_payload_bytes: 1_048_576,
                maximum_solver_multiply_adds: 100_000_000,
            },
            maximum_retention_error_increase_q48: 0,
            maximum_retention_output_delta_q24: 8 * Q as u64,
        },
    })
}

#[test]
fn large_actual_material_uses_an_independent_owner_limit_and_one_less_refuses() -> TestResult {
    let numerical = large_numerical()?;
    let learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    assert_eq!(
        (
            learner.trainable_parameters().len(),
            learner.working_bytes_bound()
        ),
        (1024, 608_256)
    );
    assert!(learner.dataset_bytes() > learner.working_bytes_bound());
    let temp = Temp::new()?;
    let mut exact = owners();
    exact.budget.maximum_observation_bytes = learner.dataset_bytes();
    let mut journal = open_for(&temp, exact.clone())?;
    let before = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    assert_eq!(
        preview.inputs().dataset_observations.len() as u64,
        learner.dataset_bytes()
    );
    assert!(
        preview.inputs().dataset_observations.capacity() as u64
            <= exact.budget.maximum_observation_bytes
    );
    codec::validate_inputs(&exact, preview.inputs())?;
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        before
    );
    assert!(learner.attempt_receipt().is_none());
    let small_temp = Temp::new()?;
    let mut short = exact;
    short.budget.maximum_observation_bytes -= 1;
    let mut short_journal = open_for(&small_temp, short.clone())?;
    assert_eq!(
        short_journal.preview(&learner, &request, numerical.context()),
        Err(E::CapacityExceeded)
    );
    let mut cold_inputs = preview.inputs().clone();
    cold_inputs.owner_budget = short.budget;
    assert_eq!(
        codec::validate_inputs(&short, &cold_inputs),
        Err(E::CapacityExceeded)
    );
    assert_eq!(
        short_journal.readback(&request)?,
        CellHeadTrainingStatusV1::Empty
    );
    Ok(())
}

#[test]
fn raw_owner_refuses_changed_context_and_all_moments_profiles() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, _) = numerical(&temp, "candidate")?;
    let raw = numerical.learner()?;
    let request = numerical.request(&raw)?;
    let mut journal = temp.open()?;
    let mut context = numerical.supervision.clone();
    context.source_scope.principal_digest = d("relabelled-source");
    assert!(
        journal
            .preview(
                &raw,
                &request,
                CellHeadTrainingContextV1 {
                    binding: &numerical.binding,
                    supervision: &context
                }
            )
            .is_err()
    );
    let mut binding = numerical.binding.clone();
    binding.spec.source_profile_digest = d("different-input-interpretation");
    assert!(
        journal
            .preview(
                &raw,
                &request,
                CellHeadTrainingContextV1 {
                    binding: &binding,
                    supervision: &numerical.supervision
                }
            )
            .is_err()
    );
    let statistics = CellHeadActionOnlyStatisticsV1::from_samples(
        &numerical.binding,
        &numerical.supervision,
        &numerical.data.scope,
        &numerical.parent,
        &numerical.data.training,
    )?;
    let single = CellHeadUpdateLearnerV1::new_for_action_only_statistics(
        &numerical.binding,
        &numerical.supervision,
        &numerical.parent,
        &numerical.data,
        &numerical.plan,
        &statistics,
    )?;
    let sources = CellHeadActionOnlySourceSetV1::from_contributions(&[statistics.clone()])?;
    let union = CellHeadUpdateLearnerV1::new_for_action_only_source_set(
        &numerical.binding,
        &numerical.parent,
        &numerical.data,
        &numerical.plan,
        &sources,
    )?;
    let groups = vec![CellHeadSourceRetentionGroupV1::from_rows(
        &sources.contributions()[0],
        &numerical.data.retention,
    )?];
    let strict = CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
        &numerical.binding,
        &numerical.parent,
        &numerical.data,
        &numerical.plan,
        &sources,
        &groups,
    )?;
    for learner in [&single, &union, &strict] {
        assert!(matches!(
            journal.preview(learner, &numerical.request(learner)?, numerical.context()),
            Err(E::Learner(CellExecutionError::InvalidInput))
        ));
        assert!(learner.attempt_receipt().is_none());
    }
    let preview = journal.preview(&raw, &request, numerical.context())?;
    let mut forged = preview.inputs().clone();
    let mut material: serde_json::Value = serde_json::from_slice(&forged.dataset_observations)?;
    material[0] = serde_json::Value::String(
        "hepta.cell.action-only-onehot.source-set-update-dataset.v1".to_owned(),
    );
    forged.dataset_observations = serde_json::to_vec(&material)?;
    forged.request.dataset_bytes = forged.dataset_observations.len() as u64;
    forged.request.budget.maximum_dataset_bytes = forged.request.dataset_bytes;
    forged.request.dataset_digest = Digest32::of_bytes(&forged.dataset_observations);
    assert_eq!(
        codec::validate_inputs(&owners(), &forged),
        Err(E::ContextMismatch)
    );
    assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    Ok(())
}

#[test]
fn owner_budget_and_version_are_bound_and_frames_reject_one_less() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    let mut changed = owners();
    changed.budget.maximum_observation_bytes -= 1;
    let mut other_inputs = preview.inputs().clone();
    other_inputs.owner_budget = changed.budget;
    assert_ne!(
        codec::use_digest(&changed, &other_inputs)?,
        preview.digest()
    );
    let completion = journal
        .admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?
        .run()?;
    let encoded = completion::encode(&completion, owners().budget.maximum_frame_payload_bytes)?;
    assert_eq!(
        completion::encode(&completion, encoded.len() as u64 - 1),
        Err(E::CapacityExceeded)
    );
    assert_eq!(
        completion::encode(&completion, encoded.len() as u64)?,
        encoded
    );
    let CellHeadTrainingStatusV1::Completed { admission, .. } = journal.readback(&request)? else {
        return Err("missing admission".into());
    };
    let admission_bytes = codec::encode_admission(&admission)?;
    let mut short = owners();
    short.budget.maximum_frame_payload_bytes = admission_bytes.len() as u64 - 1;
    assert_eq!(
        codec::decode_admission(&admission_bytes, &short),
        Err(E::CapacityExceeded)
    );
    let original = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    drop(journal);
    assert!(matches!(
        CellHeadTrainingJournalV1::open(temp.file("training")?, temp.witness()?, changed),
        Err(E::ContextMismatch)
    ));
    let mut legacy = original;
    legacy[..8].copy_from_slice(b"HPTCTJ01");
    temp.write("training", &legacy)?;
    assert!(temp.open().is_err());
    assert_eq!(fs::read(temp.0.join("training"))?, legacy);
    Ok(())
}
