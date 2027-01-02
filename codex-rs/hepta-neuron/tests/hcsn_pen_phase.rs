use std::error::Error;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_neuron::HcsnPenPhaseErrorV1;
use codex_hepta_neuron::HcsnPenPhaseFileErrorV1;
use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_neuron::HcsnPenReadoutPairV1;
use codex_hepta_neuron::JournalError;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

const MODEL: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
const ROWS: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1-rows.bin");
const MODEL_PIN: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";

fn model() -> Result<HcsnPenPhaseV1, Box<dyn Error>> {
    Ok(HcsnPenPhaseV1::load(MODEL, MODEL_PIN.parse()?)?)
}

#[test]
fn evaluates_real_raw_traces_against_frozen_scalar_outputs() -> Result<(), Box<dyn Error>> {
    let expected: Digest32 =
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10".parse()?;
    assert_eq!(Digest32::of_bytes(ROWS), expected);
    let model = model()?;
    let mut maximum = 0.0_f32;
    for row in ROWS[12..].as_chunks::<61>().0 {
        let index = u16::from_le_bytes([row[0], row[1]]);
        let prediction = model.predict(&row[2..18])?;
        assert_eq!(
            prediction.spike_count,
            u16::from_le_bytes([row[19], row[20]]),
            "raw row {index}"
        );
        let reference_logits: [f32; 10] = std::array::from_fn(|index| {
            let offset = 21 + index * 4;
            f32::from_le_bytes([
                row[offset],
                row[offset + 1],
                row[offset + 2],
                row[offset + 3],
            ])
        });
        // The frozen scalar reference has an exact tie on row 1313.
        // Different native libm implementations may select either tied class.
        assert_eq!(
            reference_logits[usize::from(prediction.class())],
            reference_logits[usize::from(row[18])],
            "raw row {index}"
        );
        for (actual, reference) in prediction.logits.iter().zip(reference_logits) {
            maximum = maximum.max((actual - reference).abs());
        }
        assert_eq!(prediction, model.predict(&row[2..18])?);
    }
    println!("frozen raw rows=8 scalar max_logit_abs={maximum}");
    assert!(maximum <= 0.003, "frozen scalar logit drift: {maximum}");
    Ok(())
}

#[test]
fn constant_drive_matches_independent_analytic_hit_and_reset_solution() -> Result<(), Box<dyn Error>>
{
    let mut values = vec![0.0_f32; 2664];
    values[2..4].copy_from_slice(&[1.0, 1.0]);
    for i in 0..1025 {
        let t = i as f32 / 1024.0;
        values[4 + 2 * i..6 + 2 * i].copy_from_slice(&[t, 1.0 - t]);
    }
    let head = 4 + 2050 + 48 + 24 + 48;
    values[head] = 1.0;
    values[head + 48 + 24] = 1.0;
    let mut bytes = b"HCSNPD01".to_vec();
    bytes.extend(values.iter().flat_map(|v| v.to_le_bytes()));
    let model = HcsnPenPhaseV1::load(&bytes, Digest32::of_bytes(&bytes))?;
    let prediction = model.predict(&[0; 16])?;
    let period = 2.0_f64.ln();
    let mut total = 0.0;
    let mut last = 0.0;
    for step in 1..=8 {
        let t = step as f64 * 0.2;
        let completed = (t / period).floor() as usize;
        let voltage = 1.0 - (-(t - completed as f64 * period)).exp();
        let filtered: f64 = (1..=completed).map(|k| (k as f64 * period - t).exp()).sum();
        let phase = 2.0 * voltage;
        last = filtered + phase + 0.2 * (4.0 - 1.0 / (phase * (1.0 - phase))).exp();
        total += last;
    }
    assert_eq!(prediction.spike_count, 48);
    assert!((f64::from(prediction.logits[0]) - total / 8.0).abs() < 2e-6);
    assert!((f64::from(prediction.logits[1]) - last).abs() < 2e-6);
    Ok(())
}

#[test]
fn rejects_mismatched_identity_layout_and_invalid_model_fields() -> Result<(), Box<dyn Error>> {
    for pin in [Digest32::ZERO, Digest32::of_bytes(b"other artifact")] {
        assert_eq!(
            HcsnPenPhaseV1::load(MODEL, pin).err(),
            Some(HcsnPenPhaseErrorV1::Identity)
        );
    }
    for bytes in [&MODEL[..MODEL.len() - 1], &[MODEL, b"!"].concat()] {
        assert_eq!(
            HcsnPenPhaseV1::load(bytes, Digest32::of_bytes(bytes)).err(),
            Some(HcsnPenPhaseErrorV1::ModelSize)
        );
    }
    let mut unknown = MODEL.to_vec();
    unknown[0] ^= 1;
    assert_eq!(
        HcsnPenPhaseV1::load(&unknown, Digest32::of_bytes(&unknown)).err(),
        Some(HcsnPenPhaseErrorV1::Format)
    );
    for (field, value, error) in [
        (100, f32::NAN, HcsnPenPhaseErrorV1::NonFinite),
        (2650, f32::INFINITY, HcsnPenPhaseErrorV1::NonFinite),
        (0, 101.0, HcsnPenPhaseErrorV1::Normalization),
        (2, 0.0, HcsnPenPhaseErrorV1::Normalization),
        (4, 0.5, HcsnPenPhaseErrorV1::PriceTable),
        (208, 0.0, HcsnPenPhaseErrorV1::PriceTable),
    ] {
        let mut bytes = MODEL.to_vec();
        bytes[8 + 4 * field..12 + 4 * field].copy_from_slice(&value.to_le_bytes());
        assert_eq!(
            HcsnPenPhaseV1::load(&bytes, Digest32::of_bytes(&bytes)).err(),
            Some(error)
        );
    }
    Ok(())
}

#[test]
fn rejects_bad_raw_coordinates_and_finite_arithmetic_overflow() -> Result<(), Box<dyn Error>> {
    let model = model()?;
    for points in [&[0_u8; 15][..], &[0_u8; 17][..], &[]] {
        assert_eq!(
            model.predict(points).err(),
            Some(HcsnPenPhaseErrorV1::InputLength)
        );
    }
    assert_eq!(
        model.predict(&[101; 16]).err(),
        Some(HcsnPenPhaseErrorV1::Coordinate)
    );
    let mut bytes = MODEL.to_vec();
    let head = 4 + 2050 + 48 + 24 + 48;
    for field in head..head + 48 {
        bytes[8 + 4 * field..12 + 4 * field].copy_from_slice(&f32::MAX.to_le_bytes());
    }
    let overflowing = HcsnPenPhaseV1::load(&bytes, Digest32::of_bytes(&bytes))?;
    assert_eq!(
        overflowing.predict(&[0; 16]).err(),
        Some(HcsnPenPhaseErrorV1::Arithmetic)
    );
    Ok(())
}

#[test]
fn paired_readouts_match_independent_models_in_load_order() -> Result<(), Box<dyn Error>> {
    let pin = MODEL_PIN.parse()?;
    let first = model()?;
    let mut other = MODEL.to_vec();
    // Negate the entire 10 x 48 readout and all ten intercepts in the fixture.
    for word in other[8704..].chunks_exact_mut(4) {
        word[3] ^= 0x80;
    }
    let other_pin = Digest32::of_bytes(&other);
    let second = HcsnPenPhaseV1::load(&other, other_pin)?;
    let pair = HcsnPenReadoutPairV1::load(MODEL, pin, &other, other_pin)?;
    let reversed = HcsnPenReadoutPairV1::load(&other, other_pin, MODEL, pin)?;
    let mut count = 0;
    for row in ROWS[12..].chunks_exact(61) {
        let x = &row[2..18];
        let a = first.predict(x)?;
        let b = second.predict(x)?;
        assert_ne!(a.logits, b.logits);
        assert_eq!(a.spike_count, b.spike_count);
        for (actual, expected) in [
            (pair.predict(x)?, [a, b]),
            (reversed.predict(x)?, [b, a]),
            (pair.predict(x)?, [a, b]),
        ] {
            for (got, want) in actual.into_iter().zip(expected) {
                assert_eq!(got.spike_count, want.spike_count);
                assert_eq!(got.logits.map(f32::to_bits), want.logits.map(f32::to_bits));
                assert_eq!(got.class(), want.class());
            }
        }
        count += 1;
    }
    assert_eq!(count, 8);
    Ok(())
}

#[test]
fn paired_readouts_reject_incompatible_encoders_and_invalid_pins() -> Result<(), Box<dyn Error>> {
    let pin = MODEL_PIN.parse()?;
    for (first_pin, second_pin) in [(Digest32::ZERO, pin), (pin, Digest32::ZERO)] {
        assert_eq!(
            HcsnPenReadoutPairV1::load(MODEL, first_pin, MODEL, second_pin).err(),
            Some(HcsnPenPhaseErrorV1::Identity)
        );
    }
    let mut other = MODEL.to_vec();
    // Change a finite encoder embedding while retaining a valid complete model.
    let field = 4 + 2050;
    other[8 + 4 * field + 3] ^= 0x80;
    let other_pin = Digest32::of_bytes(&other);
    HcsnPenPhaseV1::load(&other, other_pin)?;
    for (first, first_pin, second, second_pin) in [
        (MODEL, pin, other.as_slice(), other_pin),
        (other.as_slice(), other_pin, MODEL, pin),
    ] {
        assert_eq!(
            HcsnPenReadoutPairV1::load(first, first_pin, second, second_pin).err(),
            Some(HcsnPenPhaseErrorV1::Format)
        );
    }
    Ok(())
}

#[test]
fn paired_readouts_propagate_input_and_either_head_failure() -> Result<(), Box<dyn Error>> {
    let pin = MODEL_PIN.parse()?;
    let pair = HcsnPenReadoutPairV1::load(MODEL, pin, MODEL, pin)?;
    assert_eq!(
        pair.predict(&[0; 15]).err(),
        Some(HcsnPenPhaseErrorV1::InputLength)
    );
    assert_eq!(
        pair.predict(&[101; 16]).err(),
        Some(HcsnPenPhaseErrorV1::Coordinate)
    );
    let mut overflowing = MODEL.to_vec();
    for word in overflowing[8704..8704 + 48 * 4].chunks_exact_mut(4) {
        word.copy_from_slice(&f32::MAX.to_le_bytes());
    }
    let overflowing_pin = Digest32::of_bytes(&overflowing);
    for (first, first_pin, second, second_pin) in [
        (MODEL, pin, overflowing.as_slice(), overflowing_pin),
        (overflowing.as_slice(), overflowing_pin, MODEL, pin),
    ] {
        let pair = HcsnPenReadoutPairV1::load(first, first_pin, second, second_pin)?;
        assert_eq!(
            pair.predict(&[0; 16]).err(),
            Some(HcsnPenPhaseErrorV1::Arithmetic)
        );
    }
    Ok(())
}

// Ordinary temporary files contain the unchanged, separately pinned trained
// regression artifact. No new model or owner is manufactured by these cases.
struct ModelFile {
    directory: PathBuf,
    path: PathBuf,
}

impl ModelFile {
    fn new(bytes: &[u8]) -> Result<Self, Box<dyn Error>> {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let sequence = NEXT.fetch_add(1, Ordering::Relaxed);
        let process = std::process::id();
        let stamp = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let directory =
            std::env::temp_dir().join(format!("hepta-hcsn-pen-file-{process}-{stamp}-{sequence}"));
        fs::create_dir(&directory)?;
        let result = Self {
            path: directory.join("model.bin"),
            directory,
        };
        fs::write(&result.path, bytes)?;
        Ok(result)
    }
}

impl Drop for ModelFile {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.path);
        let _ = fs::remove_dir(&self.directory);
    }
}

#[test]
fn file_loader_owns_complete_trained_model_and_rewinds_input() -> Result<(), Box<dyn Error>> {
    let fixture = ModelFile::new(MODEL)?;
    let mut file = File::open(&fixture.path)?;
    file.seek(SeekFrom::Start(17))?;
    let loaded = HcsnPenPhaseV1::load_file(file, MODEL_PIN.parse()?)?;
    let reference = model()?;
    let path = fixture.path.clone();
    drop(fixture);
    assert!(!path.exists());
    for row in ROWS[12..].chunks_exact(61) {
        assert_eq!(
            loaded.predict(&row[2..18])?,
            reference.predict(&row[2..18])?
        );
    }
    Ok(())
}

#[test]
fn file_loader_keeps_original_identity_rejection_and_releases_lock() -> Result<(), Box<dyn Error>> {
    let fixture = ModelFile::new(MODEL)?;
    for pin in [
        Digest32::ZERO,
        Digest32::of_bytes(b"different pinned version"),
    ] {
        assert_eq!(
            HcsnPenPhaseV1::load_file(File::open(&fixture.path)?, pin).err(),
            Some(HcsnPenPhaseFileErrorV1::Model(
                HcsnPenPhaseErrorV1::Identity
            ))
        );
        let writer = OpenOptions::new()
            .read(true)
            .write(true)
            .open(&fixture.path)?;
        writer.try_lock()?;
    }
    Ok(())
}

#[test]
fn file_loader_rejects_short_or_trailing_payload() -> Result<(), Box<dyn Error>> {
    for bytes in [&MODEL[..MODEL.len() - 1], &[MODEL, b"!"].concat()] {
        let fixture = ModelFile::new(bytes)?;
        assert_eq!(
            HcsnPenPhaseV1::load_file(File::open(&fixture.path)?, MODEL_PIN.parse()?).err(),
            Some(HcsnPenPhaseFileErrorV1::Model(
                HcsnPenPhaseErrorV1::ModelSize
            ))
        );
    }
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn file_loader_checks_size_before_attempting_payload_read() -> Result<(), Box<dyn Error>> {
    let fixture = ModelFile::new(&MODEL[..MODEL.len() - 1])?;
    // The shared lock is available on this write-only Linux handle, but any
    // payload read would fail. ModelSize must precede such a read attempt.
    let file = OpenOptions::new().write(true).open(&fixture.path)?;
    assert_eq!(
        HcsnPenPhaseV1::load_file(file, MODEL_PIN.parse()?).err(),
        Some(HcsnPenPhaseFileErrorV1::Model(
            HcsnPenPhaseErrorV1::ModelSize
        ))
    );
    Ok(())
}

#[test]
fn file_loader_rejects_independent_writer_without_waiting() -> Result<(), Box<dyn Error>> {
    let fixture = ModelFile::new(MODEL)?;
    let writer = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&fixture.path)?;
    writer.try_lock()?;
    assert_eq!(
        HcsnPenPhaseV1::load_file(File::open(&fixture.path)?, MODEL_PIN.parse()?).err(),
        Some(HcsnPenPhaseFileErrorV1::Storage(JournalError::Busy))
    );
    Ok(())
}

#[test]
fn file_loader_checks_actual_same_length_bytes_and_preserves_decoder_error()
-> Result<(), Box<dyn Error>> {
    let mut bytes = MODEL.to_vec();
    bytes[0] ^= 1;
    let fixture = ModelFile::new(&bytes)?;
    assert_eq!(
        HcsnPenPhaseV1::load_file(File::open(&fixture.path)?, MODEL_PIN.parse()?).err(),
        Some(HcsnPenPhaseFileErrorV1::Model(
            HcsnPenPhaseErrorV1::Identity
        ))
    );
    assert_eq!(
        HcsnPenPhaseV1::load_file(File::open(&fixture.path)?, Digest32::of_bytes(&bytes)).err(),
        Some(HcsnPenPhaseFileErrorV1::Model(HcsnPenPhaseErrorV1::Format))
    );
    Ok(())
}

#[cfg(unix)]
#[test]
fn file_loader_rejects_nonregular_handle() -> Result<(), Box<dyn Error>> {
    let fixture = ModelFile::new(MODEL)?;
    assert_eq!(
        HcsnPenPhaseV1::load_file(File::open(&fixture.directory)?, MODEL_PIN.parse()?).err(),
        Some(HcsnPenPhaseFileErrorV1::Storage(JournalError::NotRegular))
    );
    Ok(())
}
