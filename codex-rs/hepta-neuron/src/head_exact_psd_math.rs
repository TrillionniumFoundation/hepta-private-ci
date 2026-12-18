//! Exact integer congruence verification using a deterministic CRT bound.
//!
//! C has at most 5120 bits per entry; nonnegative D has at most 10240.
//! For n <= 65, |G_ij| <= 2^70, and actual word heights bC/bD, each entry
//! of C G C^T - diag(D) has magnitude strictly below 2^B, where
//! B = max(2*bC + 70 + 2*ceil(log2(n)), bD) + 1.
//! Distinct primes above 2^30 with 30*m > B therefore prove an exact
//! zero residual, without a probabilistic assumption or modular inversion.

use std::fmt;

#[path = "head_exact_psd_primes.rs"]
mod primes;

const MAX_TRANSFORM_WORDS: usize = 160;
const MAX_DIAGONAL_WORDS: usize = 320;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadPsdIntegerSignV1 {
    Nonnegative,
    Negative,
}

/// Canonical bounded signed integer, in little-endian base-2^32 words.
/// Zero is the empty nonnegative representation. Leading zero words are invalid.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadPsdIntegerV1 {
    sign: HeadPsdIntegerSignV1,
    words: Vec<u32>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadExactPsdMathErrorV1 {
    Dimensions,
    NoncanonicalInteger,
    WordRange,
    Transform,
    NegativeDiagonal,
    GramRange,
    AsymmetricGram,
    IdentityMismatch,
}

impl fmt::Display for HeadExactPsdMathErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HeadExactPsdMathErrorV1 {}

impl HeadPsdIntegerV1 {
    pub fn from_le_words(
        sign: HeadPsdIntegerSignV1,
        words: Vec<u32>,
    ) -> Result<Self, HeadExactPsdMathErrorV1> {
        if words.len() > MAX_DIAGONAL_WORDS {
            return Err(HeadExactPsdMathErrorV1::WordRange);
        }
        if words.last() == Some(&0) || (words.is_empty() && sign == HeadPsdIntegerSignV1::Negative)
        {
            return Err(HeadExactPsdMathErrorV1::NoncanonicalInteger);
        }
        Ok(Self { sign, words })
    }

    pub fn sign(&self) -> HeadPsdIntegerSignV1 {
        self.sign
    }

    pub fn words_le(&self) -> &[u32] {
        &self.words
    }

    fn is_zero(&self) -> bool {
        self.words.is_empty()
    }

    fn bit_length(&self) -> u32 {
        self.words.last().map_or(0, |word| {
            ((self.words.len() - 1) * 32) as u32 + 32 - word.leading_zeros()
        })
    }

    fn residue(&self, prime: u64) -> u64 {
        let mut value = 0_u64;
        for word in self.words.iter().rev() {
            // value < 2^31, so the complete shifted word stays below 2^63.
            value = ((value << 32) | u64::from(*word)) % prime;
        }
        if self.sign == HeadPsdIntegerSignV1::Negative && value != 0 {
            prime - value
        } else {
            value
        }
    }

    pub(crate) fn append_canonical(&self, bytes: &mut Vec<u8>) {
        bytes.push(u8::from(self.sign == HeadPsdIntegerSignV1::Negative));
        bytes.extend_from_slice(&(self.words.len() as u32).to_be_bytes());
        for word in &self.words {
            bytes.extend_from_slice(&word.to_be_bytes());
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ExactPsdCheck {
    pub rank: usize,
    pub verification_primes: usize,
    pub residual_bound_bits: u32,
}

pub(crate) fn verify_exact_psd(
    width: usize,
    gram: &[i128],
    transform: &[HeadPsdIntegerV1],
    diagonal: &[HeadPsdIntegerV1],
) -> Result<ExactPsdCheck, HeadExactPsdMathErrorV1> {
    use HeadExactPsdMathErrorV1 as E;
    if !(1..=65).contains(&width)
        || gram.len() != width * width
        || transform.len() != width * width
        || diagonal.len() != width
    {
        return Err(E::Dimensions);
    }
    let mut transform_bits = 0;
    for row in 0..width {
        for col in 0..width {
            let value = &transform[row * width + col];
            if value.words.len() > MAX_TRANSFORM_WORDS {
                return Err(E::WordRange);
            }
            if (row < col && !value.is_zero())
                || (row == col && (value.is_zero() || value.sign == HeadPsdIntegerSignV1::Negative))
            {
                return Err(E::Transform);
            }
            transform_bits = transform_bits.max(value.bit_length());
            if gram[row * width + col].unsigned_abs() > 1_u128 << 70 {
                return Err(E::GramRange);
            }
            if gram[row * width + col] != gram[col * width + row] {
                return Err(E::AsymmetricGram);
            }
        }
    }
    if diagonal
        .iter()
        .any(|value| value.sign == HeadPsdIntegerSignV1::Negative)
    {
        return Err(E::NegativeDiagonal);
    }
    let diagonal_bits = diagonal
        .iter()
        .map(HeadPsdIntegerV1::bit_length)
        .max()
        .unwrap_or(0);
    let ceil_log_width = usize::BITS - (width - 1).leading_zeros();
    let residual_bound_bits = (2 * transform_bits + 70 + 2 * ceil_log_width).max(diagonal_bits) + 1;
    let verification_primes = (residual_bound_bits / 30 + 1) as usize;
    if verification_primes > primes::PRIMES.len() {
        return Err(E::WordRange);
    }
    for prime in primes::PRIMES
        .iter()
        .take(verification_primes)
        .copied()
        .map(u64::from)
    {
        let c: Vec<_> = transform.iter().map(|value| value.residue(prime)).collect();
        let g: Vec<_> = gram
            .iter()
            .map(|value| value.rem_euclid(i128::from(prime)) as u64)
            .collect();
        let mut product = vec![0_u64; width * width];
        for row in 0..width {
            for col in 0..width {
                let mut sum = 0_u128;
                for inner in 0..=row {
                    sum += u128::from(c[row * width + inner]) * u128::from(g[inner * width + col]);
                }
                // At most 65 products below 2^62: sum < 2^69 < u128::MAX.
                product[row * width + col] = (sum % u128::from(prime)) as u64;
            }
        }
        // G is symmetric, so checking the lower triangle checks every entry.
        for row in 0..width {
            for col in 0..=row {
                let mut sum = 0_u128;
                for inner in 0..=col {
                    sum += u128::from(product[row * width + inner])
                        * u128::from(c[col * width + inner]);
                }
                let expected = if row == col {
                    diagonal[row].residue(prime)
                } else {
                    0
                };
                if (sum % u128::from(prime)) as u64 != expected {
                    return Err(E::IdentityMismatch);
                }
            }
        }
    }
    Ok(ExactPsdCheck {
        rank: diagonal.iter().filter(|value| !value.is_zero()).count(),
        verification_primes,
        residual_bound_bits,
    })
}

#[cfg(test)]
#[path = "head_exact_psd_math_tests.rs"]
mod tests;
