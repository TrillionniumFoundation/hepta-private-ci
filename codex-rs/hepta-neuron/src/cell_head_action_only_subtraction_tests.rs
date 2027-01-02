use super::*;
use pretty_assertions::assert_eq;

#[test]
fn every_action_remainder_rebuilds_identically_with_one_prior_and_frozen_channels() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let total = f.stats(&training)?;
    let original = total.clone();
    for mask in 1..(1 << training.len()) - 1 {
        let removed: Vec<_> = training
            .iter()
            .enumerate()
            .filter(|(index, _)| mask & (1 << index) != 0)
            .map(|(_, row)| row.clone())
            .collect();
        let retained: Vec<_> = training
            .iter()
            .enumerate()
            .filter(|(index, _)| mask & (1 << index) == 0)
            .map(|(_, row)| row.clone())
            .collect();
        let contribution = f.stats(&removed)?;
        let remainder = total
            .subtract(&contribution)?
            .ok_or("unexpected empty remainder")?;
        let rebuilt = f.stats(&retained)?;
        assert_eq!(
            (&remainder, remainder.digest()),
            (&rebuilt, rebuilt.digest())
        );
        let fit = remainder.fit(f.parent.head(), &plan())?;
        let direct = rebuilt.fit(f.parent.head(), &plan())?;
        assert_eq!(fit.artifact().to_bytes()?, direct.artifact().to_bytes()?);
        assert_eq!(fit.receipt().fit.training_rows, retained.len());
        let mut certificate = remainder.certify_affine_gap(fit.artifact(), 4 * Q as u64)?;
        let mut rebuilt_certificate =
            rebuilt.certify_affine_gap(direct.artifact(), 4 * Q as u64)?;
        certificate.certificate_elapsed_nanos = 0;
        rebuilt_certificate.certificate_elapsed_nanos = 0;
        assert_eq!(certificate, rebuilt_certificate);
        assert_eq!(
            remainder.subtract(&contribution),
            Err(CellHeadRidgeError::Samples)
        );
        assert_eq!(total, original);
    }
    assert_eq!(total.subtract(&original)?, None);
    assert_eq!(total, original);
    Ok(())
}

#[test]
fn action_subtraction_rechecks_context_and_complete_row_commitments() -> TestResult {
    let f = Fixture::new()?;
    let training = rows(f.parent.head())?;
    let total = f.stats(&training)?;
    let original = total.clone();
    let mut unknown = training[0].clone();
    unknown.row_id = Digest32::of_bytes(b"unseen-event");
    let mut changed_source = training[0].clone();
    changed_source.source_digest = Digest32::of_bytes(b"another-source");
    let mut changed_target = training[0].clone();
    changed_target.targets_q24 = vec![0, Q];
    let changed_features = sample(f.parent.head(), /*id*/ 0, [0, 0], vec![Q, 0])?;
    for row in [unknown, changed_source, changed_target, changed_features] {
        let contribution = f.stats(&[row])?;
        let before = contribution.clone();
        assert_eq!(
            total.subtract(&contribution),
            Err(CellHeadRidgeError::Samples)
        );
        assert_eq!((&total, &contribution), (&original, &before));
    }
    let mut ids = f.binding.spec.candidate_ids.clone();
    ids.reverse();
    let reordered = binding(&f.parent, ids)?;
    let mut recipe = f.supervision.clone();
    recipe.target_recipe_digest = Digest32::of_bytes(b"replacement-recipe");
    let mut scope = f.scope.clone();
    scope.run_id = StableId::new("other-run")?;
    for (binding, supervision, head_scope) in [
        (&reordered, &f.supervision, &f.scope),
        (&f.binding, &recipe, &f.scope),
        (&f.binding, &f.supervision, &scope),
    ] {
        let contribution = CellHeadActionOnlyStatisticsV1::from_samples(
            binding,
            supervision,
            head_scope,
            &f.parent,
            &training[..1],
        )?;
        assert_eq!(
            total.subtract(&contribution),
            Err(CellHeadRidgeError::Binding)
        );
        assert_eq!(total, original);
    }
    let mut corrupted = total;
    corrupted.gram_q48[0] = i128::MIN;
    let before = corrupted.clone();
    assert_eq!(
        corrupted.subtract(&f.stats(&training[..1])?),
        Err(CellHeadRidgeError::Numerical)
    );
    assert_eq!(corrupted, before);
    Ok(())
}
