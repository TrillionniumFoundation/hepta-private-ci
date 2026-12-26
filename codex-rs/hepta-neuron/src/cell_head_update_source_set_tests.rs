use super::*;
use pretty_assertions::assert_eq;

#[path = "cell_head_update_source_retention_tests.rs"]
mod source_retention;

fn source(
    f: &ActionFixture,
    rows: &[CellHeadFitSampleV1],
    suffix: &str,
) -> TestResult<CellHeadActionOnlyStatisticsV1> {
    let mut supervision = f.supervision.clone();
    supervision.source_scope.run_id = StableId::new(format!("source-run:{suffix}"))?;
    supervision.source_scope.principal_digest = Digest32::of_bytes(suffix.as_bytes());
    Ok(CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &supervision,
        &f.data.data.scope,
        &f.data.parent,
        rows,
    )?)
}

fn sources(f: &ActionFixture) -> TestResult<CellHeadActionOnlySourceSetV1> {
    Ok(CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(f, &f.data.data.training[..2], "a")?,
        source(f, &f.data.data.training[2..], "b")?,
    ])?)
}

fn learner<'a>(
    f: &'a ActionFixture,
    sources: &'a CellHeadActionOnlySourceSetV1,
) -> Result<CellHeadUpdateLearnerV1<'a>, CellExecutionError> {
    CellHeadUpdateLearnerV1::new_for_action_only_source_set(
        &f.binding,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
        sources,
    )
}

fn request(
    f: &ActionFixture,
    learner: &CellHeadUpdateLearnerV1<'_>,
) -> TestResult<CellUpdateRequestV1> {
    let mut request = f.data.request(learner)?;
    request.base_bundle_digest = learner.proposal_base_digest();
    Ok(request)
}

#[test]
fn source_union_proposes_cold_artifact_with_retention_and_exact_replay() -> TestResult {
    let mut f = fixture()?;
    let sources = sources(&f)?;
    f.data.plan.ridge.maximum_solver_multiply_adds = 85;
    let expected = sources.fit(f.data.parent.head(), &f.data.plan.ridge)?;
    let mut learner = learner(&f, &sources)?;
    assert_eq!(
        (learner.steps_bound(), learner.trainable_parameters().len()),
        (117, 6)
    );
    let request = request(&f, &learner)?;
    let calls = f.calls.load(Ordering::SeqCst);
    let result = learner.propose(&request)?;
    let CellUpdateOutcomeV1::Candidate(candidate) = &result else {
        return Err("expected source-set candidate".into());
    };
    let receipt = learner.attempt_receipt().ok_or("missing receipt")?.clone();
    assert_eq!(
        (
            candidate.executed_steps,
            candidate.authority,
            receipt.fit_attempted,
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted,
        ),
        (117, AuthorityPosture::DENY_ALL, true, 2, 2)
    );
    let artifact = learner.candidate_artifact().ok_or("missing artifact")?;
    let bytes = artifact.to_bytes()?;
    assert_eq!(bytes, expected.artifact().to_bytes()?);
    assert_eq!(
        (
            &artifact.head().weights_q24()[4..],
            &artifact.head().bias_q24()[2..],
            artifact.head().abstain_threshold_q24()
        ),
        (
            &f.data.parent.head().weights_q24()[4..],
            &f.data.parent.head().bias_q24()[2..],
            f.data.parent.head().abstain_threshold_q24()
        )
    );
    let mut spec = f.binding.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&bytes);
    let mut cold = FrozenCellActionHeadV1::from_bytes(
        &bytes,
        spec,
        SharedEncoderOwnerV1::new(
            artifact.head().encoder_digest(),
            artifact.head().generation(),
            Projection(f.calls.clone()),
        )?,
    )?;
    let input = vec![Q, Q / 2, 0, 0, 0];
    let output = cold
        .execute(&CellActionHeadRequestV1 {
            request_id: id("cold-source-set-head"),
            binding_digest: cold.binding().binding_digest,
            source_cell_id: f.supervision.source_scope.cell_id.clone(),
            source_evidence_digest: d("controlled-source-set-observation"),
            source_profile_digest: f.binding.spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_q24: input,
        })
        .outcome?;
    assert_eq!(
        output.action_logits_q24.as_ref(),
        [3 * Q / 8, Q / 8].as_slice()
    );
    assert_eq!(learner.propose(&request)?, result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    assert_eq!(f.calls.load(Ordering::SeqCst), calls + 1);
    Ok(())
}

#[test]
fn union_input_checks_reject_changed_rows_scope_binding_and_parent() -> TestResult {
    for change in 0..7 {
        let mut f = fixture()?;
        let sources = sources(&f)?;
        match change {
            0 => {
                f.data.data.training.pop();
            }
            1 => f.data.data.training[3].targets_q24.swap(0, 1),
            2 => f.data.data.training[3].source_digest = d("changed-event-source"),
            3 => {
                f.data.data.training[3].features = projected(
                    f.data.parent.head(),
                    f.binding.head_generation,
                    &[Q / 3, Q / 2],
                    &f.calls,
                )?;
            }
            4 => f.data.data.scope.run_id = id("changed-consumer-run"),
            5 => f.binding.binding_digest = d("changed-binding"),
            6 => {
                let weights = f.data.parent.head().weights_q24().to_vec();
                replace_parent(&mut f, weights, vec![Q, 0, Q / 7, Q / 2])?;
            }
            _ => unreachable!(),
        }
        assert!(matches!(
            learner(&f, &sources),
            Err(CellExecutionError::InvalidInput)
        ));
    }
    Ok(())
}

#[test]
fn union_withdrawal_requires_matching_dataset_while_retaining_other_contexts() -> TestResult {
    let mut f = fixture()?;
    let original = sources(&f)?;
    let removed = source(&f, &f.data.data.training[..1], "a")?;
    let remaining = original.subtract(&removed)?.ok_or("missing remainder")?;
    assert_eq!(remaining.source_contexts().len(), 2);
    assert!(learner(&f, &remaining).is_err());
    f.data.data.training.remove(0);
    assert!(learner(&f, &original).is_err());
    let expected = remaining.fit(f.data.parent.head(), &f.data.plan.ridge)?;
    let mut learner = learner(&f, &remaining)?;
    let request = request(&f, &learner)?;
    assert!(matches!(
        learner.propose(&request)?,
        CellUpdateOutcomeV1::Candidate(_)
    ));
    assert_eq!(
        learner
            .candidate_artifact()
            .ok_or("missing candidate")?
            .to_bytes()?,
        expected.artifact().to_bytes()?
    );
    Ok(())
}

#[test]
fn source_assignment_changes_proposal_identity_but_sharding_does_not() -> TestResult {
    let f = fixture()?;
    let original = sources(&f)?;
    let reordered = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &f.data.data.training[3..], "b")?,
        source(&f, &f.data.data.training[..1], "a")?,
        source(&f, &f.data.data.training[2..3], "b")?,
        source(&f, &f.data.data.training[1..2], "a")?,
    ])?;
    let reassigned = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &f.data.data.training[2..], "a")?,
        source(&f, &f.data.data.training[..2], "b")?,
    ])?;
    let mut original_learner = learner(&f, &original)?;
    let canonical = learner(&f, &reordered)?;
    let mut changed = learner(&f, &reassigned)?;
    assert_eq!(
        (
            original_learner.dataset_digest(),
            original_learner.proposal_base_digest()
        ),
        (canonical.dataset_digest(), canonical.proposal_base_digest())
    );
    assert_ne!(original_learner.dataset_digest(), changed.dataset_digest());
    assert_ne!(
        original_learner.proposal_base_digest(),
        changed.proposal_base_digest()
    );
    let original_request = request(&f, &original_learner)?;
    let changed_request = request(&f, &changed)?;
    assert_eq!(
        changed.propose(&original_request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(changed.attempt_receipt().is_none());
    original_learner.propose(&original_request)?;
    changed.propose(&changed_request)?;
    assert_eq!(
        original_learner
            .candidate_artifact()
            .ok_or("missing original")?
            .to_bytes()?,
        changed
            .candidate_artifact()
            .ok_or("missing reassigned")?
            .to_bytes()?
    );
    let single = source(&f, &f.data.data.training, "single")?;
    let single_set =
        CellHeadActionOnlySourceSetV1::from_contributions(std::slice::from_ref(&single))?;
    let set_learner = learner(&f, &single_set)?;
    let single_supervision = single_set
        .source_contexts()
        .next()
        .ok_or("missing source")?;
    let single_learner = CellHeadUpdateLearnerV1::new_for_action_only_statistics(
        &f.binding,
        single_supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
        &single,
    )?;
    assert_ne!(
        single_learner.dataset_digest(),
        set_learner.dataset_digest()
    );
    assert_ne!(
        single_learner.proposal_base_digest(),
        set_learner.proposal_base_digest()
    );
    Ok(())
}

#[test]
fn union_holdout_excludes_rows_and_inputs_from_nonfirst_source() -> TestResult {
    let mut f = fixture()?;
    let sources = sources(&f)?;
    let saved = f.data.data.retention[1].clone();
    f.data.data.retention[1].row_id = f.data.data.training[3].row_id;
    assert!(learner(&f, &sources).is_err());
    f.data.data.retention[1] = saved;
    let xy = f.data.data.training[3].features.feature_vector_q24();
    f.data.data.retention[1].parent_features = projected(
        f.data.parent.head(),
        f.binding.head_generation,
        xy,
        &f.calls,
    )?;
    f.data.data.retention[1].candidate_features = projected(
        f.data.parent.head(),
        f.binding.head_generation.next()?,
        xy,
        &f.calls,
    )?;
    assert!(learner(&f, &sources).is_err());
    Ok(())
}

#[test]
fn union_retention_failure_replays_and_rejects_changed_attempt() -> TestResult {
    let mut f = fixture()?;
    let weights = f.data.parent.head().weights_q24().to_vec();
    replace_parent(&mut f, weights, vec![2 * Q, Q, Q / 7, Q / 2])?;
    f.data.plan.ridge.ridge = 1.0;
    for row in &mut f.data.data.training {
        row.targets_q24 = vec![0, Q];
    }
    for row in &mut f.data.data.retention {
        row.targets_q24 = vec![Q, 0];
    }
    let sources = sources(&f)?;
    let mut learner = learner(&f, &sources)?;
    let request = request(&f, &learner)?;
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    let receipt = learner
        .attempt_receipt()
        .ok_or("missing failed attempt")?
        .clone();
    assert_eq!(
        (
            receipt.fit_attempted,
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (true, 1, 1)
    );
    let mut changed = request.clone();
    changed.budget.maximum_steps += 1;
    assert_eq!(
        learner.propose(&changed),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(learner.propose(&request), receipt.result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}

#[test]
fn union_solve_and_request_budgets_reject_before_attempt() -> TestResult {
    let mut f = fixture()?;
    let sources = sources(&f)?;
    f.data.plan.ridge.maximum_solver_multiply_adds = 84;
    assert!(matches!(
        learner(&f, &sources),
        Err(CellExecutionError::CapacityExceeded)
    ));
    f.data.plan.ridge.maximum_solver_multiply_adds = 85;
    let mut learner = learner(&f, &sources)?;
    let exact = request(&f, &learner)?;
    let mut short = exact.clone();
    short.budget.maximum_steps = learner.steps_bound() - 1;
    assert_eq!(
        learner.propose(&short),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.attempt_receipt().is_none());
    assert!(matches!(
        learner.propose(&exact)?,
        CellUpdateOutcomeV1::Candidate(_)
    ));
    Ok(())
}
