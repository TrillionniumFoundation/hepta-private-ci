use super::*;

fn q(n: i128, d: i128) -> Rat {
    Rat::new(n, d).unwrap()
}
fn rows(input: &[&[i128]]) -> Vec<Vec<Rat>> {
    input
        .iter()
        .map(|r| r.iter().map(|n| q(*n, 1)).collect())
        .collect()
}

#[test]
fn underdetermined_minimum_norm() {
    assert_eq!(
        solve_edit(&[], &rows(&[&[1, 1, 0]]), &rows(&[&[2]]), 3),
        Ok(Outcome::Admissible(AdmissibleEdit {
            delta: rows(&[&[1, 1, 0]]),
            guard_rank: 0,
            joint_rank: 1,
            free_dimensions_per_output: 2,
            squared_norm: q(2, 1),
        }))
    );
}

#[test]
fn contradiction_is_a_direct_witness() {
    let a = rows(&[&[1, 0], &[0, 1], &[2, 3]]);
    let Outcome::Incompatible(witness) = solve_edit(&a[..2], &a[2..], &rows(&[&[1]]), 2).unwrap()
    else {
        panic!("expected contradiction");
    };
    for j in 0..2 {
        let column = a.iter().map(|r| r[j]).collect::<Vec<_>>();
        assert_eq!(dot(&witness.coefficients, &column), Ok(Rat::ZERO));
    }
    assert_eq!(witness.target_contradiction, vec![witness.coefficients[2]]);
    assert_ne!(witness.target_contradiction, vec![Rat::ZERO]);
}

#[test]
fn near_guard_rank_is_exact() {
    let denominator = 1_000_000_000_000_000_000_i128;
    let guards = rows(&[&[1, 0]]);
    let keys = vec![vec![Rat::ONE, q(1, denominator)]];
    let Outcome::Admissible(result) = solve_edit(&guards, &keys, &rows(&[&[1]]), 2).unwrap() else {
        panic!("nonzero rational key direction must remain available");
    };
    assert_eq!(result.delta, rows(&[&[0, denominator]]));
    assert_eq!(result.squared_norm, q(denominator * denominator, 1));
}

#[test]
fn overflow_is_inconclusive_not_incompatible() {
    let huge = 10_i128.pow(20);
    let result = solve_edit(
        &rows(&[&[1, 0]]),
        &[vec![Rat::ONE, q(1, huge)]],
        &rows(&[&[1]]),
        2,
    );
    assert_eq!(result, Err(Error::NumericalRange));
}

#[test]
fn forged_rational_representation_is_rejected() {
    let bad = vec![vec![Rat {
        num: i128::MIN,
        den: 1,
    }]];
    assert_eq!(solve_edit(&[], &bad, &rows(&[&[1]]), 1), Err(Error::Shape));
    let noncanonical = vec![vec![Rat { num: 2, den: 2 }]];
    assert_eq!(
        solve_edit(&[], &noncanonical, &rows(&[&[1]]), 1),
        Err(Error::Shape)
    );
}

#[test]
fn cross_cancel_before_multiplication() {
    let large = i128::MAX - 1;
    assert_eq!(q(large, 3).mul(q(3, large)), Ok(Rat::ONE));
}

#[test]
fn full_guard_rank_allows_only_zero_change() {
    assert!(matches!(
        solve_edit(
            &rows(&[&[1, 0], &[0, 1]]),
            &rows(&[&[2, 3]]),
            &rows(&[&[0]]),
            2
        ),
        Ok(Outcome::Admissible(_))
    ));
    assert!(matches!(
        solve_edit(
            &rows(&[&[1, 0], &[0, 1]]),
            &rows(&[&[2, 3]]),
            &rows(&[&[1]]),
            2
        ),
        Ok(Outcome::Incompatible(_))
    ));
}

#[test]
fn parameter_norm_is_not_invariant_to_duplicate_features() {
    let Outcome::Admissible(base) = solve_edit(&[], &rows(&[&[1, 0]]), &rows(&[&[1]]), 2).unwrap()
    else {
        panic!()
    };
    let Outcome::Admissible(duplicate) =
        solve_edit(&[], &rows(&[&[1, 1, 0]]), &rows(&[&[1]]), 3).unwrap()
    else {
        panic!()
    };
    assert_eq!(base.squared_norm, Rat::ONE);
    assert_eq!(duplicate.squared_norm, q(1, 2));
    assert_eq!(base.joint_rank, duplicate.joint_rank);
    assert_eq!(
        duplicate.delta[0][0].add(duplicate.delta[0][1]),
        Ok(base.delta[0][0])
    );
}
