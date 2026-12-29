//! Experimental vector trace for the existing typed Cell owner.
//!
//! The HTR2 snapshot is a separate research format. Its expected digest
//! comes from a previously checked checkpoint. Import does not replay the
//! history or install a state in the owner. The existing journal still
//! reconstructs checkpoints from ticks through CellKernelV1::step.

use std::io::Read;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellExecutionError::StateTransitionRejected;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;

const H: i64 = 8 << 24;
const MAX_TAU: u64 = 86_400_000_000;
const MAGIC: &[u8; 4] = b"HTR2";
// Magic, rule, config + parent + five frame identities, three u64s,
// drive + prediction + internal value per component, final digest.
fn encoded_len(width: usize) -> usize {
    5 + 7 * 32 + 3 * 8 + width * 32 + 32
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum TraceRuleV2 {
    Truncate37 = 37,
    NearestEven48 = 48,
}

impl TraceRuleV2 {
    fn scale(self) -> i128 {
        1_i128 << (self as u8)
    }

    // Round base + num / den exactly once, using the parity of the sum.
    fn rounded(self, base: i128, num: i128, den: i128) -> i128 {
        let b = base + num / den;
        let r = num % den;
        match self {
            Self::Truncate37 if b > 0 && r < 0 => b - 1,
            Self::Truncate37 if b < 0 && r > 0 => b + 1,
            Self::NearestEven48 if 2 * r.abs() > den
                || (2 * r.abs() == den && b % 2 != 0) =>
            {
                b + r.signum()
            }
            _ => b,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalTraceConfigV2 {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub generation: Generation,
    pub width: usize,
    pub time_constant_micros: u64,
    pub rule: TraceRuleV2,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalTraceCheckpointV2 {
    rule: TraceRuleV2,
    config: Digest32,
    predecessor: Digest32,
    // Scope, objective, body, NDU, input. The first three persist across ticks.
    frame: [Digest32; 5],
    sequence: u64,
    monotonic_micros: u64,
    drive: Vec<i64>,
    prediction: Vec<i64>,
    scaled: Vec<i128>,
    digest: Digest32,
}

impl TemporalTraceCheckpointV2 {
    pub fn scaled(&self) -> &[i128] {
        &self.scaled
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    pub fn trace_q24(&self) -> Vec<i64> {
        self.scaled
            .iter()
            .map(|&x| self.rule.rounded(0, x, self.rule.scale()) as i64)
            .collect()
    }

    fn payload(&self) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(self.bounded_encoded_bytes());
        bytes.extend_from_slice(MAGIC);
        bytes.push(self.rule as u8);
        for d in [self.config, self.predecessor].iter().chain(&self.frame) {
            bytes.extend_from_slice(d.as_array());
        }
        for n in [self.sequence, self.monotonic_micros, self.scaled.len() as u64] {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        for value in self.drive.iter().chain(&self.prediction) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in &self.scaled {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes
    }

    /// Canonical HTR2. All integers are big endian, including signed i128.
    pub fn encode(&self) -> Vec<u8> {
        let mut bytes = self.payload();
        bytes.extend_from_slice(self.digest.as_array());
        bytes
    }
}

impl sealed::Checkpoint for TemporalTraceCheckpointV2 {}

impl CellCheckpointV1 for TemporalTraceCheckpointV2 {
    fn digest(&self) -> Digest32 {
        self.digest
    }

    fn sequence(&self) -> u64 {
        self.sequence
    }

    fn bounded_encoded_bytes(&self) -> usize {
        encoded_len(self.scaled.len())
    }
}

fn take<const N: usize>(src: &mut &[u8]) -> Result<[u8; N], CellExecutionError> {
    let mut field = [0_u8; N];
    src.read_exact(&mut field).map_err(|_| StateTransitionRejected)?;
    Ok(field)
}

fn valid_vectors(width: usize, drive: &[i64], prediction: &[i64]) -> bool {
    drive.len() == width
        && prediction.len() == width
        && drive.iter().chain(prediction).all(|v| (-H..=H).contains(v))
}

impl TemporalTraceConfigV2 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || !(1..=256).contains(&self.width)
            || !(1..=MAX_TAU).contains(&self.time_constant_micros)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.temporal-trace.config.v2".to_vec();
        bytes.push(self.rule as u8);
        bytes.extend_from_slice(self.model_digest.as_array());
        bytes.extend_from_slice(self.normalization_digest.as_array());
        for n in [self.generation.get(), self.width as u64, self.time_constant_micros] {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    fn check(&self, state: &TemporalTraceCheckpointV2) -> Result<(), CellExecutionError> {
        let f = self.rule.scale();
        let bound = i128::from(H) * f;
        if state.config != self.digest()?
            || state.rule != self.rule
            || state.frame.iter().any(|v| v.is_zero())
            || state.sequence == 0
            || state.sequence > state.monotonic_micros
            || (state.sequence == 1) != state.predecessor.is_zero()
            || !valid_vectors(self.width, &state.drive, &state.prediction)
            || state.scaled.len() != self.width
            || state.scaled.iter().any(|v| !(-bound..=bound).contains(v))
            || (state.sequence == 1
                && state.scaled.iter().zip(&state.drive).any(|(&x, &d)| x != i128::from(d) * f))
            || state.digest != Digest32::of_bytes(&state.payload())
        {
            return Err(StateTransitionRejected);
        }
        Ok(())
    }

    /// Restore from this configuration and an independently retained digest.
    /// No predecessor vector or feature/model call is required.
    pub fn restore(
        &self,
        mut src: &[u8],
        expected: Digest32,
    ) -> Result<TemporalTraceCheckpointV2, CellExecutionError> {
        let config = self.digest()?;
        if src.len() != encoded_len(self.width)
            || take::<4>(&mut src)? != *MAGIC
            || take::<1>(&mut src)? != [self.rule as u8]
            || take::<32>(&mut src)? != *config.as_array()
        {
            return Err(StateTransitionRejected);
        }
        let predecessor = Digest32::from_array(take(&mut src)?);
        let mut frame = [Digest32::ZERO; 5];
        for d in &mut frame {
            *d = Digest32::from_array(take(&mut src)?);
        }
        let sequence = u64::from_be_bytes(take(&mut src)?);
        let monotonic_micros = u64::from_be_bytes(take(&mut src)?);
        if u64::from_be_bytes(take(&mut src)?) != self.width as u64 {
            return Err(StateTransitionRejected);
        }
        let mut drive = vec![0; self.width];
        let mut prediction = vec![0; self.width];
        for v in drive.iter_mut().chain(&mut prediction) {
            *v = i64::from_be_bytes(take(&mut src)?);
        }
        let mut scaled = vec![0; self.width];
        for v in &mut scaled {
            *v = i128::from_be_bytes(take(&mut src)?);
        }
        if take::<32>(&mut src)? != *expected.as_array() || !src.is_empty() {
            return Err(StateTransitionRejected);
        }
        let state = TemporalTraceCheckpointV2 {
            rule: self.rule,
            config,
            predecessor,
            frame,
            sequence,
            monotonic_micros,
            drive,
            prediction,
            scaled,
            digest: expected,
        };
        self.check(&state)?;
        Ok(state)
    }
}

impl sealed::Kernel for TemporalTraceConfigV2 {}

impl CellKernelV1 for TemporalTraceConfigV2 {
    type Checkpoint = TemporalTraceCheckpointV2;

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
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        self.digest()?;
        let ids = [frontier.scope, frontier.objective, frontier.body];
        if ids.iter().any(|v| v.is_zero()) || frontier.monotonic_micros == 0 {
            return Err(StateTransitionRejected);
        }
        if let Some(state) = previous {
            self.check(state)?;
            if state.frame[..3] != ids
                || state.sequence.checked_add(1) != Some(frontier.sequence)
                || frontier.monotonic_micros <= state.monotonic_micros
            {
                return Err(StateTransitionRejected);
            }
        } else if frontier.sequence != 1 {
            return Err(StateTransitionRejected);
        }
        Ok(())
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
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
            || !valid_vectors(self.width, &input.drive_q24, &input.prediction_q24)
        {
            return Err(StateTransitionRejected);
        }
        let f = self.rule.scale();
        let tau = i128::from(self.time_constant_micros);
        let mut scaled = Vec::with_capacity(self.width);
        for (i, &drive) in input.drive_q24.iter().enumerate() {
            let d = i128::from(drive) * f;
            let y = if let Some(prior) = previous {
                let x = prior.scaled[i];
                let dt = i128::from(input.monotonic_micros - prior.monotonic_micros);
                // |x-d| <= 2^76 and tau < 2^37. Never multiply dt by d.
                let next = self.rule.rounded(d, tau * (x - d), tau + dt);
                if !(x.min(d)..=x.max(d)).contains(&next) {
                    return Err(StateTransitionRejected);
                }
                next
            } else {
                d
            };
            scaled.push(y);
        }
        let mut state = TemporalTraceCheckpointV2 {
            rule: self.rule,
            config: self.digest()?,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            frame: [
                input.scope_digest,
                input.objective_digest,
                input.body_digest,
                input.ndu_digest,
                input.input_digest,
            ],
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            drive: input.drive_q24.clone(),
            prediction: input.prediction_q24.clone(),
            scaled,
            digest: Digest32::ZERO,
        };
        state.digest = Digest32::of_bytes(&state.payload());
        let activation_q24 = state.trace_q24();
        let active = activation_q24.iter().filter(|&&v| v > 0).count();
        let error = activation_q24
            .iter()
            .zip(&state.prediction)
            .map(|(&x, &p)| (x - p).abs())
            .sum::<i64>();
        let signal = CellKernelSignalV1 {
            activation_q24,
            active_fraction_ppm: (active * 1_000_000 / self.width) as u32,
            prediction_error_q24: error / self.width as i64,
            projection_count: 0,
        };
        Ok((state, signal))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cell_test_support::checked;
    use crate::cell_test_support::d;
    use crate::cell_test_support::definition;

    const RULES: [TraceRuleV2; 2] = [TraceRuleV2::Truncate37, TraceRuleV2::NearestEven48];

    fn config(rule: TraceRuleV2, tau: u64, width: usize) -> TemporalTraceConfigV2 {
        let base = definition();
        let config = TemporalTraceConfigV2 {
            model_digest: base.native.model_digest,
            normalization_digest: base.native.normalization_digest,
            generation: base.native.generation,
            width,
            time_constant_micros: tau,
            rule,
        };
        let mut runtime = base.runtime;
        runtime.native_config_digest = checked(config.digest());
        runtime.state_width = width;
        checked(config.validate_runtime(&runtime));
        config
    }

    fn tick(sequence: u64, time: u64, drive: Vec<i64>) -> CellKernelTickV1 {
        CellKernelTickV1 {
            scope_digest: d("scope"),
            objective_digest: d("objective"),
            body_digest: d("body"),
            ndu_digest: d("ndu"),
            input_digest: Digest32::of_bytes(&sequence.to_be_bytes()),
            sequence,
            monotonic_micros: time,
            prediction_q24: vec![0; drive.len()],
            drive_q24: drive,
        }
    }

    fn cold(
        kernel: &TemporalTraceConfigV2,
        original: &TemporalTraceCheckpointV2,
    ) -> TemporalTraceCheckpointV2 {
        let bytes = original.encode();
        assert_eq!(bytes.len(), original.bounded_encoded_bytes());
        assert_eq!(bytes.len(), 285 + 32 * kernel.width);
        let restored = checked(kernel.restore(&bytes, original.digest()));
        assert_eq!(&restored, original);
        assert_eq!(restored.encode(), bytes);
        restored
    }

    #[test]
    fn restored_vector_continues_exactly() {
        for rule in RULES {
            let kernel = config(rule, 10, 4);
            let first = tick(1, 10, vec![6, -4, 1, -1]);
            let (initial, signal) = checked(kernel.step(&first, None));
            assert_eq!(signal.activation_q24, first.drive_q24);
            assert_eq!(initial.sequence(), 1);
            assert_eq!(initial.predecessor, Digest32::ZERO);
            let mut second = tick(2, 20, vec![0, 0, 1, -1]);
            second.ndu_digest = d("next-ndu");
            second.prediction_q24 = vec![1, 1, 0, 0];
            let (state, output) = checked(kernel.step(&second, Some(&initial)));
            assert_eq!(
                checked(kernel.step(&second, Some(&cold(&kernel, &initial)))),
                (state.clone(), output.clone())
            );
            assert_eq!(state.predecessor, initial.digest());
            assert_eq!(state.frame[3], second.ndu_digest);
            assert_eq!(state.frame[4], second.input_digest);
            assert_eq!(state.sequence(), 2);
            assert_eq!(state.monotonic_micros(), 20);
            assert_eq!(output.activation_q24, vec![3, -2, 1, -1]);
            assert_eq!(output.active_fraction_ppm, 500_000);
            assert_eq!(output.prediction_error_q24, 1);
            assert_eq!(output.projection_count, 0);
            let third = tick(3, 21, vec![5, -6, -7, 7]);
            let uninterrupted = checked(kernel.step(&third, Some(&state)));
            let recovered = cold(&kernel, &state);
            assert_eq!(checked(kernel.step(&third, Some(&recovered))), uninterrupted);
        }
    }

    #[test]
    fn both_rules_preserve_hidden_state() {
        const Q: i64 = 1 << 24;
        let mut ids = Vec::new();
        for rule in RULES {
            let kernel = config(rule, MAX_TAU, 4);
            ids.push(checked(kernel.digest()));
            let (start, _) = checked(kernel.step(&tick(1, 1, vec![0; 4]), None));
            let next = tick(2, 2, vec![Q, -Q, 1, -1]);
            let (state, signal) = checked(kernel.step(&next, Some(&start)));
            assert_eq!(signal.activation_q24, vec![0; 4]);
            assert!(state.scaled()[0] > 0);
            assert!(state.scaled()[2] > 0);
            assert_eq!(state.scaled()[0], -state.scaled()[1]);
            assert_eq!(state.scaled()[2], -state.scaled()[3]);
            let recovered = cold(&kernel, &state);
            let next = tick(3, 3, vec![Q, -Q, 1, -1]);
            let resumed = checked(kernel.step(&next, Some(&recovered)));
            assert_eq!(resumed, checked(kernel.step(&next, Some(&state))));
            assert!(resumed.0.scaled()[0] > state.scaled()[0]);

            let halfway = tick(2, 1 + MAX_TAU, vec![1, 3, -1, -3]);
            let (ties, signal) = checked(kernel.step(&halfway, Some(&start)));
            let half = rule.scale() / 2;
            assert_eq!(ties.scaled(), &[half, 3 * half, -half, -3 * half]);
            let expected = match rule {
                TraceRuleV2::Truncate37 => vec![0, 1, 0, -1],
                TraceRuleV2::NearestEven48 => vec![0, 2, 0, -2],
            };
            assert_eq!(signal.activation_q24, expected);
        }
        assert_ne!(ids[0], ids[1]);
    }

    #[test]
    fn full_width_clock_and_drive_limits() {
        for rule in RULES {
            for width in [1, 256] {
                let kernel = config(rule, 1, width);
                let first = tick(1, 1, vec![-H; width]);
                let (initial, _) = checked(kernel.step(&first, None));
                let mut last = tick(2, u64::MAX, vec![H; width]);
                last.prediction_q24 = vec![-H; width];
                let (state, signal) = checked(kernel.step(&last, Some(&initial)));
                // Here tau + dt = u64::MAX. The scaled distance from drive
                // is 2^65 / (2^64-1) or 2^76 / (2^64-1), respectively.
                let (distance, displayed) = match rule {
                    TraceRuleV2::Truncate37 => (3, H - 1),
                    TraceRuleV2::NearestEven48 => (4096, H),
                };
                let exact = i128::from(H) * rule.scale() - distance;
                assert_eq!(state.scaled(), vec![exact; width].as_slice());
                assert_eq!(signal.activation_q24, vec![displayed; width]);
                assert_eq!(signal.prediction_error_q24, H + displayed);
                assert_eq!(cold(&kernel, &state).monotonic_micros(), u64::MAX);
            }
        }
    }
}
