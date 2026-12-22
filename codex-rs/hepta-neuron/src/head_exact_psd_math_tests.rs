use pretty_assertions::assert_eq;

use super::*;

fn integer(value: i128) -> HeadPsdIntegerV1 {
    let sign = if value < 0 {
        HeadPsdIntegerSignV1::Negative
    } else {
        HeadPsdIntegerSignV1::Nonnegative
    };
    let mut magnitude = value.unsigned_abs();
    let mut words = Vec::new();
    while magnitude != 0 {
        words.push(magnitude as u32);
        magnitude >>= 32;
    }
    HeadPsdIntegerV1::from_le_words(sign, words).unwrap()
}

fn power_two(exponent: usize) -> HeadPsdIntegerV1 {
    let mut words = vec![0; exponent / 32 + 1];
    words[exponent / 32] = 1 << (exponent % 32);
    HeadPsdIntegerV1::from_le_words(HeadPsdIntegerSignV1::Nonnegative, words).unwrap()
}

#[test]
fn all_moduli_are_distinct_primes_with_the_declared_lower_bound() {
    let mut seen = std::collections::BTreeSet::new();
    for p in primes::PRIMES {
        assert!(p > 1 << 30 && p < 1 << 31);
        assert!(seen.insert(p));
        assert_ne!(p % 2, 0);
        let mut divisor = 3_u64;
        while divisor * divisor <= u64::from(p) {
            assert_ne!(u64::from(p) % divisor, 0, "composite modulus {p}");
            divisor += 2;
        }
    }
    assert!(30 * primes::PRIMES.len() > 10325);
}

#[test]
fn legitimate_rank_one_native_gap_is_admitted_exactly() {
    let q = 1_i128 << 24;
    let x = (1_i128 << 20) + 1;
    let gram = [x * x, x * q, x * q, q * q];
    let c = [1, 0, -q, x].map(integer);
    let d = [x * x, 0].map(integer);
    let check = verify_exact_psd(2, &gram, &c, &d).unwrap();
    assert_eq!(check.rank, 1);
    assert!(check.verification_primes > 1);
    assert!(30 * check.verification_primes > check.residual_bound_bits as usize);
}

#[test]
fn zero_pivots_and_positive_definite_matrices_keep_the_exact_rank() {
    let fixtures = [
        (
            vec![0, 0, 0, 0, 4, 2, 0, 2, 1],
            vec![1, 0, 0, 0, 1, 0, 0, -1, 2],
            vec![0, 4, 0],
            1,
        ),
        (
            vec![2, 1, 0, 1, 2, 1, 0, 1, 2],
            vec![1, 0, 0, -1, 2, 0, 1, -2, 3],
            vec![2, 6, 12],
            3,
        ),
    ];
    for (g, c, d, expected_rank) in fixtures {
        let c: Vec<_> = c.into_iter().map(integer).collect();
        let d: Vec<_> = d.into_iter().map(integer).collect();
        assert_eq!(verify_exact_psd(3, &g, &c, &d).unwrap().rank, expected_rank);
    }
}

#[test]
fn a_residual_hidden_by_four_primes_is_rejected_by_the_full_bound() {
    let product = primes::PRIMES
        .iter()
        .take(4)
        .map(|p| i128::from(*p))
        .product::<i128>();
    let forged = integer(1 + product);
    for prime in primes::PRIMES.iter().take(4) {
        assert_eq!(forged.residue(u64::from(*prime)), 1);
    }
    assert_ne!(forged.residue(u64::from(primes::PRIMES[4])), 1);
    assert_eq!(
        verify_exact_psd(1, &[1], &[integer(1)], &[forged]),
        Err(HeadExactPsdMathErrorV1::IdentityMismatch)
    );
}

#[test]
fn one_word_tampering_and_non_psd_grams_cannot_enter() {
    let c = [integer(1), integer(0), integer(-1), integer(2)];
    for (gram, diagonal) in [([4, 2, 2, 1], [4, 1]), ([4, 2, 2, 0], [4, 0])] {
        assert_eq!(
            verify_exact_psd(2, &gram, &c, &diagonal.map(integer)),
            Err(HeadExactPsdMathErrorV1::IdentityMismatch)
        );
    }
    assert_eq!(
        verify_exact_psd(1, &[-1], &[integer(1)], &[integer(1)]),
        Err(HeadExactPsdMathErrorV1::IdentityMismatch)
    );
}

#[test]
fn complete_width_and_maximum_witness_height_are_supported() {
    let n = 65;
    let mut gram = vec![0_i128; n * n];
    let mut c = vec![integer(0); n * n];
    let d = vec![power_two(10238); n];
    for i in 0..n {
        gram[i * n + i] = 1;
        c[i * n + i] = power_two(5119);
    }
    let checked = verify_exact_psd(n, &gram, &c, &d).unwrap();
    assert_eq!(checked.rank, n);
    assert_eq!(checked.verification_primes, 345);
}

#[test]
fn noncanonical_words_and_oversized_witnesses_are_rejected() {
    use HeadPsdIntegerSignV1::Negative;
    use HeadPsdIntegerSignV1::Nonnegative;
    assert_eq!(
        HeadPsdIntegerV1::from_le_words(Negative, vec![]),
        Err(HeadExactPsdMathErrorV1::NoncanonicalInteger)
    );
    assert_eq!(
        HeadPsdIntegerV1::from_le_words(Nonnegative, vec![0]),
        Err(HeadExactPsdMathErrorV1::NoncanonicalInteger)
    );
    assert_eq!(
        HeadPsdIntegerV1::from_le_words(Nonnegative, vec![1; 321]),
        Err(HeadExactPsdMathErrorV1::WordRange)
    );
    assert_eq!(
        verify_exact_psd(1, &[1], &[power_two(5120)], &[integer(1)]),
        Err(HeadExactPsdMathErrorV1::WordRange)
    );
}

#[test]
fn sign_shape_and_original_integer_gram_bounds_are_checked() {
    assert_eq!(
        verify_exact_psd(1, &[1], &[integer(0)], &[integer(0)]),
        Err(HeadExactPsdMathErrorV1::Transform)
    );
    assert_eq!(
        verify_exact_psd(1, &[1], &[integer(-1)], &[integer(1)]),
        Err(HeadExactPsdMathErrorV1::Transform)
    );
    assert_eq!(
        verify_exact_psd(1, &[1], &[integer(1)], &[integer(-1)]),
        Err(HeadExactPsdMathErrorV1::NegativeDiagonal)
    );
    assert_eq!(
        verify_exact_psd(1, &[1_i128 << 71], &[integer(1)], &[integer(1)]),
        Err(HeadExactPsdMathErrorV1::GramRange)
    );
    assert_eq!(
        verify_exact_psd(
            2,
            &[1, 1, 0, 1],
            &[integer(1), integer(0), integer(0), integer(1)],
            &[integer(1), integer(1)]
        ),
        Err(HeadExactPsdMathErrorV1::AsymmetricGram)
    );
}
