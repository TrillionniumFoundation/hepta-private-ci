// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//! Bounded signed dyadics reused from the qualified Hepta33 research core.
//! Integer arithmetic only. Finite binary64 input words are interpreted as
//! exact real constants; this module neither rounds floats nor divides.

use core::cmp::Ordering;

pub const MAX_BITS: u32 = 65_536;
pub const MAX_ABS_EXPONENT: i32 = 65_536;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Refusal {
    NonFinite,
    BitCap,
    ExponentCap,
    LimbBudget,
    OperationBudget,
    CounterOverflow,
    InternalInvariant,
}

#[derive(Clone, Copy, Debug)]
pub struct Limits {
    pub magnitude_bits: u32,
    pub absolute_exponent: i32,
    pub operation_attempts: u64,
    pub limb_iterations: u64,
}
#[derive(Clone, Debug)]
pub struct Work {
    limits: Limits,
    pub operations_attempted: u64,
    pub operations_returned: u64,
    pub limb_iterations_attempted: u64,
    pub limb_iterations_admitted: u64,
}
impl Work {
    pub fn new(limits: Limits) -> Result<Self, Refusal> {
        if limits.magnitude_bits == 0 || limits.magnitude_bits > MAX_BITS {
            return Err(Refusal::BitCap);
        }
        if limits.absolute_exponent < 0 || limits.absolute_exponent > MAX_ABS_EXPONENT {
            return Err(Refusal::ExponentCap);
        }
        Ok(Self {
            limits,
            operations_attempted: 0,
            operations_returned: 0,
            limb_iterations_attempted: 0,
            limb_iterations_admitted: 0,
        })
    }
    fn begin(&mut self) -> Result<(), Refusal> {
        self.operations_attempted = self
            .operations_attempted
            .checked_add(1)
            .ok_or(Refusal::CounterOverflow)?;
        if self.operations_attempted > self.limits.operation_attempts {
            return Err(Refusal::OperationBudget);
        }
        Ok(())
    }
    fn limb(&mut self) -> Result<(), Refusal> {
        self.limb_iterations_attempted = self
            .limb_iterations_attempted
            .checked_add(1)
            .ok_or(Refusal::CounterOverflow)?;
        if self.limb_iterations_attempted > self.limits.limb_iterations {
            return Err(Refusal::LimbBudget);
        }
        self.limb_iterations_admitted = self
            .limb_iterations_admitted
            .checked_add(1)
            .ok_or(Refusal::CounterOverflow)?;
        Ok(())
    }
    fn returned(&mut self) -> Result<(), Refusal> {
        self.operations_returned = self
            .operations_returned
            .checked_add(1)
            .ok_or(Refusal::CounterOverflow)?;
        Ok(())
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct Nat(Vec<u32>);
impl Nat {
    fn zero() -> Self {
        Self(Vec::new())
    }
    fn from_u64(value: u64) -> Self {
        if value == 0 {
            Self::zero()
        } else if value >> 32 == 0 {
            Self(vec![value as u32])
        } else {
            Self(vec![value as u32, (value >> 32) as u32])
        }
    }
    fn is_zero(&self) -> bool {
        self.0.is_empty()
    }
    fn bits(&self) -> u32 {
        self.0.last().map_or(0, |last| {
            32 * (self.0.len() as u32 - 1) + 32 - last.leading_zeros()
        })
    }
    fn trim(&mut self, work: &mut Work) -> Result<(), Refusal> {
        while self.0.last() == Some(&0) {
            work.limb()?;
            self.0.pop();
        }
        Ok(())
    }
    fn compare(&self, other: &Self, work: &mut Work) -> Result<Ordering, Refusal> {
        match self.0.len().cmp(&other.0.len()) {
            Ordering::Equal => (),
            order => return Ok(order),
        }
        for (&a, &b) in self.0.iter().zip(&other.0).rev() {
            work.limb()?;
            if a != b {
                return Ok(a.cmp(&b));
            }
        }
        Ok(Ordering::Equal)
    }
    fn left(&self, shift: u32, work: &mut Work) -> Result<Self, Refusal> {
        if self.is_zero() {
            return Ok(Self::zero());
        }
        let bits = self.bits().checked_add(shift).ok_or(Refusal::BitCap)?;
        if bits > work.limits.magnitude_bits {
            return Err(Refusal::BitCap);
        }
        let mut output = vec![0u32; bits.div_ceil(32) as usize];
        let whole = (shift / 32) as usize;
        let part = shift % 32;
        for (i, &word) in self.0.iter().enumerate() {
            work.limb()?;
            let value = (word as u64) << part;
            output[i + whole] |= value as u32;
            if value >> 32 != 0 {
                let next = output
                    .get_mut(i + whole + 1)
                    .ok_or(Refusal::InternalInvariant)?;
                *next |= (value >> 32) as u32;
            }
        }
        Ok(Self(output))
    }
    fn trailing(&self, work: &mut Work) -> Result<u32, Refusal> {
        for (i, &word) in self.0.iter().enumerate() {
            work.limb()?;
            if word != 0 {
                return Ok(32 * i as u32 + word.trailing_zeros());
            }
        }
        Err(Refusal::InternalInvariant)
    }
    fn right(&self, shift: u32, work: &mut Work) -> Result<Self, Refusal> {
        if self.is_zero() || shift >= self.bits() {
            return Ok(Self::zero());
        }
        let bits = self.bits() - shift;
        let mut output = vec![0u32; bits.div_ceil(32) as usize];
        let whole = (shift / 32) as usize;
        let part = shift % 32;
        for (i, out) in output.iter_mut().enumerate() {
            work.limb()?;
            let low = self.0[i + whole] as u64;
            let high = self.0.get(i + whole + 1).copied().unwrap_or(0) as u64;
            *out = if part == 0 {
                low as u32
            } else {
                ((low >> part) | (high << (32 - part))) as u32
            };
        }
        let mut result = Self(output);
        result.trim(work)?;
        Ok(result)
    }
    fn add(&self, other: &Self, work: &mut Work) -> Result<Self, Refusal> {
        let count = self.0.len().max(other.0.len());
        // One carry limb is permitted transiently, then the canonical cap is checked.
        if count > work.limits.magnitude_bits.div_ceil(32) as usize {
            return Err(Refusal::BitCap);
        }
        let mut output = Vec::with_capacity(count + 1);
        let mut carry = 0u64;
        for i in 0..count {
            work.limb()?;
            let value = self.0.get(i).copied().unwrap_or(0) as u64
                + other.0.get(i).copied().unwrap_or(0) as u64
                + carry;
            output.push(value as u32);
            carry = value >> 32;
        }
        if carry != 0 {
            output.push(carry as u32);
        }
        Ok(Self(output))
    }
    fn subtract_ge(&self, other: &Self, work: &mut Work) -> Result<Self, Refusal> {
        let mut output = Vec::with_capacity(self.0.len());
        let mut borrow = 0u64;
        for i in 0..self.0.len() {
            work.limb()?;
            let a = self.0[i] as u64;
            let b = other.0.get(i).copied().unwrap_or(0) as u64 + borrow;
            if a >= b {
                output.push((a - b) as u32);
                borrow = 0;
            } else {
                output.push(((1u64 << 32) + a - b) as u32);
                borrow = 1;
            }
        }
        if borrow != 0 {
            return Err(Refusal::InternalInvariant);
        }
        let mut result = Self(output);
        result.trim(work)?;
        Ok(result)
    }
    fn multiply(&self, other: &Self, work: &mut Work) -> Result<Self, Refusal> {
        if self.is_zero() || other.is_zero() {
            return Ok(Self::zero());
        }
        let minimum_bits = self
            .bits()
            .checked_add(other.bits())
            .and_then(|x| x.checked_sub(1))
            .ok_or(Refusal::BitCap)?;
        if minimum_bits > work.limits.magnitude_bits {
            return Err(Refusal::BitCap);
        }
        let count = self
            .0
            .len()
            .checked_add(other.0.len())
            .ok_or(Refusal::BitCap)?;
        if count > work.limits.magnitude_bits.div_ceil(32) as usize + 1 {
            return Err(Refusal::BitCap);
        }
        let mut output = vec![0u32; count];
        for (i, &a) in self.0.iter().enumerate() {
            let mut carry = 0u64;
            for (j, &b) in other.0.iter().enumerate() {
                work.limb()?;
                // The maximum is (2^32-1)^2 + 2(2^32-1) = 2^64-1.
                let value = (a as u64) * (b as u64) + output[i + j] as u64 + carry;
                output[i + j] = value as u32;
                carry = value >> 32;
            }
            if output[i + other.0.len()] != 0 {
                return Err(Refusal::InternalInvariant);
            }
            output[i + other.0.len()] = carry as u32;
        }
        let mut result = Self(output);
        result.trim(work)?;
        Ok(result)
    }
}

/// Canonical sign * odd magnitude * 2^exponent. Real zero discards signed-zero
/// provenance; original IEEE words stay in the separately retained capsule.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Dyadic {
    negative: bool,
    magnitude: Nat,
    exponent: i32,
}
impl Dyadic {
    fn zero() -> Self {
        Self {
            negative: false,
            magnitude: Nat::zero(),
            exponent: 0,
        }
    }
    fn check(&self, work: &Work) -> Result<(), Refusal> {
        if self.magnitude.bits() > work.limits.magnitude_bits {
            return Err(Refusal::BitCap);
        }
        if self.exponent.unsigned_abs() > work.limits.absolute_exponent as u32 {
            return Err(Refusal::ExponentCap);
        }
        Ok(())
    }
    fn normalize(
        negative: bool,
        mut magnitude: Nat,
        mut exponent: i32,
        work: &mut Work,
    ) -> Result<Self, Refusal> {
        magnitude.trim(work)?;
        if magnitude.is_zero() {
            return Ok(Self::zero());
        }
        let trailing = magnitude.trailing(work)?;
        if trailing != 0 {
            magnitude = magnitude.right(trailing, work)?;
            exponent = exponent
                .checked_add(trailing as i32)
                .ok_or(Refusal::ExponentCap)?;
        }
        let value = Self {
            negative,
            magnitude,
            exponent,
        };
        value.check(work)?;
        Ok(value)
    }
    pub fn from_f64_word(word: u64, work: &mut Work) -> Result<Self, Refusal> {
        work.begin()?;
        let encoded = (word >> 52) & 0x7ff;
        let fraction = word & 0x000f_ffff_ffff_ffff;
        if encoded == 0x7ff {
            return Err(Refusal::NonFinite);
        }
        let (magnitude, exponent) = if encoded == 0 {
            (fraction, -1074)
        } else {
            ((1u64 << 52) | fraction, encoded as i32 - 1023 - 52)
        };
        let value = Self::normalize(word >> 63 != 0, Nat::from_u64(magnitude), exponent, work)?;
        work.returned()?;
        Ok(value)
    }
    pub fn from_scaled_i64(value: i64, exponent: i32, work: &mut Work) -> Result<Self, Refusal> {
        work.begin()?;
        let result = Self::normalize(
            value < 0,
            Nat::from_u64(value.unsigned_abs()),
            exponent,
            work,
        )?;
        work.returned()?;
        Ok(result)
    }
    fn add_sign(&self, other: &Self, reverse_sign: bool, work: &mut Work) -> Result<Self, Refusal> {
        work.begin()?;
        self.check(work)?;
        other.check(work)?;
        let other_negative = other.negative ^ (reverse_sign && !other.magnitude.is_zero());
        let value = if self.magnitude.is_zero() {
            Self {
                negative: other_negative,
                magnitude: other.magnitude.clone(),
                exponent: other.exponent,
            }
        } else if other.magnitude.is_zero() {
            self.clone()
        } else {
            let exponent = self.exponent.min(other.exponent);
            let a = self
                .magnitude
                .left((self.exponent - exponent) as u32, work)?;
            let b = other
                .magnitude
                .left((other.exponent - exponent) as u32, work)?;
            let (negative, magnitude) = if self.negative == other_negative {
                (self.negative, a.add(&b, work)?)
            } else {
                match a.compare(&b, work)? {
                    Ordering::Greater => (self.negative, a.subtract_ge(&b, work)?),
                    Ordering::Less => (other_negative, b.subtract_ge(&a, work)?),
                    Ordering::Equal => (false, Nat::zero()),
                }
            };
            Self::normalize(negative, magnitude, exponent, work)?
        };
        value.check(work)?;
        work.returned()?;
        Ok(value)
    }
    pub fn add(&self, other: &Self, work: &mut Work) -> Result<Self, Refusal> {
        self.add_sign(other, false, work)
    }
    pub fn subtract(&self, other: &Self, work: &mut Work) -> Result<Self, Refusal> {
        self.add_sign(other, true, work)
    }
    pub fn multiply(&self, other: &Self, work: &mut Work) -> Result<Self, Refusal> {
        work.begin()?;
        self.check(work)?;
        other.check(work)?;
        let exponent = self
            .exponent
            .checked_add(other.exponent)
            .ok_or(Refusal::ExponentCap)?;
        let magnitude = self.magnitude.multiply(&other.magnitude, work)?;
        let value = Self::normalize(self.negative ^ other.negative, magnitude, exponent, work)?;
        work.returned()?;
        Ok(value)
    }
    pub fn compare(&self, other: &Self, work: &mut Work) -> Result<Ordering, Refusal> {
        work.begin()?;
        self.check(work)?;
        other.check(work)?;
        let order = if self.magnitude.is_zero() && other.magnitude.is_zero() {
            Ordering::Equal
        } else if self.negative != other.negative {
            if self.negative {
                Ordering::Less
            } else {
                Ordering::Greater
            }
        } else if self.magnitude.is_zero() {
            Ordering::Less
        } else if other.magnitude.is_zero() {
            Ordering::Greater
        } else {
            let top_a = self.exponent as i64 + self.magnitude.bits() as i64;
            let top_b = other.exponent as i64 + other.magnitude.bits() as i64;
            let magnitude_order = if top_a != top_b {
                top_a.cmp(&top_b)
            } else {
                let exponent = self.exponent.min(other.exponent);
                self.magnitude
                    .left((self.exponent - exponent) as u32, work)?
                    .compare(
                        &other
                            .magnitude
                            .left((other.exponent - exponent) as u32, work)?,
                        work,
                    )?
            };
            if self.negative {
                magnitude_order.reverse()
            } else {
                magnitude_order
            }
        };
        work.returned()?;
        Ok(order)
    }
    pub fn components(&self) -> (bool, i32, &[u32]) {
        (self.negative, self.exponent, &self.magnitude.0)
    }
    pub fn is_zero(&self) -> bool {
        self.magnitude.is_zero()
    }
}
