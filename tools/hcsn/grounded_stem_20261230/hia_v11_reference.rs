// ABI-only adapter. Model::decode and Model::forward are unmodified upstream.
#![allow(dead_code)]
#![forbid(unsafe_code)]
mod hcsn_qvi;
use hcsn_qvi::{Model, TraceMode, State, MODEL_BYTES, MAX_SEQUENCE_STEPS};
use std::io::{self, Read, Write};

fn append(out: &mut Vec<u8>, data: &[f64]) {
    for value in data {
        assert!(value.is_finite());
        out.extend(value.to_le_bytes());
    }
}
fn state(out: &mut Vec<u8>, s: &State) {
    append(out, &s.boundary);
    for row in &s.active { append(out, row); }
    for row in &s.age { append(out, row); }
    append(out, &s.escape);
}

fn main() {
    let mut raw = Vec::new();
    let cap = 32 + MODEL_BYTES + 40*MAX_SEQUENCE_STEPS;
    io::stdin().take((cap+1) as u64).read_to_end(&mut raw).unwrap();
    assert!((32+MODEL_BYTES..=cap).contains(&raw.len()));
    let n = |offset| u64::from_le_bytes(raw[offset..offset+8].try_into().unwrap());
    assert_eq!(&raw[..8], b"HCSF011\0");
    assert_eq!(n(8), 1);
    let steps = usize::try_from(n(16)).unwrap();
    assert!((1..=MAX_SEQUENCE_STEPS).contains(&steps));
    let mode = match n(24) {
        0 => TraceMode::Omit,
        1 => TraceMode::Retain,
        _ => panic!("unexpected trace flag"),
    };
    assert_eq!(raw.len(), 32+MODEL_BYTES+40*steps);
    let checkpoint = &raw[32..32+MODEL_BYTES];
    let model = Model::decode(checkpoint).unwrap();
    assert_eq!(model.encode(), checkpoint);
    let rows = raw[32+MODEL_BYTES..].chunks_exact(40).map(|row| {
        std::array::from_fn(|j| f64::from_le_bytes(row[8*j..8*j+8].try_into().unwrap()))
    }).collect::<Vec<[f64;5]>>();
    let result = model.forward(&rows,mode).unwrap();
    let mut out = b"HCSO011\0".to_vec();
    out.extend(&raw[8..32]);
    state(&mut out, &result.state);
    append(&mut out, &result.features);
    append(&mut out, &result.logits);
    append(&mut out, &result.event_count);
    append(&mut out, &[result.maximum_mass_error, result.minimum_probability]);
    assert_eq!(out.len(), 3456);
    assert_eq!(result.trace.len(), if mode == TraceMode::Retain { steps } else { 0 });
    for step in &result.trace {
        state(&mut out, &step.state);
        for pair in &step.observations { append(&mut out, pair); }
        append(&mut out, &step.drive);
        append(&mut out, &step.target);
        append(&mut out, &step.velocity);
        append(&mut out, &step.events);
    }
    assert_eq!(out.len(), 3456+3584*result.trace.len());
    io::stdout().write_all(&out).unwrap();
}
