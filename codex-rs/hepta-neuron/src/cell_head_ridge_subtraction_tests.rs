use super::*;
use pretty_assertions::assert_eq;

#[test]
fn every_nonempty_remainder_matches_rebuilt_rows_and_fixed_prior_fit() -> TestResult {
    let head = parent(/*width*/ 2, /*generation*/ 1, b"encoder")?;
    let rows = [(-Q, -Q), (-Q, Q), (Q, -Q), (Q, Q)]
        .into_iter()
        .enumerate()
        .map(|(id, (x, y))| sample(&head, id, vec![x, y], vec![y + Q / 4, x / 2]))
        .collect::<TestResult<Vec<_>>>()?;
    let total = CellHeadRidgeStatisticsV1::from_samples(&head, &rows)?;
    let original = total.clone();
    for mask in 1..(1 << rows.len()) - 1 {
        let removed: Vec<_> = rows
            .iter()
            .enumerate()
            .filter(|(index, _)| mask & (1 << index) != 0)
            .map(|(_, row)| row.clone())
            .collect();
        let retained: Vec<_> = rows
            .iter()
            .enumerate()
            .filter(|(index, _)| mask & (1 << index) == 0)
            .map(|(_, row)| row.clone())
            .collect();
        let contribution = CellHeadRidgeStatisticsV1::from_samples(&head, &removed)?;
        let remainder = total
            .subtract(&contribution)?
            .ok_or("unexpected empty remainder")?;
        let rebuilt = CellHeadRidgeStatisticsV1::from_samples(&head, &retained)?;
        assert_eq!(
            (&remainder, remainder.digest()),
            (&rebuilt, rebuilt.digest())
        );
        let fit = remainder.fit(&head, &plan())?;
        let direct = rebuilt.fit(&head, &plan())?;
        assert_eq!(fit.artifact().to_bytes()?, direct.artifact().to_bytes()?);
        assert_eq!(fit.receipt().training_rows, retained.len());
        let mut certificate = remainder.certify_affine_gap(fit.artifact(), Q as u64)?;
        let mut rebuilt_certificate = rebuilt.certify_affine_gap(direct.artifact(), Q as u64)?;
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
fn subtraction_rejects_unknown_changed_parent_and_arithmetic_without_mutation() -> TestResult {
    let head = parent(/*width*/ 2, /*generation*/ 1, b"encoder")?;
    let rows = vec![
        sample(&head, /*id*/ 1, vec![-Q, Q], vec![Q, -Q])?,
        sample(&head, /*id*/ 2, vec![Q, Q], vec![Q, Q])?,
    ];
    let total = CellHeadRidgeStatisticsV1::from_samples(&head, &rows)?;
    let original = total.clone();
    let mut unknown = rows[1].clone();
    unknown.row_id = Digest32::of_bytes(b"unknown-event");
    let mut changed_source = rows[1].clone();
    changed_source.source_digest = Digest32::of_bytes(b"different-source");
    let mut changed_target = rows[1].clone();
    changed_target.targets_q24[0] = -Q;
    let changed_features = sample(&head, /*id*/ 2, vec![Q / 2, Q], vec![Q, Q])?;
    for row in [unknown, changed_source, changed_target, changed_features] {
        let contribution = CellHeadRidgeStatisticsV1::from_samples(&head, &[row])?;
        let before = contribution.clone();
        assert_eq!(
            total.subtract(&contribution),
            Err(CellHeadRidgeError::Samples)
        );
        assert_eq!((&total, &contribution), (&original, &before));
    }
    let next = parent(/*width*/ 2, /*generation*/ 2, b"encoder")?;
    let changed_parent = CellHeadRidgeStatisticsV1::from_samples(
        &next,
        &[sample(&next, /*id*/ 2, vec![Q, Q], vec![Q, Q])?],
    )?;
    assert_eq!(
        total.subtract(&changed_parent),
        Err(CellHeadRidgeError::Binding)
    );
    let contribution = CellHeadRidgeStatisticsV1::from_samples(&head, &rows[1..])?;
    let mut duplicate = contribution.clone();
    duplicate.rows.push(duplicate.rows[0].clone());
    assert_eq!(total.subtract(&duplicate), Err(CellHeadRidgeError::Samples));
    let mut full_mismatch = total.clone();
    full_mismatch.gram_q48[0] = i128::MIN;
    assert_eq!(
        total.subtract(&full_mismatch),
        Err(CellHeadRidgeError::Numerical)
    );
    for component in 0..2 {
        // Only private test access can violate the bounded constructor invariant.
        // Exercise both defensive checked-subtraction failure paths explicitly.
        let mut corrupted = total.clone();
        if component == 0 {
            corrupted.gram_q48[0] = i128::MIN;
        } else {
            corrupted.rhs_q48[0] = i128::MIN;
        }
        let before = corrupted.clone();
        assert_eq!(
            corrupted.subtract(&contribution),
            Err(CellHeadRidgeError::Numerical)
        );
        assert_eq!(corrupted, before);
    }
    assert_eq!(total, original);
    Ok(())
}
