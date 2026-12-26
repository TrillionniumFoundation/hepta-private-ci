use std::error::Error;

use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::hcsn_rollover::Error as ModelError;
use codex_hepta_neuron::hcsn_rollover::RolloverEncoder;
use codex_hepta_neuron::hcsn_rollover::RolloverHead;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const OFFSET: usize = 16 + 4096 * 64;

fn fixture() -> Vec<u8> {
    let mut blob = vec![0; OFFSET + (41 + 49) * 24 * 8];
    blob[..8].copy_from_slice(b"HXRFL001");
    for chunk in blob[16..OFFSET].chunks_exact_mut(64) {
        chunk[..8].copy_from_slice(&1.0_f64.to_le_bytes());
    }
    // Current first channel to hidden coordinate zero in both layers.
    for off in [OFFSET, OFFSET + 41 * 24 * 8] {
        blob[off..off + 8].copy_from_slice(&1.0_f64.to_le_bytes());
    }
    blob
}

fn request(
    encoder_digest: Digest32,
    generation: Generation,
    data: Vec<i64>,
) -> Result<SharedEncoderRequestV1> {
    Ok(SharedEncoderRequestV1 {
        encoder_digest,
        generation,
        request_id: StableId::new("request:rollover")?,
        input_digest: canonical_shared_encoder_input_digest_v1(&data),
        input_features_q24: data,
    })
}

#[test]
fn rejects_malformed_models_before_execution() -> Result<()> {
    let g = Generation::new(/*value*/ 1)?;
    let b = fixture();
    assert!(matches!(
        RolloverEncoder::load(&b, Digest32::ZERO, g),
        Err(ModelError::Digest)
    ));
    for n in [0, 7, 12, 16, OFFSET, b.len() - 1] {
        assert!(RolloverEncoder::load(&b[..n], Digest32::of_bytes(&b[..n]), g).is_err());
    }
    for (off, v, expected) in [
        (16, 0., ModelError::Table),
        (OFFSET, f64::NAN, ModelError::Parameter),
        (OFFSET + 8, f64::INFINITY, ModelError::Parameter),
        (OFFSET, 1025., ModelError::Parameter),
    ] {
        let mut buf = b.clone();
        buf[off..off + 8].copy_from_slice(&v.to_le_bytes());
        assert_eq!(
            RolloverEncoder::load(&buf, Digest32::of_bytes(&buf), g).err(),
            Some(expected)
        );
    }
    Ok(())
}

#[test]
fn masks_ranges_digests_and_failed_windows_are_isolated() -> Result<()> {
    let g = Generation::new(/*value*/ 1)?;
    let b = fixture();
    let id = Digest32::of_bytes(&b);
    let mut driver = RolloverEncoder::load(&b, id, g)?;
    let mut v = vec![0; 242];
    v[0] = Q;
    v[241] = Q;
    let valid = request(id, g, v.clone())?;
    let first = driver.encode(&valid)?;
    assert_eq!(first.feature_vector_q24.len(), 72);
    // Independent analytic solution with poles .55 and unit impulse.
    let desired = (0.45_f64.powi(2) * 12. * 0.55_f64.powi(11) * Q as f64).round() as i64;
    assert_eq!(first.feature_vector_q24[48], desired);
    for (index, value) in [(0, 9 * Q), (0, i64::MIN), (240, Q), (241, 2), (121, 1)] {
        let mut bad = v.clone();
        bad[index] = value;
        assert!(driver.encode(&request(id, g, bad)?).is_err());
    }
    let mut bad = valid.clone();
    bad.input_digest = Digest32::ZERO;
    assert!(driver.encode(&bad).is_err());
    assert!(
        driver
            .encode(&request(id, Generation::new(/*value*/ 2)?, v.clone())?)
            .is_err()
    );
    assert!(driver.encode(&request(Digest32::ZERO, g, v)?).is_err());
    assert!(driver.encode(&request(id, g, vec![0; 241])?).is_err());
    assert_eq!(driver.encode(&valid)?, first);
    Ok(())
}

#[test]
fn out_of_table_does_not_persist_state() -> Result<()> {
    let g = Generation::new(/*value*/ 1)?;
    let mut b = fixture();
    b[OFFSET..OFFSET + 8].copy_from_slice(&100.0_f64.to_le_bytes());
    let id = Digest32::of_bytes(&b);
    let mut driver = RolloverEncoder::load(&b, id, g)?;
    let mut v = vec![0; 242];
    let before = driver.encode(&request(id, g, v.clone())?)?;
    v[110] = Q;
    assert!(driver.encode(&request(id, g, v)?).is_err());
    assert_eq!(driver.encode(&request(id, g, vec![0; 242])?)?, before);
    Ok(())
}

#[test]
fn head_binding_and_shared_fanout() -> Result<()> {
    let g = Generation::new(/*value*/ 1)?;
    let b = fixture();
    let id = Digest32::of_bytes(&b);
    let driver = RolloverEncoder::load(&b, id, g)?;
    let mut hd = vec![0; 48 + 73 * 4 * 8];
    hd[..8].copy_from_slice(b"HXRHD001");
    assert!(matches!(
        RolloverHead::load(&hd, Digest32::of_bytes(&hd), &driver),
        Err(ModelError::Binding)
    ));
    hd[16..48].copy_from_slice(id.as_array());
    let end = hd.len();
    hd[end - 8..].copy_from_slice(&0.25_f64.to_le_bytes());
    let head = RolloverHead::load(&hd, Digest32::of_bytes(&hd), &driver)?;
    let mut owner = SharedEncoderOwnerV1::new(id, g, driver)?;
    let cells = [StableId::new("cell:a")?, StableId::new("cell:b")?];
    let batch = owner.encode_for_cells(&request(id, g, vec![0; 242])?, &cells)?;
    assert_eq!(head.predict(&batch)?, vec![0., 0., 0., 0.25]);
    assert!(std::ptr::eq(
        batch.features_for_cell(&cells[0]).ok_or("missing")?,
        batch.features_for_cell(&cells[1]).ok_or("missing")?
    ));
    let next = Generation::new(/*value*/ 2)?;
    let mut other = SharedEncoderOwnerV1::new(id, next, RolloverEncoder::load(&b, id, next)?)?;
    let stale = other.encode_for_cells(&request(id, next, vec![0; 242])?, &cells)?;
    assert_eq!(head.predict(&stale).err(), Some(ModelError::Binding));
    Ok(())
}
#[test]
fn indexed_quote_symmetry_and_derivatives() -> Result<()> {
    use codex_hepta_neuron::hcsn_rollover::relay::Receiver;
    use codex_hepta_neuron::hcsn_rollover::relay::Write;
    use codex_hepta_neuron::hcsn_rollover::relay::quote;
    let rest = quote(0.05)?;
    let q = [quote(0.062)?, quote(0.030)?];
    for r in [Receiver::Eighth, Receiver::Twelfth] {
        assert_eq!(
            r.write([rest, rest])?,
            Write {
                amplitude: 0.0,
                gradient: [0.0; 2]
            }
        );
        let y = r.write(q)?;
        assert_eq!(
            r.write([q[1], q[0]])?,
            Write {
                amplitude: y.amplitude,
                gradient: [y.gradient[1], y.gradient[0]]
            }
        );
        for i in 0..2 {
            let mut plus = q;
            let mut minus = q;
            plus[i] += 1e-6;
            minus[i] -= 1e-6;
            let slope = (r.write(plus)?.amplitude - r.write(minus)?.amplitude) / 2e-6;
            assert!((slope - y.gradient[i]).abs() < 2e-8);
        }
        for x in [0.0, -1.0, f64::NAN, f64::INFINITY, f64::MAX] {
            assert_eq!(r.write([x, rest]), Err(ModelError::Input));
        }
        for x in [-8.0, 8.0] {
            let peak = r.write([quote(x)?, rest])?;
            assert!((0.05..=0.06).contains(&peak.amplitude));
            assert!(peak.gradient.iter().all(|v| v.is_finite()));
        }
        assert_eq!(quote(f64::NAN), Err(ModelError::Input));
    }
    Ok(())
}
#[test]
fn implicit_receiver_pullback_and_table_binding() -> Result<()> {
    use codex_hepta_neuron::hcsn_rollover::memory::Calibration;
    use codex_hepta_neuron::hcsn_rollover::memory::receive;
    assert!(matches!(Calibration::load(&[]), Err(ModelError::Size)));
    let stale = vec![0_u8; 4096 * 64];
    assert!(matches!(Calibration::load(&stale), Err(ModelError::Digest)));
    for x in [f64::NAN, f64::INFINITY, -1.01, 1.01] {
        assert_eq!(receive([x, 0.0]), Err(ModelError::Input));
    }
    for pair in [
        [0.0, 0.0],
        [0.0145, -0.0145],
        [-0.015, 0.013],
        [0.016, -0.015],
        [-0.7, 0.1],
    ] {
        let pulse = receive(pair)?;
        assert!((-0.5..=0.0).contains(&pulse.drive));
        for i in 0..2 {
            let mut a = pair;
            let mut b = pair;
            a[i] += 1e-8;
            b[i] -= 1e-8;
            let numeric = (receive(a)?.drive - receive(b)?.drive) / 2e-8;
            assert!((pulse.gradient[i] - numeric).abs() < 1e-7);
        }
    }
    Ok(())
}
