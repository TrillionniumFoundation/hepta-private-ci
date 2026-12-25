//! Exact integer line search for a *proposal*. A bounded readout is a
//! prediction aid. It cannot write a journal, select a model or perform ACT.
use crate::CellExecutionError;
use crate::FrozenTemporalCreditProposalV1;
use codex_hepta_types::Digest32;

const Q: i64 = 1 << 24;
const DEN: i128 = 1 << 32;
const LAST: u16 = 4096;
const BIAS: i64 = 32 * Q;
const IMAGE: &str = "4e1bf2b614ddd636dc3bb253238d82366dbf4131678bafbfbca5db363c55b897";
const BAD: CellExecutionError = CellExecutionError::InvalidInput;
const WRONG: CellExecutionError = CellExecutionError::ModelBindingMismatch;

/// Five unsigned operands of the outside_readout scalar ABI. The host
/// validates the actual mapped image and keeps it live across each call.
pub trait CellTemporalReadoutNativeV1 {
    fn readout_library_digest(&self) -> Digest32;
    fn readout(&mut self, operands: [u64; 5]) -> Result<u64, CellExecutionError>;
}

pub(super) struct Observation {
    pub(super) features: [i64; 2],
    pub(super) residual: i64,
}

/// Immutable result of a training-only line search. The only prediction
/// returned here is a correction; the caller must supply the base forecast.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalReadoutV1 {
    credit: FrozenTemporalCreditProposalV1,
    direction: [i64; 2],
    rate: u16,
    tested: u16,
    before: u128,
    after: u128,
    digest: Digest32,
}

impl CellTemporalReadoutV1 {
    pub fn credit(&self) -> &FrozenTemporalCreditProposalV1 {
        &self.credit
    }
    pub fn rate_q12(&self) -> u16 {
        self.rate
    }
    pub fn evaluated_rates(&self) -> u16 {
        self.tested
    }
    /// (no correction, fitted correction), in Q48 squared-error sums.
    pub fn training_loss_q48(&self) -> (u128, u128) {
        (self.before, self.after)
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// Zero or a signed additive correction. It can exceed the single
    /// register's domain. Do not commit the result as an observation.
    pub fn correction_q24(&self, memory: i64, trace: i64) -> Result<i64, CellExecutionError> {
        let x = project(memory, trace)?;
        Ok(correction(x, self.direction, self.rate))
    }

    pub fn correction_native_q24(
        &self,
        memory: i64,
        trace: i64,
        port: &mut impl CellTemporalReadoutNativeV1,
    ) -> Result<i64, CellExecutionError> {
        let x = project(memory, trace)?;
        let expected = correction(x, self.direction, self.rate);
        compare(port, x, self.direction, self.rate, expected)?;
        Ok(expected)
    }
}

fn project(memory: i64, trace: i64) -> Result<[i64; 2], CellExecutionError> {
    if [memory, trace]
        .into_iter()
        .all(|v| (-8 * Q..=8 * Q).contains(&v))
    {
        Ok([memory / 8, trace / 8])
    } else {
        Err(BAD)
    }
}

fn dot([x, z]: [i64; 2], [p, q]: [i64; 2]) -> i128 {
    i128::from(x) * i128::from(p) + i128::from(z) * i128::from(q)
}

fn correction(x: [i64; 2], d: [i64; 2], rate: u16) -> i64 {
    // Both operands are in [-Q,Q], so the result is in [-32 Q,32 Q].
    (dot(x, d) * i128::from(rate) / DEN) as i64
}

fn compare(
    port: &mut dyn CellTemporalReadoutNativeV1,
    x: [i64; 2],
    d: [i64; 2],
    rate: u16,
    expected: i64,
) -> Result<(), CellExecutionError> {
    let image: Digest32 = IMAGE
        .parse()
        .map_err(|_| CellExecutionError::InvalidDefinition)?;
    if port.readout_library_digest() != image {
        return Err(WRONG);
    }
    let [a, b, c, e] = [x[0], x[1], d[0], d[1]].map(|v| (v + Q) as u64);
    let actual = port.readout([a, b, c, e, u64::from(rate)])?;
    if actual != (BIAS + expected) as u64 || port.readout_library_digest() != image {
        return Err(WRONG);
    }
    Ok(())
}

// g is at most 2^49 in absolute value. Summing at most 63 positions
// leaves both the numerator and denominator within a signed 128-bit word.
fn seed(rows: &[Observation], d: [i64; 2]) -> Option<u16> {
    let (mut xy, mut xx) = (0_i128, 0_i128);
    for row in rows {
        let g = dot(row.features, d);
        xy += g * i128::from(row.residual);
        xx += g * g;
    }
    if xx == 0 {
        return None;
    }
    let num = (xy * DEN).clamp(0, i128::from(LAST) * xx);
    let base = num / xx;
    let twice = 2 * (num % xx);
    let raise = twice > xx || (twice == xx && base % 2 == 1);
    Some(base as u16 + u16::from(raise))
}

fn relaxed_floor(rows: &[Observation], d: [i64; 2], rate: u16) -> u128 {
    // Sum the Q64 squares in separate limbs. An individual scaled gap
    // is at most 3*2^60, but summing its squares directly could overflow.
    let (mut high, mut low) = (0_u128, 0_u128);
    for row in rows {
        let residual = i128::from(row.residual) * DEN - dot(row.features, d) * i128::from(rate);
        let square = residual.unsigned_abs().pow(2);
        high += square >> 64;
        low += square & u128::from(u64::MAX);
    }
    high + (low >> 64)
}

struct Search<'a, 'p> {
    rows: &'a [Observation],
    direction: [i64; 2],
    port: Option<&'p mut dyn CellTemporalReadoutNativeV1>,
    tested: u16,
}

impl Search<'_, '_> {
    fn score(&mut self, k: u16) -> Result<u128, CellExecutionError> {
        let mut loss = 0;
        for r in self.rows {
            let y = correction(r.features, self.direction, k);
            if let Some(port) = self.port.as_deref_mut() {
                compare(port, r.features, self.direction, k, y)?;
            }
            loss += u128::from((y - r.residual).unsigned_abs()).pow(2);
        }
        self.tested += 1;
        Ok(loss)
    }

    fn solve(&mut self) -> Result<(u128, u16), CellExecutionError> {
        let Some(center) = seed(self.rows, self.direction) else {
            return Ok((self.score(0)?, 0));
        };
        let initial = self.score(center)?;
        let mut best = (initial, center);
        let n = self.rows.len() as u128;
        // If an integer rate ties or beats the seed its real residual
        // norm is at most sqrt(initial)+sqrt(n). Flooring both sides
        // after squaring only widens the retained set. The real quadratic
        // is nondecreasing in either direction from its nearest grid point.
        let bound = initial + n + (4 * n * initial).isqrt();
        for k in (0..center).rev() {
            if relaxed_floor(self.rows, self.direction, k) > bound {
                break;
            }
            best = best.min((self.score(k)?, k));
        }
        for k in center + 1..=LAST {
            if relaxed_floor(self.rows, self.direction, k) > bound {
                break;
            }
            best = best.min((self.score(k)?, k));
        }
        Ok(best)
    }
}

pub(super) fn choose(
    credit: FrozenTemporalCreditProposalV1,
    rows: &[Observation],
    port: Option<&mut dyn CellTemporalReadoutNativeV1>,
) -> Result<CellTemporalReadoutV1, CellExecutionError> {
    let [a, b] = credit.group_deltas.as_slice() else {
        return Err(WRONG);
    };
    let direction = [a.delta_q24, b.delta_q24];
    if a.group_id.as_str() != "forecast-memory"
        || b.group_id.as_str() != "forecast-trace"
        || rows.is_empty()
        || rows.len() > 63
        || credit.matched_feedback_count as usize != rows.len()
        || !direction.iter().all(|v| (-Q..=Q).contains(v))
        || rows.iter().any(|r| {
            !(-16 * Q..=16 * Q).contains(&r.residual)
                || !r.features.iter().all(|v| (-Q..=Q).contains(v))
        })
    {
        return Err(BAD);
    }
    let before = rows
        .iter()
        .map(|r| u128::from(r.residual.unsigned_abs()).pow(2))
        .sum();
    let mut search = Search {
        rows,
        direction,
        port,
        tested: 0,
    };
    let (after, rate) = search.solve()?;
    if after > before {
        return Err(WRONG);
    }
    // Commit to full residuals, not just their truncated credit signals.
    let mut binding = b"hepta.cj06.forecast.readout.q24.v1\0".to_vec();
    binding.extend_from_slice(credit.causal_training_digest.as_array());
    for row in rows {
        for v in [row.features[0], row.features[1], row.residual] {
            binding.extend_from_slice(&v.to_le_bytes());
        }
    }
    for v in direction {
        binding.extend_from_slice(&v.to_le_bytes());
    }
    binding.extend_from_slice(&rate.to_le_bytes());
    Ok(CellTemporalReadoutV1 {
        credit,
        direction,
        rate,
        tested: search.tested,
        before,
        after,
        digest: Digest32::of_bytes(&binding),
    })
}

#[cfg(test)]
#[path = "cell_temporal_readout_tests.rs"]
mod tests;
