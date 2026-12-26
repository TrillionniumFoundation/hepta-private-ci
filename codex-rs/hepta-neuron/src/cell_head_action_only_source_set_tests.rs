use super::*;
use pretty_assertions::assert_eq;

#[path = "cell_head_action_only_source_set_subtraction_tests.rs"]
mod subtraction;

fn source(
    f: &Fixture,
    rows: &[CellHeadFitSampleV1],
    suffix: &str,
) -> TestResult<CellHeadActionOnlyStatisticsV1> {
    let mut supervision = f.supervision.clone();
    supervision.source_scope.run_id = StableId::new(format!("source-run:{suffix}"))?;
    supervision.source_scope.principal_digest = Digest32::of_bytes(suffix.as_bytes());
    Ok(CellHeadActionOnlyStatisticsV1::from_samples(
        &f.binding,
        &supervision,
        &f.scope,
        &f.parent,
        rows,
    )?)
}

#[test]
fn different_source_scopes_pool_without_relabeling_or_relaxing_legacy_merge() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let a = source(&f, &training[..2], "a")?;
    let b = source(&f, &training[2..], "b")?;
    let mut legacy = a.clone();
    assert_eq!(legacy.merge(&b), Err(CellHeadRidgeError::Binding));
    assert_eq!(legacy, a);
    let set = CellHeadActionOnlySourceSetV1::from_contributions(&[a.clone(), b.clone()])?;
    let reverse = CellHeadActionOnlySourceSetV1::from_contributions(&[b.clone(), a.clone()])?;
    let reshards = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &training[3..], "b")?,
        source(&f, &training[..1], "a")?,
        source(&f, &training[2..3], "b")?,
        source(&f, &training[1..2], "a")?,
    ])?;
    assert_eq!((&set, &set), (&reverse, &reshards));
    assert_eq!(set.source_contexts().len(), 2);
    assert!(set.source_contexts().any(|s| *s == a.supervision));
    assert!(set.source_contexts().any(|s| *s == b.supervision));
    assert!(set.contributions().contains(&a));
    assert!(set.contributions().contains(&b));
    let fit = set.fit(f.parent.head(), &plan())?;
    let pooled = f.stats(&training)?.fit(f.parent.head(), &plan())?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    assert_eq!(cold.to_bytes()?, pooled.artifact().to_bytes()?);
    assert_eq!(
        (
            fit.receipt().profile,
            fit.receipt().fit.authority,
            fit.receipt().fit.training_rows
        ),
        (
            CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1,
            AuthorityPosture::DENY_ALL,
            4
        )
    );
    assert_ne!(
        fit.receipt().fit.plan_digest,
        pooled.receipt().fit.plan_digest
    );
    assert_ne!(
        fit.receipt().fit.training_digest,
        pooled.receipt().fit.training_digest
    );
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
    let holdout = sample(cold.head(), /*id*/ 81, [Q / 2, -Q / 2], vec![Q, 0])?;
    let output = cold.head().evaluate(&holdout.features)?;
    assert!(output.action_logits_q24[0] > output.action_logits_q24[1]);
    assert!(
        fit.evaluate_holdout(cold.head(), std::slice::from_ref(&holdout))
            .is_ok()
    );
    // All sources, including a non-first source, are excluded from heldout use.
    let reused_input = sample(cold.head(), /*id*/ 82, [Q, Q], vec![0, Q])?;
    assert!(fit.evaluate_holdout(cold.head(), &[reused_input]).is_err());
    let mut reused_id = holdout;
    reused_id.row_id = training[3].row_id;
    assert!(fit.evaluate_holdout(cold.head(), &[reused_id]).is_err());
    Ok(())
}

#[test]
fn source_row_assignment_and_new_turn_are_bound_even_when_numeric_moments_match() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let build = |a: &[CellHeadFitSampleV1], b: &[CellHeadFitSampleV1], name: &str| {
        CellHeadActionOnlySourceSetV1::from_contributions(&[
            source(&f, a, "a").unwrap(),
            source(&f, b, name).unwrap(),
        ])
    };
    let original = build(&training[..2], &training[2..], "b")?;
    let reassigned = build(&training[2..], &training[..2], "b")?;
    let new_turn = build(&training[..2], &training[2..], "b:new-turn")?;
    for changed in [&reassigned, &new_turn] {
        assert_ne!(original.context_digest(), changed.context_digest());
        assert_ne!(original.digest(), changed.digest());
        assert_eq!(
            original
                .fit(f.parent.head(), &plan())?
                .artifact()
                .to_bytes()?,
            changed
                .fit(f.parent.head(), &plan())?
                .artifact()
                .to_bytes()?
        );
    }
    Ok(())
}

#[test]
fn mixed_interpretations_and_consumer_scopes_reject_without_changing_contributions() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let a = source(&f, &training[..2], "a")?;
    for field in 0..5 {
        let mut supervision = f.supervision.clone();
        let mut scope = f.scope.clone();
        let mut binding = f.binding.clone();
        match field {
            0 => supervision.route_policy_digest = Digest32::of_bytes(b"different-route"),
            1 => supervision.action_semantics_digest = Digest32::of_bytes(b"different-actions"),
            2 => supervision.target_recipe_digest = Digest32::of_bytes(b"different-targets"),
            3 => scope.principal_digest = Digest32::of_bytes(b"different-consumer"),
            4 => {
                binding = super::binding(
                    &f.parent,
                    vec![StableId::new("right")?, StableId::new("left")?],
                )?
            }
            _ => unreachable!(),
        }
        let b = CellHeadActionOnlyStatisticsV1::from_samples(
            &binding,
            &supervision,
            &scope,
            &f.parent,
            &training[2..],
        )?;
        let contributions = [a.clone(), b];
        let before = contributions.clone();
        assert_eq!(
            CellHeadActionOnlySourceSetV1::from_contributions(&contributions),
            Err(CellHeadRidgeError::Binding)
        );
        assert_eq!(contributions, before);
    }
    Ok(())
}

#[test]
fn duplicate_events_reject_across_source_contexts() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let a = source(&f, &training[..2], "a")?;
    let mut duplicate = training[0].clone();
    duplicate.source_digest = Digest32::of_bytes(b"another-source-assertion");
    duplicate.targets_q24 = vec![0, Q];
    let b = source(&f, &[duplicate], "b")?;
    assert_eq!(
        CellHeadActionOnlySourceSetV1::from_contributions(&[a, b]),
        Err(CellHeadRidgeError::Samples)
    );
    Ok(())
}

#[test]
fn source_and_total_row_limits_are_independent() -> TestResult {
    let f = Fixture::new()?;
    let head = f.parent.head();
    let mut contributions = Vec::new();
    for i in 0..17 {
        let sample = sample(head, i, [0, 0], vec![Q, 0])?;
        contributions.push(source(&f, &[sample], &format!("source:{i}"))?);
    }
    assert!(CellHeadActionOnlySourceSetV1::from_contributions(&contributions[..16]).is_ok());
    assert_eq!(
        CellHeadActionOnlySourceSetV1::from_contributions(&contributions),
        Err(CellHeadRidgeError::Samples)
    );
    let rows = (0..256)
        .map(|i| sample(head, i, [0, 0], vec![Q, 0]))
        .collect::<TestResult<Vec<_>>>()?;
    let a = source(&f, &rows, "a")?;
    assert!(CellHeadActionOnlySourceSetV1::from_contributions(std::slice::from_ref(&a)).is_ok());
    let extra = source(&f, &[sample(head, /*id*/ 256, [0, 0], vec![Q, 0])?], "b")?;
    assert_eq!(
        CellHeadActionOnlySourceSetV1::from_contributions(&[a, extra]),
        Err(CellHeadRidgeError::Samples)
    );
    assert_eq!(
        CellHeadActionOnlySourceSetV1::from_contributions(&[]),
        Err(CellHeadRidgeError::Samples)
    );
    Ok(())
}

#[test]
fn source_set_fit_keeps_parent_and_exact_solver_budget_gates() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let set = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &training[..2], "a")?,
        source(&f, &training[2..], "b")?,
    ])?;
    let fit = set.fit(f.parent.head(), &plan())?;
    assert_eq!(
        set.fit(fit.artifact().head(), &plan()).map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    let mut exact = plan();
    exact.maximum_solver_payload_bytes = fit.receipt().fit.solver_payload_bytes_bound;
    exact.maximum_solver_multiply_adds = fit.receipt().fit.solver_multiply_adds;
    assert_eq!(
        set.fit(f.parent.head(), &exact)?.artifact().to_bytes()?,
        fit.artifact().to_bytes()?
    );
    let mut short = exact.clone();
    short.maximum_solver_payload_bytes -= 1;
    assert_eq!(
        set.fit(f.parent.head(), &short).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    short = exact;
    short.maximum_solver_multiply_adds -= 1;
    assert_eq!(
        set.fit(f.parent.head(), &short).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    Ok(())
}

#[test]
fn correct_pooled_fit_can_worsen_minority_source_loss() -> TestResult {
    let f = Fixture::new()?;
    let a_rows = (0..100)
        .map(|i| sample(f.parent.head(), i, [0, 0], vec![Q, 0]))
        .collect::<TestResult<Vec<_>>>()?;
    let b_rows = [sample(
        f.parent.head(),
        /*id*/ 100,
        [0, 0],
        vec![0, Q],
    )?];
    let set = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &a_rows, "majority")?,
        source(&f, &b_rows, "minority")?,
    ])?;
    let fit = set.fit(f.parent.head(), &plan())?;
    let before = f.parent.head().evaluate(&b_rows[0].features)?;
    let after_row = sample(fit.artifact().head(), /*id*/ 101, [0, 0], vec![0, Q])?;
    let after = fit.artifact().head().evaluate(&after_row.features)?;
    let loss = |output: &CellHeadOutputV1| {
        output
            .action_logits_q24
            .iter()
            .zip([0, Q])
            .map(|(prediction, target)| i128::from(*prediction - target).pow(2))
            .sum::<i128>()
    };
    assert!(loss(&after) > loss(&before));
    assert_eq!(fit.receipt().fit.authority, AuthorityPosture::DENY_ALL);
    Ok(())
}
