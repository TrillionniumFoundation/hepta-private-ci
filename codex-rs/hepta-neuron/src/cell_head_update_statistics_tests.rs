use super::*;
use pretty_assertions::assert_eq;

fn stats(
    f: &ActionFixture,
    rows: &[CellHeadFitSampleV1],
) -> TestResult<CellHeadActionOnlyStatisticsV1> {
    Ok(CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &f.supervision,
        &f.data.data.scope,
        &f.data.parent,
        rows,
    )?)
}

fn learner<'a>(
    f: &'a ActionFixture,
    statistics: &'a CellHeadActionOnlyStatisticsV1,
) -> Result<CellHeadUpdateLearnerV1<'a>, CellExecutionError> {
    CellHeadUpdateLearnerV1::new_for_action_only_statistics(
        &f.binding,
        &f.supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
        statistics,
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
fn merged_moments_propose_with_solver_only_budget_and_exact_replay() -> TestResult {
    let mut f = fixture()?;
    let whole = stats(&f, &f.data.data.training)?;
    let mut merged = stats(&f, &f.data.data.training[..2])?;
    merged.merge(&stats(&f, &f.data.data.training[2..])?)?;
    // 85 solve terms; earlier accumulation's 60 terms are explicitly outside
    // proposal cost. The old per-row path still requires all 145 terms.
    f.data.plan.ridge.maximum_solver_multiply_adds = 85;
    let fresh = whole.fit(f.data.parent.head(), &f.data.plan.ridge)?;
    assert!(matches!(
        CellHeadUpdateLearnerV1::new_for_action_only(
            &f.binding,
            &f.supervision,
            &f.data.parent,
            &f.data.data,
            &f.data.plan,
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    let mut learner = learner(&f, &merged)?;
    assert_eq!(learner.steps_bound(), 117);
    let request = request(&f, &learner)?;
    let calls = f.calls.load(Ordering::SeqCst);
    let result = learner.propose(&request)?;
    let CellUpdateOutcomeV1::Candidate(candidate) = &result else {
        return Err("expected moments-backed candidate".into());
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
    assert_eq!(
        learner
            .candidate_artifact()
            .ok_or("missing artifact")?
            .to_bytes()?,
        fresh.artifact().to_bytes()?
    );
    assert_eq!(learner.propose(&request)?, result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    assert_eq!(f.calls.load(Ordering::SeqCst), calls);
    Ok(())
}

#[test]
fn moments_binding_refuses_changed_content_context_and_withdrawn_rows() -> TestResult {
    let mut f = fixture()?;
    let whole = stats(&f, &f.data.data.training)?;
    let removed = stats(&f, &f.data.data.training[..1])?;
    let remainder = whole.subtract(&removed)?.ok_or("missing remainder")?;
    assert!(learner(&f, &remainder).is_err());
    let row = f.data.data.training.remove(0);
    assert!(learner(&f, &whole).is_err());
    assert!(learner(&f, &remainder).is_ok());
    f.data.data.training.insert(0, row);
    let original = f.data.data.training[0].clone();
    f.data.data.training[0].targets_q24.swap(0, 1);
    assert!(learner(&f, &whole).is_err());
    f.data.data.training[0] = original.clone();
    f.data.data.training[0].source_digest = d("another-source-same-event");
    assert!(learner(&f, &whole).is_err());
    f.data.data.training[0] = original;
    f.data.data.training.reverse();
    assert!(learner(&f, &whole).is_ok());
    f.supervision.target_recipe_digest = d("other-one-hot-recipe");
    assert!(learner(&f, &whole).is_err());
    Ok(())
}

#[test]
fn withdrawn_source_set_remainder_uses_original_single_source_update_binding() -> TestResult {
    let mut f = fixture()?;
    let retained = stats(&f, &f.data.data.training[..2])?;
    let mut other_supervision = f.supervision.clone();
    other_supervision.source_scope.run_id = StableId::new("other-source-run")?;
    other_supervision.source_scope.principal_digest = d("other-source-principal");
    let removed = crate::CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &other_supervision,
        &f.data.data.scope,
        &f.data.parent,
        &f.data.data.training[2..],
    )?;
    let set = crate::CellHeadActionOnlySourceSetV1::from_contributions(&[
        retained.clone(),
        removed.clone(),
    ])?;
    let remaining = set.subtract(&removed)?.ok_or("missing retained source")?;
    assert_eq!(remaining.contributions(), &[retained]);
    let statistics = &remaining.contributions()[0];
    // The old admitted data still contains withdrawn rows and must be refused.
    assert!(learner(&f, statistics).is_err());
    f.data.data.training.truncate(/*len*/ 2);
    let expected = remaining.fit(f.data.parent.head(), &f.data.plan.ridge)?;
    let mut learner = learner(&f, statistics)?;
    let request = request(&f, &learner)?;
    let result = learner.propose(&request)?;
    assert!(matches!(result, CellUpdateOutcomeV1::Candidate(_)));
    assert_eq!(
        learner
            .candidate_artifact()
            .ok_or("missing candidate")?
            .to_bytes()?,
        expected.artifact().to_bytes()?
    );
    let receipt = learner.attempt_receipt().ok_or("missing attempt")?.clone();
    assert_eq!(learner.propose(&request)?, result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    Ok(())
}

#[test]
fn moments_proposal_domain_is_separate_and_replays_only_exact_request() -> TestResult {
    let f = fixture()?;
    let statistics = stats(&f, &f.data.data.training)?;
    let mut per_row = CellHeadUpdateLearnerV1::new_for_action_only(
        &f.binding,
        &f.supervision,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
    )?;
    let mut moments = learner(&f, &statistics)?;
    assert_ne!(moments.dataset_digest(), per_row.dataset_digest());
    assert_ne!(
        moments.proposal_base_digest(),
        per_row.proposal_base_digest()
    );
    let per_row_request = request(&f, &per_row)?;
    let moments_request = request(&f, &moments)?;
    assert_eq!(
        moments.propose(&per_row_request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(moments.attempt_receipt().is_none());
    assert_eq!(
        per_row.propose(&moments_request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(per_row.attempt_receipt().is_none());
    let result = moments.propose(&moments_request)?;
    let receipt = moments.attempt_receipt().ok_or("missing receipt")?.clone();
    let mut retry = moments_request.clone();
    retry.budget.maximum_steps += 1;
    assert_eq!(
        moments.propose(&retry),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(moments.propose(&moments_request)?, result);
    assert_eq!(moments.attempt_receipt(), Some(&receipt));
    Ok(())
}

#[test]
fn moments_retention_failure_is_retained_without_refitting() -> TestResult {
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
    let statistics = stats(&f, &f.data.data.training)?;
    let mut learner = learner(&f, &statistics)?;
    let request = request(&f, &learner)?;
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    let receipt = learner.attempt_receipt().ok_or("missing failure")?.clone();
    assert_eq!(
        (
            receipt.fit_attempted,
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted,
        ),
        (true, 1, 1)
    );
    assert_eq!(learner.propose(&request), receipt.result);
    assert_eq!(learner.attempt_receipt(), Some(&receipt));
    assert!(learner.candidate_artifact().is_none());
    Ok(())
}
