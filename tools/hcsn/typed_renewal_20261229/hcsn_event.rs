//! Compact, integer, event-clock HCSN for the typed Cell journal.
//! A valid observation advances each clock once, independent of wall-clock gaps.
//! Q30 boundary and readiness are authoritative. Q24 is only the policy signal.
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;

#[path = "hcsn_weights.rs"]
mod weights;
use weights::TABLE;

const H: i64 = 8 * (1 << 24);
const ONE: u32 = 1 << 30;
const STRIDE: u64 = 1 << 20;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnEventConfigV1 {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub generation: Generation,
    pub width: usize,
}

impl HcsnEventConfigV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || !(1..=256).contains(&self.width)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut b = b"hepta.cell.hcsn-event.config.v1.q30.257.half-up.dt91.135".to_vec();
        b.extend_from_slice(self.model_digest.as_array());
        b.extend_from_slice(self.normalization_digest.as_array());
        b.extend_from_slice(&self.generation.get().to_be_bytes());
        b.extend_from_slice(&(self.width as u64).to_be_bytes());
        for row in &TABLE {
            for word in row {
                b.extend_from_slice(&word.to_be_bytes());
            }
        }
        Ok(Digest32::of_bytes(&b))
    }
}

// For an input in [-8,8] at Q24 the signed drive is in [-.4,.4].
// 256 intervals exactly partition the 2^28-wide source range.
fn weights_at(clock: usize, drive: i64) -> [u64; 5] {
    let pos = (drive + H) as u64;
    let left = (pos / STRIDE).min(255);
    let frac = pos - left * STRIDE;
    let i = clock * 257 + left as usize;
    std::array::from_fn(|k| {
        (u64::from(TABLE[i][k]) * (STRIDE - frac) + u64::from(TABLE[i + 1][k]) * frac + STRIDE / 2)
            / STRIDE
    })
}

fn advance(old: [u32; 8], drive: i64) -> [u32; 8] {
    let mut state = [0; 8];
    let one = u64::from(ONE);
    for clock in 0..2 {
        for sign in 0..2 {
            let w = weights_at(clock, if sign == 0 { drive } else { -drive });
            let j = 4 * clock + 2 * sign;
            let b = u64::from(old[j]);
            let u = u64::from(old[j + 1]);
            // Both use the old readiness. The table row sums leave a
            // three-unit margin before interpolation, bounding the sum by 2^60.
            state[j] = ((w[0] * b + w[1] * u + w[2] * one + one / 2) / one) as u32;
            state[j + 1] = ((w[3] * u + w[4] * one + one / 2) / one) as u32;
        }
    }
    state
}

fn project(s: &[u32; 8]) -> i64 {
    let a = i64::from(s[0]) - i64::from(s[2]);
    let b = i64::from(s[4]) - i64::from(s[6]);
    3 * (a + b) / 128
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnEventCheckpointV1 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    state: Vec<[u32; 8]>,
    digest: Digest32,
}

impl HcsnEventCheckpointV1 {
    pub fn state_q30(&self) -> &[[u32; 8]] {
        &self.state
    }

    pub fn signals_q24(&self) -> impl ExactSizeIterator<Item = i64> + '_ {
        self.state.iter().map(project)
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut b = b"hepta.cell.hcsn-event.checkpoint.v1".to_vec();
        for d in [
            self.config,
            self.scope,
            self.objective,
            self.body,
            self.predecessor,
            self.input,
        ] {
            b.extend_from_slice(d.as_array());
        }
        for v in [
            self.sequence,
            self.monotonic_micros,
            self.state.len() as u64,
        ] {
            b.extend_from_slice(&v.to_be_bytes());
        }
        for v in self.state.iter().flatten() {
            b.extend_from_slice(&v.to_be_bytes());
        }
        Digest32::of_bytes(&b)
    }
}

impl sealed::Checkpoint for HcsnEventCheckpointV1 {}

impl CellCheckpointV1 for HcsnEventCheckpointV1 {
    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 3 * 8 + 32 * self.state.len()
    }
}

impl sealed::Kernel for HcsnEventConfigV1 {}

impl CellKernelV1 for HcsnEventConfigV1 {
    type Checkpoint = HcsnEventCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()?),
                self.width,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&HcsnEventCheckpointV1>,
    ) -> Result<(), CellExecutionError> {
        let config = self.digest()?;
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            if prior.config != config
                || prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence.checked_add(1) != Some(frontier.sequence)
                || frontier.monotonic_micros <= prior.monotonic_micros
                || prior.state.len() != self.width
                || prior.state.iter().flatten().any(|&v| v > ONE)
                || prior.calculate_digest() != prior.digest
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        } else if frontier.sequence != 1 {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&HcsnEventCheckpointV1>,
    ) -> Result<(HcsnEventCheckpointV1, CellKernelSignalV1), CellExecutionError> {
        self.validate_frontier(
            &CellKernelFrontierV1 {
                scope: input.scope_digest,
                objective: input.objective_digest,
                body: input.body_digest,
                sequence: input.sequence,
                monotonic_micros: input.monotonic_micros,
            },
            previous,
        )?;
        if input.ndu_digest.is_zero()
            || input.input_digest.is_zero()
            || input.drive_q24.len() != self.width
            || input.prediction_q24.len() != self.width
            || input
                .drive_q24
                .iter()
                .chain(&input.prediction_q24)
                .any(|value| !(-H..=H).contains(value))
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let state = input
            .drive_q24
            .iter()
            .enumerate()
            .map(|(i, &drive)| {
                let old = previous.map_or([ONE / 2; 8], |p| p.state[i]);
                advance(old, drive)
            })
            .collect();
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = HcsnEventCheckpointV1 {
            config: self.digest()?,
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            state,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        let signals_q24: Vec<i64> = checkpoint.signals_q24().collect();
        let prediction_error_q24 = signals_q24
            .iter()
            .zip(&input.prediction_q24)
            .map(|(&trace, &prediction)| (trace - prediction).abs())
            .sum::<i64>()
            / self.width as i64;
        let active_fraction_ppm = (signals_q24.iter().filter(|&&value| value > 0).count()
            * 1_000_000
            / self.width) as u32;
        Ok((
            checkpoint,
            CellKernelSignalV1 {
                activation_q24: signals_q24,
                active_fraction_ppm,
                prediction_error_q24,
                projection_count: 0,
            },
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;

    #[test]
    fn table_preserves_the_box_and_complementary_observations() {
        let one = u64::from(ONE);
        for row in &TABLE {
            for part in [&row[..3], &row[3..]] {
                assert!(part.iter().map(|&x| u64::from(x)).sum::<u64>() <= one - 3);
            }
        }
        let mut a = [ONE / 2; 8];
        let mut b = a;
        let mut z = 41_u32;
        for j in 0..32768 {
            z = z.wrapping_mul(1664525).wrapping_add(1013904223);
            let v = match j % 8 {
                0 => H,
                1 => -H,
                2 => 0,
                _ => i64::from(z >> 4) - H,
            };
            a = advance(a, v);
            b = advance(b, -v);
            assert!(a.iter().all(|&x| x <= ONE));
            assert_eq!(project(&a), -project(&b));
            for i in 0..8 {
                assert_eq!(a[i], b[i ^ 2]);
            }
        }
    }

    #[test]
    fn state_lineage_clock_and_input_domain_precede_calculation() {
        let d = Digest32::of_bytes(b"kernel");
        let cfg = HcsnEventConfigV1 {
            model_digest: d,
            normalization_digest: d,
            generation: Generation::new(1).unwrap_or_else(|_| panic!("generation")),
            width: 1,
        };
        let mut t = CellKernelTickV1 {
            scope_digest: d,
            objective_digest: d,
            body_digest: d,
            ndu_digest: d,
            input_digest: d,
            sequence: 1,
            monotonic_micros: 1,
            drive_q24: vec![H],
            prediction_q24: vec![0],
        };
        let (prior, _) = cfg.step(&t, None).unwrap_or_else(|_| panic!("initial"));
        t.sequence = 2;
        assert!(cfg.step(&t, Some(&prior)).is_err());
        t.monotonic_micros = u64::MAX;
        let (after, _) = cfg
            .step(&t, Some(&prior))
            .unwrap_or_else(|_| panic!("large gap"));
        t.monotonic_micros = 2;
        let (short, _) = cfg
            .step(&t, Some(&prior))
            .unwrap_or_else(|_| panic!("short gap"));
        assert_eq!(short.state_q30(), after.state_q30());
        assert_ne!(short.digest(), after.digest());
        let mut modified = prior.clone();
        modified.state[0][0] ^= 1;
        assert!(cfg.step(&t, Some(&modified)).is_err());
        modified.state[0][0] = ONE + 1;
        modified.digest = modified.calculate_digest();
        assert!(cfg.step(&t, Some(&modified)).is_err());
        t.drive_q24[0] = H + 1;
        assert!(cfg.step(&t, Some(&prior)).is_err());
        assert!(prior.into_sparse_checkpoint().is_err());
    }
}
