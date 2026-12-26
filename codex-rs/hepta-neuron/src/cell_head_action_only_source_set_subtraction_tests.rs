use super::*;
use pretty_assertions::assert_eq;

#[test]
fn every_source_subset_rebuilds_and_refits_identically_in_both_removal_orders() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let a = source(&f, &training[..2], "a")?;
    let b = source(&f, &training[2..], "b")?;
    let total = CellHeadActionOnlySourceSetV1::from_contributions(&[a, b])?;
    let before = total.clone();
    for mask in 1..1 << training.len() {
        let mut removed = Vec::new();
        let mut retained = Vec::new();
        for (name, offset) in [("a", 0), ("b", 2)] {
            let (deleted, kept): (Vec<_>, Vec<_>) = training[offset..offset + 2]
                .iter()
                .enumerate()
                .partition(|(index, _)| mask & (1 << (index + offset)) != 0);
            for (selected, target) in [(deleted, &mut removed), (kept, &mut retained)] {
                if !selected.is_empty() {
                    let samples = selected
                        .into_iter()
                        .map(|(_, row)| row.clone())
                        .collect::<Vec<_>>();
                    target.push(source(&f, &samples, name)?);
                }
            }
        }
        let rebuilt = if retained.is_empty() {
            None
        } else {
            Some(CellHeadActionOnlySourceSetV1::from_contributions(
                &retained,
            )?)
        };
        for order in [removed.clone(), removed.iter().rev().cloned().collect()] {
            let mut remainder = Some(total.clone());
            for contribution in &order {
                remainder = remainder
                    .ok_or("premature empty source set")?
                    .subtract(contribution)?;
            }
            assert_eq!(&remainder, &rebuilt);
            if let Some(remainder) = remainder {
                let rebuilt = rebuilt.as_ref().ok_or("missing rebuilt source set")?;
                assert_eq!(remainder.digest(), rebuilt.digest());
                assert_ne!(remainder.context_digest(), total.context_digest());
                let fit = remainder.fit(f.parent.head(), &plan())?;
                let refit = rebuilt.fit(f.parent.head(), &plan())?;
                assert_eq!(fit.artifact().to_bytes()?, refit.artifact().to_bytes()?);
                assert_eq!(
                    fit.receipt().fit.training_digest,
                    refit.receipt().fit.training_digest
                );
                assert_eq!(fit.receipt().fit.authority, AuthorityPosture::DENY_ALL);
                for contribution in &removed {
                    assert!(remainder.subtract(contribution).is_err());
                }
                let mut restored = remainder.contributions().to_vec();
                restored.extend_from_slice(&removed);
                assert_eq!(
                    CellHeadActionOnlySourceSetV1::from_contributions(&restored)?,
                    total
                );
            }
            assert_eq!(total, before);
        }
    }
    Ok(())
}

#[test]
fn subtraction_rejects_wrong_context_and_changed_rows_without_mutating_inputs() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let total = CellHeadActionOnlySourceSetV1::from_contributions(&[
        source(&f, &training[..2], "a")?,
        source(&f, &training[2..], "b")?,
    ])?;
    let before = total.clone();
    let mut changed_source = training[0].clone();
    changed_source.source_digest = Digest32::of_bytes(b"replacement-source");
    let mut changed_target = training[0].clone();
    changed_target.targets_q24 = vec![0, Q];
    let changed_features = sample(f.parent.head(), /*id*/ 0, [0, 0], vec![Q, 0])?;
    for row in [
        changed_source,
        changed_target,
        changed_features,
        training[2].clone(),
    ] {
        let contribution = source(&f, &[row], "a")?;
        let original = contribution.clone();
        assert_eq!(
            total.subtract(&contribution),
            Err(CellHeadRidgeError::Samples)
        );
        assert_eq!((&total, &contribution), (&before, &original));
    }
    let unknown = source(&f, &training[..1], "unknown")?;
    assert_eq!(total.subtract(&unknown), Err(CellHeadRidgeError::Binding));
    assert_eq!(total, before);
    Ok(())
}

#[test]
fn complete_source_removal_is_canonical_and_preserves_remaining_holdout_exclusion() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let a = source(&f, &training[..2], "a")?;
    let b = source(&f, &training[2..], "b")?;
    let total = CellHeadActionOnlySourceSetV1::from_contributions(&[a.clone(), b.clone()])?;
    let remainder = total.subtract(&a)?.ok_or("missing source b")?;
    let expected = CellHeadActionOnlySourceSetV1::from_contributions(std::slice::from_ref(&b))?;
    assert_eq!(remainder, expected);
    assert_eq!(
        remainder.source_contexts().collect::<Vec<_>>(),
        vec![&b.supervision]
    );
    assert_eq!(remainder.subtract(&a), Err(CellHeadRidgeError::Binding));
    let fit = remainder.fit(f.parent.head(), &plan())?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    let reused_input = sample(cold.head(), /*id*/ 92, [Q, Q], vec![0, Q])?;
    assert_eq!(
        fit.evaluate_holdout(cold.head(), &[reused_input]),
        Err(CellHeadRidgeError::SplitOverlap)
    );
    assert_eq!(remainder.subtract(&b)?, None);
    Ok(())
}

#[test]
fn maximum_source_set_can_remove_and_restore_each_full_source_without_drift() -> TestResult {
    let f = Fixture::new()?;
    let mut contributions = Vec::new();
    for source_index in 0..16 {
        let samples = (0..16)
            .map(|row| sample(f.parent.head(), 16 * source_index + row, [0, 0], vec![Q, 0]))
            .collect::<TestResult<Vec<_>>>()?;
        contributions.push(source(&f, &samples, &format!("source:{source_index}"))?);
    }
    let total = CellHeadActionOnlySourceSetV1::from_contributions(&contributions)?;
    let before = total.clone();
    for removed in &contributions {
        let remaining = total
            .subtract(removed)?
            .ok_or("missing remaining sources")?;
        let kept = contributions
            .iter()
            .filter(|source| *source != removed)
            .cloned()
            .collect::<Vec<_>>();
        assert_eq!(
            remaining,
            CellHeadActionOnlySourceSetV1::from_contributions(&kept)?
        );
        let mut restored = remaining.contributions().to_vec();
        restored.push(removed.clone());
        assert_eq!(
            CellHeadActionOnlySourceSetV1::from_contributions(&restored)?,
            total
        );
        assert_eq!(total, before);
    }
    Ok(())
}
