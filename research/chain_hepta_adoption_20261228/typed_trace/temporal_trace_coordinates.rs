//! Experimental coordinate-wise trace. This is a separate frozen kernel
//! and checkpoint format. Existing owner definitions are not rewritten.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellExecutionError::InvalidDefinition;
use crate::CellExecutionError::StateTransitionRejected;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;
use crate::temporal_trace_v2::TraceRuleV2;

const H: i64 = 8 << 24;
const MAX_TAU: u64 = 86_400_000_000;
const MAGIC: &[u8; 5] = b"HTC2\x01";
const HEADER: usize = 5 + 8 * 32 + 3 * 8;
const ROW: usize = 5 + 4 + 4 + 16;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CoordinateMode {
    pub tau_micros: u64,
    pub rule: TraceRuleV2,
}

impl CoordinateMode {
    fn bytes(self) -> Result<[u8; 5], CellExecutionError> {
        if !(1..=MAX_TAU).contains(&self.tau_micros) {
            return Err(InvalidDefinition);
        }
        let tag = (self.rule == TraceRuleV2::NearestEven48) as u64;
        let bytes = (2 * (self.tau_micros - 1) + tag).to_be_bytes();
        Ok([bytes[3], bytes[4], bytes[5], bytes[6], bytes[7]])
    }

    fn scale(self) -> i128 {
        1_i128 << (self.rule as u8)
    }

    fn advance(self, prior: i128, drive: i64, dt: u64) -> i128 {
        let tau = i128::from(self.tau_micros);
        let d = i128::from(drive) * self.scale();
        // |tau*(prior-d)| < 2^113. No product of a u64 interval and d.
        rounded(self.rule, d, tau * (prior - d), tau + i128::from(dt))
    }
}

// Use Euclidean division here, independently of the scalar kernel. The
// exact value lies in [floor, floor+1). The remainder is never negative.
fn rounded(rule: TraceRuleV2, base: i128, numerator: i128, denominator: i128) -> i128 {
    let floor = base + numerator.div_euclid(denominator);
    let r = numerator.rem_euclid(denominator);
    let up = match rule {
        TraceRuleV2::Truncate37 => floor < 0 && r != 0,
        TraceRuleV2::NearestEven48 => {
            2 * r > denominator || (2 * r == denominator && floor % 2 != 0)
        }
    };
    floor + up as i128
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CoordinateTraceConfig {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub weights_digest: Digest32,
    pub generation: Generation,
    pub modes: Vec<CoordinateMode>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CoordinateCheckpoint {
    // HTC2 | format | config, weights, predecessor, scope, objective, body,
    // NDU, input | sequence,time,width | rows | digest of preceding bytes.
    // A row holds a u40 mode, two i32 Q24 channels and an i128 trace.
    // Every field is big endian. Only validated constructors create this type.
    wire: Box<[u8]>,
    digest: Digest32,
    sequence: u64,
    time: u64,
}

fn read<const N: usize>(bytes: &[u8], offset: usize) -> [u8; N] {
    let mut value = [0; N];
    value.copy_from_slice(&bytes[offset..offset + N]);
    value
}

impl CoordinateCheckpoint {
    pub fn encoded(&self) -> &[u8] {
        &self.wire
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.time
    }

    fn rows(&self) -> impl Iterator<Item = &[u8]> {
        self.wire[HEADER..self.wire.len() - 32].chunks_exact(ROW)
    }

    pub fn scaled(&self) -> Vec<i128> {
        self.rows().map(|row| i128::from_be_bytes(read(row, 13))).collect()
    }

    pub fn trace_q24(&self) -> Vec<i64> {
        self.rows()
            .map(|row| {
                let rule = if row[4] & 1 == 0 {
                    TraceRuleV2::Truncate37
                } else {
                    TraceRuleV2::NearestEven48
                };
                let x = i128::from_be_bytes(read(row, 13));
                rounded(rule, 0, x, 1_i128 << (rule as u8)) as i64
            })
            .collect()
    }
}

impl sealed::Checkpoint for CoordinateCheckpoint {}

impl CellCheckpointV1 for CoordinateCheckpoint {
    fn digest(&self) -> Digest32 {
        self.digest
    }

    fn sequence(&self) -> u64 {
        self.sequence
    }

    fn bounded_encoded_bytes(&self) -> usize {
        self.wire.len()
    }
}

impl CoordinateTraceConfig {
    pub fn new(
        model_digest: Digest32,
        normalization_digest: Digest32,
        weights_digest: Digest32,
        generation: Generation,
        modes: Vec<CoordinateMode>,
    ) -> Result<Self, CellExecutionError> {
        let config = Self {
            model_digest,
            normalization_digest,
            weights_digest,
            generation,
            modes,
        };
        config.digest()?;
        Ok(config)
    }

    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || self.weights_digest.is_zero()
            || !(1..=256).contains(&self.modes.len())
        {
            return Err(InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.coordinate-trace.htc2.config.v1".to_vec();
        for digest in [self.model_digest, self.normalization_digest, self.weights_digest] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(&(self.modes.len() as u64).to_be_bytes());
        for mode in &self.modes {
            bytes.extend_from_slice(&mode.bytes()?);
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn encoded_len(&self) -> Result<usize, CellExecutionError> {
        self.digest()?;
        Ok(HEADER + ROW * self.modes.len() + 32)
    }

    /// Expected identity comes from an independently retained checkpoint.
    /// Loading a checkpoint does not replace the owner's journal recovery.
    pub fn restore(
        &self,
        bytes: &[u8],
        expected: Digest32,
    ) -> Result<CoordinateCheckpoint, CellExecutionError> {
        if bytes.len() != self.encoded_len()? {
            return Err(StateTransitionRejected);
        }
        self.decode(bytes.into(), expected)
    }

    fn decode(
        &self,
        wire: Box<[u8]>,
        expected: Digest32,
    ) -> Result<CoordinateCheckpoint, CellExecutionError> {
        let size = self.encoded_len()?;
        if wire.len() != size
            || &wire[..5] != MAGIC
            || &wire[5..37] != self.digest()?.as_array()
            || &wire[37..69] != self.weights_digest.as_array()
            || &wire[size - 32..] != expected.as_array()
            || Digest32::of_bytes(&wire[..size - 32]) != expected
        {
            return Err(StateTransitionRejected);
        }
        let sequence = u64::from_be_bytes(read(&wire, 261));
        let time = u64::from_be_bytes(read(&wire, 269));
        let width = u64::from_be_bytes(read(&wire, 277));
        if sequence == 0 || sequence > time
            || width != self.modes.len() as u64
            || (sequence == 1) != Digest32::from_array(read(&wire, 69)).is_zero()
            || [101, 133, 165, 197, 229].iter()
                .any(|&i| Digest32::from_array(read(&wire, i)).is_zero())
        {
            return Err(StateTransitionRejected);
        }
        let state = CoordinateCheckpoint { wire, digest: expected, sequence, time };
        for (row, mode) in state.rows().zip(&self.modes) {
            let drive = i64::from(i32::from_be_bytes(read(row, 5)));
            let prediction = i64::from(i32::from_be_bytes(read(row, 9)));
            let x = i128::from_be_bytes(read(row, 13));
            let limit = i128::from(H) * mode.scale();
            if row[..5] != mode.bytes()?
                || !(-H..=H).contains(&drive)
                || !(-H..=H).contains(&prediction)
                || !(-limit..=limit).contains(&x)
                || (sequence == 1 && x != i128::from(drive) * mode.scale())
            {
                return Err(StateTransitionRejected);
            }
        }
        Ok(state)
    }
}

impl sealed::Kernel for CoordinateTraceConfig {}

impl CellKernelV1 for CoordinateTraceConfig {
    type Checkpoint = CoordinateCheckpoint;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if self.weights_digest != runtime.weights_digest {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()?),
                self.modes.len(),
            )
            .map_err(|_| InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        let config = self.digest()?;
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
        {
            return Err(StateTransitionRejected);
        }
        if let Some(prior) = previous {
            // The checkpoint is immutable and built only by decode.
            let bytes = prior.encoded();
            if bytes.len() != self.encoded_len()?
                || &bytes[5..37] != config.as_array()
                || &bytes[101..133] != frontier.scope.as_array()
                || &bytes[133..165] != frontier.objective.as_array()
                || &bytes[165..197] != frontier.body.as_array()
                || prior.sequence.checked_add(1) != Some(frontier.sequence)
                || frontier.monotonic_micros <= prior.time
                || Digest32::of_bytes(&bytes[..bytes.len() - 32]) != prior.digest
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
        let width = self.modes.len();
        if input.ndu_digest.is_zero() || input.input_digest.is_zero()
            || input.drive_q24.len() != width
            || input.prediction_q24.len() != width
            || input.drive_q24.iter().chain(&input.prediction_q24)
                .any(|v| !(-H..=H).contains(v))
        {
            return Err(StateTransitionRejected);
        }
        let mut bytes = Vec::with_capacity(self.encoded_len()?);
        bytes.extend_from_slice(MAGIC);
        for digest in [
            self.digest()?,
            self.weights_digest,
            previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input.scope_digest,
            input.objective_digest,
            input.body_digest,
            input.ndu_digest,
            input.input_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for n in [input.sequence, input.monotonic_micros, width as u64] {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        for (i, &mode) in self.modes.iter().enumerate() {
            let drive = input.drive_q24[i];
            let scaled = if let Some(prior) = previous {
                let prior_x = i128::from_be_bytes(read(prior.encoded(), HEADER + ROW * i + 13));
                let d = i128::from(drive) * mode.scale();
                let y = mode.advance(prior_x, drive, input.monotonic_micros - prior.time);
                if !(prior_x.min(d)..=prior_x.max(d)).contains(&y) {
                    return Err(StateTransitionRejected);
                }
                y
            } else {
                i128::from(drive) * mode.scale()
            };
            bytes.extend_from_slice(&mode.bytes()?);
            bytes.extend_from_slice(&(drive as i32).to_be_bytes());
            bytes.extend_from_slice(&(input.prediction_q24[i] as i32).to_be_bytes());
            bytes.extend_from_slice(&scaled.to_be_bytes());
        }
        let digest = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(digest.as_array());
        let state = self.decode(bytes.into_boxed_slice(), digest)?;
        let activation_q24 = state.trace_q24();
        let active = activation_q24.iter().filter(|&&v| v > 0).count();
        let error: i64 = activation_q24.iter().zip(&input.prediction_q24)
            .map(|(&x, &p)| (x - p).abs()).sum();
        Ok((state, CellKernelSignalV1 {
            activation_q24,
            active_fraction_ppm: (active * 1_000_000 / width) as u32,
            prediction_error_q24: error / width as i64,
            projection_count: 0,
        }))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cell_test_support::checked;
    use crate::cell_test_support::d;
    use crate::cell_test_support::definition;
    use crate::cell_test_support::id;
    use crate::cell_test_support::input;
    use crate::cell_test_support::scope;
    use crate::temporal_trace_v2::TemporalTraceConfigV2;
    use crate::temporal_trace_v2::TraceRuleV2::NearestEven48;
    use crate::temporal_trace_v2::TraceRuleV2::Truncate37;
    use crate::*;
    use codex_hepta_infer_core::NeuronFeatureObservationV1;
    use codex_hepta_infer_core::NeuronFeatureReceiptV1;
    use codex_hepta_infer_core::NeuronFeatureRequestV1;
    use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
    use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
    use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
    use codex_hepta_types::AuthorityPosture;
    use std::cell::Cell;
    use std::fs;
    use std::fs::OpenOptions;

    const Q: i64 = 1 << 24;

    fn mode(tau_micros: u64, rule: TraceRuleV2) -> CoordinateMode {
        CoordinateMode { tau_micros, rule }
    }

    fn kernel(modes: Vec<CoordinateMode>) -> CoordinateTraceConfig {
        let base = definition();
        checked(CoordinateTraceConfig::new(
            base.native.model_digest,
            base.native.normalization_digest,
            base.runtime.weights_digest,
            base.native.generation,
            modes,
        ))
    }

    fn tick(sequence: u64, time: u64, drive: Vec<i64>) -> CellKernelTickV1 {
        CellKernelTickV1 {
            scope_digest: d("coordinate-test"),
            objective_digest: d("temporal"),
            body_digest: d("body"),
            ndu_digest: d("observation"),
            input_digest: Digest32::of_bytes(&sequence.to_be_bytes()),
            sequence,
            monotonic_micros: time,
            prediction_q24: vec![0; drive.len()],
            drive_q24: drive,
        }
    }

    fn cold(config: &CoordinateTraceConfig, state: &CoordinateCheckpoint) -> CoordinateCheckpoint {
        let restored = checked(config.restore(state.encoded(), state.digest()));
        assert_eq!(&restored, state);
        assert_eq!(restored.encoded(), state.encoded());
        assert_eq!(restored.bounded_encoded_bytes(), 317 + 29 * config.modes.len());
        restored
    }

    #[test]
    fn uniform_matches_scalar_kernel() {
        for rule in [Truncate37, NearestEven48] {
            for tau in [1, 10, 65_537, MAX_TAU] {
                let cfg = kernel(vec![mode(tau, rule); 8]);
                let reference = TemporalTraceConfigV2 {
                    model_digest: cfg.model_digest,
                    normalization_digest: cfg.normalization_digest,
                    generation: cfg.generation,
                    width: 8,
                    time_constant_micros: tau,
                    rule,
                };
                let mut previous = None;
                let mut baseline = None;
                let mut drive = vec![-H, -Q, -3, -1, 0, 1, 3, H];
                for (i, time) in [1, 2, 3, 13, 65_550, u64::MAX].into_iter().enumerate() {
                    let frame = tick(1 + i as u64, time, drive.clone());
                    let (p, signal) = checked(cfg.step(&frame, previous.as_ref()));
                    let (v, wanted) = checked(reference.step(&frame, baseline.as_ref()));
                    assert_eq!(p.scaled().as_slice(), v.scaled());
                    assert_eq!(p.trace_q24(), v.trace_q24());
                    assert_eq!(signal, wanted);
                    previous = Some(cold(&cfg, &p));
                    baseline = Some(v);
                    drive.rotate_left(3);
                }
            }
        }
    }

    #[test]
    fn mixed_scales_roundtrip_and_continue() {
        let cfg = kernel(vec![
            mode(1, NearestEven48), mode(MAX_TAU, NearestEven48),
            mode(1, Truncate37), mode(1, NearestEven48),
            mode(1, Truncate37), mode(1, NearestEven48),
        ]);
        let mut reordered = cfg.clone();
        reordered.modes.swap(0, 1);
        assert_ne!(checked(cfg.digest()), checked(reordered.digest()));
        let (first, _) = checked(cfg.step(&tick(1, 1, vec![0; 6]), None));
        let next = tick(2, 2, vec![Q, Q, 3, 3, -3, -3]);
        let (state, signal) = checked(cfg.step(&next, Some(&first)));
        assert_eq!(signal.activation_q24, vec![Q / 2, 0, 1, 2, -1, -2]);
        assert_eq!(state.scaled()[1], 54_657_019_477);
        let restored = cold(&cfg, &state);
        let third = tick(3, 1_002, vec![Q, Q, 1, 1, -1, -1]);
        let after = checked(cfg.step(&third, Some(&restored)));
        assert_eq!(after, checked(cfg.step(&third, Some(&state))));
        assert!(after.0.scaled()[1] > state.scaled()[1]);
        assert_eq!(after.0.sequence(), 3);
    }

    #[test]
    fn spectrum_151_step() {
        // Frozen, ordered microsecond constants. Each tau is the nearest
        // even integer to 1e6/rate, clipped to [1, 86_400_000_000].
        const TAUS: [u64; 151] = [
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            86400000000, 86400000000, 86400000000, 86400000000, 86400000000, 86400000000,
            64630986294, 42882126143, 28451936880, 18877625366, 12525148673, 8310332801,
            5513837246, 3658385518, 2427308607, 1610499233, 1068552953, 708976068,
            470399771, 312106367, 207079999, 137395871, 91161027, 60484589,
            40131026, 26626605, 17666532, 11721598, 7777184, 5160097,
            3423682, 2271585, 1507178, 1000000, 663492, 440221,
            292083, 193795, 128581, 85313, 56604, 37556,
            24918, 16533, 10970, 7278, 4829, 3204,
            2126, 1410, 936, 621, 412, 273,
            181, 120, 80, 53, 35, 23,
            15, 10, 7, 5, 3, 2,
            1, 1, 1, 1, 1, 1,
            1, 1, 1, 1, 1, 1,
            1, 1, 1, 1, 1, 1,
            1, 1, 1, 1, 1, 1,
            1, 1, 1, 1, 1, 1,
            1, 1, 1, 1, 1, 1,
            1, 1, 1, 1, 1, 1,
            1,
        ];
        const EXPECTED: [i64; 151] = [
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 0,
            0, 0, 1, 1, 1, 2,
            3, 5, 7, 10, 16, 24,
            36, 54, 81, 122, 184, 277,
            418, 630, 950, 1431, 2157, 3251,
            4899, 7382, 11124, 16760, 25248, 38025,
            57244, 86128, 129473, 194376, 291251, 435139,
            647319, 956894, 1401605, 2026723, 2878232, 3990775,
            5366992, 6961500, 8665917, 10349917, 11881881, 13179274,
            14205941, 14979657, 15534459, 15932779, 16209871, 16400016,
            16529277, 16611105, 16660592, 16693747, 16727035, 16743729,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456, 16760456, 16760456, 16760456, 16760456, 16760456,
            16760456,
        ];
        let cfg = kernel(TAUS.into_iter().map(|t| mode(t, NearestEven48)).collect());
        let (start, _) = checked(cfg.step(&tick(1, 1, vec![0; 151]), None));
        let (state, signal) = checked(cfg.step(&tick(2, 1_001, vec![Q; 151]), Some(&start)));
        let recovered = cold(&cfg, &state);
        assert_eq!(recovered.bounded_encoded_bytes(), 4_696);
        assert_eq!(signal.activation_q24.as_slice(), &EXPECTED);
        assert_eq!(recovered.trace_q24().as_slice(), &EXPECTED);
        // Positive-only direct rational oracle, independent of translated division.
        for (&tau, actual) in TAUS.iter().zip(recovered.scaled()) {
            let n = (i128::from(Q) << 48) * 1000;
            let s = i128::from(tau) + 1000;
            let q = n / s;
            let r = n % s;
            let expected = q + (2 * r > s || (2 * r == s && q % 2 != 0)) as i128;
            assert_eq!(actual, expected);
        }
        assert_eq!(signal.activation_q24.iter().sum::<i64>(), 983_541_555);
    }

    struct Encoder(Cell<usize>);

    impl CellInputEncoderV1<CoordinateTraceConfig> for Encoder {
        fn encode(
            &self,
            request: &CellEncodingRequestV1<'_, CoordinateTraceConfig>,
        ) -> Result<CellEncodedInputV1, CellExecutionError> {
            self.0.set(self.0.get() + 1);
            let prior = request.checkpoint.map_or(0, |p| p.trace_q24()[0]);
            Ok(CellEncodedInputV1 {
                encoder_digest: request.encoder_digest,
                feature_vector_q24: vec![Q, prior],
                consumed_bytes: request.observation.len(),
                truncated_bytes: 0,
            })
        }
    }

    struct Control(usize);

    impl NeuronInferenceControlPort for Control {
        fn execute_feature(
            &mut self,
            request: &NeuronFeatureRequestV1,
        ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
            assert_eq!(request.weights_digest, d("weights"));
            assert_eq!(request.expected_output_width, 256);
            let prior = if self.0 == 0 { 0 } else { Q };
            assert_eq!(request.feature_vector_q24, vec![Q, prior]);
            self.0 += 1;
            let mut drive = vec![0; 256];
            drive[..32].fill(Q);
            // The second drive depends on the checkpoint read after reopen.
            drive[0] += request.feature_vector_q24[1];
            drive[31] = H;
            drive[32] = -H;
            build_neuron_feature_receipt_v1(
                request,
                NeuronModelRuntimeTupleV1 {
                    model_id: request.model_id.clone(),
                    model_manifest_digest: d("manifest"),
                    weights_digest: request.weights_digest,
                    tokenizer_digest: d("tokenizer"),
                    preprocessor_digest: d("preprocessor"),
                    quantization_digest: d("quantization"),
                    runtime_digest: d("runtime"),
                    device_digest: d("device"),
                },
                NeuronFeatureObservationV1 {
                    encoder_digest: request.encoder_digest,
                    head_digest: request.head_digest,
                    prediction_q24: drive.clone(),
                    drive_q24: drive,
                    queue_age_micros: 3,
                    latency_micros: 20,
                    observed_memory_bytes: 4096,
                    transient_allocation_bytes: 4096,
                    status: NeuronFeatureTerminalStatusV1::Succeeded,
                },
            )
            .map_err(|_| NeuronModelError::Rejected)
        }
    }

    #[test]
    fn owner_reopens_and_consumes() {
        let native = kernel((0..256).map(|i| match i % 4 {
            0 => mode(10, NearestEven48),
            1 => mode(MAX_TAU, Truncate37),
            2 => mode(1, Truncate37),
            _ => mode(1000, NearestEven48),
        }).collect());
        let base = definition();
        let mut runtime = base.runtime;
        runtime.native_config_digest = checked(native.digest());
        runtime.state_width = 256;
        assert_eq!(runtime.resource_envelope.checkpoint_bytes, 8192);
        let spec = CellDefinitionV1 {
            cell_id: base.cell_id,
            bundle_digest: d("coordinate-trace-test-bundle"),
            state_schema_digest: d("htc2-test-schema"),
            runtime,
            native,
            candidates: base.candidates,
            max_input_bytes: base.max_input_bytes,
            max_queue_age_micros: base.max_queue_age_micros,
            max_resident_bytes: base.max_resident_bytes,
        };
        let dir = std::env::temp_dir().join(format!("hepta-htc2-{}", std::process::id()));
        checked(fs::create_dir(&dir));
        let file = |name: &str| {
            checked(OpenOptions::new().read(true).write(true)
                .create(true).truncate(false).open(dir.join(name)))
        };
        let open = || {
            let witness = checked(FileAnchorWitnessStore::open(
                file("witness"),
                JournalScope {
                    scope_digest: d("htc2-owner-journal"),
                    objective_digest: d("htc2-journal-owner"),
                },
                checked(Generation::new(1)),
                64,
            ));
            checked(CellOwnerJournalV1::open(
                file("journal"),
                witness,
                vec![CellJournalPartitionV1 {
                    scope: scope("run1"),
                    definition: spec.clone(),
                    source_frontier: d("frontier"),
                    writer_epoch: 1,
                }],
                64,
            ))
        };
        let encoder = Encoder(Cell::new(0));
        let mut control = Control(0);
        let mut journal = open();
        for index in 1..=2 {
            let mut frame = input("run1");
            let now = index * 10;
            frame.operation_id = id(if index == 1 { "first" } else { "second" });
            frame.monotonic_micros = now;
            let prepared = checked(prepare_cell_step(&spec, &journal, &encoder, frame.clone(), now));
            let inferred = checked(infer_cell(prepared, &mut journal, &mut control, now + 1));
            let receipt = checked(commit_cell_step(
                &mut journal, checked(decide_cell(inferred, now + 2)), now + 3,
            ));
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(receipt.selected_candidate, id("a"));
            assert_eq!(receipt.cost.checkpoint_bytes, 7_741);
            assert_eq!(receipt.representation.drive_q24[0], Q * (index as i64));
            let snapshot = checked(journal.snapshot(&frame.scope));
            drop(journal);
            journal = open();
            let restored = checked(journal.snapshot(&frame.scope));
            assert_eq!(restored, snapshot);
            let state = checked(restored.checkpoint.ok_or("missing trace"));
            assert_eq!(state.digest(), receipt.checkpoint_after);
            assert_eq!(state.sequence(), index);
            assert_eq!(state.trace_q24()[0], if index == 1 { Q } else { 3 * Q / 2 });
            assert_eq!(cold(&spec.native, &state), state);
            let replay = checked(enter_cell_step(&spec, &journal, &encoder, frame, now + 4));
            let CellStepEntryV1::Replayed(saved) = replay else {
                panic!("committed operation prepared again")
            };
            assert_eq!(*saved, receipt);
            assert_eq!(control.0, index as usize);
            assert_eq!(encoder.0.get(), index as usize);
        }
        drop(journal);
        checked(fs::remove_file(dir.join("journal")));
        checked(fs::remove_file(dir.join("witness")));
        checked(fs::remove_dir(&dir));
    }
}
