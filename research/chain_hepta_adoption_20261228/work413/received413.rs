//! Local read-only kernel interoperability. No model, authority, journal or witness.
use crate::cell_test_support::checked;
use crate::temporal_trace_anchored::{AnchoredCheckpoint, AnchoredTraceConfig};
use crate::{CellCheckpointV1, CellKernelTickV1, CellKernelV1};
use codex_hepta_types::Digest32;
use std::fs;

const FRAME: usize = 6973;
const WIDTH: usize = 256;

fn field<const N: usize>(b: &[u8], pos: usize) -> [u8; N] {
    checked(b[pos..pos + N].try_into())
}

fn digest(b: &[u8], pos: usize) -> Digest32 {
    Digest32::from_array(field(b, pos))
}

fn state(cfg: &AnchoredTraceConfig, c: &AnchoredCheckpoint) -> (Vec<u8>, Vec<u8>) {
    let hidden: Vec<u8> = checked(cfg.scaled(c)).into_iter().flat_map(i128::to_be_bytes).collect();
    let visible: Vec<u8> = checked(cfg.trace_q24(c)).into_iter().flat_map(i64::to_be_bytes).collect();
    assert_eq!((hidden.len(), visible.len()), (4096, 2048));
    (hidden, visible)
}

// Prior drives and predictions are observed request channels stored in successor rows.
// The fifth tick instead gets its own explicit request and no successor checkpoint.
fn tick(
    prior: &AnchoredCheckpoint,
    clock: &[u8],
    ids: &[u8],
    channels: &[u8],
    stride: usize,
) -> CellKernelTickV1 {
    let prev = prior.encoded();
    let channel = |offset: usize| -> Vec<i64> {
        (0..WIDTH)
            .map(|j| i64::from(i32::from_be_bytes(field(channels, j * stride + offset))))
            .collect()
    };
    CellKernelTickV1 {
        scope_digest: digest(prev, 101),
        objective_digest: digest(prev, 133),
        body_digest: digest(prev, 165),
        ndu_digest: digest(ids, 0),
        input_digest: digest(ids, 32),
        sequence: u64::from_be_bytes(field(clock, 0)),
        monotonic_micros: u64::from_be_bytes(field(clock, 8)),
        drive_q24: channel(0),
        prediction_q24: channel(4),
    }
}

fn advance(
    cfg: &AnchoredTraceConfig,
    prev: &AnchoredCheckpoint,
    input: &CellKernelTickV1,
) -> (AnchoredCheckpoint, u32, i64) {
    let (next, signal) = checked(cfg.step(input, Some(prev)));
    assert_eq!(next.sequence(), prev.sequence() + 1);
    assert_eq!(digest(next.encoded(), 69), prev.digest());
    assert_eq!(next.monotonic_micros(), input.monotonic_micros);
    let values = checked(cfg.trace_q24(&next));
    assert_eq!(values, signal.activation_q24);
    let active = values.iter().filter(|&&v| v > 0).count();
    let error = values.iter().zip(&input.prediction_q24).map(|(x, y)| (x - y).abs()).sum::<i64>();
    assert_eq!(signal.active_fraction_ppm, (active * 1_000_000 / WIDTH) as u32);
    assert_eq!(signal.prediction_error_q24, error / WIDTH as i64);
    assert_eq!(signal.projection_count, 0);
    (next, signal.active_fraction_ppm, signal.prediction_error_q24)
}

#[test]
fn restore_and_tick() {
    let data = checked(fs::read("/tmp/received413/input"));
    assert_eq!(data.len(), 31460);
    let pin = digest(&data, 0);
    let cfg = checked(crate::rate_reader::read_config(&data[32..928], pin));
    assert_eq!(checked(cfg.digest()), pin);
    assert_eq!(checked(cfg.encoded_len()), FRAME);
    let mut pos = 928;
    let mut held: Vec<AnchoredCheckpoint> = Vec::new();
    for sequence in 1..=4 {
        let certs = &data[pos..pos + 128];
        let wire = &data[pos + 128..pos + 128 + FRAME];
        pos += 128 + FRAME;
        assert_eq!(Digest32::of_bytes(wire), digest(certs, 0));
        let current = checked(cfg.restore(wire, digest(certs, 32)));
        assert_eq!(current.encoded(), wire);
        assert_eq!(current.sequence(), sequence);
        let (hidden, visible) = state(&cfg, &current);
        assert_eq!(Digest32::of_bytes(&hidden), digest(certs, 64));
        assert_eq!(Digest32::of_bytes(&visible), digest(certs, 96));
        if let Some(previous) = held.last() {
            let request = tick(previous, &wire[261..277], &wire[197..261], &wire[303..FRAME - 32], 26);
            let (next, _, _) = advance(&cfg, previous, &request);
            assert_eq!(next.encoded(), wire);
            assert_eq!(state(&cfg, &next), (hidden, visible));
        }
        held.push(current);
    }
    let last = &held[3];
    let req = &data[pos..];
    assert_eq!(req.len(), 2128);
    let request = tick(last, &req[..16], &req[16..80], &req[80..], 8);
    let (fifth, active, error) = advance(&cfg, last, &request);
    let loaded = checked(cfg.restore(fifth.encoded(), fifth.digest()));
    assert_eq!(loaded.encoded(), fifth.encoded());
    let (hidden, visible) = state(&cfg, &loaded);
    assert_eq!(state(&cfg, &fifth), (hidden.clone(), visible.clone()));
    let mut out = loaded.encoded().to_vec();
    out.extend(hidden);
    out.extend(visible);
    out.extend(active.to_be_bytes());
    out.extend(error.to_be_bytes());
    assert_eq!(out.len(), 13129);
    for (j, old) in held.iter().enumerate() {
        let q = 928 + j * (128 + FRAME);
        assert_eq!(old.encoded(), &data[q + 128..q + 128 + FRAME]);
    }
    checked(fs::write("/tmp/received413/result", &out));
}
