use pretty_assertions::assert_eq;

use super::*;

fn uint_from_u128(mut value: u128) -> Uint {
    let mut result = Uint::zero();
    for word in result.words.iter_mut().take(4) {
        *word = value as u32;
        value >>= 32;
    }
    result
}

fn uint_as_u128(value: &Uint) -> u128 {
    assert!(value.words[4..].iter().all(|word| *word == 0));
    value.words[..4]
        .iter()
        .rev()
        .fold(0_u128, |result, word| (result << 32) | u128::from(*word))
}

fn next_random(state: &mut u64) -> u64 {
    *state = state
        .wrapping_mul(6_364_136_223_846_793_005)
        .wrapping_add(1_442_695_040_888_963_407);
    *state
}

/// Independent exact trace/Newton oracle, used only on small bounded fixtures.
fn exact_newton_coefficients(width: usize, gram: &[i128]) -> Vec<i128> {
    let mut power = vec![0_i128; width * width];
    for index in 0..width {
        power[index * width + index] = 1;
    }
    let mut traces = vec![0_i128];
    let mut elementary = vec![1_i128];
    for order in 1..=width {
        let mut next = vec![0_i128; width * width];
        for row in 0..width {
            for col in 0..width {
                next[row * width + col] = (0..width)
                    .map(|inner| power[row * width + inner] * gram[inner * width + col])
                    .sum();
            }
        }
        power = next;
        traces.push((0..width).map(|index| power[index * width + index]).sum());
        let numerator: i128 = (1..=order)
            .map(|index| {
                let sign = if index % 2 == 1 { 1 } else { -1 };
                sign * elementary[order - index] * traces[index]
            })
            .sum();
        assert_eq!(numerator % order as i128, 0);
        elementary.push(numerator / order as i128);
    }
    elementary.into_iter().rev().collect()
}

fn principal_minor_psd3(gram: &[i128]) -> bool {
    let [a, b, c, _, d, e, _, _, f] = gram else {
        panic!("three by three matrix required");
    };
    let determinant = a * (d * f - e * e) - b * (b * f - c * e) + c * (b * e - c * d);
    [
        *a,
        *d,
        *f,
        a * d - b * b,
        a * f - c * c,
        d * f - e * e,
        determinant,
    ]
    .iter()
    .all(|value| *value >= 0)
}

#[test]
fn fixed_uint_operations_match_u128_and_detect_capacity() {
    let mut state = 663_019_u64;
    for _ in 0..200 {
        let left = (u128::from(next_random(&mut state)) << 32)
            | u128::from(next_random(&mut state) as u32);
        let right = u128::from(next_random(&mut state));
        let factor = next_random(&mut state) as u32;
        let mut result = uint_from_u128(left);
        result
            .add_mul_small(&uint_from_u128(right), factor)
            .unwrap();
        assert_eq!(uint_as_u128(&result), left + right * u128::from(factor));
        let mut product = uint_from_u128(left);
        product.mul_small(factor).unwrap();
        assert_eq!(uint_as_u128(&product), left * u128::from(factor));
        for divisor in [2_u32, 3, 5, 65_537, primes::PRIMES[0], u32::MAX] {
            assert_eq!(
                result.mod_small(divisor),
                (uint_as_u128(&result) % u128::from(divisor)) as u32
            );
        }
        assert_eq!(uint_as_u128(&result.halved()), uint_as_u128(&result) / 2);
    }
    let maximum = Uint {
        words: [u32::MAX; INTEGER_WORDS],
    };
    assert_eq!(
        maximum.clone().mul_small(2),
        Err(HeadCharpolyPsdMathErrorV1::WordCapacity)
    );
    assert_eq!(
        maximum.clone().add_mul_small(&Uint::one(), 1),
        Err(HeadCharpolyPsdMathErrorV1::WordCapacity)
    );
    let mut zero = Uint::zero();
    zero.add_mul_small(&maximum, 0).unwrap();
    assert!(zero.is_zero());
}

#[test]
fn fixed_uint_comparison_and_halving_cross_every_limb() {
    let mut prefix = Uint::zero();
    for bit in 0..(32 * INTEGER_WORDS) as u32 {
        let power = Uint::power_of_two(bit).unwrap();
        assert_eq!(power.bit_length(), bit + 1);
        assert_eq!(power.compare(&prefix), Ordering::Greater);
        if bit == 0 {
            assert!(power.halved().is_zero());
        } else {
            assert_eq!(power.halved(), Uint::power_of_two(bit - 1).unwrap());
        }
        prefix.add_mul_small(&power, 1).unwrap();
        assert_eq!(prefix.bit_length(), bit + 1);
    }
    assert_eq!(prefix.words, [u32::MAX; INTEGER_WORDS]);
    assert_eq!(
        Uint::power_of_two((32 * INTEGER_WORDS) as u32),
        Err(HeadCharpolyPsdMathErrorV1::WordCapacity)
    );
}

#[test]
fn signed_reconstruction_checks_strict_height_monic_and_modulus() {
    use HeadCharpolyPsdMathErrorV1 as E;
    let modulus = uint_from_u128(101);
    let polynomial = |constant| vec![uint_from_u128(constant), Uint::one()];
    assert_eq!(
        validate_reconstruction(1, &polynomial(15), &modulus, 4),
        Ok(1)
    );
    assert_eq!(
        validate_reconstruction(1, &polynomial(0), &modulus, 4),
        Ok(0)
    );
    assert_eq!(
        validate_reconstruction(1, &polynomial(16), &modulus, 4),
        Err(E::CoefficientBound)
    );
    assert_eq!(
        validate_reconstruction(1, &polynomial(85), &modulus, 4),
        Err(E::CoefficientBound)
    );
    assert_eq!(
        validate_reconstruction(1, &polynomial(86), &modulus, 4),
        Err(E::NegativeCoefficient { degree: 0 })
    );
    assert_eq!(
        validate_reconstruction(1, &polynomial(101), &modulus, 4),
        Err(E::ArithmeticInvariant)
    );
    assert_eq!(
        validate_reconstruction(1, &[Uint::zero(), Uint::zero()], &modulus, 4),
        Err(E::LeadingCoefficient)
    );
    assert_eq!(
        validate_reconstruction(1, &polynomial(1), &uint_from_u128(32), 4),
        Err(E::InsufficientModulus)
    );
}

#[test]
fn all_15625_symmetric_three_by_three_matrices_match_independent_oracles() {
    for mut encoded in 0..15_625 {
        let mut values = [0_i128; 6];
        for value in &mut values {
            *value = encoded % 5 - 2;
            encoded /= 5;
        }
        let [a, b, c, d, e, f] = values;
        let gram = [a, b, c, b, d, e, c, e, f];
        let expected = exact_newton_coefficients(3, &gram);
        let prime = u64::from(primes::PRIMES[0]);
        assert_eq!(
            charpoly_plus_mod(3, &gram, prime),
            expected
                .iter()
                .map(|value| value.rem_euclid(i128::from(prime)) as u64)
                .collect::<Vec<_>>(),
            "{gram:?}"
        );
        let psd = principal_minor_psd3(&gram);
        match verify_charpoly_psd(3, &gram) {
            Ok(check) => {
                assert!(psd, "{gram:?}");
                let nullity = expected.iter().position(|value| *value != 0).unwrap();
                assert_eq!(check.rank, 3 - nullity, "{gram:?}");
            }
            Err(HeadCharpolyPsdMathErrorV1::NegativeCoefficient { .. }) => {
                assert!(!psd, "{gram:?}")
            }
            Err(other) => panic!("unexpected result {other:?} for {gram:?}"),
        }
    }
}

#[test]
fn hessenberg_similarity_matches_newton_on_nonsymmetric_matrices_and_small_primes() {
    let mut state = 663_019_u64;
    for width in 1..=6 {
        for _ in 0..20 {
            let gram: Vec<i128> = (0..width * width)
                .map(|_| i128::from(next_random(&mut state) % 9) - 4)
                .collect();
            let expected = exact_newton_coefficients(width, &gram);
            for prime in [2_u64, 3, 5, 7, u64::from(primes::PRIMES[0])] {
                assert_eq!(
                    charpoly_plus_mod(width, &gram, prime),
                    expected
                        .iter()
                        .map(|value| value.rem_euclid(i128::from(prime)) as u64)
                        .collect::<Vec<_>>(),
                    "width={width}, prime={prime}, gram={gram:?}"
                );
            }
        }
    }
}

#[test]
fn explicit_similarity_swaps_and_zero_subdiagonals() {
    let fixtures = [
        (3, vec![1, 0, 2, 0, 4, 3, 2, 3, 5]),
        (4, vec![0, 0, 0, 1, 0, 0, 2, 3, 0, 2, 4, 5, 1, 3, 5, 6]),
        (3, vec![2, 0, 0, 0, 3, 5, 0, 5, 7]),
    ];
    for (width, gram) in fixtures {
        let prime = u64::from(primes::PRIMES[0]);
        assert_eq!(
            charpoly_plus_mod(width, &gram, prime),
            exact_newton_coefficients(width, &gram)
                .iter()
                .map(|value| value.rem_euclid(i128::from(prime)) as u64)
                .collect::<Vec<_>>()
        );
    }
}

#[test]
fn modular_rank_collapse_and_negative_aliases_do_not_change_integer_verdict() {
    use HeadCharpolyPsdMathErrorV1 as E;
    let prime = i128::from(primes::PRIMES[0]);
    let check = verify_charpoly_psd(2, &[prime, prime, prime, prime]).unwrap();
    assert_eq!(check.rank, 1);
    let product = prime * i128::from(primes::PRIMES[1]);
    assert_eq!(
        charpoly_plus_mod(1, &[-product], primes::PRIMES[0].into())[0],
        0
    );
    assert_eq!(
        charpoly_plus_mod(1, &[-product], primes::PRIMES[1].into())[0],
        0
    );
    assert_eq!(
        verify_charpoly_psd(1, &[-product]),
        Err(E::NegativeCoefficient { degree: 0 })
    );
    let positive = verify_charpoly_psd(1, &[product]).unwrap();
    assert_eq!(positive.rank, 1);
    assert_eq!(positive.verification_primes, 3);
}

#[test]
fn rank_deficiency_and_multiple_negative_eigenvalues() {
    let rows = [[1_i128, 2, 3, 4], [0, 1, 0, 1]];
    let mut gram = vec![0_i128; 16];
    for row in 0..4 {
        for col in 0..4 {
            gram[row * 4 + col] = rows.iter().map(|sample| sample[row] * sample[col]).sum();
        }
    }
    assert_eq!(verify_charpoly_psd(4, &gram).unwrap().rank, 2);
    for (width, bad) in [
        (3, vec![-1, 0, 0, 0, -1, 0, 0, 0, 3]),
        (3, vec![4, -3, -3, -3, 4, -3, -3, -3, 4]),
        (2, vec![0, 1, 1, 0]),
    ] {
        assert!(matches!(
            verify_charpoly_psd(width, &bad),
            Err(HeadCharpolyPsdMathErrorV1::NegativeCoefficient { .. })
        ));
    }
}

#[test]
fn width_65_zero_and_maximum_entry_profile_fit_fixed_words() {
    let zero = verify_charpoly_psd(65, &vec![0; 65 * 65]).unwrap();
    assert_eq!(zero.rank, 0);
    assert_eq!(zero.entry_bound_exponent, 0);
    let mut maximum = vec![0_i128; 65 * 65];
    for index in 0..65 {
        maximum[index * 65 + index] = 1_i128 << 70;
    }
    let check = verify_charpoly_psd(65, &maximum).unwrap();
    assert_eq!(check.rank, 65);
    assert_eq!(check.entry_bound_exponent, 70);
    assert_eq!(check.coefficient_bound_bits, 4843);
    assert_eq!(check.verification_primes, 162);
    assert!(check.crt_modulus_bits <= 31 * 162);
    assert!(check.crt_modulus_bits > check.coefficient_bound_bits + 1);
}

#[test]
fn symmetry_cannot_be_replaced_by_nonnegative_polynomial_coefficients() {
    let rotation = [0_i128, -1, 1, 0];
    assert_eq!(
        charpoly_plus_mod(2, &rotation, primes::PRIMES[0].into()),
        vec![1, 0, 1]
    );
    assert_eq!(
        verify_charpoly_psd(2, &rotation),
        Err(HeadCharpolyPsdMathErrorV1::AsymmetricGram)
    );
}

#[test]
fn dimensions_and_full_i128_range_are_checked_before_arithmetic() {
    use HeadCharpolyPsdMathErrorV1 as E;
    assert_eq!(verify_charpoly_psd(0, &[]), Err(E::Dimensions));
    assert_eq!(verify_charpoly_psd(66, &[]), Err(E::Dimensions));
    assert_eq!(verify_charpoly_psd(usize::MAX, &[]), Err(E::Dimensions));
    assert_eq!(verify_charpoly_psd(2, &[1, 0, 1]), Err(E::Dimensions));
    for word in [
        i128::MIN,
        i128::MAX,
        (1_i128 << 70) + 1,
        -(1_i128 << 70) - 1,
    ] {
        assert_eq!(verify_charpoly_psd(1, &[word]), Err(E::GramRange));
    }
    assert_eq!(
        verify_charpoly_psd(1, &[1]).unwrap().entry_bound_exponent,
        0
    );
    assert_eq!(
        verify_charpoly_psd(1, &[2]).unwrap().entry_bound_exponent,
        1
    );
    assert_eq!(
        verify_charpoly_psd(1, &[3]).unwrap().entry_bound_exponent,
        2
    );
}

#[test]
fn fixed_prime_profile_covers_all_adaptive_bounds() {
    let mut modulus = Uint::one();
    for (index, prime) in primes::PRIMES.iter().copied().take(162).enumerate() {
        assert!((1_u32 << 30) < prime && prime < (1_u32 << 31));
        assert!(!primes::PRIMES[..index].contains(&prime));
        let mut divisor = 3_u32;
        assert_ne!(prime % 2, 0);
        while u64::from(divisor) * u64::from(divisor) <= u64::from(prime) {
            assert_ne!(prime % divisor, 0, "prime={prime}, divisor={divisor}");
            divisor += 2;
        }
        modulus.mul_small(prime).unwrap();
    }
    assert!(modulus.bit_length() <= (32 * INTEGER_WORDS) as u32);
    for width in 1..=65 {
        for exponent in 0..=70 {
            let bound = coefficient_bound_bits(width, exponent);
            let count = (bound + 1) / 30 + 1;
            assert!(30 * count > bound + 1);
            assert!(count <= 162);
            assert!(bound <= 4843);
        }
    }
}
