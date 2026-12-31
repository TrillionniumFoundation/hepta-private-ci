//! Full default Stem.direct("smoke") oracle, with every stored F32 parameter.

use super::*;
use pretty_assertions::assert_eq;

const FIXTURE: &[u8] = include_bytes!("../fixtures/hcsn_leased/smoke64_reference.bin");

struct Reader {
    offset: usize,
}
impl Reader {
    fn word<const N: usize>(&mut self) -> [u8; N] {
        let mut word = [0; N];
        word.copy_from_slice(&FIXTURE[self.offset..self.offset + N]);
        self.offset += N;
        word
    }
    fn number(&mut self) -> f64 {
        f64::from_le_bytes(self.word())
    }
    fn weights(&mut self, count: usize) -> Vec<f32> {
        (0..count)
            .map(|_| f32::from_le_bytes(self.word()))
            .collect()
    }
    fn dense(&mut self, columns: usize, rows: usize) -> HcsnLeasedDenseV1 {
        let weights = self.weights(columns * rows);
        let bias = self.weights(rows);
        checked(HcsnLeasedDenseV1::new(columns, weights, bias))
    }
}

#[test]
fn hcsn_leased_default_smoke64_matches_all_parameters_state_features_and_probes() {
    assert_eq!(
        Digest32::of_bytes(FIXTURE).to_string(),
        "e18780523ade101fde349499ed04ecaafec9c3bd6b0cd1d175d1b6d69815966c"
    );
    let mut reader = Reader { offset: 0 };
    assert_eq!(&reader.word::<8>(), b"HLSM6401");
    let dimensions: [u32; 4] = std::array::from_fn(|_| u32::from_le_bytes(reader.word()));
    assert_eq!(dimensions, [64, 2, 15, 4]);
    let [
        dt_min,
        dt_max,
        rms_epsilon,
        initial_boundary,
        initial_ready,
        residual_scale,
    ] = std::array::from_fn(|_| reader.number());
    let dynamics = HcsnLeasedDynamicsV1 {
        dt_min,
        dt_max,
        rms_epsilon,
        initial_boundary,
        initial_ready,
        residual_scale,
    };
    let rates = std::array::from_fn(|_| reader.number());
    let memory_weights = std::array::from_fn(|_| reader.number());
    assert_eq!(u32::from_le_bytes(reader.word()), 37380);
    let parameters_begin = reader.offset;
    let input = reader.dense(/*columns*/ 32, /*rows*/ 64);
    let blocks = (0..2)
        .map(|_| HcsnLeasedBlockV1 {
            drive: reader.dense(/*columns*/ 64, /*rows*/ 64),
            time: reader.dense(/*columns*/ 64, /*rows*/ 64),
            gate: reader.dense(/*columns*/ 64, /*rows*/ 64),
            out: reader.dense(/*columns*/ 64, /*rows*/ 64),
        })
        .collect();
    let readout = reader.weights(28 * 71);
    assert_eq!(reader.offset - parameters_begin, 37380 * 4);
    let model = checked(HcsnLeasedModelV1::new(
        input,
        blocks,
        dynamics,
        readout,
        rates,
        memory_weights,
        HcsnLeasedReceiptModeV1::Disabled,
    ));
    let config = checked(HcsnLeasedConfigV1::new(
        model.clone(),
        d("smoke-normalization"),
        checked(Generation::new(/*value*/ 1)),
    ));
    let mut state = model.initial();
    let mut previous = None;
    let mut monotonic_micros = 2000;
    let mut maximum = 0.0_f64;
    for event in 0..4 {
        let elapsed = reader.number();
        let input = std::array::from_fn(|_| reader.number());
        let result = checked(model.step_numeric32(&input, elapsed, &state));
        if event == 1 {
            assert_eq!(result.state.memory_bits(), state.memory_bits());
            assert_ne!(result.state.boundary_bits(), state.boundary_bits());
        }
        let actual: Vec<_> = std::iter::once(result.state.physical_time())
            .chain(
                result
                    .state
                    .boundary_bits()
                    .iter()
                    .chain(result.state.ready_bits())
                    .chain(result.state.memory_bits())
                    .map(|&v| f64::from_bits(v)),
            )
            .chain(result.features.iter().copied())
            .chain(result.probes)
            .collect();
        assert_eq!(actual.len(), 416);
        for (item, value) in actual.into_iter().enumerate() {
            let expected = reader.number();
            let error = (value - expected).abs();
            maximum = maximum.max(error);
            assert!(
                error <= 2e-12,
                "smoke64 event {event} item {item}: error {error}, actual {value}, expected {expected}"
            );
        }
        monotonic_micros += (elapsed * 1e6) as u64;
        let tick = CellKernelTickV1 {
            scope_digest: d("smoke-scope"),
            objective_digest: d("smoke-objective"),
            ndu_digest: d("smoke-ndu"),
            body_digest: d("smoke-body"),
            input_digest: d(&format!("smoke-input-{event}")),
            sequence: event + 1,
            monotonic_micros,
            drive_q24: input.map(|value| (value * Q as f64) as i64).to_vec(),
            prediction_q24: vec![0; 32],
        };
        let (checkpoint, _) = checked(config.step(&tick, previous.as_ref()));
        assert_eq!(checkpoint.state(), &result.state);
        assert_eq!(
            checked(HcsnLeasedCheckpointV1::decode(
                &checkpoint.encode(),
                &config
            )),
            checkpoint
        );
        previous = Some(checkpoint);
        state = result.state;
    }
    assert_eq!(reader.offset, FIXTURE.len());
    assert_eq!(state.receipt(), (0, None));
    assert_eq!(state.physical_time(), 18.375);
    eprintln!(
        "hcsn_leased_smoke64: 37380 actual F32 parameters; 1664 independent Python oracle F64 comparisons; max absolute error={maximum:e}"
    );
}
