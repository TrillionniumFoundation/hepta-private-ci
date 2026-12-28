//! Bounded signed raw Q32 arithmetic for the original reverse DR recurrence.
//!
//! |r| <= S, |q| and |v| <= 129*S, gamma <= S, rho <= 50*S.
//! Rounding each nonnegative-coefficient product to nearest/ties-even gives
//! B(0)=S and B(h+1)=50*B(h)+6629*S without additional rounding slack.
//! At h=128, B needs 762 magnitude bits; the largest product needs 794.
//! Thirteen u64 limbs cover both. Revisit this proof if those limits change.

use super::SCALE;
use super::SequentialError;
use codex_hepta_types::FixedQ32;

const LIMBS: usize = 13;
const LOW_MASK: u64 = (1_u64 << 32) - 1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct WideQ32 {
    negative: bool,
    words: [u64; LIMBS],
}

impl WideQ32 {
    pub(super) fn from_raw(raw: i64) -> Self {
        let mut words = [0; LIMBS];
        words[0] = raw.unsigned_abs();
        Self {
            negative: raw < 0,
            words,
        }
    }

    pub(super) fn add_small(&mut self, offset: i128) -> Result<(), SequentialError> {
        let offset = i64::try_from(offset).map_err(|_| SequentialError::Arithmetic)?;
        let magnitude = offset.unsigned_abs();
        if magnitude == 0 {
            return Ok(());
        }
        let mut words = self.words;
        let mut negative = self.negative;
        if self.negative == (offset < 0) {
            let mut carry = u128::from(magnitude);
            for word in &mut words {
                let sum = u128::from(*word) + carry;
                *word = sum as u64;
                carry = sum >> 64;
            }
            if carry != 0 {
                return Err(SequentialError::Arithmetic);
            }
        } else if words[1..].iter().any(|word| *word != 0) || words[0] >= magnitude {
            let mut borrow = magnitude;
            for word in &mut words {
                let (difference, borrowed) = word.overflowing_sub(borrow);
                *word = difference;
                borrow = u64::from(borrowed);
            }
            if borrow != 0 {
                return Err(SequentialError::Arithmetic);
            }
        } else {
            words[0] = magnitude - words[0];
            negative = offset < 0;
        }
        self.words = words;
        self.negative = negative;
        self.normalize_zero();
        Ok(())
    }

    pub(super) fn mul_q32(&mut self, factor: i128) -> Result<(), SequentialError> {
        if !(0..=50 * SCALE).contains(&factor) {
            return Err(SequentialError::Arithmetic);
        }
        let factor = factor as u64;
        let mut words = self.words;
        let mut carry = 0_u128;
        for word in &mut words {
            // factor < 2^38 and carry < factor: each temporary is < 2^102.
            let product = u128::from(*word) * u128::from(factor) + carry;
            *word = product as u64;
            carry = product >> 64;
        }
        if carry != 0 {
            return Err(SequentialError::Arithmetic);
        }
        let remainder = words[0] & LOW_MASK;
        for index in 0..LIMBS - 1 {
            words[index] = (words[index] >> 32) | (words[index + 1] << 32);
        }
        words[LIMBS - 1] >>= 32;
        if remainder > (1_u64 << 31) || (remainder == (1_u64 << 31) && words[0] & 1 != 0) {
            let mut increment = 1_u64;
            for word in &mut words {
                let (sum, overflow) = word.overflowing_add(increment);
                *word = sum;
                increment = u64::from(overflow);
            }
            if increment != 0 {
                return Err(SequentialError::Arithmetic);
            }
        }
        self.words = words;
        // Nearest/ties-even is odd: round(-x) = -round(x), including ties.
        self.normalize_zero();
        Ok(())
    }

    pub(super) fn into_fixed(self) -> Result<FixedQ32, SequentialError> {
        if self.words[1..].iter().any(|word| *word != 0) {
            return Err(SequentialError::Arithmetic);
        }
        let magnitude = i128::from(self.words[0]);
        let raw = if self.negative { -magnitude } else { magnitude };
        i64::try_from(raw)
            .map(FixedQ32::from_raw)
            .map_err(|_| SequentialError::Arithmetic)
    }

    fn normalize_zero(&mut self) {
        if self.words.iter().all(|word| *word == 0) {
            self.negative = false;
        }
    }
}

#[cfg(test)]
#[path = "sequential_wide_tests.rs"]
mod tests;
