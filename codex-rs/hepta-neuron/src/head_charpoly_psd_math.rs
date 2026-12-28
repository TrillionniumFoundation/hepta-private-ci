//! Deterministic PSD verification without a transmitted congruence witness.
//!
//! For a real symmetric G, det(t I + G) has nonnegative coefficients iff G is
//! positive semidefinite. We compute this polynomial over fixed prime fields,
//! then reconstruct its integer coefficients by a proved signed CRT bound.
//!
//! The finite domain is n <= 65 and |G_ij| <= 2^70. If entries have magnitude at
//! most 2^e, every coefficient has magnitude strictly below 2^B, where
//! B = n*e + n + ceil(n*ceil(log2(n))/2) <= 4843.
//! More than B+1 bits of CRT modulus determine every signed coefficient.
//! At most 162 primes in (2^30, 2^31) are needed. All CRT integers stay below
//! 2^(31*162), so 160 base-2^32 words suffice. No large-integer product,
//! large-integer division, floating-point test, or probabilistic test is used.
//!
//! This verifies PSD of the declared Gram. It does not establish sample
//! provenance, bounded integer row realizability, or the truth of a target.

use std::cmp::Ordering;
use std::fmt;

#[path = "head_exact_psd_primes.rs"]
mod primes;

const MAX_WIDTH: usize = 65;
const MAX_GRAM_MAGNITUDE: u128 = 1_u128 << 70;
const INTEGER_WORDS: usize = 160;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadCharpolyPsdMathErrorV1 {
    Dimensions,
    GramRange,
    AsymmetricGram,
    WordCapacity,
    ArithmeticInvariant,
    InsufficientModulus,
    LeadingCoefficient,
    CoefficientBound,
    NegativeCoefficient { degree: usize },
}

impl fmt::Display for HeadCharpolyPsdMathErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HeadCharpolyPsdMathErrorV1 {}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct CharpolyPsdCheck {
    pub rank: usize,
    pub verification_primes: usize,
    pub coefficient_bound_bits: u32,
    pub entry_bound_exponent: u32,
    pub crt_modulus_bits: u32,
}

/// Unsigned fixed-capacity integer, least-significant base-2^32 word first.
/// It is internal only: no caller can supply noncanonical CRT state.
#[derive(Clone, Debug, Eq, PartialEq)]
struct Uint {
    words: [u32; INTEGER_WORDS],
}

impl Uint {
    fn zero() -> Self {
        Self {
            words: [0; INTEGER_WORDS],
        }
    }

    fn one() -> Self {
        let mut value = Self::zero();
        value.words[0] = 1;
        value
    }

    fn power_of_two(bit: u32) -> Result<Self, HeadCharpolyPsdMathErrorV1> {
        if bit >= (32 * INTEGER_WORDS) as u32 {
            return Err(HeadCharpolyPsdMathErrorV1::WordCapacity);
        }
        let mut value = Self::zero();
        value.words[bit as usize / 32] = 1_u32 << (bit % 32);
        Ok(value)
    }

    fn is_zero(&self) -> bool {
        self.words.iter().all(|word| *word == 0)
    }

    fn bit_length(&self) -> u32 {
        self.words
            .iter()
            .rposition(|word| *word != 0)
            .map_or(0, |index| {
                (index * 32) as u32 + 32 - self.words[index].leading_zeros()
            })
    }

    fn compare(&self, other: &Self) -> Ordering {
        self.words.iter().rev().cmp(other.words.iter().rev())
    }

    fn mod_small(&self, divisor: u32) -> u32 {
        let mut residue = 0_u64;
        for word in self.words.iter().rev() {
            residue = ((residue << 32) | u64::from(*word)) % u64::from(divisor);
        }
        residue as u32
    }

    fn add_mul_small(
        &mut self,
        other: &Self,
        factor: u32,
    ) -> Result<(), HeadCharpolyPsdMathErrorV1> {
        if factor == 0 {
            return Ok(());
        }
        let mut carry = 0_u64;
        for (word, other_word) in self.words.iter_mut().zip(other.words.iter()) {
            // Even with factor == u32::MAX, product + word + carry <= u64::MAX.
            let value = u64::from(*other_word) * u64::from(factor) + u64::from(*word) + carry;
            *word = value as u32;
            carry = value >> 32;
        }
        if carry != 0 {
            return Err(HeadCharpolyPsdMathErrorV1::WordCapacity);
        }
        Ok(())
    }

    fn mul_small(&mut self, factor: u32) -> Result<(), HeadCharpolyPsdMathErrorV1> {
        let mut carry = 0_u64;
        for word in &mut self.words {
            let value = u64::from(*word) * u64::from(factor) + carry;
            *word = value as u32;
            carry = value >> 32;
        }
        if carry != 0 {
            return Err(HeadCharpolyPsdMathErrorV1::WordCapacity);
        }
        Ok(())
    }

    fn halved(&self) -> Self {
        let mut result = Self::zero();
        let mut carry = 0_u32;
        for index in (0..INTEGER_WORDS).rev() {
            result.words[index] = (self.words[index] >> 1) | (carry << 31);
            carry = self.words[index] & 1;
        }
        result
    }
}

fn mul_mod(left: u64, right: u64, prime: u64) -> u64 {
    // Residues are below 2^31, so the complete product is below 2^62.
    left * right % prime
}

fn add_mod(left: u64, right: u64, prime: u64) -> u64 {
    let sum = left + right;
    if sum >= prime { sum - prime } else { sum }
}

fn sub_mod(left: u64, right: u64, prime: u64) -> u64 {
    if left >= right {
        left - right
    } else {
        left + prime - right
    }
}

fn pow_mod(mut base: u64, mut exponent: u64, prime: u64) -> u64 {
    let mut result = 1_u64;
    while exponent != 0 {
        if exponent & 1 != 0 {
            result = mul_mod(result, base, prime);
        }
        base = mul_mod(base, base, prime);
        exponent >>= 1;
    }
    result
}

/// Ascending coefficients of det(t I + G) over a prime field.
/// Similarity and the Hessenberg recurrence also work for nonsymmetric G;
/// the public verification entry point separately requires symmetry.
fn charpoly_plus_mod(width: usize, gram: &[i128], prime: u64) -> Vec<u64> {
    let mut matrix: Vec<u64> = gram
        .iter()
        .map(|value| {
            let residue = value.rem_euclid(i128::from(prime)) as u64;
            if residue == 0 { 0 } else { prime - residue }
        })
        .collect();
    for col in 1..width {
        let Some(pivot) = (col..width).find(|&row| matrix[row * width + col - 1] != 0) else {
            continue;
        };
        if pivot != col {
            for other in 0..width {
                matrix.swap(col * width + other, pivot * width + other);
            }
            for row in 0..width {
                matrix.swap(row * width + col, row * width + pivot);
            }
        }
        let inverse = pow_mod(matrix[col * width + col - 1], prime - 2, prime);
        for row in col + 1..width {
            let factor = mul_mod(matrix[row * width + col - 1], inverse, prime);
            if factor == 0 {
                continue;
            }
            for other in col - 1..width {
                matrix[row * width + other] = sub_mod(
                    matrix[row * width + other],
                    mul_mod(factor, matrix[col * width + other], prime),
                    prime,
                );
            }
            // Pair left E with right E^-1; row elimination alone changes det(tI-G).
            for other in 0..width {
                matrix[other * width + col] = add_mod(
                    matrix[other * width + col],
                    mul_mod(factor, matrix[other * width + row], prime),
                    prime,
                );
            }
        }
    }
    let mut polynomials = vec![vec![1_u64]];
    for size in 1..=width {
        let mut current = vec![0_u64; size + 1];
        for (degree, value) in polynomials[size - 1].iter().copied().enumerate() {
            current[degree] = sub_mod(
                current[degree],
                mul_mod(matrix[(size - 1) * width + size - 1], value, prime),
                prime,
            );
            current[degree + 1] = value;
        }
        let mut product = 1_u64;
        for index in (1..size).rev() {
            product = mul_mod(product, matrix[index * width + index - 1], prime);
            if product == 0 {
                break;
            }
            let scale = mul_mod(matrix[(index - 1) * width + size - 1], product, prime);
            for (degree, value) in polynomials[index - 1].iter().copied().enumerate() {
                current[degree] = sub_mod(current[degree], mul_mod(scale, value, prime), prime);
            }
        }
        polynomials.push(current);
    }
    polynomials[width].clone()
}

fn coefficient_bound_bits(width: usize, entry_exponent: u32) -> u32 {
    let width = width as u32;
    let ceil_log_width = u32::BITS - (width - 1).leading_zeros();
    width * entry_exponent + width + (width * ceil_log_width).div_ceil(2)
}

fn validate_reconstruction(
    width: usize,
    coefficients: &[Uint],
    modulus: &Uint,
    bound_bits: u32,
) -> Result<usize, HeadCharpolyPsdMathErrorV1> {
    use HeadCharpolyPsdMathErrorV1 as E;
    if coefficients.len() != width + 1 {
        return Err(E::ArithmeticInvariant);
    }
    let twice_height = Uint::power_of_two(bound_bits + 1)?;
    if modulus.compare(&twice_height) != Ordering::Greater {
        return Err(E::InsufficientModulus);
    }
    if coefficients[width] != Uint::one() {
        return Err(E::LeadingCoefficient);
    }
    let half_modulus = modulus.halved();
    let height = Uint::power_of_two(bound_bits)?;
    let mut negative_degree = None;
    for (degree, value) in coefficients.iter().enumerate() {
        if value.compare(modulus) != Ordering::Less {
            return Err(E::ArithmeticInvariant);
        }
        if value.compare(&half_modulus) == Ordering::Greater {
            // Signed magnitude is modulus-value. Test it is strictly below
            // 2^B using value+2^B>modulus; no large-integer subtraction is needed.
            let mut shifted = value.clone();
            shifted.add_mul_small(&height, 1)?;
            if shifted.compare(modulus) != Ordering::Greater {
                return Err(E::CoefficientBound);
            }
            negative_degree.get_or_insert(degree);
        } else if value.bit_length() > bound_bits {
            return Err(E::CoefficientBound);
        }
    }
    if let Some(degree) = negative_degree {
        return Err(E::NegativeCoefficient { degree });
    }
    let nullity = coefficients
        .iter()
        .position(|value| !value.is_zero())
        .ok_or(E::ArithmeticInvariant)?;
    Ok(width - nullity)
}

/// Check the original Gram without receiving a witness or changing its entries.
/// Arithmetic/height failures are errors, never interpreted as non-PSD proofs.
pub(crate) fn verify_charpoly_psd(
    width: usize,
    gram: &[i128],
) -> Result<CharpolyPsdCheck, HeadCharpolyPsdMathErrorV1> {
    use HeadCharpolyPsdMathErrorV1 as E;
    if !(1..=MAX_WIDTH).contains(&width) || gram.len() != width * width {
        return Err(E::Dimensions);
    }
    let mut magnitude = 0_u128;
    for row in 0..width {
        for col in 0..width {
            let value = gram[row * width + col];
            if value.unsigned_abs() > MAX_GRAM_MAGNITUDE {
                return Err(E::GramRange);
            }
            if value != gram[col * width + row] {
                return Err(E::AsymmetricGram);
            }
            magnitude = magnitude.max(value.unsigned_abs());
        }
    }
    let entry_bound_exponent = if magnitude == 0 {
        0
    } else {
        u128::BITS - (magnitude - 1).leading_zeros()
    };
    let coefficient_bound_bits = coefficient_bound_bits(width, entry_bound_exponent);
    let verification_primes = ((coefficient_bound_bits + 1) / 30 + 1) as usize;
    if verification_primes > 162 || verification_primes > primes::PRIMES.len() {
        return Err(E::WordCapacity);
    }
    let mut coefficients = vec![Uint::zero(); width + 1];
    let mut modulus = Uint::one();
    for prime in primes::PRIMES.iter().take(verification_primes).copied() {
        let values = charpoly_plus_mod(width, gram, u64::from(prime));
        let modulus_residue = modulus.mod_small(prime);
        if modulus_residue == 0 {
            return Err(E::ArithmeticInvariant);
        }
        let inverse = pow_mod(
            u64::from(modulus_residue),
            u64::from(prime) - 2,
            u64::from(prime),
        );
        for (coefficient, value) in coefficients.iter_mut().zip(values) {
            let difference = sub_mod(
                value,
                u64::from(coefficient.mod_small(prime)),
                u64::from(prime),
            );
            let increment = mul_mod(difference, inverse, u64::from(prime)) as u32;
            coefficient.add_mul_small(&modulus, increment)?;
        }
        modulus.mul_small(prime)?;
    }
    let rank = validate_reconstruction(width, &coefficients, &modulus, coefficient_bound_bits)?;
    Ok(CharpolyPsdCheck {
        rank,
        verification_primes,
        coefficient_bound_bits,
        entry_bound_exponent,
        crt_modulus_bits: modulus.bit_length(),
    })
}

#[cfg(test)]
#[path = "head_charpoly_psd_math_tests.rs"]
mod tests;
