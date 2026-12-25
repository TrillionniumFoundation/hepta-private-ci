use super::*;
use pretty_assertions::assert_eq;

fn original_source<'a>(
    sources: &'a CellHeadActionOnlySourceSetV1,
    name: &str,
) -> TestResult<&'a CellHeadActionOnlyStatisticsV1> {
    sources
        .contributions()
        .iter()
        .zip(sources.source_contexts())
        .find_map(|(source, context)| {
            (context.source_scope.principal_digest == d(name)).then_some(source)
        })
        .ok_or_else(|| "missing original source".into())
}

fn groups(
    f: &ActionFixture,
    sources: &CellHeadActionOnlySourceSetV1,
) -> TestResult<Vec<CellHeadSourceRetentionGroupV1>> {
    Ok(vec![
        CellHeadSourceRetentionGroupV1::from_rows(
            original_source(sources, "a")?,
            &f.data.data.retention[..1],
        )?,
        CellHeadSourceRetentionGroupV1::from_rows(
            original_source(sources, "b")?,
            &f.data.data.retention[1..],
        )?,
    ])
}

fn strict<'a>(
    f: &'a ActionFixture,
    sources: &'a CellHeadActionOnlySourceSetV1,
    groups: &[CellHeadSourceRetentionGroupV1],
) -> Result<CellHeadUpdateLearnerV1<'a>, CellExecutionError> {
    CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
        &f.binding,
        &f.data.parent,
        &f.data.data,
        &f.data.plan,
        sources,
        groups,
    )
}

#[test]
fn strict_source_gate_rejects_reachable_aggregate_counterexample() -> TestResult {
    let mut f = fixture()?;
    replace_parent(
        &mut f,
        vec![-3 * Q / 4, 0, 3 * Q / 4, 0, 0, 0, 0, 0],
        vec![3 * Q / 4, Q / 4, 0, Q / 2],
    )?;
    let mut training = Vec::new();
    for i in 0..6 {
        let x = if i < 3 { -Q / 2 } else { Q / 2 };
        training.push(CellHeadFitSampleV1 {
            row_id: d(&format!("strict-train:{i}")),
            source_digest: d(&format!("strict-source-assertion:{i}")),
            features: projected(
                f.data.parent.head(),
                f.binding.head_generation,
                &[x, 0],
                &f.calls,
            )?,
            targets_q24: if i < 3 { vec![0, Q] } else { vec![Q, 0] },
        });
    }
    f.data.data.training = training;
    for (i, row) in f.data.data.retention.iter_mut().enumerate() {
        let x = if i == 0 { 0 } else { Q };
        row.parent_features = projected(
            f.data.parent.head(),
            f.binding.head_generation,
            &[x, 0],
            &f.calls,
        )?;
        row.candidate_features = projected(
            f.data.parent.head(),
            f.binding.head_generation.next()?,
            &[x, 0],
            &f.calls,
        )?;
        row.targets_q24 = vec![Q, 0];
    }
    f.data.plan.ridge.ridge = 2.0;
    f.data.plan.maximum_retention_error_increase_q48 = 0;
    f.data.plan.maximum_retention_output_delta_q24 = (9 * Q / 16) as u64;
    let sources = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &f.data.data.training[..3], "a")?,
        source(&f, &f.data.data.training[3..], "b")?,
    ])?;
    let groups = groups(&f, &sources)?;
    let mut aggregate = learner(&f, &sources)?;
    let request_aggregate = request(&f, &aggregate)?;
    assert!(matches!(
        aggregate.propose(&request_aggregate)?,
        CellUpdateOutcomeV1::Candidate(_)
    ));
    let candidate = aggregate
        .candidate_artifact()
        .ok_or("missing aggregate candidate")?;
    let mut losses = Vec::new();
    for row in &f.data.data.retention {
        let before = f.data.parent.head().evaluate(&row.parent_features)?;
        let after = candidate.head().evaluate(&row.candidate_features)?;
        assert_eq!(
            after.action_logits_q24.as_ref(),
            [9 * Q / 16, 7 * Q / 16].as_slice()
        );
        let loss = |values: &[i64]| {
            values
                .iter()
                .zip(&row.targets_q24)
                .map(|(p, t)| u128::from(p.abs_diff(*t)).pow(2))
                .sum::<u128>()
        };
        losses.push((
            loss(&before.action_logits_q24),
            loss(&after.action_logits_q24),
        ));
    }
    let q48 = (Q as u128).pow(2);
    assert_eq!(
        losses,
        vec![(q48 / 8, 49 * q48 / 128), (2 * q48, 49 * q48 / 128)]
    );
    let mut strict = strict(&f, &sources, &groups)?;
    let request = request(&f, &strict)?;
    assert_ne!(strict.dataset_digest(), aggregate.dataset_digest());
    assert_eq!(
        strict.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    let receipt = strict
        .attempt_receipt()
        .ok_or("missing strict rejection")?
        .clone();
    assert_eq!(
        (
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (2, 2)
    );
    assert!(strict.candidate_artifact().is_none());
    assert_eq!(strict.propose(&request), receipt.result);
    let mut changed = request.clone();
    changed.budget.maximum_steps += 1;
    assert_eq!(
        strict.propose(&changed),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(strict.attempt_receipt(), Some(&receipt));
    Ok(())
}

#[test]
fn strict_source_gate_preserves_canonical_identity_cold_output_and_replay() -> TestResult {
    let f = fixture()?;
    let sources = sources(&f)?;
    let groups = groups(&f, &sources)?;
    let reshards = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &f.data.data.training[3..], "b")?,
        source(&f, &f.data.data.training[..1], "a")?,
        source(&f, &f.data.data.training[2..3], "b")?,
        source(&f, &f.data.data.training[1..2], "a")?,
    ])?;
    let reversed = vec![groups[1].clone(), groups[0].clone()];
    let canonical = strict(&f, &reshards, &reversed)?;
    let mut strict = strict(&f, &sources, &groups)?;
    assert_eq!(
        (strict.dataset_digest(), strict.proposal_base_digest()),
        (canonical.dataset_digest(), canonical.proposal_base_digest())
    );
    let request = request(&f, &strict)?;
    let result = strict.propose(&request)?;
    let CellUpdateOutcomeV1::Candidate(candidate) = &result else {
        return Err("missing strict candidate".into());
    };
    assert_eq!(
        (candidate.authority, candidate.executed_steps),
        (AuthorityPosture::DENY_ALL, 123)
    );
    let bytes = strict
        .candidate_artifact()
        .ok_or("missing artifact")?
        .to_bytes()?;
    let cold = CellHeadArtifactV1::from_bytes(&bytes)?;
    for row in &f.data.data.retention {
        let before = f.data.parent.head().evaluate(&row.parent_features)?;
        let after = cold.head().evaluate(&row.candidate_features)?;
        assert_eq!(
            (before.value_q24, before.uncertainty_q24, before.abstain),
            (after.value_q24, after.uncertainty_q24, after.abstain)
        );
    }
    let receipt = strict.attempt_receipt().ok_or("missing attempt")?.clone();
    assert_eq!(
        (
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (2, 2)
    );
    assert_eq!(strict.propose(&request)?, result);
    assert_eq!(strict.attempt_receipt(), Some(&receipt));
    Ok(())
}

#[test]
fn strict_groups_reject_missing_unknown_duplicate_or_unassigned_rows() -> TestResult {
    let f = fixture()?;
    let sources = sources(&f)?;
    let groups = groups(&f, &sources)?;
    assert!(strict(&f, &sources, &groups[..1]).is_err());
    assert!(strict(&f, &sources, &[groups[0].clone(), groups[0].clone()]).is_err());
    assert!(
        CellHeadSourceRetentionGroupV1::from_rows(original_source(&sources, "a")?, &[]).is_err()
    );
    let unknown = source(&f, &f.data.data.training[..2], "unknown")?;
    let bad = CellHeadSourceRetentionGroupV1::from_rows(&unknown, &f.data.data.retention[..1])?;
    assert!(strict(&f, &sources, &[bad, groups[1].clone()]).is_err());
    let shard = source(&f, &f.data.data.training[..1], "a")?;
    let bad = CellHeadSourceRetentionGroupV1::from_rows(&shard, &f.data.data.retention[..1])?;
    assert!(strict(&f, &sources, &[bad, groups[1].clone()]).is_err());
    let duplicate = CellHeadSourceRetentionGroupV1::from_rows(
        original_source(&sources, "b")?,
        &f.data.data.retention[..1],
    )?;
    assert!(strict(&f, &sources, &[groups[0].clone(), duplicate]).is_err());
    let mut extra = f.data.data.retention[0].clone();
    extra.row_id = d("undeclared-retention");
    let unknown_row =
        CellHeadSourceRetentionGroupV1::from_rows(original_source(&sources, "a")?, &[extra])?;
    assert!(strict(&f, &sources, &[unknown_row, groups[1].clone()]).is_err());
    Ok(())
}

#[test]
fn strict_groups_bind_paired_features_targets_and_source_assertions() -> TestResult {
    for edit in 0..6 {
        let mut f = fixture()?;
        let sources = sources(&f)?;
        let groups = groups(&f, &sources)?;
        match edit {
            0 => f.data.data.retention[1].source_digest = d("other-retention-source"),
            1 => f.data.data.retention[1].targets_q24.swap(0, 1),
            2 => f.data.data.retention[1].row_id = d("other-retention-row"),
            3 => {
                f.data.data.retention[1].candidate_features = projected(
                    f.data.parent.head(),
                    f.binding.head_generation.next()?,
                    &[Q / 4, Q / 2],
                    &f.calls,
                )?
            }
            4 => {
                f.data.data.retention[1].parent_features = projected(
                    f.data.parent.head(),
                    f.binding.head_generation,
                    &[Q / 4, Q / 2],
                    &f.calls,
                )?
            }
            5 => {
                f.data.data.retention[1].candidate_features =
                    f.data.data.retention[1].parent_features.clone()
            }
            _ => unreachable!(),
        }
        assert!(matches!(
            strict(&f, &sources, &groups),
            Err(CellExecutionError::InvalidInput)
        ));
    }
    Ok(())
}

#[test]
fn strict_groups_reject_stale_withdrawal_and_cross_group_input_contamination() -> TestResult {
    let mut f = fixture()?;
    let original = sources(&f)?;
    let old_groups = groups(&f, &original)?;
    let removed = source(&f, &f.data.data.training[..1], "a")?;
    let remainder = original.subtract(&removed)?.ok_or("missing remainder")?;
    f.data.data.training.remove(0);
    assert!(strict(&f, &remainder, &old_groups).is_err());
    let renewed = groups(&f, &remainder)?;
    assert!(strict(&f, &remainder, &renewed).is_ok());
    for use_training in [false, true] {
        let mut f = fixture()?;
        let sources = sources(&f)?;
        let xy = if use_training {
            f.data.data.training[3]
                .features
                .feature_vector_q24()
                .to_vec()
        } else {
            f.data.data.retention[0]
                .parent_features
                .feature_vector_q24()
                .to_vec()
        };
        f.data.data.retention[1].parent_features = projected(
            f.data.parent.head(),
            f.binding.head_generation,
            &xy,
            &f.calls,
        )?;
        f.data.data.retention[1].candidate_features = projected(
            f.data.parent.head(),
            f.binding.head_generation.next()?,
            &xy,
            &f.calls,
        )?;
        let matching = groups(&f, &sources)?;
        assert!(strict(&f, &sources, &matching).is_err());
    }
    Ok(())
}

#[test]
fn strict_assignment_changes_identity_without_claiming_source_authentication() -> TestResult {
    let f = fixture()?;
    let sources = sources(&f)?;
    let original = groups(&f, &sources)?;
    let swapped = vec![
        CellHeadSourceRetentionGroupV1::from_rows(
            original_source(&sources, "a")?,
            &f.data.data.retention[1..],
        )?,
        CellHeadSourceRetentionGroupV1::from_rows(
            original_source(&sources, "b")?,
            &f.data.data.retention[..1],
        )?,
    ];
    let first = strict(&f, &sources, &original)?;
    let mut changed = strict(&f, &sources, &swapped)?;
    // The API binds a declaration; a live source owner must verify its truth.
    assert_ne!(first.dataset_digest(), changed.dataset_digest());
    assert_ne!(first.proposal_base_digest(), changed.proposal_base_digest());
    assert_eq!(
        changed.propose(&request(&f, &first)?),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(changed.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn strict_budget_accounts_for_group_work_without_repeating_head_evaluation() -> TestResult {
    let f = fixture()?;
    let sources = sources(&f)?;
    let groups = groups(&f, &sources)?;
    let aggregate = learner(&f, &sources)?;
    let mut strict = strict(&f, &sources, &groups)?;
    assert_eq!(
        (strict.steps_bound(), strict.working_bytes_bound()),
        (
            aggregate.steps_bound() + 6,
            aggregate.working_bytes_bound() + 768
        )
    );
    let mut exact = request(&f, &strict)?;
    exact.budget.maximum_steps = strict.steps_bound();
    exact.budget.maximum_working_bytes = strict.working_bytes_bound();
    let mut short = exact.clone();
    short.budget.maximum_steps -= 1;
    assert_eq!(
        strict.propose(&short),
        Err(CellExecutionError::InvalidInput)
    );
    short = exact.clone();
    short.budget.maximum_working_bytes -= 1;
    assert_eq!(
        strict.propose(&short),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(strict.attempt_receipt().is_none());
    assert!(matches!(
        strict.propose(&exact)?,
        CellUpdateOutcomeV1::Candidate(_)
    ));
    let receipt = strict.attempt_receipt().ok_or("missing attempt")?;
    assert_eq!(
        (
            receipt.parent_retention_evaluations_attempted,
            receipt.candidate_retention_evaluations_attempted
        ),
        (2, 2)
    );
    Ok(())
}
