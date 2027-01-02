//! Bounded two-sensor, four-phase Erlang-2 belief profile for the typed owner.
//! Phase 0/1 is positive, 2/3 negative; transitions follow 0->1->2->3->0.
//! The first event anchors time. Forecasting never advances the saved posterior.
//! Replay qualification is for the same binary/platform; supplied runtime and
//! clock identities must be authenticated by the host, not by this parser.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde::Deserialize;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;

const Q: i64 = 1 << 24;
const MAX_GAP: u64 = (1 << 53) - 1;
const FLOOR: f64 = 1.0 / ((1_u64 << 24) as f64);

#[path = "phase_belief_clone.rs"]
pub(crate) mod warm_clone;

#[path = "phase_belief_forecast.rs"]
pub(crate) mod forecast;

#[cfg(feature = "hia-native")]
#[path = "phase_belief_native.rs"]
pub(crate) mod native;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum NumericalBackend {
    RustP32,
    #[cfg(feature = "hia-native")]
    HiaP32B3 {
        build_seal: Digest32,
    },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct NumericPhase {
    schema: String,
    rate_bits: u32,
    // Sensor index, observation (- then +), phase; these are actual F32 weights.
    emission_bits: [[[u32; 4]; 2]; 2],
    max_gap_micros: u64,
    forecast_horizon_micros: u64,
}

/// Frozen numeric weights and physical-clock/numerical-runtime bindings.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PhaseBeliefConfigV1 {
    model_digest: Digest32,
    normalization_digest: Digest32,
    generation: Generation,
    runtime_digest: Digest32,
    clock_epoch: Digest32,
    numeric: NumericPhase,
    numerical_backend: NumericalBackend,
}

impl PhaseBeliefConfigV1 {
    /// Exact numeric bytes define model identity. No state or authority is parsed.
    pub fn parse_numeric(
        bytes: &[u8],
        normalization_digest: Digest32,
        generation: Generation,
        runtime_digest: Digest32,
        clock_epoch: Digest32,
    ) -> Result<Self, CellExecutionError> {
        if bytes.is_empty()
            || bytes.len() > 8192
            || normalization_digest.is_zero()
            || runtime_digest.is_zero()
            || clock_epoch.is_zero()
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let p: NumericPhase =
            serde_json::from_slice(bytes).map_err(|_| CellExecutionError::InvalidDefinition)?;
        let rate = f32::from_bits(p.rate_bits);
        if p.schema != "hepta.phase-belief.numeric.v1"
            || !rate.is_finite()
            || !(1.0e-6..=1.0e6).contains(&rate)
            || !(1..=MAX_GAP).contains(&p.max_gap_micros)
            || p.forecast_horizon_micros > MAX_GAP
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        for sensor in p.emission_bits {
            for phase in 0..4 {
                let negative = f64::from(f32::from_bits(sensor[0][phase]));
                let positive = f64::from(f32::from_bits(sensor[1][phase]));
                if !(FLOOR..=1.0 - FLOOR).contains(&negative)
                    || !(FLOOR..=1.0 - FLOOR).contains(&positive)
                    || negative + positive != 1.0
                {
                    return Err(CellExecutionError::InvalidDefinition);
                }
            }
            if sensor[0][0] != sensor[0][1]
                || sensor[0][2] != sensor[0][3]
                || sensor[1][0] != sensor[1][1]
                || sensor[1][2] != sensor[1][3]
                || sensor[0][0] != sensor[1][2]
                || sensor[0][2] != sensor[1][0]
            {
                return Err(CellExecutionError::InvalidDefinition);
            }
        }
        Ok(Self {
            model_digest: Digest32::of_bytes(bytes),
            normalization_digest,
            generation,
            runtime_digest,
            clock_epoch,
            numeric: p,
            numerical_backend: NumericalBackend::RustP32,
        })
    }

    /// Select the actual B3-admitted static HIA artifact. This creates a distinct
    /// configuration: existing Rust checkpoints and journals cannot be relabeled.
    #[cfg(feature = "hia-native")]
    pub fn parse_numeric_hia(
        bytes: &[u8],
        normalization_digest: Digest32,
        generation: Generation,
        runtime_digest: Digest32,
        clock_epoch: Digest32,
    ) -> Result<Self, CellExecutionError> {
        let mut config = Self::parse_numeric(
            bytes,
            normalization_digest,
            generation,
            runtime_digest,
            clock_epoch,
        )?;
        config.numerical_backend = NumericalBackend::HiaP32B3 {
            build_seal: native::build_seal(),
        };
        Ok(config)
    }

    pub fn model_digest(&self) -> Digest32 {
        self.model_digest
    }

    pub fn digest(&self) -> Digest32 {
        // Version fixes positive Taylor n=0..32, cyclic convolution, operation
        // order, normalization, and the a>=40 rounding-scale mixing cutoff.
        let mut bytes = match self.numerical_backend {
            NumericalBackend::RustP32 => b"hepta.cell.phase-belief.poisson32-square.v1".to_vec(),
            #[cfg(feature = "hia-native")]
            NumericalBackend::HiaP32B3 { build_seal } => {
                let mut bytes = b"hepta.cell.phase-belief.hia-poisson32-square.v1".to_vec();
                bytes.extend_from_slice(build_seal.as_array());
                bytes
            }
        };
        for digest in [
            self.model_digest,
            self.normalization_digest,
            self.runtime_digest,
            self.clock_epoch,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Complete posterior at observation time; construction is private to the kernel.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PhaseBeliefCheckpointV1 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    probability_bits: [u64; 4],
    digest: Digest32,
}

impl PhaseBeliefCheckpointV1 {
    pub fn probability_bits(&self) -> &[u64; 4] {
        &self.probability_bits
    }
    pub fn probabilities(&self) -> [f64; 4] {
        self.probability_bits.map(f64::from_bits)
    }
    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.phase-belief.checkpoint.v1".to_vec();
        for digest in [
            self.config,
            self.scope,
            self.objective,
            self.body,
            self.predecessor,
            self.input,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [self.sequence, self.monotonic_micros]
            .into_iter()
            .chain(self.probability_bits)
        {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

impl sealed::Checkpoint for PhaseBeliefCheckpointV1 {}
impl CellCheckpointV1 for PhaseBeliefCheckpointV1 {
    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 6 * 8
    }
}
impl sealed::Kernel for PhaseBeliefConfigV1 {}

impl CellKernelV1 for PhaseBeliefConfigV1 {
    type Checkpoint = PhaseBeliefCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        #[cfg(feature = "hia-native")]
        native::validate_backend(self)?;
        if runtime.input_feature_dimension != 2
            || runtime.weights_digest != self.model_digest
            || runtime.runtime_digest != self.runtime_digest
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()),
                /*state_width*/ 4,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&PhaseBeliefCheckpointV1>,
    ) -> Result<(), CellExecutionError> {
        #[cfg(feature = "hia-native")]
        native::validate_backend(self)?;
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
            || frontier
                .monotonic_micros
                .checked_add(self.numeric.forecast_horizon_micros)
                .is_none()
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            let p = prior.probabilities();
            let delta = frontier
                .monotonic_micros
                .checked_sub(prior.monotonic_micros);
            if prior.config != self.digest()
                || prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence.checked_add(/*rhs*/ 1) != Some(frontier.sequence)
                || !matches!(delta, Some(dt) if (1..=self.numeric.max_gap_micros).contains(&dt))
                || p.iter().any(|v| !v.is_finite() || v.is_sign_negative())
                || (self.numerical_backend != NumericalBackend::RustP32
                    && p.iter().any(|&v| v > 1.0))
                || (p.iter().sum::<f64>() - 1.0).abs() > 1.0e-12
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
        previous: Option<&PhaseBeliefCheckpointV1>,
    ) -> Result<(PhaseBeliefCheckpointV1, CellKernelSignalV1), CellExecutionError> {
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
            || input.drive_q24.len() != 4
            || input.prediction_q24.len() != 4
            || input.prediction_q24.iter().any(|&v| v != 0)
            || input.drive_q24[2..].iter().any(|&v| v != 0)
            || input.drive_q24[..2]
                .iter()
                .any(|&v| v != -Q && v != 0 && v != Q)
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let elapsed = previous.map_or(0, |p| input.monotonic_micros - p.monotonic_micros);
        let prior = previous.map_or([0.25; 4], PhaseBeliefCheckpointV1::probabilities);
        let (posterior, forecast) = match self.numerical_backend {
            NumericalBackend::RustP32 => {
                let rate = f64::from(f32::from_bits(self.numeric.rate_bits));
                let mut posterior = propagate(prior, rate, elapsed)?;
                // Simultaneous sensor likelihoods are conditionally independent.
                for (sensor, &observation) in input.drive_q24[..2].iter().enumerate() {
                    if observation != 0 {
                        let row = &self.numeric.emission_bits[sensor][usize::from(observation > 0)];
                        for (mass, &bits) in posterior.iter_mut().zip(row) {
                            *mass *= f64::from(f32::from_bits(bits));
                        }
                    }
                }
                posterior = normalize(posterior)?;
                let forecast = propagate(posterior, rate, self.numeric.forecast_horizon_micros)?;
                (posterior, forecast)
            }
            #[cfg(feature = "hia-native")]
            NumericalBackend::HiaP32B3 { .. } => {
                let [p0, p1, p2, p3, _evidence, f0, f1, f2, f3] = native::evaluate(
                    &self.numeric,
                    prior,
                    [input.drive_q24[0], input.drive_q24[1]],
                    elapsed,
                )?;
                ([p0, p1, p2, p3], [f0, f1, f2, f3])
            }
        };
        let plus = ((forecast[0] + forecast[1]) * Q as f64).round() as i64;
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = PhaseBeliefCheckpointV1 {
            config: self.digest(),
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            probability_bits: posterior.map(f64::to_bits),
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        Ok((
            checkpoint,
            CellKernelSignalV1 {
                activation_q24: vec![plus, Q - plus, 0, 0],
                active_fraction_ppm: (u32::from(plus > 0) + u32::from(plus < Q)) * 250_000,
                // Forecast ambiguity, not a measured task error or calibrated risk.
                prediction_error_q24: plus.min(Q - plus),
                projection_count: 0,
            },
        ))
    }
}

fn normalize(mut p: [f64; 4]) -> Result<[f64; 4], CellExecutionError> {
    let evidence: f64 = p.iter().sum();
    if !evidence.is_finite()
        || evidence <= 0.0
        || p.iter().any(|v| !v.is_finite() || v.is_sign_negative())
    {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    for value in &mut p {
        *value /= evidence;
    }
    Ok(p)
}

pub(crate) fn propagate(
    prior: [f64; 4],
    rate: f64,
    micros: u64,
) -> Result<[f64; 4], CellExecutionError> {
    if micros == 0 {
        return Ok(prior);
    }
    let mut a = rate * micros as f64 / 1_000_000.0;
    if a >= 40.0 {
        return Ok([0.25; 4]);
    }
    let mut squares = 0;
    while a > 0.5 {
        a *= 0.5;
        squares += 1;
    }
    // Common exp(-a) cancels under normalization. Tail n>=33 at a<=0.5
    // is far below F64 roundoff, including at most seven convolution squares.
    let mut w = [1.0, 0.0, 0.0, 0.0];
    let mut term = 1.0;
    for n in 1..=32 {
        term *= a / n as f64;
        w[n % 4] += term;
    }
    w = normalize(w)?;
    for _ in 0..squares {
        let mut next = [0.0; 4];
        for (k, value) in next.iter_mut().enumerate() {
            for i in 0..4 {
                *value += w[i] * w[(k + 4 - i) % 4];
            }
        }
        w = normalize(next)?;
    }
    let mut prediction = [0.0; 4];
    for (j, value) in prediction.iter_mut().enumerate() {
        for i in 0..4 {
            *value += prior[i] * w[(j + 4 - i) % 4];
        }
    }
    normalize(prediction)
}

#[cfg(test)]
#[path = "phase_belief_cell_tests.rs"]
mod tests;
