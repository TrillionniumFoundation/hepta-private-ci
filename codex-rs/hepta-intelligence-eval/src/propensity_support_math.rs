//! Fixed u256 products for the bounded propensity-support comparison.

use std::cmp::Ordering;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct U256([u64; 4]);

impl U256 {
    pub(super) fn square(value: u128) -> Self {
        let factors = [value as u64, (value >> 64) as u64];
        let mut words = [0_u64; 4];
        for (left_index, left) in factors.into_iter().enumerate() {
            let mut carry = 0_u128;
            for (right_index, right) in factors.into_iter().enumerate() {
                let index = left_index + right_index;
                // The product plus two u64 addends is at most u128::MAX.
                let product =
                    u128::from(left) * u128::from(right) + u128::from(words[index]) + carry;
                words[index] = product as u64;
                carry = product >> 64;
            }
            words[left_index + 2] = carry as u64;
        }
        Self(words)
    }

    pub(super) fn checked_add(self, other: Self) -> Option<Self> {
        let mut words = [0_u64; 4];
        let mut carry = 0_u128;
        for (index, word) in words.iter_mut().enumerate() {
            let sum = u128::from(self.0[index]) + u128::from(other.0[index]) + carry;
            *word = sum as u64;
            carry = sum >> 64;
        }
        (carry == 0).then_some(Self(words))
    }

    pub(super) fn checked_mul(self, factor: u64) -> Option<Self> {
        let mut words = [0_u64; 4];
        let mut carry = 0_u128;
        for (index, word) in words.iter_mut().enumerate() {
            // carry < factor, so a full u64 factor still fits this temporary.
            let product = u128::from(self.0[index]) * u128::from(factor) + carry;
            *word = product as u64;
            carry = product >> 64;
        }
        (carry == 0).then_some(Self(words))
    }

    pub(super) fn cmp(&self, other: &Self) -> Ordering {
        self.0.iter().rev().cmp(other.0.iter().rev())
    }
}

#[cfg(test)]
#[path = "propensity_support_tests.rs"]
mod tests;
