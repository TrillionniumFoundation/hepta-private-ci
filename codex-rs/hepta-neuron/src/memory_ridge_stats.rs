//! Checked integer sufficient statistics. Floating point never updates them.

use std::mem::size_of;

use super::ActiveRow;
use super::MemoryCellArtifactV1;
use super::MemoryCellRidgeErrorV1 as E;

#[derive(Clone, Copy)]
pub(super) enum RowChange {
    Add,
    Remove,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct ExactStatistics {
    pub(super) width: usize,
    pub(super) outputs: usize,
    /// Column-packed upper triangle: column * (column + 1) / 2 + row.
    pub(super) s: Vec<i128>,
    /// Feature-major, output-minor, matching the serialized integer head.
    pub(super) b: Vec<i128>,
    pub(super) c: i128,
}

pub(super) fn add(left: i128, right: i128) -> Result<i128, E> {
    left.checked_add(right).ok_or(E::ArithmeticOverflow)
}

pub(super) fn mul(left: i128, right: i128) -> Result<i128, E> {
    left.checked_mul(right).ok_or(E::ArithmeticOverflow)
}

fn changed(value: i128, term: i128, change: RowChange) -> Result<i128, E> {
    match change {
        RowChange::Add => value.checked_add(term),
        RowChange::Remove => value.checked_sub(term),
    }
    .ok_or(E::ArithmeticOverflow)
}

impl ExactStatistics {
    pub(super) fn anchored(anchor: &MemoryCellArtifactV1, lambda: u64) -> Result<Self, E> {
        let width = anchor.hidden_width + 1;
        let outputs = anchor.output_bits;
        let lambda = i128::from(lambda);
        let mut s = vec![0; width * (width + 1) / 2];
        for row in 0..width {
            s[row * (row + 1) / 2 + row] = lambda;
        }
        let second = (anchor.input_dimension + 1) * anchor.hidden_width;
        let mut b = Vec::with_capacity(width * outputs);
        let mut c = 0;
        for word in &anchor.weights[second..] {
            let word = i128::from(*word);
            b.push(mul(lambda, word)?);
            c = add(c, mul(lambda, mul(word, word)?)?)?;
        }
        Ok(Self {
            width,
            outputs,
            s,
            b,
            c,
        })
    }

    pub(super) fn numeric_bytes(&self) -> usize {
        (self.s.len() + self.b.len() + 1) * size_of::<i128>()
    }

    pub(super) fn at(&self, row: usize, column: usize) -> i128 {
        let (row, column) = (row.min(column), row.max(column));
        self.s[column * (column + 1) / 2 + row]
    }

    pub(super) fn with_row(&self, row: &ActiveRow, change: RowChange) -> Result<Self, E> {
        if row.hidden_q12.len() != self.width
            || row.observation.target_logits_q24.len() != self.outputs
        {
            return Err(E::InvalidStatistics);
        }
        let mut next = self.clone();
        let weight = i128::from(row.observation.weight);
        for column in 0..self.width {
            for index in 0..=column {
                let term = mul(
                    weight,
                    mul(
                        i128::from(row.hidden_q12[index]),
                        i128::from(row.hidden_q12[column]),
                    )?,
                )?;
                let position = column * (column + 1) / 2 + index;
                next.s[position] = changed(next.s[position], term, change)?;
            }
            for output in 0..self.outputs {
                let term = mul(
                    weight,
                    mul(
                        i128::from(row.hidden_q12[column]),
                        i128::from(row.observation.target_logits_q24[output]),
                    )?,
                )?;
                let position = column * self.outputs + output;
                next.b[position] = changed(next.b[position], term, change)?;
            }
        }
        for target in &row.observation.target_logits_q24 {
            let target = i128::from(*target);
            next.c = changed(next.c, mul(weight, mul(target, target)?)?, change)?;
        }
        Ok(next)
    }

    pub(super) fn merge_disjoint(&self, other: &Self, anchor: &Self) -> Result<Self, E> {
        if self.width != other.width
            || self.outputs != other.outputs
            || self.width != anchor.width
            || self.outputs != anchor.outputs
            || self.s.len() != other.s.len()
            || self.b.len() != other.b.len()
        {
            return Err(E::InvalidStatistics);
        }
        let mut next = self.clone();
        for ((value, added), prior) in next.s.iter_mut().zip(&other.s).zip(&anchor.s) {
            *value = add(*value, *added)?
                .checked_sub(*prior)
                .ok_or(E::ArithmeticOverflow)?;
        }
        for ((value, added), prior) in next.b.iter_mut().zip(&other.b).zip(&anchor.b) {
            *value = add(*value, *added)?
                .checked_sub(*prior)
                .ok_or(E::ArithmeticOverflow)?;
        }
        next.c = add(self.c, other.c)?
            .checked_sub(anchor.c)
            .ok_or(E::ArithmeticOverflow)?;
        Ok(next)
    }

    /// Exact J(W) in raw squared-logit units, including the single anchor term.
    pub(super) fn objective(&self, words: &[i16]) -> Result<i128, E> {
        if words.len() != self.width * self.outputs {
            return Err(E::InvalidStatistics);
        }
        let mut result = self.c;
        for output in 0..self.outputs {
            for column in 0..self.width {
                let right = i128::from(words[column * self.outputs + output]);
                let linear = mul(2, mul(right, self.b[column * self.outputs + output])?)?;
                result = result.checked_sub(linear).ok_or(E::ArithmeticOverflow)?;
                for row in 0..=column {
                    let left = i128::from(words[row * self.outputs + output]);
                    let factor = if row == column { 1 } else { 2 };
                    let term = mul(factor, mul(self.at(row, column), mul(left, right)?)?)?;
                    result = add(result, term)?;
                }
            }
        }
        if result < 0 {
            return Err(E::InvalidStatistics);
        }
        Ok(result)
    }
}
