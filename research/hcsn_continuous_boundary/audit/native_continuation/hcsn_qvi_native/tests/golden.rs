use hepta_hcsn_qvi_research::*;
use std::path::Path;
fn read(name: &str) -> Vec<u8> {
    std::fs::read(
        Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("fixtures")
            .join(name),
    )
    .fixture("retained fixture")
}
struct Reader {
    data: Vec<u8>,
    position: usize,
}
impl Reader {
    fn u32(&mut self) -> usize {
        let result = u32::from_be_bytes(
            self.data[self.position..self.position + 4]
                .try_into()
                .fixture("frozen HCSN fixture"),
        );
        self.position += 4;
        result as usize
    }
    fn f64(&mut self) -> f64 {
        let result = f64::from_le_bytes(
            self.data[self.position..self.position + 8]
                .try_into()
                .fixture("frozen HCSN fixture"),
        );
        self.position += 8;
        assert!(result.is_finite());
        result
    }
    fn compare(&mut self, actual: impl IntoIterator<Item = f64>, maximum: &mut f64) {
        for x in actual {
            let expected = self.f64();
            assert!(x.is_finite());
            *maximum = maximum.max((x - expected).abs());
        }
    }
}

#[test]
fn exact_full_law_golden_parity() {
    let mut maxima = [0.0_f64; 12];
    let mut steps = 0;
    for (name, model_name) in [
        ("training", "teacher"),
        ("holdout16", "teacher"),
        ("holdout64", "teacher"),
        ("zero128", "teacher"),
        ("edge192", "edge"),
        ("trained_raw", "trained_raw"),
        ("trained_anchored_folded", "trained_anchored_folded"),
    ] {
        let bytes = read(&format!("{model_name}.hcsnq"));
        let model = Model::decode(&bytes).fixture("frozen HCSN fixture");
        assert_eq!(model.encode(), bytes);
        let mut r = Reader {
            data: read(&format!("{name}.golden")),
            position: 8,
        };
        assert_eq!(&r.data[..8], b"HCSNQT01");
        let batch = r.u32();
        let length = r.u32();
        for _ in 0..batch {
            let inputs: Vec<[f64; 5]> = (0..length)
                .map(|_| std::array::from_fn(|_| r.f64()))
                .collect();
            let output = model
                .forward(&inputs, TraceMode::Retain)
                .fixture("frozen HCSN fixture");
            assert_eq!(output.trace.len(), length);
            assert!(output.maximum_mass_error < 1e-12);
            assert!(output.minimum_probability >= -2e-14);
            for tick in &output.trace {
                r.compare(tick.state.boundary, &mut maxima[0]);
                r.compare(tick.observations.into_iter().flatten(), &mut maxima[1]);
                r.compare(tick.drive, &mut maxima[2]);
                r.compare(tick.target, &mut maxima[3]);
                r.compare(tick.velocity, &mut maxima[4]);
                r.compare(tick.state.active.into_iter().flatten(), &mut maxima[5]);
                r.compare(tick.state.age.into_iter().flatten(), &mut maxima[6]);
                r.compare(tick.state.escape, &mut maxima[7]);
                r.compare(tick.events, &mut maxima[8]);
            }
            r.compare(output.features, &mut maxima[9]);
            r.compare(output.logits, &mut maxima[10]);
            r.compare(output.event_count, &mut maxima[11]);
            steps += length;
        }
        assert_eq!(r.position, r.data.len());
    }
    println!(
        "HCSN_NATIVE_PARITY {{\"cases\":7,\"steps\":{steps},\"max_errors\":{maxima:?},\"tolerance\":2e-11}}"
    );
    for error in maxima {
        assert!(error <= 2e-11, "oracle error {error:e}");
    }
}

#[test]
fn typed_decoder_rejects_wrong_versions_layout_and_nonfinite_weights() {
    let original = read("teacher.hcsnq");
    for length in 0..MODEL_BYTES {
        assert_eq!(
            Model::decode(&original[..length]).err(),
            Some(Error::Length)
        );
    }
    let mut extra = original.clone();
    extra.push(0);
    assert_eq!(Model::decode(&extra).err(), Some(Error::Length));
    for (position, error) in [
        (0, Error::Magic),
        (11, Error::Version),
        (15, Error::ScalarType),
        (19, Error::ParameterCount),
        (23, Error::ParameterCount),
        (27, Error::Topology),
        (29, Error::Shape),
        (40, Error::Constants),
        (129, Error::Shape),
        (137, Error::Shape),
    ] {
        let mut bad = original.clone();
        bad[position] ^= 1;
        assert_eq!(
            Model::decode(&bad).err(),
            Some(error),
            "position {position}"
        );
    }
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut bad = original.clone();
        bad[198..206].copy_from_slice(&value.to_le_bytes());
        assert_eq!(Model::decode(&bad).err(), Some(Error::NonfiniteParameter));
    }
    let mut bad = original.clone();
    bad[198 + 28 * 8..198 + 29 * 8].copy_from_slice(&(-1000.0_f64).to_le_bytes());
    assert_eq!(Model::decode(&bad).err(), Some(Error::NonpositiveGain));
}

#[test]
fn reset_uses_new_frame_and_age_is_full_fifo() {
    let model = Model::decode(&read("teacher.hcsnq")).fixture("frozen HCSN fixture");
    let mut state = model.initial_state().fixture("frozen HCSN fixture");
    state.boundary[0] = -0.25;
    state.active[0] = [0.0; ACTIVE];
    state.age[0] = [0.0; AGE];
    state.age[0][0] = 1.0;
    state.escape[0] = 0.0;
    let mut velocity = [0.0; CELLS];
    velocity[0] = 0.3;
    let (next, events) = law_step(&state, velocity).fixture("frozen HCSN fixture");
    let moment = next.boundary[0]
        + next.active[0]
            .iter()
            .enumerate()
            .map(|(j, p)| p * (j as f64 + 0.5) * SPACING)
            .sum::<f64>();
    assert!((moment - RESET).abs() < 4e-16);
    assert_eq!(events[0], 0.0);
    assert_eq!(next.age[0], [0.0; AGE]);
    assert!(
        (state.boundary[0]
            + next.active[0]
                .iter()
                .enumerate()
                .map(|(j, p)| p * (j as f64 + 0.5) * SPACING)
                .sum::<f64>()
            - RESET)
            .abs()
            > 1e-3
    );
    state.age[0] = [0.0; AGE];
    state.age[0][AGE - 1] = 1.0;
    for remaining in (0..AGE - 1).rev() {
        let (next, _) = law_step(&state, [0.0; CELLS]).fixture("frozen HCSN fixture");
        assert_eq!(next.age[0][remaining], 1.0);
        assert_eq!(next.active[0], [0.0; ACTIVE]);
        state = next;
    }
    let (released, _) = law_step(&state, [0.0; CELLS]).fixture("frozen HCSN fixture");
    assert_eq!(released.age[0], [0.0; AGE]);
    assert!((released.active[0].iter().sum::<f64>() - 1.0).abs() < 3e-16);
}

#[test]
fn lower_law_does_not_cross_layers_and_rejected_steps_do_not_mutate() {
    let model = Model::decode(&read("teacher.hcsnq")).fixture("frozen HCSN fixture");
    let state = model.initial_state().fixture("frozen HCSN fixture");
    let first = model.step(&state, [0.0; 5]).fixture("frozen HCSN fixture");
    let mut changed = state.clone();
    changed.active[0] = [0.0; ACTIVE];
    changed.active[0][0] = 1.0;
    let second = model
        .step(&changed, [0.0; 5])
        .fixture("frozen HCSN fixture");
    assert_ne!(first.observations[0], second.observations[0]);
    assert_eq!(first.drive[4..], second.drive[4..]);
    assert_eq!(
        model.forward(&[], TraceMode::Omit).err(),
        Some(Error::InvalidInput)
    );
    assert_eq!(
        model
            .forward(&vec![[0.0; 5]; MAX_SEQUENCE_STEPS + 1], TraceMode::Omit)
            .err(),
        Some(Error::InvalidInput)
    );
    assert_eq!(
        model.step(&state, [f64::NAN; 5]).err(),
        Some(Error::InvalidInput)
    );
    assert_eq!(
        state.boundary,
        model
            .initial_state()
            .fixture("frozen HCSN fixture")
            .boundary
    );
    changed.active[0][0] = -1.0;
    assert_eq!(
        model.step(&changed, [0.0; 5]).err(),
        Some(Error::InvalidState)
    );
    let mut speed = [0.0; CELLS];
    speed[0] = 0.61;
    assert_eq!(law_step(&state, speed).err(), Some(Error::InvalidVelocity));
}

/// Resolve frozen fixture operations with a diagnostic; never changes production validation.
trait Fixture<T> {
    fn fixture(self, context: &str) -> T;
}
impl<T, E: std::fmt::Debug> Fixture<T> for Result<T, E> {
    fn fixture(self, context: &str) -> T {
        match self {
            Ok(value) => value,
            Err(error) => panic!("{context}: {error:?}"),
        }
    }
}
impl<T> Fixture<T> for Option<T> {
    fn fixture(self, context: &str) -> T {
        match self {
            Some(value) => value,
            None => panic!("{context}: missing fixture value"),
        }
    }
}
