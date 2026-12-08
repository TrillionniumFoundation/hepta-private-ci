use hepta_hcsn_qvi_research::*;
use std::path::Path;
use std::time::Instant;
fn read(name: &str) -> Vec<u8> {
    std::fs::read(
        Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("fixtures")
            .join(name),
    )
    .expect("retained scientific inputs")
}
fn u32be(data: &[u8], start: usize) -> usize {
    u32::from_be_bytes(
        data[start..start + 4]
            .try_into()
            .fixture("frozen HCSN fixture"),
    ) as usize
}
fn f32le(data: &[u8], start: usize) -> f64 {
    f32::from_le_bytes(
        data[start..start + 4]
            .try_into()
            .fixture("frozen HCSN fixture"),
    ) as f64
}
fn argmax(values: &[f64]) -> usize {
    values
        .iter()
        .enumerate()
        .max_by(|a, b| a.1.total_cmp(b.1).then_with(|| b.0.cmp(&a.0)))
        .fixture("frozen HCSN fixture")
        .0
}

#[test]
fn frozen_actual_training_predictions_are_measured_after_native_export() {
    let data = read("development_inputs.bin");
    assert_eq!(&data[..8], b"HCSNI01\0");
    let batch = u32be(&data, 8);
    let unique = u32be(&data, 12);
    let repeats = u32be(&data, 16);
    assert_eq!((batch, unique, repeats), (1495, 8, 10));
    assert_eq!(data.len(), 20 + batch * unique * 5 * 4 + batch);
    let labels = &data[20 + batch * unique * 5 * 4..];
    for name in ["trained_raw", "trained_anchored_folded"] {
        let model = Model::decode(&read(&format!("{name}.hcsnq"))).fixture("frozen HCSN fixture");
        let expected = read(&format!("{name}.torch_logits.bin"));
        assert_eq!(&expected[..8], b"HCSNP01\0");
        assert_eq!((u32be(&expected, 8), u32be(&expected, 12)), (batch, 10));
        assert_eq!(expected.len(), 16 + batch * 10 * 4);
        let started = Instant::now();
        let mut maximum = 0.0_f64;
        let mut squares = 0.0;
        let mut disagreements = 0;
        let mut native_correct = 0;
        let mut torch_correct = 0;
        let mut max_mass = 0.0_f64;
        let mut out = Vec::new();
        out.extend_from_slice(b"HCSNO01\0");
        out.extend_from_slice(&(batch as u32).to_be_bytes());
        out.extend_from_slice(&10_u32.to_be_bytes());
        for sample in 0..batch {
            let inputs: Vec<[f64; 5]> = (0..unique * repeats)
                .map(|tick| {
                    std::array::from_fn(|f| {
                        f32le(&data, 20 + ((sample * unique + tick / repeats) * 5 + f) * 4)
                    })
                })
                .collect();
            let reference: [f64; 10] =
                std::array::from_fn(|f| f32le(&expected, 16 + (sample * 10 + f) * 4));
            let actual = model
                .forward(&inputs, TraceMode::Omit)
                .fixture("frozen HCSN fixture");
            for f in 0..10 {
                let error = actual.logits[f] - reference[f];
                maximum = maximum.max(error.abs());
                squares += error * error;
                out.extend_from_slice(&actual.logits[f].to_le_bytes());
            }
            let a = argmax(&actual.logits);
            let b = argmax(&reference);
            disagreements += usize::from(a != b);
            native_correct += usize::from(a == labels[sample] as usize);
            torch_correct += usize::from(b == labels[sample] as usize);
            max_mass = max_mass.max(actual.maximum_mass_error);
        }
        let seconds = started.elapsed().as_secs_f64();
        // Retain the measured precision difference. This is not a claim of bitwise
        // identity to the earlier FP32/GPU arithmetic or a new development search.
        assert!(maximum.is_finite());
        assert!(max_mass < 1e-11);
        println!(
            "HCSN_TRAINED_PARITY {{\"model\":\"{name}\",\"examples\":{batch},\"max_logit_error\":{maximum},\"rms_logit_error\":{},\"argmax_disagreements\":{disagreements},\"native_correct\":{native_correct},\"torch_correct\":{torch_correct},\"maximum_mass_error\":{max_mass},\"seconds\":{seconds},\"precision\":\"native-f64-versus-retained-torch-f32\"}}",
            (squares / (batch * 10) as f64).sqrt()
        );
        if let Ok(root) = std::env::var("HCSN_NATIVE_RESULTS") {
            let path = Path::new(&root);
            std::fs::create_dir_all(path).fixture("frozen HCSN fixture");
            std::fs::write(path.join(format!("{name}.native_logits.bin")), out)
                .fixture("frozen HCSN fixture");
        }
    }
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
